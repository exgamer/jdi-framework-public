package middleware

import (
	"mime"
	"net/http"

	"example.com/parking-service/pkg/httpchain"
	"example.com/parking-service/pkg/httpresponse"
)

// RequireJSONMiddleware Маршрут с телом принимает только application/json, иначе 415: форма или multipart
// обошли бы проверку partner_id, которую ResolveAdminPartnersMiddleware делает по JSON
func RequireJSONMiddleware(response *httpresponse.Writer) httpchain.Middleware {
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if !isJSON(r) {
				response.Error(w, r, http.StatusUnsupportedMediaType, "тело запроса — только application/json")

				return
			}

			next.ServeHTTP(w, r)
		})
	}
}

func isJSON(r *http.Request) bool {
	mediaType, _, err := mime.ParseMediaType(r.Header.Get("Content-Type"))

	return err == nil && mediaType == "application/json"
}
