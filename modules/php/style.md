# Code style (PHP)

Refines `core/style.md` for PHP. Slot `style` is assembled down the module chain (language → framework → SDK): framework formatting and the project SDK's practice — in their style files; on conflict the more specific wins. The project's formatter config (`php-cs-fixer`, `phpcs`) wins over the examples below.

---

<a id="header"></a>
## File header

- `declare(strict_types=1);` in every file (else scalar types are coerced silently).
- `@param`/`@return` in a docblock — only if they add information beyond the signature (`array<int, string[]>`, generic, `list<…>`); not `@param int $id` duplicating a typed signature.

<a id="class-header"></a>
## Class header

Rule — `core/style.md`, «Comments» («Class header»); here — the PHP form.

- Every class, interface, trait and enum — a docblock: one line on its purpose (language — slot `org.language`, no slot — `core/style.md`, «Language») + `@author` with the author's own name and email (`First Last <name@example.com>` in examples is a placeholder); the line says more than the name — a rule, a boundary or the participants (`comment-restates-name`):
  ```php
  // bad: restates the name SetDefaultTariffCommand
  /**
   * Command for setting the default tariff.
   */

  // good
  /**
   * SetDefault transition: the active tariff becomes the default, the previous one's flag is cleared — a parking has only one.
   *
   * @author First Last <name@example.com>
   */
  ```
  Workflow — one line on the scenario (what it does, with which participants), no architecture or links (`core/style.md`, «Not written»):
  ```php
  /**
   * Creates a parking tariff, notifying partner billing and emitting tariff.created via outbox.
   *
   * @author First Last <name@example.com>
   */
  ```
- Boilerplate docblocks (`@package App\…`, "Implements the business logic for managing…", "Ensures type safety…") — `comment-restates-name` / `ai-style-comment`.
- What to write in comments and docblocks, levels and tags — `core/style.md`, «Comments». PHP example of a description repeating the name (`comment-restates-name`):

    ```php
    // bad
    /**
     * Non-deleted buildings by a set of ids.
     *
     * @param  array<int, int>  $ids
     * @return array<int, Building> map building id => building
     */
    public function findAliveByIds(array $ids): array;

    // good
    /**
     * @param  array<int, int>  $ids
     * @return array<int, Building> map building id => building
     */
    public function findAliveByIds(array $ids): array;
    ```
- An anonymous migration class (`return new class () extends Migration`) — docblock optional, without `@author` (the author is in history).

## Classes

- <a id="ctor-promotion"></a>Constructor — promotion: `private readonly Type $name`, one per line, trailing comma.

  ```php
  public function __construct(
      private readonly TariffRepositoryInterface $repository,
      private readonly LoggerInterface $logger,
  ) {
  }
  ```

## Code form

- Early return instead of `else` (`core/style.md`, "Code form"; `else-after-return`): a check with exit — right away, the main scenario without nesting; a branch ended with `return`/`throw`/`continue` — no `else`/`elseif` after it; choice by value — `match`.

  ```php
  // bad
  if ($session === null) {
      throw new SessionNotFoundException('session not found');
  } else {
      if ($session->isClosed()) {
          return $session;
      } else {
          $this->close($session);

          return $session;
      }
  }

  // good
  if ($session === null) {
      throw new SessionNotFoundException('session not found');
  }

  if ($session->isClosed()) {
      return $session;
  }

  $this->close($session);

  return $session;
  ```
- Reads top to bottom (`core/style.md`, "Code form"; `nested-call-chain`): a call is not nested in a call, no index on a call result in place, an `array_*` chain — `foreach` with named variables, a lambda — per `core/style.md`, "Code form", item 3, a closure parameter does not shadow an outer variable.

  ```php
  // bad: a call in a call and an index on the result
  return $this->buildSettingCardsWorkflow->execute([$this->settingService->getByKey($key)])[0];

  // good: sequentially
  $setting = $this->settingService->getByKey($key);
  $cards = $this->buildSettingCardsWorkflow->execute([$setting]);

  return $cards[0];

  // bad: four calls nested in each other
  $ids = array_values(array_unique(array_filter(array_map(fn ($s) => $s->buildingId, $settings))));

  // good
  $buildingIds = [];
  foreach ($settings as $setting) {
      if ($setting->buildingId !== null) {
          $buildingIds[$setting->buildingId] = $setting->buildingId;
      }
  }
  $buildingIds = array_values($buildingIds);
  ```

  One level with a short argument — allowed; a call inside an argument or an index on the result — unfold:

  ```php
  // allowed: the argument is one mapper/helper call on input data
  $this->requestOtpWorkflow->execute(PhoneRequestMapper::toDto($request));
  $paginator = ContractPagination::restore($items, Mapper::perPage($request), $request->page());
  ```
