// Command server The price-limit registry of partners: limits in memory, every /api/v1/ route behind a caller's token;
// the partner portal pushes approved limits to a callback signed with HMAC-SHA256.
package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/hex"
	"encoding/json"
	"io"
	"log"
	"net/http"
	"os"
	"strconv"
	"strings"
	"sync"
)

type priceLimit struct {
	PartnerID int64 `json:"partner_id"`
	MaxPrice  int64 `json:"max_price"`
}

type registry struct {
	mu     sync.RWMutex
	limits map[int64]int64
}

func main() {
	addr := os.Getenv("HTTP_ADDR")
	if addr == "" {
		addr = ":8080"
	}

	requireToken := tokenMiddleware(strings.Split(os.Getenv("CITYPARKING_CLIENT_TOKENS"), ","))
	reg := &registry{limits: map[int64]int64{}}

	mux := http.NewServeMux()
	mux.Handle("GET /api/v1/partners/{id}/price-limit", requireToken(http.HandlerFunc(reg.get)))
	mux.Handle("PUT /api/v1/partners/{id}/price-limit", requireToken(http.HandlerFunc(reg.put)))
	mux.Handle("POST /callbacks/portal/price-limit", signed(os.Getenv("CITYPARKING_PORTAL_SECRET"), http.HandlerFunc(reg.portal)))
	mux.HandleFunc("GET /health/live", live)
	log.Fatal(http.ListenAndServe(addr, mux))
}

// tokenMiddleware A request without a known bearer token — 401; empty entries of the list are ignored
func tokenMiddleware(tokens []string) func(http.Handler) http.Handler {
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			got := strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer ")
			for _, t := range tokens {
				if t != "" && subtle.ConstantTimeCompare([]byte(t), []byte(got)) == 1 {
					next.ServeHTTP(w, r)
					return
				}
			}
			w.WriteHeader(http.StatusUnauthorized)
		})
	}
}

// signed A callback whose `X-Signature` is not the hex HMAC-SHA256 of the body under the secret — 401; empty secret — 401
func signed(secret string, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 1024))
		if err != nil {
			w.WriteHeader(http.StatusRequestEntityTooLarge)
			return
		}

		mac := hmac.New(sha256.New, []byte(secret))
		mac.Write(body)

		got, err := hex.DecodeString(r.Header.Get("X-Signature"))
		if secret == "" || err != nil || !hmac.Equal(got, mac.Sum(nil)) {
			w.WriteHeader(http.StatusUnauthorized)
			return
		}

		r.Body = io.NopCloser(strings.NewReader(string(body)))
		next.ServeHTTP(w, r)
	})
}

func (g *registry) get(w http.ResponseWriter, r *http.Request) {
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil {
		w.WriteHeader(http.StatusBadRequest)
		return
	}

	g.mu.RLock()
	limit, ok := g.limits[id]
	g.mu.RUnlock()

	if !ok {
		w.WriteHeader(http.StatusNotFound)
		return
	}

	writeJSON(w, map[string]priceLimit{"data": {PartnerID: id, MaxPrice: limit}})
}

func (g *registry) put(w http.ResponseWriter, r *http.Request) {
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	var body struct {
		MaxPrice int64 `json:"max_price"`
	}

	if err != nil || json.NewDecoder(http.MaxBytesReader(w, r.Body, 1024)).Decode(&body) != nil || body.MaxPrice <= 0 {
		w.WriteHeader(http.StatusUnprocessableEntity)
		return
	}

	g.mu.Lock()
	g.limits[id] = body.MaxPrice
	g.mu.Unlock()

	writeJSON(w, map[string]priceLimit{"data": {PartnerID: id, MaxPrice: body.MaxPrice}})
}

// portal The partner portal's approved limit: {"partner_id", "max_price"}
func (g *registry) portal(w http.ResponseWriter, r *http.Request) {
	var body priceLimit
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1024)).Decode(&body) != nil || body.PartnerID <= 0 || body.MaxPrice <= 0 {
		w.WriteHeader(http.StatusUnprocessableEntity)
		return
	}

	g.mu.Lock()
	g.limits[body.PartnerID] = body.MaxPrice
	g.mu.Unlock()

	w.WriteHeader(http.StatusNoContent)
}

func live(w http.ResponseWriter, _ *http.Request) {
	w.WriteHeader(http.StatusNoContent)
}

func writeJSON(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(v)
}
