# HTTP Entrypoint (Gin)

## Rules

- **Handler** — a struct with methods, each returns `gin.HandlerFunc`; no plain handler functions
- **HTTP responses** — only via `gosdk-http-core/pkg/response`; no direct `c.JSON(...)`
- **An incoming call with an external contract** (a partner's webhook whose protocol fixes the status codes and the body): `validators.ValidateRequestBody` answers 422 in the SDK envelope — bind with `binding.JSON.BindBody` and answer what the protocol says (400 with its text) through the `Raw` helpers of `response` (`FormattedRawResponse`, `ErrorResponseWithStatusRaw`), the response type — the protocol's body, not `structures.Response[T]`; Swagger describes the protocol's shape. Own API — the rules below.
- **Validation** — only via `validators` from `gosdk-http-core`, no manual validation:
  ```go
  // GET / query parameters
  request := indexRequest{}
  if ok := validators.ValidateRequestQuery(c, &request); !ok {
      return
  }

  // POST / PUT / PATCH / body
  request := createRequest{}
  if ok := validators.ValidateRequestBody(c, &request); !ok {
      return
  }
  ```
- **Request DTO** — `validation.Request` embed is mandatory; type unexported — language [#unexported-by-default](../../../go/conventions.md#unexported-by-default)
- **Response DTO** — `structures.Response[T]` embed is mandatory; type unexported — language [#unexported-by-default](../../../go/conventions.md#unexported-by-default)
- **Order in a handler**: validation → Request→Domain mapping → service call → Domain→Response mapping → HTTP response
- All endpoints carry Swagger annotations: `@Security` on a route with auth and **all** codes the route actually returns (`../../../backend/architecture/rest-api.md`, «Documentation»): 401/403 — behind auth and permission, 422 — validation (and path id), 404 — by ID, 400/413/415 — strict body. Standard errors — ready SDK structs:
  ```go
  // @Failure 400 {object} structures.BadRequestErrorResponse
  // @Failure 401 {object} structures.BadRequestErrorResponse
  // @Failure 403 {object} structures.ForbiddenErrorResponse
  // @Failure 404 {object} structures.NotFoundErrorResponse
  // @Failure 413 {object} structures.BadRequestErrorResponse
  // @Failure 415 {object} structures.BadRequestErrorResponse
  // @Failure 422 {object} structures.ValidationErrorResponse
  // @Failure 500 {object} structures.InternalServerResponse
  ```
- **Long responses under `HANDLER_TIMEOUT`**: http-core ≥ v1.7.0 — the stream or file route is exempted with `gin.WithoutHandlerTimeout(method, fullPath)` and gets its own `gin.WriteDeadline(d)` (`capabilities.md`, «Long response»). Older: the SDK's timeout writer buffers a non-streaming response whole — a file response calls `Flush` before writing the body; SSE and other streams outlive the handler timeout and `WriteTimeout` only by their own route timeout, or the client reconnects (`Last-Event-ID`, replay from a bounded buffer) before the limit.
- **Middleware** — only named functions, no anonymous functions in `Use(...)`. Standard ones — `gosdk-http-core/pkg/middleware`:
  ```go
  // good
  service.Use(middleware.RequestInfoMiddleware(a))
  router.Use(appInfoMiddleware(appInfo)) // own, named, lives in the service

  // bad
  service.Use(func(c *gin.Context) { ... })
  ```
- **Own middleware** needed by one service (special router, own listener, specific check) — a named function **in the service itself**, next to the router or kernel using it, with a test; not a violation, not moved to the SDK. Only what several services need goes into `gosdk-http-core` (gateway, review 2026-09: `appInfoMiddleware` for the data-plane listener stayed in the gateway).
- <a id="middleware-abort"></a>**Middleware or a handler stops a request with an error only through an error response** — `response.ErrorResponse(c, err)` (or another `response.*` error helper; it aborts the request itself), then `return`: `FormattedResponseMiddleware` writes the response from the context, and without it an aborted request is not an error — before http-core v1.8.0 a bare `c.Abort()` gives 200 `{"success":true,"data":null}` and `c.AbortWithStatus(401)` — 401 with the same success body; from v1.8.0 `c.AbortWithStatus(4xx/5xx)` — that status with the SDK's generic error body, a bare `c.Abort()` — 500 and ERROR in the log (`abort-without-response`); `c.AbortWithStatus(<400)` without a body (CORS preflight 204) — left as is, allowed. A client that went away (`context.Canceled`) — also through an error response (`../capabilities.md`, «Client cancelled the request»), not a bare `c.Abort()`.

  ```go
  // Bad: the client gets 200 {"success":true} (http-core < v1.8.0) or 500 — not 401
  func bearerAuth(c *gin.Context) {
  	if !valid(c) {
  		c.Abort()
  		return
  	}
  	c.Next()
  }

  // Good: the response is in the context, FormattedResponseMiddleware writes 401
  func bearerAuth(c *gin.Context) {
  	if !valid(c) {
  		response.ErrorResponse(c, exception.NewUntrackableHttpException(http.StatusUnauthorized, errUnauthorized, nil)) // aborts the request
  		return
  	}
  	c.Next()
  }
  ```

## Packages

Paths as in the reference example's `go.mod`:
- `github.com/exgamer/gosdk-http-core/pkg/response`
- `github.com/exgamer/gosdk-http-core/pkg/validators`
- `github.com/exgamer/gosdk-http-core/pkg/gin/validation`
- `github.com/exgamer/gosdk-http-core/pkg/middleware`
- `github.com/exgamer/gosdk-http-core/pkg/structures`

Reference example for all samples below — `../../examples/tariff/internal/entrypoints/admin/http/billing/tariff/` (`request.go`, `mapper.go`, `handler.go`, `routes.go`).

## request.go

`validation.Request` embed is mandatory; all rules — in the `binding` tag (gin validator, `SetTagName("binding")`; `ValidateRequest*` ignores the `validate` tag — a rule there is silently unchecked, tag `validate-tag-ignored`; verified by the reference example test `TestHandler_Index_PageBound`); bounds — per `../../../backend/architecture/rest-api.md`, «Input validation»: `*_id` — `gt=0`, strings — `max`, numbers — upper bound, enum — `oneof`, `page` — `lte=10000` (more — 422), `per_page` — `lte=100`. The tag bound is a format bound: a literal, also when it equals a domain constant (`lte=1440` and `MaxGraceMinutes` — the tag cannot reference a constant, the business rule stays in the domain validator); values from a domain list — own rule (`CustomValidationRules`, `currency`), the bound stays in the tag next to it (`max=3,currency`). `page` 0/not passed (`uint` 0) → 1 in the entrypoint mapper, before the offset is computed (`../../../backend/architecture/rest-api.md`, «Input validation», tag `list-params-contract`), `per_page` not passed → 30 (`../infra/postgres.md`, «Pagination»):

```go
// indexRequest Tariff list filter
type indexRequest struct {
	validation.Request
	ParkingID uint `form:"parking_id" binding:"omitempty,gt=0"`
	Page      uint `form:"page" binding:"omitempty,lte=10000"`
	PerPage   uint `form:"per_page" binding:"omitempty,lte=100"`
}

// createRequest Tariff creation
type createRequest struct {
	validation.Request
	ParkingID    uint   `json:"parking_id" binding:"required,gt=0"`
	Name         string `json:"name" binding:"required,max=255"`
	Currency     string `json:"currency" binding:"required,max=3,currency"`
	GraceMinutes uint   `json:"grace_minutes" binding:"lte=1440"`
	Price        uint   `json:"price" binding:"required,gt=0,lte=100000000"`
}
```

## response.go

`structures.Response[T]` embed is mandatory:

```go
// tariffData Tariff in the response
type tariffData struct {
	ID        uint   `json:"id"`
	ParkingID uint   `json:"parking_id"`
	Name      string `json:"name"`
	Price     uint   `json:"price"`
}

type tariffResponse struct {
	structures.Response[tariffData]
}
```

## mapper.go

Request — into the mapper by value; mapper on `nil` — language [#mapper-nil](../../../go/conventions.md#mapper-nil), form in the reference example — `../infra.md`, «Rules».

```go
func createRequestToParams(request createRequest) *tariffworkflow.CreateTariffParams {
	return &tariffworkflow.CreateTariffParams{
		ParkingID:    request.ParkingID,
		Name:         request.Name,
		Currency:     common.Currency(request.Currency),
		GraceMinutes: request.GraceMinutes,
		Price:        request.Price,
	}
}

func tariffToData(tariff *tariffdomain.Tariff) *tariffData {
	if tariff == nil {
		return nil
	}

	return &tariffData{
		ID:        tariff.ID,
		ParkingID: tariff.ParkingID,
		Name:      tariff.Name,
		Price:     tariff.Price,
	}
}
```

## handler.go

```go
func NewHandler(tariffService *tariffdomain.Service, createTariffWorkflow *tariffworkflow.CreateTariffWorkflow) *Handler {
	return &Handler{
		tariffService:        tariffService,
		createTariffWorkflow: createTariffWorkflow,
	}
}

type Handler struct {
	tariffService        *tariffdomain.Service
	createTariffWorkflow *tariffworkflow.CreateTariffWorkflow
}

// @Summary		Create a tariff
// @Description	Price — not above the parking limit, otherwise 422; parking_id of an inaccessible parking — 403
// @Tags			admin-tariff
// @Accept			json
// @Produce		json
// @Param			message	body	createRequest	true	"Tariff"
// @Security		BearerAuth
// @Success		201	{object}	tariffResponse
// @Failure		400	{object}	structures.BadRequestErrorResponse
// @Failure		401	{object}	structures.BadRequestErrorResponse
// @Failure		403	{object}	structures.ForbiddenErrorResponse
// @Failure		413	{object}	structures.BadRequestErrorResponse
// @Failure		415	{object}	structures.BadRequestErrorResponse
// @Failure		422	{object}	structures.ValidationErrorResponse
// @Failure		500	{object}	structures.InternalServerResponse
// @Router			/api/admin/v1/billing/tariffs [post]
func (h *Handler) Create() gin.HandlerFunc {
	return func(c *gin.Context) {
		request := createRequest{}
		if ok := validators.ValidateRequestBody(c, &request); !ok {
			return
		}

		scope, err := adminmiddleware.ParkingScopeFromContext(c.Request.Context())
		if err != nil {
			response.ErrorResponse(c, err)

			return
		}

		if !scope.Allows(request.ParkingID) {
			response.ErrorResponseUntrackableSentry(c, http.StatusForbidden, errors.New("нет доступа к парковке"), nil)

			return
		}

		tariff, err := h.createTariffWorkflow.Exec(c.Request.Context(), createRequestToParams(request))
		if err != nil {
			response.ErrorResponse(c, err)

			return
		}

		response.SuccessCreated(c, tariffToData(tariff))
	}
}
```

Reading a path parameter (`:id` in the route). Invalid id — **422**, convert the `GetIntQueryParam` error into `ValidationException` (`../exceptions.md`, «In the handler»; tag `request-missing-bounds`; existing `response.BadRequest` (400) — inherited, level — `approaches/process/review-tags.md`):

```go
id, err := validators.GetIntQueryParam(c, "id")
if err != nil {
	response.ErrorResponse(c, exception.NewValidationException(map[string]any{"id": "id должен быть положительным целым числом"}, false))

	return
}
```

> `GetIntQueryParam` reads a **path parameter** via `c.Param(name)` despite its name — correct for `/:id` routes.

> The `GetIntQueryParam` limit below `bigint` is an SDK limit, not a finding (`../../../backend/architecture/rest-api.md`, «Input validation»): in `gosdk-http-core` 1.0.14 and 1.1.0 (check — `regex.StringIsPositiveInt` from `gosdk-core` 1.0.9–1.1.0) it accepts at most 18 digits, `id` ≥ 10^18 — error, hence 422; the SDK error text "Max: 2147483647" is wrong — do not return it in the response. Another project version — verify against `../reference/` and that version's source.

Swaggo path parameters — `:id` (Gin style) or `{id}` in `@Router`; both fine. An action on a record — `POST` to a verb subresource (`../../../backend/architecture/rest-api.md`, «Methods»), not `DELETE`:
```go
// @Router /api/admin/v1/billing/tariffs/{id}/set-default [post]
```

## routes.go

URL — `/api/<context>/<version>/<domain>/<module>/<entity>` (scheme — slot `org.api`, «URL scheme»; general — `../../../backend/architecture/rest-api.md`, «URL»; a module equal to the entity is not repeated): group `/api` → `/<context>/<version>/<domain>` → entity routes.

`SetRoutes(a, router, handler, auth…)` — router and auth middleware are built by `module.go` and passed as arguments (`../../structure.md`, «Bootstrap / Application Layer», «Module routes»); no container in `routes.go` (`di-resolve-in-business-code`), `a` — only for SDK middleware; `SetRoutes` returns no error. 4+ parameters of `SetRoutes` — not `too-many-params` (`core/style.md`, «Code form»).

Each module has its own group with the full middleware chain: `RequestInfo` → `Logger` (except a group with secrets or a body of arbitrary schema, below) → `Debug` → `Sentry` → `FormattedResponse` (except a group without `response.*`, below) → `Metrics` → auth, if the routes need it → routes. A group of `admin`/`client` without auth while other groups of the context have it — `missing-auth-middleware`; public on purpose — `//nolint:gocheck // <reason>` on the group line. No shared group or chain helper across a context's modules: a module's `routes.go` shows its whole chain; the same chain in modules of one context — not `infra-logic-duplicated`.

Mandatory middleware (missing — tag `sdk-middleware-missing`):
- `middleware.RequestInfoMiddleware(a)`
- `middleware.LoggerMiddleware()` — except a group with secrets in the request or a body of arbitrary schema (proxy, passthrough) (below)
- `middleware.DebugMiddleware()`
- `middleware.SentryMiddleware()`
- `middleware.MetricsMiddleware(a)`

`middleware.FormattedResponseMiddleware()` — also mandatory (tag `response-middleware-missing`): `response.Success`/`ErrorResponse`/`Raw*` only put data into the context; it writes the body — without it the response is empty. Not needed only for a group whose handlers do not call `response.*`.

`LoggerMiddleware` at DEBUG logs the request body and headers (http-core ≥ v1.11.0 masks the SDK key list in a JSON body and a form, own names — `SENSITIVE_KEYS`; older — the body as is): a group with endpoints accepting passwords, tokens, secrets, API keys (login, password change, HMAC, `Api-Key`) — without it or with those endpoints excluded, reason in a comment in `routes.go` (`sensitive-data-in-logs`; reference example — `examples/tariff/internal/entrypoints/integration/http/billing/tariff/routes.go`). A group whose body has an arbitrary schema (proxy, passthrough) — without it: key-list masking does not know its keys, only request metadata goes to the log (`../../security.md`, `sensitive-data-in-logs`). A secret request **header** other than `Authorization` and `Cookie` (CSRF token, `Api-Key`, signature) — `LoggerMiddleware` logs it at DEBUG and `SentryMiddleware` sends it with a tracked error at any level (`../capabilities.md`, «HTTP (incoming)»): a service middleware right after `RequestInfo`, before `Logger`, moves its value into `context.Context` and masks the header; the check reads the value from the context.

Mandatory order: SDK stack → `FormattedResponseMiddleware` and metrics → auth (its refusals are wrapped by `FormattedResponseMiddleware`, hence after it) → context scope (only a group whose requests carry the owner id) → route permission (`RequirePermissionMiddleware`) → `RequireJSONBodyMiddleware` on routes with a body — JSON only; the size limit — `ValidateRequestBody` at http-core ≥ v1.11.0 (`../../structure.md`, «Entrypoint Layer») → handler:

```go
func SetRoutes(a *app.App, router *gin.Engine, handler *Handler, adminAuth gin.HandlerFunc) {
	service := router.Group("/api")
	{
		service.Use(middleware.RequestInfoMiddleware(a)) // fills request info
		service.Use(middleware.LoggerMiddleware())       // formatted logs
		service.Use(middleware.DebugMiddleware())        // debug info in the response
		service.Use(middleware.SentryMiddleware())       // sends errors to Sentry

		billing := service.Group("/admin/v1/billing")
		{
			billing.Use(middleware.FormattedResponseMiddleware()) // formatted response
			billing.Use(middleware.MetricsMiddleware(a))          // Prometheus metrics
			// FormattedResponseMiddleware wraps auth middleware refusals — they go after it
			billing.Use(adminAuth)
			billing.Use(adminmiddleware.ResolveAdminParkingsMiddleware()) // scope into context.Context: requests carry parking_id

			billing.GET("/tariffs/:id", adminmiddleware.RequirePermissionMiddleware("parking.admin.tariffs.view"), handler.View())
			billing.POST("/tariffs", adminmiddleware.RequirePermissionMiddleware("parking.admin.tariffs.create"), adminmiddleware.RequireJSONBodyMiddleware(), handler.Create())
			billing.POST("/tariffs/:id/set-default", adminmiddleware.RequirePermissionMiddleware("parking.admin.tariffs.update"), handler.SetDefault())
		}
	}
}
```

## Response helpers

```go
response.Success(c, data)                  // 200
response.SuccessCreated(c, data)           // 201
response.SuccessDeleted(c, nil)            // 204
response.BadRequest(c, err, nil)           // 400
response.NotFound(c, err, nil)             // 404
response.InternalServerError(c, err, nil)  // 500
response.ErrorResponse(c, err)             // auto by AppException type

response.ErrorResponseUntrackableSentry(c, http.StatusForbidden, err, nil) // given status without sending to Sentry: expected 401/403/415 refusals from middleware and handler
```

List — the SDK's `pagination.Paginated[{E}Data]` as is (items remapped by the mapper, the `Pagination` block — the one the repository returned): the reference list format for all stacks (slot `org.api`, «Response format»). Own list response type with other keys or recomputed `pagination` — tag `pagination-format`. Reference example — `examples/tariff/internal/entrypoints/admin/http/billing/tariff/mapper.go` (`paginatedToData`).
