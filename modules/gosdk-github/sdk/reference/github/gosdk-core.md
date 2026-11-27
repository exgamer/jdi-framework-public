# github.com/exgamer/gosdk-core v1.3.1

## `github.com/exgamer/gosdk-core/pkg/app`

- Variables: `ErrKernelNotInited`
- Variables: `ErrModuleNotInited`
- Variables: `ErrShutdownDeadline` — ErrShutdownDeadline Остановка не уложилась в shutdownDeadline: какой-то stop hook не вернулся.
- `type App struct`
  - `func NewApp() *App`
  - `func (app *App) AddStopHook(hook func(ctx context.Context) error)` — AddStopHook Добавить функцию, которая будет вызвана на shutdown (в обратном порядке добавления). Хук, добавленный до инициализации приложения, тоже вызывается.
  - `func (app *App) Fail(err error)` — Fail — аварийная остановка: WaitForShutdown останавливает приложение и возвращает err. Можно вызывать до инициализации приложения; повторная ошибка только логируется.
  - `func (app *App) GetContext() context.Context`
  - `func (app *App) InitKernel(name string) error` — InitKernel выполняет init kernel (один раз)
  - `func (app *App) InitKernels() error`
  - `func (app *App) InitModule(name string) error` — InitModule выполняет init модуля (один раз)
  - `func (app *App) InitModules() error`
  - `func (app *App) RegisterAndInitKernels(k ...KernelInterface) error`
  - `func (app *App) RegisterAndInitModules(m ...ModuleInterface) error`
  - `func (app *App) RegisterKernel(k KernelInterface) error` — RegisterKernel регистрирует kernel
  - `func (app *App) RegisterKernels(k ...KernelInterface) error`
  - `func (app *App) RegisterModule(m ModuleInterface) error` — RegisterModule регистрирует модуль
  - `func (app *App) RegisterModules(m ...ModuleInterface) error`
  - `func (app *App) RunAll() error`
  - `func (app *App) RunKernel(name string) error` — RunKernel запускает kernel
  - `func (app *App) SetEnvFiles(paths ...string) *App`
  - `func (app *App) WaitForShutdown() error` — WaitForShutdown Ждёт SIGINT/SIGTERM, Fail или отмену контекста приложения и останавливает приложение: stop hooks в обратном порядке (Stop kernel'ов — в обратном порядке запуска), затем зависимости контейнера. Возвращает …
- `type KernelInterface interface{Name, Init, Start, Stop}`
- `type KernelManager struct`
  - `func NewKernelManager() *KernelManager`
  - `func (km *KernelManager) Init(app *App, name string) error` — Init выполняет Init(kernel) ровно один раз, остальные ждут завершения и получают ту же ошибку.
  - `func (km *KernelManager) InitAll(app *App) error` — InitAll Init kernel'ов последовательно в порядке регистрации: kernel может опираться на то, что зарегистрировали в контейнере kernel'ы перед ним.
  - `func (km *KernelManager) Register(k KernelInterface) error`
  - `func (km *KernelManager) RegisterAll(kernels ...KernelInterface) error`
  - `func (km *KernelManager) Run(app *App, name string) error` — Run гарантирует Init + Start (start тоже один раз, остальные ждут).
  - `func (km *KernelManager) RunAll(app *App) error` — RunAll Start kernel'ов последовательно в порядке регистрации; первая ошибка останавливает запуск следующих. Stop уже запущенных kernel'ов — через stop hook в обратном порядке (WaitForShutdown). Start, который блокирует д…
- `type ModuleInterface interface{Name, Init}`
- `type ModuleManager struct`
  - `func NewModuleManager() *ModuleManager`
  - `func (m *ModuleManager) Init(app *App, name string) error`
  - `func (m *ModuleManager) InitAll(app *App) error`
  - `func (m *ModuleManager) Register(mod ModuleInterface) error`
  - `func (m *ModuleManager) RegisterAll(modules ...ModuleInterface) error`

## `github.com/exgamer/gosdk-core/pkg/config`

- `func InitConfig[E any](config *E) error` — InitConfig Инициализирует конфиг: значения из .env (viper), поверх — из окружения процесса. Ключ поля — тег mapstructure, встроенные структуры с ",squash" заполняются рекурсивно; значение из окружения разбирается так же,…
- `func LoadEnv(paths ...string) (string, error)` — LoadEnv читает env файлы по порядку + всегда включает OS ENV. Первый найденный файл используется.
- `type AppInfo struct` — AppInfo Данные приложения
  - `func GetInstanceAppInfo(appConfig *BaseConfig) *AppInfo`
- `type BaseConfig struct` — BaseConfig Основной конфиг приложения
- `type Secret string` — Secret Строка-секрет в конфиге (пароль, токен, ключ). Заполняется InitConfig из окружения как обычная строка; при печати (fmt, %v/%+v/%#v/%s/%q, String, json, slog) выводится «***». Настоящее значение — Value().
  - `func (s Secret) Format(f fmt.State, verb rune)` — Format Маска для любого глагола fmt.
  - `func (s Secret) GoString() string` — GoString Маска вместо значения для %#v.
  - `func (s Secret) LogValue() slog.Value` — LogValue Маска в slog.
  - `func (s Secret) MarshalJSON() ([]byte, error)` — MarshalJSON Маска в JSON (дамп конфига, лог структурой).
  - `func (s Secret) String() string` — String Маска вместо значения.
  - `func (s Secret) Value() string` — Value Настоящее значение секрета — передавать только туда, где оно нужно (DSN, заголовок авторизации).

## `github.com/exgamer/gosdk-core/pkg/constants`

- Constants: `AppInfoKey` — AppInfoKey Строковый ключ AppInfo в контексте до v1.1.0. Ключом контекста core больше не служит.
- Constants: `EnLang`
- Constants: `JSON`
- Constants: `KzLang`
- Constants: `LangCodeEN`
- Constants: `LangCodeKZ`
- Constants: `LangCodeRu`
- Constants: `RuLang`
- Constants: `XML`
- `func GetLanguageByCode(code string) int`
- `func GetLanguageCode(lang int) string`
- `func GetLanguages() []int`

## `github.com/exgamer/gosdk-core/pkg/context`

- `func CorrelationID(ctx context.Context) string` — CorrelationID Читает id, положенный WithCorrelationID; "" — если ctx == nil или id нет.
- `func EnsureCorrelationID(ctx context.Context) (context.Context, string)` — EnsureCorrelationID Возвращает ctx с id корреляции и сам id: уже положенный — как есть, иначе новый UUIDv4.
- `func GetAppInfoFromContext(ctx context.Context) *config.AppInfo` — GetAppInfoFromContext Читает AppInfo, положенный WithAppInfo; nil — если ctx == nil, значения нет или оно не *config.AppInfo. Строковый ключ "app_info" не читается.
- `func NewCorrelationID() string` — NewCorrelationID Новый случайный id корреляции в формате UUIDv4 — для единицы работы, которой нужен свой id независимо от ctx (сообщение без id, запуск команды).
- `func WithAppInfo(ctx context.Context, info *config.AppInfo) context.Context` — WithAppInfo Кладёт AppInfo в контекст; читать — GetAppInfoFromContext.
- `func WithCorrelationID(ctx context.Context, id string) context.Context` — WithCorrelationID Кладёт сквозной id корреляции в контекст; читать — CorrelationID. Пустой id не кладётся — возвращается исходный ctx.

## `github.com/exgamer/gosdk-core/pkg/debug`

- Variables: `DebugCollectorKey`
- `func AddDebugStep(ctx context.Context, step string)` — AddDebugStep — удобный хелпер из бизнес-кода (где есть ctx)
- `func WithDebugCollector(ctx context.Context, dbg *DebugCollector) context.Context` — WithDebugCollector кладёт коллектор в context
- `type Category struct`
- `type DebugCollector struct` — DebugCollector Сбор отладочной информации запроса. Методы безопасны для вызова из нескольких горутин (запросы к БД, кешу и внешним сервисам параллельно); json.Marshal коллектора — под той же блокировкой.
  - `func GetDebugFromContext(ctx context.Context) *DebugCollector` — GetDebugFromContext достаёт коллектор из context.Context
  - `func NewDebugCollector() *DebugCollector`
  - `func (d *DebugCollector) AddStatement(cat string, duration time.Duration, stmt any)` — AddStatement добавляет statement в категорию и обновляет total по категории
  - `func (d *DebugCollector) AddStep(step string)` — AddStep добавляет шаг (удобно для бизнес-логики)
  - `func (d *DebugCollector) CalculateTotalTime()`
  - `func (d *DebugCollector) Cat(name string) *Category` — Cat возвращает категорию (создаёт при отсутствии)
  - `func (d *DebugCollector) MarshalJSON() ([]byte, error)` — MarshalJSON Сериализация под блокировкой: ответ с debug не гоняется с запросами, которые ещё пишут шаги.
  - `func (d *DebugCollector) SetMeta(key string, value any)` — SetMeta записывает значение в Meta под блокировкой.

## `github.com/exgamer/gosdk-core/pkg/di`

- Variables: `ErrDependencyNotFound`, `ErrFactoryFailed`, `ErrCircularDependency`
- `func GetBaseConfig(c *Container) (*config.BaseConfig, error)` — GetBaseConfig возвращает BaseConfig.
- `func GetLocation(c *Container) (*time.Location, error)` — GetLocation возвращает Location Timezone.
- `func Has[T any](c *Container) bool` — Has - зарегистрирована ли зависимость (инстанс или фабрика). Фабрику не вызывает.
- `func HasNamed[T any](c *Container, name string) bool` — HasNamed - как Has, но для зависимости, зарегистрированной через RegisterNamed
- `func MustResolve[T any](c *Container) T` — MustResolve - как Resolve, но паникует ошибкой вместо её возврата. Для старта приложения, где без зависимости продолжать нельзя.
- `func MustResolveNamed[T any](c *Container, name string) T` — MustResolveNamed - как ResolveNamed, но паникует ошибкой вместо её возврата
- `func Register[T any](c *Container, instance T)` — Register - регистрирует зависимость (структуру, указатель, интерфейс или фабрику). Ключом служит статический тип T, а не динамический тип значения, поэтому интерфейс резолвится по интерфейсу: Register[Svc](c, impl) -> Re…
- `func RegisterNamed[T any](c *Container, name string, instance T)` — RegisterNamed - как Register, но под именем: несколько зависимостей одного типа. Пустое имя - то же, что Register.
- `func Resolve[T any](c *Container) (T, error)` — Resolve - получает зависимость. Фабрика вызывается при первом запросе ровно один раз, результат кешируется как синглтон под запрошенным типом T. Конкурентные запросы ждут результата этого вызова. Если фабрика вернула оши…
- `func ResolveNamed[T any](c *Container, name string) (T, error)` — ResolveNamed - как Resolve, но для зависимости, зарегистрированной через RegisterNamed
- `type Container struct` — Container - контейнер зависимостей с поддержкой фабрик
  - `func NewContainer() *Container` — NewContainer - конструктор контейнера
  - `func (c *Container) Close(ctx context.Context) error` — Close - закрывает объекты, созданные фабриками контейнера, в обратном порядке создания: зависимый объект закрывается раньше своих зависимостей. Готовые инстансы, переданные в Register, не закрываются - ими владеет тот, к…

## `github.com/exgamer/gosdk-core/pkg/errorreporter`

- `func Capture(ctx context.Context, err error, opts Options) error` — Capture отправляет ошибку в error-трекер с явно указанными опциями и возвращает ту же ошибку, помеченную как отправленная - это позволяет репортить и пробрасывать ошибку одной строкой:
- `func CaptureError(ctx context.Context, err error, tags map[string]string) error` — CaptureError фиксирует ошибку с уровнем error и возвращает её обратно, готовую к пробросу наверх - удобно для сценария "выбить ошибку и отправить в Sentry" одной строкой:
- `func CaptureSoft(ctx context.Context, err error, tags map[string]string) error` — CaptureSoft фиксирует некритичную ошибку и НЕ прерывает выполнение. Используется, когда у вызывающего кода есть fallback и саму ошибку не нужно пробрасывать наверх - например Redis недоступен, но можно сходить в БД напря…
- `func Flush(timeout time.Duration) bool` — Flush синхронно ждёт отправки уже поставленных в очередь событий, если текущий Reporter это поддерживает (реализует Flusher). Для noop-репортера или реализации без поддержки Flush - no-op, возвращает true сразу.
- `func IsConfigured() bool` — IsConfigured сообщает, зарегистрирован ли реальный (не noop) Reporter. Полезно, если код хочет заранее понять, что репортинг реально куда-то улетит.
- `func SetReporter(r Reporter)` — SetReporter регистрирует активную реализацию Reporter. Вызывается один раз адаптером при инициализации (например SentryKernel.Init).
- `func WasReported(err error) bool` — WasReported сообщает, что ошибка уже была отправлена в error-трекер через этот пакет. Используется адаптерами верхних слоёв (например HTTP-транспортом), чтобы не отправить один и тот же инцидент дважды, когда ошибка репо…
- `type Flusher interface{Flush}` — Flusher - опциональный интерфейс для Reporter. Некоторые реализации (например sentry-go) отправляют события асинхронно в фоновой горутине - без явного ожидания перед завершением процесса последнее событие можно потерять.…
- `type Level string` — Level - уровень серьёзности события для error-репортера
  - constants: `LevelWarning`, `LevelError`, `LevelFatal`
- `type Options struct` — Options - дополнительные данные события
- `type Reporter interface{Capture}` — Reporter - абстракция над системой трекинга ошибок (Sentry, Rollbar и т.п.). gosdk-core ничего не знает про конкретного вендора - реальную реализацию регистрирует соответствующий адаптер (например SentryKernel из gosdk-s…

## `github.com/exgamer/gosdk-core/pkg/exception`

- `type AppException struct` — AppException Модель данных для описания ошибки
  - `func NewAppException(err error, context map[string]any, trackInSentry bool) *AppException`
  - `func NewForbiddenException(err error, trackInSentry bool) *AppException`
  - `func NewNotFoundException(err error, trackInSentry bool) *AppException`
  - `func NewValidationException(context map[string]any, trackInSentry bool) *AppException`
  - `func (e *AppException) Error() string`
  - `func (e *AppException) Unwrap() error`
- `type ErrorKind string`
  - constants: `ErrorKindValidation`, `ErrorKindNotFound`, `ErrorKindForbidden`, `ErrorKindInternal`

## `github.com/exgamer/gosdk-core/pkg/helpers`

- `func GetDurationAsString(duration time.Duration) string` — GetDurationAsString - Возвращает Duration в виде строки с указанием секунды, миллисекунды и тп

## `github.com/exgamer/gosdk-core/pkg/logger`

- `func Debug(ctx context.Context, msg string)`
- `func Dump(ctx context.Context, v ...any)`
- `func Error(ctx context.Context, msg string)`
- `func Fatal(ctx context.Context, msg string)`
- `func Info(ctx context.Context, msg string)`
- `func Init()`
- `func IsDebugLevel() bool`
- `func IsTraceLevel() bool`
- `func SetLevel(level Level)`
- `func SetLogger(custom *stdlog.Logger)`
- `func Trace(ctx context.Context, msg string)`
- `func Warning(ctx context.Context, msg string)`
- `type Level int`
  - `func GetLevel() Level`
  - `func ParseLevel(name string) Level`
  - `func (l Level) String() string`
  - constants: `LevelTrace`, `LevelDebug`, `LevelInfo`, `LevelWarn`, `LevelError`, `LevelFatal`

## `github.com/exgamer/gosdk-core/pkg/regex`

- `func IsLatinCyrillicWithSpaces(s string) bool` — IsLatinCyrillicWithSpaces - проверяет чтоыб строка содержала только кирилицу, латиницу, пробел и цифры
- `func StringIsPositiveInt(param string) error` — StringIsPositiveInt - проверяет является ли строка положительным int

## `github.com/exgamer/gosdk-core/pkg/slice`

- `func Filter[T any](slice []T, filter func(T) bool) []T` — Filter - Фильтрация слайса
- `func Map[T any, Y any](slice []T, callback func(int, T) Y) []Y` — Map - Созание нового слайса
- `func RemoveAt[T any](slice []T, index int) []T` — RemoveAt - удаляет элемент по индексу из слайса без сохранения порядка. Если индек не корректный возвращает слайс без изменений
- `func RemoveAtOrderly[T any](slice []T, index int) []T` — RemoveAtOrderly - удаляет элемент по индексу из слайса, сохраняя порядок. Если индек не корректный возвращает слайс без изменений
- `func RemoveDuplicates[T comparable](input []T) []T`
- `func RemoveMultiple[T any](slice []T, filter func(T) bool) []T` — RemoveMultiple - удаляет элементы, соответствующие условию фильтрации.
- `func StructToMap(obj interface{}) (newMap map[string]interface{}, err error)` — StructToMap - Превращает структуру в map[string]interface{} используя json

## `github.com/exgamer/gosdk-core/pkg/structures`

- `func GetFieldsAsJsonTags(str interface{}) []string`
- `func GetFieldsAsMapStructureTags(str interface{}) []string`
- `func GetFieldsAsUpperSnake(str interface{}) []string`
- `func GetStructName(structure interface{}) string` — GetStructName - Возвращает название структуры

## `github.com/exgamer/gosdk-core/pkg/validation`

- `func CheckValidEmail(email string) bool` — CheckValidEmail - проверка адреса email
- `func CheckValidPhone(phone string) bool` — CheckValidPhone - проверка номера телефона
- `func NormalizePhoneNumber(phone string) (string, error)` — нормализация номера телефона "+7 (775)-557-70-41" -> 77755577041, "+77755577041" -> 77755577041, "87755577041" -> 77755577041, "8(775)557-70-41" -> 77755577041, "" -> The phone number does not match the format "+77755577…

