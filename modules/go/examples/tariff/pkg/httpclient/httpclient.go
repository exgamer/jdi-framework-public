// Package httpclient Клиент внешнего HTTP-сервиса: базовый URL, таймаут попытки, ID запроса в заголовке,
// повтор GET на временной ошибке, JSON ответа с пределом размера. Сбой — типизированная ошибка: ответил ошибкой или мусором — ErrBadResponse,
// не ответил вовремя — ErrTimeout, недоступен — ErrUnavailable; HTTP-код по ним выбирает точка входа
package httpclient

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math/rand/v2"
	"net"
	"net/http"
	"strings"
	"time"

	"example.com/parking-service/pkg/requestid"
)

const (
	// maxResponseBytes Предел тела ответа: внешний сервис не забьёт память
	maxResponseBytes = 1 << 20
	// maxAttempts Попыток GET на временной ошибке, включая первую
	maxAttempts = 3
	// baseDelay Пауза перед второй попыткой; дальше — вдвое больше, плюс случайная доля
	baseDelay = 100 * time.Millisecond
)

var (
	// ErrBadResponse Ответ не 2xx или не разбирается
	ErrBadResponse = errors.New("upstream bad response")
	// ErrTimeout Сервис не ответил за таймаут клиента
	ErrTimeout = errors.New("upstream timeout")
	// ErrUnavailable Соединение не установлено: отказ, DNS, сеть
	ErrUnavailable = errors.New("upstream unavailable")
)

// StatusError Ответ не 2xx; тело не читается — у сервисов оно бывает не JSON. В цепочке — ErrBadResponse
type StatusError struct {
	Method     string
	URL        string
	StatusCode int
}

func (e *StatusError) Error() string {
	return fmt.Sprintf("%s %s: status %d", e.Method, e.URL, e.StatusCode)
}

func (e *StatusError) Unwrap() error {
	return ErrBadResponse
}

// IsStatus Ошибка — ответ с этим кодом
func IsStatus(err error, statusCode int) bool {
	var statusErr *StatusError

	return errors.As(err, &statusErr) && statusErr.StatusCode == statusCode
}

// New baseURL — со схемой, хвостовой «/» снимается; timeout — на одну попытку, обязателен: без него зависший сервис держит запрос без предела.
// Общий срок операции со всеми повторами — дедлайн ctx; без дедлайна — timeout на каждую попытку плюс паузы
func New(baseURL string, timeout time.Duration) *Client {
	return &Client{
		baseURL:   strings.TrimRight(baseURL, "/"),
		http:      &http.Client{Timeout: timeout},
		opTimeout: maxAttempts*timeout + maxBackoff(),
	}
}

type Client struct {
	baseURL   string
	http      *http.Client
	opTimeout time.Duration
}

// GetJSON GET baseURL+path, тело ответа 2xx — в dst. Временная ошибка (таймаут, обрыв, 502/503/504) повторяется
// до maxAttempts с экспоненциальной паузой и джиттером, пока пауза укладывается в дедлайн ctx; 4xx не повторяется
func (c *Client) GetJSON(ctx context.Context, path string, dst any) error {
	if _, ok := ctx.Deadline(); !ok {
		var cancel context.CancelFunc
		ctx, cancel = context.WithTimeout(ctx, c.opTimeout)
		defer cancel()
	}

	url := c.baseURL + path

	var err error

	for attempt := 1; attempt <= maxAttempts; attempt++ {
		err = c.getOnce(ctx, url, dst)
		if !isTemporary(err) || attempt == maxAttempts {
			return err
		}

		if waitErr := wait(ctx, backoff(attempt)); waitErr != nil {
			return err
		}
	}

	return err
}

func (c *Client) getOnce(ctx context.Context, url string, dst any) error {
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, url, http.NoBody)
	if err != nil {
		return fmt.Errorf("build request failed (url=%s): %w", url, err)
	}

	request.Header.Set("Accept", "application/json")

	if id, ok := requestid.FromContext(ctx); ok {
		request.Header.Set(requestid.HeaderName, id)
	}

	response, err := c.http.Do(request)
	if err != nil {
		return fmt.Errorf("send request failed (url=%s): %w", url, classify(err))
	}
	defer response.Body.Close()

	if response.StatusCode < 200 || response.StatusCode > 299 {
		return &StatusError{Method: request.Method, URL: url, StatusCode: response.StatusCode}
	}

	if err := json.NewDecoder(io.LimitReader(response.Body, maxResponseBytes)).Decode(dst); err != nil {
		return fmt.Errorf("decode response failed (url=%s): %w", url, errors.Join(ErrBadResponse, err))
	}

	return nil
}

// isTemporary Повтор может помочь: сервис не ответил, оборвал соединение или сам сообщил о временном сбое
func isTemporary(err error) bool {
	if errors.Is(err, ErrTimeout) || errors.Is(err, ErrUnavailable) {
		return true
	}

	var statusErr *StatusError
	if !errors.As(err, &statusErr) {
		return false
	}

	switch statusErr.StatusCode {
	case http.StatusBadGateway, http.StatusServiceUnavailable, http.StatusGatewayTimeout:
		return true
	default:
		return false
	}
}

// maxBackoff Верхняя граница суммы пауз между попытками (с джиттером до половины)
func maxBackoff() time.Duration {
	var total time.Duration
	for attempt := 1; attempt < maxAttempts; attempt++ {
		delay := baseDelay << (attempt - 1)
		total += delay + delay/2
	}

	return total
}

// backoff baseDelay·2^(attempt-1) плюс джиттер до половины: повторы разных клиентов не приходят разом
func backoff(attempt int) time.Duration {
	delay := baseDelay << (attempt - 1)

	return delay + rand.N(delay/2)
}

// wait Пауза перед повтором; дедлайн ctx раньше конца паузы или отмена — повтора нет
func wait(ctx context.Context, delay time.Duration) error {
	if deadline, ok := ctx.Deadline(); ok && time.Until(deadline) < delay {
		return context.DeadlineExceeded
	}

	timer := time.NewTimer(delay)
	defer timer.Stop()

	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-timer.C:
		return nil
	}
}

// classify Отмена запроса клиентом остаётся context.Canceled: это не сбой сервиса
func classify(err error) error {
	var netErr net.Error

	switch {
	case errors.Is(err, context.Canceled):
		return err
	case errors.Is(err, context.DeadlineExceeded), errors.As(err, &netErr) && netErr.Timeout():
		return errors.Join(ErrTimeout, err)
	default:
		return errors.Join(ErrUnavailable, err)
	}
}
