# Domain entity: creation and validation

Digest of `DOMAIN-ENTITY-CREATION.md` and `DOMAIN_ENTITY_VALIDATION.MD`.

**Bottom-line rule: if an object exists, it is valid.**

**Which rule where** (O-26): input value checks — format, ranges, relations between DTO fields — DTO validator `{E}DtoValidator` / `{entity}_validator.go` (O-18, `architecture/layers.md`, «Service, Command/Query, Workflow», row Validator). State and transition rules (can it be paid, cancelled, archived) — domain model methods: Go — entity methods (`CanArchive()`/`Archive()`); PHP on an SDK with Eloquent models in the domain — Eloquent model methods (`canArchive()`; not mutators; the model in the domain — the SDK module's override, `core/modules.md`); PHP without SDK — domain entity methods (plain class), the Eloquent model only maps the table in Infrastructure (slot `structure.layer-contents`). Service, Command and Workflow have no such inline checks — they call the model (`invariants-inline`).

---

## Who checks what

| Layer | Responsibility |
|---|---|
| Entrypoints (request DTO) | format: required, types, lengths, email/date format |
| DTO validator (O-18) | input values: ranges, relations between DTO fields, no DB data |
| Domain model (Go entity and PHP without SDK, Eloquent model in PHP on an SDK with Eloquent models in the domain) / Value Object | state and transition rules; Value Object — a single-value rule |
| Domain Service / Workflow | checks that reach the world: uniqueness, existence, permissions, other services |
| Infrastructure / Mapper | transformation, restoring an already valid entity |
| Repository | only saves and restores, does not validate |

## Creation, loading from DB, transition (Go)

```go
// NewOrder The entity sets the initial status, not the request
func NewOrder(amount Money, userID uint) *Order {
    return &Order{amount: amount, userID: userID, status: StatusDraft}
}

// OrderState Stored state of an order — named fields, not positional values (Go — in dto.go)
type OrderState struct {
    ID     uint
    Amount Money
    UserID uint
    Status Status
}

// RestoreOrder Loading from DB — no checks (data got there through the domain)
func RestoreOrder(s OrderState) *Order {
    return &Order{id: s.ID, amount: s.Amount, userID: s.UserID, status: s.Status}
}

func (o *Order) Status() Status {
    return o.status
}

// CanCancel A draft and an unpaid order can be cancelled; the error — the refusal reason (sentinel, 422)
func (o *Order) CanCancel() error {
    if o.status != StatusDraft && o.status != StatusAwaitingPayment {
        return ErrOrderNotCancellable
    }

    return nil
}

func (o *Order) Cancel() error {
    if err := o.CanCancel(); err != nil {
        return err
    }

    o.status = StatusCancelled

    return nil
}
```

The infrastructure mapper calls `Restore*`, never `New*`. `Restore*` takes the stored state as a struct with named fields (`{Entity}State`, Go — in the module's `dto.go`; with exported fields — the entity value plus the state struct: `RestoreTariff(fields Tariff, state TariffState)`), not positional values: two `bool` or two `uint` in a row get swapped silently, neither the compiler nor linters catch it. `Restore*` is not a DI constructor — the `too-many-params` exception does not cover it (`core/style.md`, «Code form»).

## Format, values, state

- Format (entrypoints): field required, length ≤ 255, valid email.
- Input values (DTO validator): amount not negative, period: end after start.
- State (model): the transition from the current status is allowed.

## Value Object

A rule about one value — in a Value Object (`Money`, `Phone`, `Period`). The entity takes an already valid type, no repeated checks downstream. Format normalization (strip spaces, convert to `7XXXXXXXXXX`) — a helper at the boundary, not an invariant (`core/style.md`, «Repeated handling — one helper»); a Value Object, if any, calls the helper rather than repeating the regex.

Money — an integer in the currency's minor units (tiyn, kopeck, cent), not floating point (`float64`, `float`). As in all reference examples (`price` — hourly price in minor units).

## Behavior in the entity

A rule **about the object** — a domain model method (`order.Cancel()` checks the status itself). A rule of a **process over several objects** — Domain Service or Workflow. No status knowledge smeared across services.

## State transition

Each transition — its own Command, endpoint and model methods (`CanPay`/`Pay`, `CanArchive`/`Archive`, `SetDefault`; which of the pair is needed — below); no generic `ChangeStatus`/`setStatus` with the status as an argument (O-28): each transition has its own conditions and side effects (`core/style.md`, «Code form», O-25).

- The model checks whether the transition is allowed (Go — a method returning the refusal sentinel: `CanArchive() error`, or the transition `Archive() error` itself when no check is needed apart from it; PHP — `canArchive()`); the Command calls it and does not repeat the condition.
- The transition method itself (`Archive()`, changing the model's state) — only when domain code calls it (the changed entity is returned, cached, published); the write is the repository's conditional UPDATE anyway — a method only a fake calls is not written.
- Write — the repository method for this transition with a conditional UPDATE (`… SET status = :new WHERE id = ? AND status = :expected`): 0 rows — the record was already changed concurrently, 422 (`patterns/concurrency.md`, `race-on-status`).
- **Bulk transition** — many records in one UPDATE without loading entities (deactivating a parking: all its tariffs transition at once): the per-record model method is not called; the UPDATE condition is the same as the model's allowance check (`CanArchive()`/`canArchive()`: the same status set), write — the repository method for this transition (all of the owner's records or a selected set of ids), own Command; the same UPDATE keeps the entity invariants of the target state — fields the target state forbids are cleared in it (every transition out of the default-eligible state, per record and bulk, clears `is_default`: a default tariff is always an active one), not left for a later check to catch. Reference examples (slot `example`): Go with the SDK — `DeactivateByParkingID`, `internal/domains/billing/tariff/deactivate_parking_tariffs_command.go`; PHP with the SDK — `archiveNotArchivedByParkingId`/`archiveByIds`, `DeactivateParkingTariffsCommand`/`ArchiveTariffsCommand`; Laravel — `deactivateMany`, `DeactivateTariffsCommand`.
- No public status setter. Go: the state field is unexported, read — getter, change — transition methods, loading from DB — `Restore*`; an exported state field in a new entity — `state-field-exported`. The getter returns a value or a copy, not a pointer to the field — `state-pointer-returned` (bad: `func (t *Tariff) ArchivedAt() *time.Time { return t.archivedAt }`; good: `if t.archivedAt == nil { return nil }; v := *t.archivedAt; return &v` or a pair `(time.Time, bool)`). PHP: status is changed only by a model method or a repository method of a specific transition; `->status =`, `status` in `fill()`/`update()`/`create()` outside them — `status-set-directly`.
- **Workflow configured as data** — statuses and transitions are records the user edits (a configurable issue workflow): one endpoint and Command for all transitions, the request carries the transition id (`POST …/{id}/transitions`), not the target status. The domain checks the transition against the configured rules for the current status; write — the same conditional UPDATE. Statuses fixed in code — the rule above.
- The initial status at creation is set by the model or factory (Go — `New*`), not the Request.
- PATCH/PUT do not change status (`architecture/rest-api.md`, «Methods»): a `status` or other state flag field in an update Request, a generic status-change endpoint — `status-in-update-request`.

```php
// Model: whether the transition is allowed; the status set is an enum subset (enum method)
public function canArchive(): bool
{
    return in_array($this->status, TariffStatusEnum::notArchived(), true);
}

// Repository: write the transition with one conditional UPDATE (same condition as canArchive()), false — status already changed;
// the transition also clears a flag an archived record must not have
public function archive(int $id): bool
{
    $updated = $this->getQuery()
        ->whereKey($id)
        ->whereIn('status', TariffStatusEnum::notArchivedValues())
        ->update([
            'status' => TariffStatusEnum::ARCHIVED->value,
            'is_default' => false,
        ]);

    return $updated > 0;
}
```

Reference example — the same pattern on the active flag: `Tariff::deactivate()` (`app/Domains/Billing/Tariff/Entities/Tariff.php`) and `TariffRepository::deactivate()` (`app/Infrastructure/Postgres/Billing/Tariff/Repositories/TariffRepository.php`) (PHP reference example, slot `example`).

## When to apply

Anemic entities in existing projects (public fields, no `New/Restore`, status written by a setter) — **do not rewrite en masse**: this file's rules are for new code and new transitions; changing a transition — convert only it. A new module with real rules (money, statuses, periods) — input values in the validator, state in the model from day one; unclear where a rule belongs — ask the user (`core/principles.md`, «Gaps and disputes»).

**Read-only entity** — the service only reads it (reference data of another domain or service: parking from a directory, admin from identity), no transitions of its state in this service — neither method nor write. Such an entity may have an open state field (Go — `IsActive`, `RevokedAt`). A transition appears in this service — from then on the «State transition» rules apply. An entity whose state the service changes (including outbox with statuses) is not an exception.
