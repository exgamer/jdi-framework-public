# github.com/exgamer/gosdk-http-core v1.11.2

## `github.com/exgamer/gosdk-http-core/internal/publictext`

Package publictext Признак HttpException «код ответа задал сервис явно» — между пакетами exception и response, без публичного API: поле исключения неэкспортируемое, читается через функцию, которую ставит пакет exception.

- Variables: `Explicit` — Explicit Код ответа исключения задан сервисом явно (публичный конструктор с кодом или функция response со статусом). Ставит пакет exception при инициализации; до неё — false.

## `github.com/exgamer/gosdk-http-core/pkg/app`

- Constants: `HttpKernelName`
- `type HttpKernel struct`
  - `func (m *HttpKernel) Init(a *app.App) error`
  - `func (m *HttpKernel) Name() string`
  - `func (m *HttpKernel) Start(a *app.App) error`
  - `func (m *HttpKernel) Stop(ctx context.Context) error`

## `github.com/exgamer/gosdk-http-core/pkg/config`

- `type HttpConfig struct` — HttpConfig Http конфиг
- `type HttpInfo struct` — HttpInfo Данные http
  - `func (s *HttpInfo) GenerateRequestId()` — GenerateRequestId Новый id корреляции в CorrelationId и RequestId.

## `github.com/exgamer/gosdk-http-core/pkg/constants`

- Constants: `NotFound`, `AccessDenied`, `OperationFailed`, `IncorrectParams`, `ValidationError`, `InternalServerError`, `Unauthorized`, `MethodNotAllowed`, `RequestTimeout`, `Conflict`, `PayloadTooLarge`, `TooManyRequests`, `…`
- Constants: `CorrelationIdHeaderName`, `XRequestIdHeaderName`, `RequestIdHeaderName`, `LanguageHeaderName`, `CityHeaderName`, `UserHeaderName`, `AppsflyerHeaderName`, `CurrentCompanyIdHeaderName`, `CompanyIdHeaderName`, `CompanyIdsHeaderName`, `IinHeaderName`, `CacheControlHeaderName`, `…`
- Constants: `HttpInfoKey` — HttpInfoKey Прежний строковый ключ HttpInfo в контексте.
- `func GetErrorTypeByStatusCode(statusCode int) string` — GetErrorTypeByStatusCode возвращает тип ошибки для респонза по хттп статус коду. Статус без отдельного типа: 4xx — ClientError, остальное — InternalServerError.

## `github.com/exgamer/gosdk-http-core/pkg/di`

- `func GetHttpConfig(c *di.Container) (*config.HttpConfig, error)` — GetHttpConfig возвращает HTTP Config.
- `func GetMetricsCollector(c *di.Container) (*metrics.Collector, error)` — GetMetricsCollector возвращает MetricsCollector.
- `func GetRouter(c *di.Container) (*gin.Engine, error)` — GetRouter возвращает HTTP router.

## `github.com/exgamer/gosdk-http-core/pkg/exception`

- `func ValidationErrorsAsMap(validationErrors validate.Errors) map[string]any` — ValidationErrorsAsMap -возвращает ошибки валидации как map
- `type HttpException struct` — HttpException Модель данных для описания HTTP-ошибки приложения.
  - `func NewHttpException(code int, err error, context map[string]any) *HttpException` — NewHttpException Исключение с кодом, заданным сервисом явно: при 5xx текст простой ошибки (без вложенной причины) уходит клиенту, ошибка с причиной (%w, обёртка) — текст статуса.
  - `func NewInternalServerErrorException(err error, context map[string]any) *HttpException` — NewInternalServerErrorException 500 без явного кода: клиенту — текст статуса, ошибка — в лог и Sentry.
  - `func NewUntrackableHttpException(code int, err error, context map[string]any) *HttpException`
  - `func NewValidationAppExceptionFromValidationErrors(validationErrors validate.Errors) *HttpException`
  - `func NewValidationHttpException(context map[string]any) *HttpException`
  - `func (e *HttpException) Error() string`
  - `func (e *HttpException) GetErrorType() string`
  - `func (e *HttpException) Unwrap() error`

