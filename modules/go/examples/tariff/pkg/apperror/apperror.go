// Package apperror Ошибки, которые видит клиент: вид определяет HTTP-код, Message и Fields — текст для клиента.
// Домен объявляет ими свои sentinel-ошибки; в HTTP-код их переводит один httpresponse.Writer.Failure
package apperror

import (
	"maps"
	"slices"
	"strings"
)

// Kind Вид ошибки для клиента
type Kind int

const (
	// KindNotFound Записи нет или она вне скоупа актора — 404
	KindNotFound Kind = iota + 1
	// KindValidation Значения нарушают правила, сообщения по полям — 422
	KindValidation
	// KindUnprocessable Операция недопустима в текущем состоянии записи — 422
	KindUnprocessable
)

// Error Ошибка для клиента; сравнение sentinel — errors.Is, разбор — errors.As
type Error struct {
	Kind    Kind
	Message string
	// Fields Поле запроса → сообщение; только у KindValidation
	Fields map[string]string
}

func (e *Error) Error() string {
	if len(e.Fields) == 0 {
		return e.Message
	}

	return e.Message + ": " + strings.Join(slices.Sorted(maps.Keys(e.Fields)), ", ")
}

func NotFound(message string) *Error {
	return &Error{Kind: KindNotFound, Message: message}
}

func Unprocessable(message string) *Error {
	return &Error{Kind: KindUnprocessable, Message: message}
}

// Validation Ошибка по полям; вызывающий передаёт непустой fields
func Validation(fields map[string]string) *Error {
	return &Error{Kind: KindValidation, Message: "данные не прошли проверку", Fields: fields}
}
