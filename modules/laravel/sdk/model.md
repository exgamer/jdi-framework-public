# Model

> Laravel topic: Eloquent model. Where to put the model file — the project SDK structure (slot `structure`); the model base class, if the SDK provides one, — its conventions (slot `conventions`); query and model rules — `../conventions.md`, section «Queries and models».

A model is a table mapping; rules of its own row's state (initial state, transition checks `can*()`, O-26, O-28) live in it only where the model serves as the domain model per the SDK (the SDK module's conventions, P-4); without SDK they are domain entity methods, and the model lives in Infrastructure and knows no state (`../structure.md#layer-contents`); no processes, queries or side effects in it. State fields (`status`, flags) are not in `$fillable`: only a model method and a repository method of the specific transition change them (`../../backend/architecture/entity.md`, «State transition»).

```php
namespace App\Models;   // directory and namespace — per the project SDK structure

use Illuminate\Database\Eloquent\Model;

/**
 * Row of your_schema.your_table: <what the name does not show — units, table constraints, soft delete if any>.
 *
 * @property int $id
 * @property string $name
 * @property int $price                 Hourly price in minor currency units
 * @property YourStatusEnum $status
 * @property Carbon $created_at
 */
class YourModel extends Model
{
    protected $table = 'your_schema.your_table';

    protected $fillable = [
        'name',
        'price',
    ];

    protected $casts = [
        'status' => YourStatusEnum::class,
        'created_at' => 'datetime',
    ];

    /**
     * Initial state of a new row — the model, not the Request.
     */
    public function initState(): self
    {
        $this->status = YourStatusEnum::DRAFT;

        return $this;
    }

    /**
     * Only a draft can be published.
     */
    public function canPublish(): bool
    {
        return $this->status === YourStatusEnum::DRAFT;
    }
}
```

`@property` description — only on non-obvious fields (`../style.md`, «Models»); class header — per the project SDK style. No relations (`hasMany`, `belongsTo`…) in the model — section «Relations» below. The model in the reference example — the stack's slot `example`.

Columns the DB fills (`DEFAULT`, trigger) are `null` in the model after `fill()->save()` (Eloquent returns only `id`); with `$timestamps = false` — `created_at`/`updated_at` too. The response after creation — from the re-read record (the repository `get…` method after the write), not from the model of `save()` (`created_at->toJSON()` on it — 500 after the write).

## What is allowed

| What | Example |
|---|---|
| `$table`, `$primaryKey`, `$timestamps` | basic properties |
| `$fillable` / `$guarded` | mass assignment protection |
| `$casts` | column typing, cast to Enum |
| `$appends` + accessor | simple computation without dependencies |
| Initial state, `can*()` | `initState()`, `canArchive()` — plain methods, not mutators (`../../backend/architecture/entity.md`, «State transition») |
| Relations | none — related data is assembled via repositories (`../conventions.md` item 5) |

## What is forbidden

```php
// ❌ Scopes — filtering belongs to the Repository
public function scopeActive(Builder $query): Builder
{
    return $query->where('status', StatusEnum::ACTIVE);
}

// ❌ Business logic in a mutator
public function setStatusAttribute(int $value): void
{
    if ($value === StatusEnum::ACTIVE->value) {
        $this->sendNotification(); // side-effect
    }
    
    $this->attributes['status'] = $value;
}

// ❌ boot() with side-effects
protected static function boot(): void
{
    parent::boot();
    static::creating(fn ($model) => $model->uuid = Str::uuid()); // logic in the model
}

// ❌ Static business methods
public static function findActiveByUser(int $userId): Collection
{
    return static::where('user_id', $userId)->where('status', 1)->get();
}
```

## Relations

No Eloquent relations (`BelongsTo`, `HasMany`…) in models, no `with()` (tag `model-has-eloquent-relations`). Related data — by a repository method in a batch by id, assembly — in the service.
