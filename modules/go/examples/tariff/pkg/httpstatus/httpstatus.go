// Package httpstatus Код ответа, записанный обработчиком: для лога и метрик запроса
package httpstatus

import "net/http"

// Recorder Обёртка ResponseWriter; обработчик не вызвал WriteHeader — 200
type Recorder struct {
	http.ResponseWriter
	Status int
}

func NewRecorder(w http.ResponseWriter) *Recorder {
	return &Recorder{ResponseWriter: w, Status: http.StatusOK}
}

func (r *Recorder) WriteHeader(status int) {
	r.Status = status
	r.ResponseWriter.WriteHeader(status)
}
