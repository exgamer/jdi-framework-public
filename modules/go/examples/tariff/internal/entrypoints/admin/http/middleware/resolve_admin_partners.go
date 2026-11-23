package middleware

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"strconv"
	"strings"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
	admindomain "example.com/parking-service/internal/domains/identity/admin"
	"example.com/parking-service/pkg/httpchain"
	"example.com/parking-service/pkg/httpresponse"
	"example.com/parking-service/pkg/requestbody"
)

const partnerIDParam = "partner_id"

type partnerScopeContextKey struct{}

// ResolveAdminPartnersMiddleware Скоуп партнёров администратора в контекст; partner_id из query или JSON-тела вне скоупа — 403;
// непустое тело не JSON — 415, больше 1 МБ — 413, не один объект или повтор partner_id — 400.
// Ставится после JWTAuthMiddleware: без администратора в контексте — 500, маршрут собран неверно
func ResolveAdminPartnersMiddleware(response *httpresponse.Writer) httpchain.Middleware {
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			admin, ok := AdminFromContext(r.Context())
			if !ok {
				response.InternalError(w, r, errors.New("resolve admin partners: no admin in context, JWTAuthMiddleware is missing on the route"))

				return
			}

			body, err := requestbody.ReadLimited(w, r, requestbody.DefaultLimit)
			if err != nil {
				response.BodyError(w, r, err)

				return
			}

			if len(body) > 0 && !isJSON(r) {
				response.Error(w, r, http.StatusUnsupportedMediaType, "тело запроса — только application/json")

				return
			}

			requestedIDs, err := requestedPartnerIDs(r, body)
			if err != nil {
				response.BodyError(w, r, err)

				return
			}

			scope := accessiblePartnerScope(admin)
			for _, requestedID := range requestedIDs {
				if !scope.Allows(requestedID) {
					response.Error(w, r, http.StatusForbidden, "нет доступа к партнёру")

					return
				}
			}

			ctx := context.WithValue(r.Context(), partnerScopeContextKey{}, scope)
			next.ServeHTTP(w, r.WithContext(ctx))
		})
	}
}

// PartnerScopeFromContext Скоуп партнёров текущего администратора; false — маршрут собран без ResolveAdminPartnersMiddleware
func PartnerScopeFromContext(ctx context.Context) (tariffdomain.PartnerScope, bool) {
	scope, ok := ctx.Value(partnerScopeContextKey{}).(tariffdomain.PartnerScope)

	return scope, ok
}

// accessiblePartnerScope All: true — только у super-admin; у остальных — их партнёры: без партнёров не видно ничего
func accessiblePartnerScope(admin *admindomain.Admin) tariffdomain.PartnerScope {
	if admin.IsSuperAdmin() {
		return tariffdomain.PartnerScope{All: true}
	}

	return tariffdomain.PartnerScope{IDs: append([]int64{}, admin.AllowedPartnerIDs...)}
}

// requestedPartnerIDs partner_id из query и тела. Значение не число — пропускается: формат проверит обработчик (422)
func requestedPartnerIDs(r *http.Request, body []byte) ([]int64, error) {
	var ids []int64

	if id, err := strconv.ParseInt(r.URL.Query().Get(partnerIDParam), 10, 64); err == nil {
		ids = append(ids, id)
	}

	if len(body) == 0 {
		return ids, nil
	}

	bodyID, err := bodyPartnerID(body)
	if err != nil {
		return nil, err
	}

	if bodyID != nil {
		ids = append(ids, *bodyID)
	}

	return ids, nil
}

// bodyPartnerID partner_id верхнего уровня JSON-объекта. Ключ сравнивается без учёта регистра, как в encoding/json,
// которым разбирает обработчик: тело — не один объект или ключ повторён — requestbody.ErrMalformed
func bodyPartnerID(body []byte) (*int64, error) {
	decoder := json.NewDecoder(bytes.NewReader(body))

	if token, err := decoder.Token(); err != nil || token != json.Delim('{') {
		return nil, requestbody.ErrMalformed
	}

	var partnerID *int64

	seen := false

	for decoder.More() {
		key, value, err := nextField(decoder)
		if err != nil {
			return nil, err
		}

		if !strings.EqualFold(key, partnerIDParam) {
			continue
		}

		if seen {
			return nil, fmt.Errorf("%w: partner_id repeated", requestbody.ErrMalformed)
		}

		seen = true

		var id int64
		if err := json.Unmarshal(value, &id); err == nil {
			partnerID = &id
		}
	}

	if token, err := decoder.Token(); err != nil || token != json.Delim('}') {
		return nil, requestbody.ErrMalformed
	}

	if _, err := decoder.Token(); !errors.Is(err, io.EOF) {
		return nil, requestbody.ErrMalformed
	}

	return partnerID, nil
}

func nextField(decoder *json.Decoder) (string, json.RawMessage, error) {
	token, err := decoder.Token()
	if err != nil {
		return "", nil, requestbody.ErrMalformed
	}

	key, ok := token.(string)
	if !ok {
		return "", nil, requestbody.ErrMalformed
	}

	var value json.RawMessage
	if err := decoder.Decode(&value); err != nil {
		return "", nil, requestbody.ErrMalformed
	}

	return key, value, nil
}
