// Package requestbody Чтение тела запроса с пределом размера и строгий разбор JSON-объекта
package requestbody

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
)

// DefaultLimit Предел тела запроса с JSON-объектом
const DefaultLimit = 1 << 20

var (
	// ErrTooLarge Тело больше предела — 413
	ErrTooLarge = errors.New("request body too large")
	// ErrMalformed Тело — не ровно один JSON-объект — 400
	ErrMalformed = errors.New("request body is not a single JSON object")
)

// ReadLimited Тело не больше limit байт; нет тела — nil, Body остаётся http.NoBody. Прочитанное тело возвращается в запрос
func ReadLimited(w http.ResponseWriter, r *http.Request, limit int64) ([]byte, error) {
	if r.Body == nil || r.Body == http.NoBody {
		return nil, nil
	}

	body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, limit))

	var maxBytesErr *http.MaxBytesError
	if errors.As(err, &maxBytesErr) {
		return nil, ErrTooLarge
	}

	if err != nil {
		return nil, fmt.Errorf("read request body failed: %w", err)
	}

	if len(body) == 0 {
		r.Body = http.NoBody

		return nil, nil
	}

	r.Body = io.NopCloser(bytes.NewReader(body))

	return body, nil
}

// Decode Тело не больше DefaultLimit — ровно один JSON-объект в dst; нет тела — ErrMalformed
func Decode(w http.ResponseWriter, r *http.Request, dst any) error {
	body, err := ReadLimited(w, r, DefaultLimit)
	if err != nil {
		return err
	}

	return DecodeObject(body, dst)
}

// DecodeObject Ровно один JSON-объект без хвоста; тип поля не совпал — *json.UnmarshalTypeError в цепочке ошибки
func DecodeObject(body []byte, dst any) error {
	trimmed := bytes.TrimSpace(body)
	if len(trimmed) == 0 || trimmed[0] != '{' {
		return ErrMalformed
	}

	decoder := json.NewDecoder(bytes.NewReader(trimmed))

	err := decoder.Decode(dst)

	var typeErr *json.UnmarshalTypeError
	if errors.As(err, &typeErr) {
		return fmt.Errorf("decode request body failed: %w", err)
	}

	if err != nil {
		return fmt.Errorf("%w: %w", ErrMalformed, err)
	}

	if _, err := decoder.Token(); !errors.Is(err, io.EOF) {
		return ErrMalformed
	}

	return nil
}