## `github.com/exgamer/gosdk-http-core/pkg/gin`

- Constants: `SensitiveKeysAllowEnv` — SensitiveKeysAllowEnv Ключи (через запятую, без учёта регистра), которые не маскируются, даже если подходят под правила SDK или SENSITIVE_KEYS: например state, если он в сервисе не секрет.
- Constants: `SensitiveKeysEnv` — SensitiveKeysEnv Переменная окружения с дополнительными чувствительными ключами (через запятую, без учёта регистра): значения таких параметров query и заголовков маскируются в событиях Sentry и в debug-логе запроса.
- `func CaptureToSentry(c *gin.Context, err error)` — CaptureToSentry отправляет ошибку в error-трекер (Sentry и т.п.) с контекстом запроса через errorreporter.Capture. Сам пакет ничего не знает про Sentry - реальную отправку делает адаптер, зарегистрированный через errorre…
- `func CheckTimeoutExemptions(router *gin.Engine)` — CheckTimeoutExemptions Пишет WARN по каждому маршруту WithoutHandlerTimeout, которого нет в роутере (путь без префикса группы, опечатка): такой маршрут остался бы под HANDLER_TIMEOUT. HttpKernel вызывает её при старте.
- `func ErrorDetailsEnabled(c *gin.Context) bool` — ErrorDetailsEnabled Включён ли HTTP_ERROR_DETAILS для запроса (роутер из InitRouter): тогда в ответе 5xx — текст ошибки и details; иначе — только текст статуса. Без InitRouter — выключено.
- `func ErrorHandler(c *gin.Context, err any)` — ErrorHandler Обработчик паники для gin.CustomRecovery без InitRouter (gateway): детали в ответе выключены.
- `func GetHttpInfoFromContext(ctx context.Context) *config.HttpInfo` — GetHttpInfoFromContext Читает HttpInfo, положенный WithHttpInfo; nil — если ctx == nil, значения нет или оно не *config.HttpInfo. Строковый ключ "http_info" не читается.
- `func GetInstanceHttpInfo(c *gin.Context) *config.HttpInfo`
- `func IncomingCorrelationID(h http.Header) string` — IncomingCorrelationID Id корреляции входящего запроса: первый допустимый (IsValidRequestId) из X-Correlation-Id, X-Request-Id, Request-Id; нет — "".
- `func InitRouter(baseConfig *baseConfig.BaseConfig, httpConfig *config.HttpConfig) *gin.Engine` — InitRouter Базовая инициализация gin
- `func IsSensitiveKey(name string) bool` — IsSensitiveKey Чувствителен ли параметр query или заголовок name: полное совпадение со списком SDK, окончание (-token, _secret, _key…), password/apikey в имени или ключ из SENSITIVE_KEYS; ключ из SENSITIVE_KEYS_ALLOW — н…
- `func IsValidRequestId(id string) bool` — IsValidRequestId Входящий id корреляции принимается как есть; иначе сервис генерирует свой.
- `func MaskBodyString(body, mask string) string` — MaskBodyString Тело запроса строкой с замаскированными секретами: JSON-объект или массив — значения чувствительных ключей (MaskJSONKeys), тело формы (`a=1&password=x`) с чувствительным параметром — его значение; прочее —…
- `func MaskHeaders(h http.Header, mask string) http.Header` — MaskHeaders Копия заголовков, у которых значения чувствительных ключей заменены на mask.
- `func MaskJSONKeys(v any, mask string) any` — MaskJSONKeys Копия разобранного JSON (map[string]any, []any, значения), в которой значения чувствительных ключей (IsSensitiveKey) на любой глубине заменены на mask. Исходное значение не меняется.
- `func MaskQuery(q url.Values, mask string) url.Values` — MaskQuery Копия параметров query, у которых значения чувствительных ключей заменены на mask.
- `func WithHttpInfo(ctx context.Context, info *config.HttpInfo) context.Context` — WithHttpInfo Кладёт HttpInfo в контекст под ключом пакета; читать — GetHttpInfoFromContext.
- `func WithoutHandlerTimeout(method, path string)` — WithoutHandlerTimeout Маршрут method path (полный шаблон с префиксом групп, как в router.Routes(): "/api/v1/files/:id") выполняется без HANDLER_TIMEOUT: ответ не буферизуется, контекст по таймауту не отменяется. Для пото…
- `func WriteDeadline(d time.Duration) gin.HandlerFunc` — WriteDeadline Middleware маршрута: срок записи ответа — d от начала обработки вместо SERVER_WRITE_TIMEOUT_SEC (0 и меньше — без срока). Для потоков (SSE) и больших файлов. Под HANDLER_TIMEOUT не действует (ответ буферизу…

## `github.com/exgamer/gosdk-http-core/pkg/gin/validation`

- `type IRequest interface{ValidationMessage, CustomValidationMessage, CustomValidationRules}` — IRequest - интерфейс для HTTP запросов
- `type Request struct` — Request - HTTP запрос
  - `func (r *Request) CustomValidationMessage(fe validator.FieldError) string`
  - `func (r *Request) CustomValidationRules() map[string]validator.Func`
  - `func (r *Request) ValidationMessage(fe validator.FieldError) string`

## `github.com/exgamer/gosdk-http-core/pkg/helpers`

- Constants: `DefaultPaginationPage`
- Constants: `DefaultPaginationPerPage`
- Constants: `MaxPaginationPerPage` — MaxPaginationPerPage Верхняя граница per_page в GetPagerRequest: больше — обрезается до неё (одна страница не выгружает таблицу целиком).
- `type PagerRequest struct`
  - `func GetPagerRequest(ctx *gin.Context) (*PagerRequest, error)` — GetPagerRequest Страница из query: page и per_page не переданы или 0 — значения по умолчанию, per_page больше MaxPaginationPerPage — MaxPaginationPerPage.

## `github.com/exgamer/gosdk-http-core/pkg/logger`

- `func FormattedError(ctx context.Context, method string, uri string, status int, requestId string, message string)` — FormattedError Форматированный лог ошибки
- `func FormattedErrorWithHttpInfo(ctx context.Context, httpInfo *config2.HttpInfo, message string)` — FormattedErrorWithHttpInfo Форматированный лог ошибки для RequestData
- `func FormattedInfo(ctx context.Context, method string, uri string, status int, requestId string, message string)` — FormattedInfo Форматированный лог
- `func FormattedLogWithHttpInfo(ctx context.Context, httpInfo *config2.HttpInfo, message string)` — FormattedLogWithHttpInfo Форматированный лог для RequestData
- `func FormattedWarning(ctx context.Context, method string, uri string, status int, requestId string, message string)` — FormattedWarning Форматированный лог предупреждения

## `github.com/exgamer/gosdk-http-core/pkg/metrics`

- Constants: `MetricNameHttpRequest`, `MetricLabelHttpStatus`, `MetricLabelHttpMethod`, `MetricLabelHttpUrl`
- `type Collector struct`
  - `func NewCollector(serviceName string) *Collector`
  - `func (m *Collector) GetMetrics(statusCode int, method string, path string, duration float64)`

## `github.com/exgamer/gosdk-http-core/pkg/middleware`

- `func CorsMiddleware(a *app.App) gin.HandlerFunc` — CorsMiddleware разрешает cross-origin запросы. Origins берутся из env CORS_ALLOWED_ORIGINS (список через запятую). Значение "*" разрешает все origins без Access-Control-Allow-Credentials (с ним любой сайт делал бы запрос…
- `func DebugMiddleware() gin.HandlerFunc` — DebugMiddleware кладёт DebugCollector в context запроса и считает TotalTime в конце
- `func FormattedResponseMiddleware() gin.HandlerFunc` — FormattedResponseMiddleware Middleware для обработки ответа
- `func LoggerMiddleware() gin.HandlerFunc` — LoggerMiddleware Middleware для логирования ответа и отправки ошибок в сентри
- `func MetricsMiddleware(a *app.App) gin.HandlerFunc` — MetricsMiddleware - мидлвар для обработки HTTP запросов метрик
- `func RequestInfoMiddleware(a *app.App) gin.HandlerFunc` — RequestInfoMiddleware Middleware заполняющий данные запроса. Id корреляции запроса (X-Correlation-Id → X-Request-Id → Request-Id → новый UUID) кладётся в контекст (sdkctx.WithCorrelationID, HttpInfo.CorrelationId) и в за…
- `func SentryMiddleware() gin.HandlerFunc` — SentryMiddleware Middleware для обработки ошибок в sentry

## `github.com/exgamer/gosdk-http-core/pkg/response`

- Variables: `ErrAbortedWithoutResponse` — ErrAbortedWithoutResponse Запрос прерван c.Abort() без ответа (response.* или ErrorResponse): FormattedResponseMiddleware отвечает 500.
- `func BadRequest(c *gin.Context, err error, ctx map[string]any)`
- `func BadRequestRaw(c *gin.Context, err error, ctx map[string]any)`
- `func Conflict(c *gin.Context, err error, ctx map[string]any)`
- `func ConflictRaw(c *gin.Context, err error, ctx map[string]any)`
- `func ErrorResponse(c *gin.Context, err error)`
- `func ErrorResponseRaw(c *gin.Context, err error)`
- `func ErrorResponseUntrackableSentry(c *gin.Context, statusCode int, err error, context map[string]any)`
- `func ErrorResponseUntrackableSentryRaw(c *gin.Context, statusCode int, err error, context map[string]any)`
- `func ErrorResponseWithStatus(c *gin.Context, statusCode int, err error, context map[string]any)` — ErrorResponseWithStatus Ошибка со статусом, заданным сервисом явно: при 5xx текст простой ошибки (без вложенной причины) уходит клиенту, ошибка с причиной — текст статуса.
- `func ErrorResponseWithStatusRaw(c *gin.Context, statusCode int, err error, context map[string]any)`
- `func Forbidden(c *gin.Context, err error, ctx map[string]any)`
- `func ForbiddenRaw(c *gin.Context, err error, ctx map[string]any)`
- `func Formatted(c *gin.Context)`
- `func FormattedRawResponse(c *gin.Context, data any)`
- `func FormattedSuccessResponse(c *gin.Context, data any)`
- `func InternalServerError(c *gin.Context, err error, ctx map[string]any)` — InternalServerError 500: код задан именем функции, а не сервисом явно — клиенту текст статуса, ошибка — в лог и Sentry.
- `func InternalServerErrorRaw(c *gin.Context, err error, ctx map[string]any)` — InternalServerErrorRaw 500 без обёртки: код задан именем функции — клиенту текст статуса, как у InternalServerError.
- `func NoContent(c *gin.Context, status int)` — NoContent Ответ без тела со статусом status (0 и меньше — 204): Formatted не пишет JSON-обёртку. Для ответов, где тело не нужно или запрещено протоколом (вебхук, back-channel logout, 204).
- `func NotFound(c *gin.Context, err error, ctx map[string]any)`
- `func NotFoundRaw(c *gin.Context, err error, ctx map[string]any)`
- `func Raw(c *gin.Context, data any, statusCode int)` — Raw кладёт data как есть (без обёртки success/data) с произвольным статусом.
- `func RawAccepted(c *gin.Context, data any)` — RawAccepted — 202 без обёртки
- `func RawCreated(c *gin.Context, data any)`
- `func RawDeleted(c *gin.Context, data any)`
- `func RawSuccess(c *gin.Context, data any)`
- `func Success(c *gin.Context, data any)`
- `func SuccessAccepted(c *gin.Context, data any)` — SuccessAccepted — 202: запрос принят, обработка продолжается асинхронно
- `func SuccessCreated(c *gin.Context, data any)`
- `func SuccessDeleted(c *gin.Context, data any)`
- `func TooManyRequests(c *gin.Context, err error, ctx map[string]any)`
- `func TooManyRequestsRaw(c *gin.Context, err error, ctx map[string]any)`
- `func Unauthorized(c *gin.Context, err error, ctx map[string]any)`
- `func UnauthorizedRaw(c *gin.Context, err error, ctx map[string]any)`
- `func UnprocessableEntity(c *gin.Context, err error, ctx map[string]any)`
- `func UnprocessableEntityRaw(c *gin.Context, err error, ctx map[string]any)`

## `github.com/exgamer/gosdk-http-core/pkg/structures`

- `type BadRequestErrorResponse struct` — BadRequestErrorResponse Структура описывает ответ для 400
- `type ForbiddenErrorResponse struct` — ForbiddenErrorResponse Структура описывает ответ для 403
- `type HttpResponse struct` — HttpResponse Модель описывающая ответ от rest запроса
- `type InternalServerErrorResponse struct` — InternalServerErrorResponse Структура описывает ответ для 500 (ошибка обработчика в общей обёртке; InternalServerResponse — тело ответа на панику)
- `type InternalServerResponse struct` — InternalServerResponse Структура описывает ответ для 500
- `type NotFoundErrorResponse struct` — NotFoundErrorResponse Структура описывает ответ 404 400
- `type PayloadTooLargeErrorResponse struct` — PayloadTooLargeErrorResponse Структура описывает ответ для 413 (тело запроса больше допустимого)
- `type RawErrorResponse struct` — RawErrorResponse Структура описывает тело ошибки без обёртки success/data — ответы response.*Raw (ErrorResponseRaw, ErrorResponseWithStatusRaw, BadRequestRaw и подобные), для Swagger
- `type Response struct`
- `type ServiceUnavailableErrorResponse struct` — ServiceUnavailableErrorResponse Структура описывает ответ для 503 (сервис или зависимость временно недоступны)
- `type UnauthorizedErrorResponse struct` — UnauthorizedErrorResponse Структура описывает ответ для 401 (нет или неверная авторизация)
- `type UnsupportedMediaTypeErrorResponse struct` — UnsupportedMediaTypeErrorResponse Структура описывает ответ для 415 (неподдерживаемый Content-Type)
- `type ValidationErrorResponse struct` — ValidationErrorResponse Структура описывает ответ для 422

## `github.com/exgamer/gosdk-http-core/pkg/validators`

- Constants: `ValidationKeysEnv` — ValidationKeysEnv Ключи ошибок 422. json — имя из тега источника (тело — json, затем form, uri; query — form, затем json, uri; путь — uri, затем form, json; нет тега — имя поля в snake_case) и полный путь вложенного поля…
- `func BindANdValidateStruct[T any](byte []byte, i *T) (map[string]string, error)` — BindANdValidateStruct - биндит в структуру массив битов и валидирует
- `func GetIntQueryParam(c *gin.Context, name string) (int, error)`
- `func ValidateRequestBody(c *gin.Context, request validation.IRequest) bool` — ValidateRequestBody - Валидация тела HTTP реквеста. Разбор по Content-Type — bindBody: без Content-Type и application/*+json — JSON, форма — только у запроса с тегами form (иначе 415), тело больше 10 МиБ — 413
- `func ValidateRequestPath(c *gin.Context, request validation.IRequest) bool` — ValidateRequestPath - Валидация параметров пути HTTP реквеста (`/stations/:code`): поля запроса с тегом `uri`, правила — тегом `binding` и CustomValidationRules, как у ValidateRequestQuery. Ошибка — 422 с ключом по полю,…
- `func ValidateRequestQuery(c *gin.Context, request validation.IRequest) bool` — ValidateRequestQuery - Валидация GET параметров HTTP реквеста

