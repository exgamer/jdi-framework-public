# github.com/exgamer/gosdk-http-request-builder v1.4.0

## `github.com/exgamer/gosdk-http-request-builder/pkg/builder`

- Constants: `CorrelationIdHeaderName` — CorrelationIdHeaderName Заголовок исходящего запроса со сквозным id корреляции. Ставится всегда, если в SetRequestHeaders нет своего X-Correlation-Id (без учёта регистра имени): значение — ручной Request-Id вызывающего, …
- Constants: `DefaultMaxResponseBytes` — DefaultMaxResponseBytes Предел тела ответа, если SetMaxResponseBytes не вызван (или вызван с 0): 10 МиБ. Без предела — SetMaxResponseBytes(math.MaxInt64)
- Variables: `ErrRedirectDowngrade` — ErrRedirectDowngrade Редирект с https на http: запрос не выполняется (секреты не уходят открытым текстом)
- Variables: `ErrResponseTooLarge` — ErrResponseTooLarge Тело ответа больше предела SetMaxResponseBytes (по умолчанию — DefaultMaxResponseBytes)
- `type CallResult struct` — CallResult Итог одного вызова для хука SetOnComplete. StatusCode 0 — ответа нет (сеть, таймаут, отмена, ошибка сборки запроса); Err — ошибка вызова или nil. URL — итоговый адрес с query-параметрами: маскировать секреты в…
- `type HttpRequestBuilder struct`
  - `func NewDeleteHttpRequestBuilder[E any](ctx context.Context, url string) *HttpRequestBuilder[E]`
  - `func NewGetHttpRequestBuilder[E any](ctx context.Context, url string) *HttpRequestBuilder[E]`
  - `func NewPatchHttpRequestBuilder[E any](ctx context.Context, url string) *HttpRequestBuilder[E]`
  - `func NewPostHttpRequestBuilder[E any](ctx context.Context, url string) *HttpRequestBuilder[E]`
  - `func NewPutHttpRequestBuilder[E any](ctx context.Context, url string) *HttpRequestBuilder[E]`
  - `func (b *HttpRequestBuilder[E]) Do() error`
  - `func (b *HttpRequestBuilder[E]) Duration() time.Duration` — Duration Длительность последнего вызова Do
  - `func (b *HttpRequestBuilder[E]) GetResult() (*HttpResponse[E], error)` — GetResult Do и разбор JSON-тела в Result. Пустое тело (204 и подобные) не разбирается: Result — нулевое значение. Ошибка разбора (при SetThrowUnmarshalError(true), по умолчанию) возвращается вместе с ответом: статус и Bo…
  - `func (b *HttpRequestBuilder[E]) SetFormBody(v url.Values) *HttpRequestBuilder[E]` — SetFormBody Тело application/x-www-form-urlencoded (OAuth token endpoint и подобные)
  - `func (b *HttpRequestBuilder[E]) SetHTTPClient(c *http.Client) *HttpRequestBuilder[E]` — SetHTTPClient Свой http.Client (транспорт, прокси, mTLS, свой CheckRedirect). Используется копия клиента: без Transport — общий транспорт builder-ов, без CheckRedirect — безопасный по умолчанию (см. README «Redirects»), …
  - `func (b *HttpRequestBuilder[E]) SetJSONBody(v any) *HttpRequestBuilder[E]` — SetJSONBody Тело JSON, Content-Type application/json. Ошибка сериализации возвращается из Do/GetResult, запрос не уходит
  - `func (b *HttpRequestBuilder[E]) SetMaxResponseBytes(n int64) *HttpRequestBuilder[E]` — SetMaxResponseBytes Предел тела ответа в байтах: тело больше предела — ошибка ErrResponseTooLarge, в HttpResponse.Body — первые n байт. 0 (по умолчанию) — DefaultMaxResponseBytes (10 МиБ); без предела — math.MaxInt64 (от…
  - `func (b *HttpRequestBuilder[E]) SetNoRedirects() *HttpRequestBuilder[E]` — SetNoRedirects Не следовать редиректам: ответ 3xx возвращается как есть (статус, заголовок Location)
  - `func (b *HttpRequestBuilder[E]) SetOnComplete(fn func(ctx context.Context, call CallResult)) *HttpRequestBuilder[E]` — SetOnComplete Хук после каждого вызова Do (и GetResult): журнал внешних вызовов, метрики. Вызывается один раз, в том числе при транспортной ошибке; ошибка разбора тела в GetResult в хук не попадает
  - `func (b *HttpRequestBuilder[E]) SetQueryParams(q map[string]string) *HttpRequestBuilder[E]`
  - `func (b *HttpRequestBuilder[E]) SetRequestHeaders(h map[string]string) *HttpRequestBuilder[E]` — SetRequestHeaders Заголовки запроса. Карта копируется: builder её не меняет, а её изменение после вызова на запрос не влияет. Content-Type из карты важнее выставленного SetJSONBody/SetXMLBody/SetFormBody
  - `func (b *HttpRequestBuilder[E]) SetRequestTimeout(t time.Duration) *HttpRequestBuilder[E]`
  - `func (b *HttpRequestBuilder[E]) SetThrowUnmarshalError(v bool) *HttpRequestBuilder[E]`
  - `func (b *HttpRequestBuilder[E]) SetXMLBody(v any) *HttpRequestBuilder[E]` — SetXMLBody Тело XML, Content-Type application/xml. Ошибка сериализации возвращается из Do/GetResult, запрос не уходит
- `type HttpResponse struct` — HttpResponse Модель описывающая ответ от rest запроса. Headers — заголовки ответа, по первому значению на имя (ключ — каноническое имя, http.CanonicalHeaderKey); Duration — длительность вызова от начала Do до прочтения т…
  - `func (r *HttpResponse[E]) IsClientError() bool`
  - `func (r *HttpResponse[E]) IsServerError() bool`
  - `func (r *HttpResponse[E]) IsSuccess() bool`
- `type HttpStatement struct`
- `type Response struct`

