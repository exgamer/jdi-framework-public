# Migrations

> Laravel topic: migrations. Where migration files live, the table schema and how `created_at`/`updated_at` are filled — the form in the project SDK (slot `conventions`); migration rules — core `../../backend/patterns/migrations.md`.

## File structure

Sample — the tariffs table creation migration in the reference example (slot `example`; columns `currency`, `price`, `is_default`, `grace_minutes` omitted):

```php
<?php

declare(strict_types=1);

use App\Domains\Billing\Tariff\Enums\TariffStatusEnum;
use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class () extends Migration {
    private string $tableName = 'parking.tariffs';

    public function up(): void
    {
        Schema::create($this->tableName, function (Blueprint $table) {
            $table->bigIncrements('id');
            $table->unsignedBigInteger('parking_id')->comment('ID парковки');
            $table->string('name')->comment('Название тарифа');
            $table->string('status', 20)
                ->default(TariffStatusEnum::ACTIVE->value)
                ->comment('Статус: ' . TariffStatusEnum::ACTIVE->value . ', ' . TariffStatusEnum::ARCHIVED->value);
            $table->timestamp('created_at')->default(DB::raw('CURRENT_TIMESTAMP'));
            $table->timestamp('updated_at')->nullable();
            $table->softDeletes();

            $table->index('parking_id');

            $table->foreign('parking_id')
                ->references('id')
                ->on('parking.parkings')
                ->onUpdate('restrict')
                ->onDelete('restrict');
        });

        DB::statement("CREATE TRIGGER on_update_current_timestamp BEFORE UPDATE ON {$this->tableName} FOR EACH ROW EXECUTE PROCEDURE parking.on_update_current_timestamp()");
    }

    public function down(): void
    {
        Schema::dropIfExists($this->tableName);
    }
};
```

**Required rules:**
- `declare(strict_types=1);` — as in any PHP file (PHP [#strict-types](../../php/checklist.md#strict-types))
- Anonymous class: `return new class () extends Migration`
- `private string $tableName` — always, the table name via the property; schema — as in the project: tables in their own schema — with the schema (`parking.tariffs`; `../../backend/patterns/migrations.md`), otherwise without
- `created_at` and `updated_at` — preferably on every table; how they are filled — as the project does (form in the SDK — slot `conventions`): `created_at` — `default(DB::raw('CURRENT_TIMESTAMP'))`, `updated_at` — `nullable()`; filled by the project SDK (per the SDK module's conventions, e.g. a trigger `on_update_current_timestamp` with the trigger function in the table's schema, not in `public`), without SDK — by Eloquent (model `$timestamps` by default: `created_at`/`updated_at` on `save()`, `updated_at` on builder `update()`; a write bypassing Eloquent — `updated_at` explicitly)
- Foreign keys — explicit (section below); `comment()` on data columns — as in the reference example
- Dropping an index on a table in its own schema — `DB::statement('DROP INDEX <schema>.<name>')` (the table's schema, as in `$tableName`), not `$table->dropIndex()` (analyzer); an index name by columns — `<schema>_<table>_<columns>_index` (sample — the index replacement migration in the reference example, slot `example`)

---

## File naming

```
YYYY_MM_DD_HHMMSS_{description}.php
```

Examples:
```
2024_02_21_000003_basket_table.php
2024_08_06_000000_orders_edits.php
2025_02_04_101010_add_is_primary_and_status_to_category_tree_table.php
```

Where they live — per the project SDK structure (slot `structure`); without SDK — `database/migrations/`.

---

## Foreign key constraints — always explicit (`../../backend/patterns/migrations.md`)

```php
$table->foreign('product_offer_id')
    ->references('id')
    ->on('product_offers')
    ->onUpdate('restrict')
    ->onDelete('restrict');
```

`RESTRICT` for both events by default, always explicit (analyzer).

---

## Change migration (ALTER TABLE) with data fill

A new required column in a table with data — three migrations: one migration — one change, data — a separate migration (`../../backend/patterns/migrations.md`).

```php
// 1. ..._add_payment_system_to_orders_table.php — nullable column
public function up(): void
{
    Schema::table($this->tableName, function (Blueprint $table) {
        $table->string('payment_system')->nullable()->comment('Платежная система');
    });
}

public function down(): void
{
    Schema::dropColumns($this->tableName, 'payment_system');
}
```

```php
// 2. ..._fill_payment_system_in_orders_table.php — data: a one-off fix — raw SQL in one UPDATE, values — from the enum
public function up(): void
{
    DB::update(
        "UPDATE {$this->tableName} SET payment_system = ? WHERE payment_method = ? AND payment_system IS NULL",
        [PaymentSystemEnum::EPAY->value, PaymentMethodEnum::CARD->value],
    );
}

public function down(): void
{
    // the column with its data is dropped by down() of migration 1
}
```

```php
// 3. ..._make_payment_system_required_in_orders_table.php — drop nullable
public function up(): void
{
    Schema::table($this->tableName, function (Blueprint $table) {
        $table->string('payment_system')->nullable(false)->change();
    });
}

public function down(): void
{
    Schema::table($this->tableName, function (Blueprint $table) {
        $table->string('payment_system')->nullable()->change();
    });
}
```

Data migration: **a one-off fix without business decisions** (fill a column, a bulk `UPDATE … WHERE`/`INSERT … SELECT`, a move between schemas/tables no domain repository knows — `public` → own schema) — **raw SQL right in the migration**, `?` placeholders (a value interpolated or concatenated — analyzer), values — from the enum; enum values are checked before the move, rollback — only what was moved (sample — the migration moving out of `public` in the reference example, slot `example`). No new repository method for a one-off migration. A repository or service method — only when it **already exists** or the domain needs it outside the migration too (typed, one `UPDATE … WHERE`, O-32); not as an array (a write — DTO or typed arguments, form in the SDK — slot `conventions`); dependency — `app(Interface::class)`: a migration has no constructor (`../conventions.md` item 1).
