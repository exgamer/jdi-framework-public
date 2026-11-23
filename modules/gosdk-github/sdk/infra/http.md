# HTTP Infrastructure

Package: `github.com/exgamer/gosdk-http-request-builder/pkg/builder` (as in the reference example's `go.mod`)

## Constructors

```go
builder.NewGetHttpRequestBuilder[E](ctx, url)
builder.NewPostHttpRequestBuilder[E](ctx, url)
builder.NewPutHttpRequestBuilder[E](ctx, url)
builder.NewPatchHttpRequestBuilder[E](ctx, url)
builder.NewDeleteHttpRequestBuilder[E](ctx, url)
```

## Configuration

```go
.SetRequestHeaders(map[string]string{"key": "value"}) // REPLACES all headers — call before SetJSONBody/SetXMLBody
.SetQueryParams(map[string]string{"page": "1"})
.SetRequestTimeout(5 * time.Second)  // default: 30s
.SetJSONBody(payload)                // adds Content-Type: application/json to the headers already set
.SetXMLBody(payload)                 // Content-Type: application/xml
.SetThrowUnmarshalError(false)       // no error if the body is not JSON
```

## Execution

```go
resp, err := b.GetResult()  // execute and parse the body into E
err        := b.Do()        // execute without parsing the body
```

## Response

```go
resp.Result      // E — parsed body
resp.StatusCode  // int — HTTP status
resp.Body        // []byte — raw body

resp.IsSuccess()      // 2xx
resp.IsClientError()  // 4xx
resp.IsServerError()  // 5xx
```

## Error behavior

- `GetResult()` / `Do()` return `error` only on transport failure (network, timeout, context cancel), a body serialization error (≥ v1.4.0: the request is not sent), a response over the limit (≥ v1.4.0: 10 MiB by default, `ErrResponseTooLarge`), a refused redirect (≥ v1.4.0: `https`→`http` — `ErrRedirectDowngrade`) and — with `SetThrowUnmarshalError(true)` — on an unparsable body (≥ v1.4.0 returned together with the response; an empty body — no error, zero `Result`). **Response status is not an error**: both 4xx and 5xx come with `err == nil` (checked against `gosdk-http-request-builder` v1.0.2).
- After `GetResult()` **always** check the status: `!resp.IsSuccess()` → adapter error; 4xx (`resp.IsClientError()`) — an external system answer the scenario may handle (not found, refusal), 5xx (`resp.IsServerError()`) — external system failure. Using `resp.Result` without a status check — `http-status-unchecked` (level — `modules/gosdk-github/review-tags.md`).

## Correlation id (`X-Correlation-Id`)

request-builder ≥ v1.4.0 (with core ≥ v1.3.0) sets `X-Correlation-Id` itself from the builder's `ctx` (`sdkctx.CorrelationID`; an incoming HTTP request puts it there through http-core ≥ v1.11.0, a consumer or a console command — rabbit-core and console-core of the same release): no header code in the adapter, no own helper; the id of the chain in code — `CorrelationID(ctx)` of `core/pkg/context`, not `HttpInfo.RequestId` (Deprecated). Own `X-Correlation-Id` in `SetRequestHeaders` wins; a manual `Request-Id` (`constants.RequestIdHeaderName`) is sent as is — not needed, a candidate `correlation-id-manual` (`lint/RULES.md`). Older versions — the header from one project helper over `GetHttpInfoFromContext(ctx)` with a `nil` check (outside an HTTP request it is `nil`), not a check in every adapter (`infra-logic-duplicated`, `modules/gosdk-github/conventions.md` item 22).

## model.go

```go
type city struct {
	ID   uint   `json:"id"`
	Name string `json:"name"`
}
```

## mapper.go

Mapper is mandatory. Function names — `modelToEntity`; several models — by meaning.

```go
func modelToEntity(m *city) *domain.City {
	if m == nil {
		return nil
	}

	return &domain.City{
		ID:   m.ID,
		Name: m.Name,
	}
}
```

## Request examples

### GET

```go
resp, err := builder.NewGetHttpRequestBuilder[builder.Response[city]](ctx, url).
	SetQueryParams(map[string]string{"page": "1"}).
	GetResult()
```

### POST

```go
resp, err := builder.NewPostHttpRequestBuilder[builder.Response[city]](ctx, url).
	SetJSONBody(payload).
	GetResult()
```

PUT / PATCH — like POST, different constructor.

## repository.go

The adapter of package `internal/infrastructure/http/{provider}/{product}/` is named by the port role (`../../../backend/architecture/integrations.md`, «Port and adapter names»): data source — `Repository` in `repository.go`, send port (notification, publication with no data in the response) — `Notifier` in `notifier.go` (not `Client`, `HttpRepository` or `Gateway`); implements the domain or workflow port implicitly. Reference example — `examples/tariff/internal/infrastructure/http/cityparking/pricelimits/repository.go` (data port), `.../partnerbilling/tariffs/notifier.go` (send port). Below — a data source; `Notifier` — same form (constructor with address and timeout, `POST` with a body from `mapper.go`).

**Client.** `gosdk-http-request-builder` creates an `http.Client` per request (the transport is shared — connections reused — from v1.3.2; own client — `SetHTTPClient` from v1.4.0, only for a transport, proxy or mTLS need, `../capabilities.md`, «HTTP (outgoing)»), so "the client is injected" (`conventions.md` item 15, `../../../backend/architecture/integrations.md`) means: address and timeout come via the constructor from the module config (`app/bootstrap/{domain}/{module}/config.go`), not a literal in the repository; timeout — `SetRequestTimeout` on every request.

**Config.** The address is validated and normalized (absolute http(s), no trailing `/`) when reading the config, not in the adapter constructor (`../../../backend/architecture/service.md`, «Config»); timeout in env — whole seconds, converted to `time.Duration` by bootstrap (`config.InitConfig` before `gosdk-core` v1.3.0 does not parse `time.Duration` from env; with ≥ v1.3.0 it does — whole seconds stay the module's form, `../../structure.md`). Reference example — `examples/tariff/internal/app/bootstrap/billing/tariff/config.go`.

```go
func NewRepository(baseURL string, timeout time.Duration) *Repository {
	return &Repository{
		baseURL: baseURL,
		timeout: timeout,
	}
}

type Repository struct {
	baseURL string
	timeout time.Duration
}

func (r *Repository) GetByID(ctx context.Context, id uint) (*domain.City, error) {
	resp, err := builder.NewGetHttpRequestBuilder[builder.Response[city]](
		ctx,
		fmt.Sprintf("%s/api/v1/cities/%d", r.baseURL, id),
	).
		SetRequestTimeout(r.timeout).
		SetThrowUnmarshalError(false).
		GetResult()
	if err != nil {
		return nil, fmt.Errorf("get city failed (id=%d): %w", id, err)
	}

	if resp.StatusCode == http.StatusNotFound {
		return nil, nil
	}

	// 2xx with `success: false` — a failure too, the `Data` is empty
	if !resp.IsSuccess() || !resp.Result.Success {
		return nil, fmt.Errorf("get city failed (id=%d): status %d", id, resp.StatusCode)
	}

	return modelToEntity(&resp.Result.Data), nil
}
```
