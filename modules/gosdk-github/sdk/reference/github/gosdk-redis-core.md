# github.com/exgamer/gosdk-redis-core v1.3.0

## `github.com/exgamer/gosdk-redis-core/pkg/app`

- Constants: `RedisKernelName`
- `func NewRedisOptions(cfg *config.RedisConfig) *redis.Options` — NewRedisOptions собирает redis.Options из конфига. Нулевые значения не передаются, чтобы действовали значения go-redis по умолчанию.
- `type RedisKernel struct`
  - `func (m *RedisKernel) Init(a *app.App) error`
  - `func (m *RedisKernel) Name() string`
  - `func (m *RedisKernel) Start(a *app.App) error`
  - `func (m *RedisKernel) Stop(ctx context.Context) error`

## `github.com/exgamer/gosdk-redis-core/pkg/config`

- `type RedisConfig struct` — RedisConfig — настройки подключения к Redis из env.
  - `func (c RedisConfig) GoString() string` — GoString Конфиг для %#v без пароля
  - `func (c RedisConfig) MarshalJSON() ([]byte, error)` — MarshalJSON Конфиг в JSON без пароля
  - `func (c RedisConfig) Masked() RedisConfig` — Masked возвращает копию конфига со скрытым паролем — для вывода в лог.
  - `func (c RedisConfig) String() string` — String Конфиг для %v и %+v без пароля

## `github.com/exgamer/gosdk-redis-core/pkg/di`

- `func GetRedisClient(c *di.Container) (*redis.Client, error)` — GetRedisClient возвращает клиент Redis

## `github.com/exgamer/gosdk-redis-core/pkg/redis`

- Variables: `ErrLockTTL` — ErrLockTTL Блокировка без срока жизни (ttl <= 0) не берётся: упавший владелец держал бы её вечно
- `type Helper struct` — Helper - Хелпер для работы с редисом
  - `func NewHelper[E any](ctx context.Context, redisClient *redis.Client) *Helper[E]` — NewHelper - Хелпер для работы с редисом
  - `func (h *Helper[E]) Delete(keys ...string) (int64, error)` — Delete Удаляет ключи; возвращает число удалённых. Контекст — из NewHelper (свой — DeleteContext)
  - `func (h *Helper[E]) DeleteContext(ctx context.Context, keys ...string) (int64, error)` — DeleteContext Delete с контекстом вызова
  - `func (h *Helper[E]) Exists(key string) (bool, error)` — Exists Есть ли ключ. Контекст — из NewHelper (свой — ExistsContext)
  - `func (h *Helper[E]) ExistsContext(ctx context.Context, key string) (bool, error)` — ExistsContext Exists с контекстом вызова
  - `func (h *Helper[E]) GetArray(key string) ([]E, error)` — GetArray Возвращает массив по ключу; контекст — из NewHelper (свой контекст вызова — GetArrayContext)
  - `func (h *Helper[E]) GetArrayContext(ctx context.Context, key string) ([]E, error)` — GetArrayContext GetArray с контекстом вызова (дедлайн, отмена, отладка) вместо контекста NewHelper
  - `func (h *Helper[E]) GetString(key string) (string, error)` — GetString Возвращает значение по ключу; контекст — из NewHelper (свой контекст вызова — GetStringContext)
  - `func (h *Helper[E]) GetStringContext(ctx context.Context, key string) (string, error)` — GetStringContext GetString с контекстом вызова (дедлайн, отмена, отладка) вместо контекста NewHelper
  - `func (h *Helper[E]) GetStruct(key string) (*E, error)` — GetStruct Возвращает значение по ключу; контекст — из NewHelper (свой контекст вызова — GetStructContext)
  - `func (h *Helper[E]) GetStructContext(ctx context.Context, key string) (*E, error)` — GetStructContext GetStruct с контекстом вызова (дедлайн, отмена, отладка) вместо контекста NewHelper
  - `func (h *Helper[E]) MGetStruct(keys []string) (map[string]E, error)` — MGetStruct Возвращает несколько структур по ключам из Redis; контекст — из NewHelper (свой контекст вызова — MGetStructContext)
  - `func (h *Helper[E]) MGetStructContext(ctx context.Context, keys []string) (map[string]E, error)` — MGetStructContext MGetStruct с контекстом вызова (дедлайн, отмена, отладка) вместо контекста NewHelper
  - `func (h *Helper[E]) MSetStruct(data map[string]E, exp time.Duration) error` — MSetStruct сохраняет несколько структур в Redis; контекст — из NewHelper (свой контекст вызова — MSetStructContext)
  - `func (h *Helper[E]) MSetStructContext(ctx context.Context, data map[string]E, exp time.Duration) error` — MSetStructContext MSetStruct с контекстом вызова (дедлайн, отмена, отладка) вместо контекста NewHelper
  - `func (h *Helper[E]) SetArray(key string, models []E, ttl time.Duration) error` — SetArray Записывает массив по ключу; контекст — из NewHelper (свой контекст вызова — SetArrayContext)
  - `func (h *Helper[E]) SetArrayContext(ctx context.Context, key string, models []E, ttl time.Duration) error` — SetArrayContext SetArray с контекстом вызова (дедлайн, отмена, отладка) вместо контекста NewHelper
  - `func (h *Helper[E]) SetString(key string, value string, ttl time.Duration) error` — SetString Записывает значение по ключу; контекст — из NewHelper (свой контекст вызова — SetStringContext)
  - `func (h *Helper[E]) SetStringContext(ctx context.Context, key string, value string, ttl time.Duration) error` — SetStringContext SetString с контекстом вызова (дедлайн, отмена, отладка) вместо контекста NewHelper
  - `func (h *Helper[E]) SetStruct(key string, model E, ttl time.Duration) error` — SetStruct Записывает значение по ключу; контекст — из NewHelper (свой контекст вызова — SetStructContext)
  - `func (h *Helper[E]) SetStructContext(ctx context.Context, key string, model E, ttl time.Duration) error` — SetStructContext SetStruct с контекстом вызова (дедлайн, отмена, отладка) вместо контекста NewHelper
  - `func (h *Helper[E]) TryLock(key string, ttl time.Duration) (token string, ok bool, err error)` — TryLock Берёт блокировку key на ttl (SET NX PX) со случайным токеном владельца. ok=false — блокировка занята. Снимать — Unlock(key, token): снимается только своя. Контекст — из NewHelper (свой — TryLockContext)
  - `func (h *Helper[E]) TryLockContext(ctx context.Context, key string, ttl time.Duration) (token string, ok bool, err error)` — TryLockContext TryLock с контекстом вызова
  - `func (h *Helper[E]) Unlock(key, token string) (bool, error)` — Unlock Снимает блокировку key, если она ещё принадлежит владельцу token; false — уже истекла или взята другим. Контекст — из NewHelper (свой — UnlockContext)
  - `func (h *Helper[E]) UnlockContext(ctx context.Context, key, token string) (bool, error)` — UnlockContext Unlock с контекстом вызова
- `type RedisQueries struct`
  - `func NewRedisQueries() RedisQueries`
- `type RedisStatement struct`

