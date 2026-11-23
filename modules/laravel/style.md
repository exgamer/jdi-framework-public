# Code style (Laravel)

Refines `core/style.md` and PHP style (`../php/style.md`) for Laravel code. Slot `style` is assembled down the module chain (language → framework → SDK); on conflict the more specific wins.

---

<a id="models"></a>
## Models

- `@property` on every field, description — on non-obvious ones (units, format, meaning of `null`; `core/style.md`, «Comments» and «Language»).
- `$table` — schema as in the project: a table in its own schema — with the schema (`'parking.tariffs'`); in `public` — without prefix (`'organizations'`; `public.` bypasses test schema substitution).
- `$fillable` — an explicit list (`conventions.md` item 7), `$casts` — enum fields are cast to enum.

## Code form

- Reads top to bottom (`core/style.md`, «Code form»; `nested-call-chain`; the PHP form — [#call-chain](../php/checklist.md#call-chain)): a closure does not hand behavior to a separate method, a subquery is written in place, a closure parameter does not shadow an outer variable.

  ```php
  // bad: behavior moves into a helper, two levels of parentheses, $query shadows $query
  $query = Order::query()
      ->where('orders.user_id', $userId)
      ->whereExists($this->service(
          static fn (Builder $query): Builder => $query->whereNotIn('services.type', self::QUANTITY_BASED_SERVICE_TYPES),
      ));

  // good: the subquery is written in place, a closure — only where Laravel cannot do without one
  $query = Order::query()
      ->where('orders.user_id', $userId)
      ->whereExists(static function (Builder $service): void {
          $service->selectRaw('1')
              ->from('services')
              ->whereColumn('services.id', 'orders.service_id')
              ->whereNull('services.deleted_at')
              ->whereNotIn('services.type', self::QUANTITY_BASED_SERVICE_TYPES);
      });
  ```
- `->when($cond, fn …)` on a Builder or collection — a plain `if` (analyzer `grep:builder-when`).
