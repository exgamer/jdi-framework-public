# Go code style

Formatting for any Go project. Common code form and comment rules — `core/style.md`; here — their Go form. The project's SDK module is read after this file; on conflict it wins.

---

## Naming

- <a id="receivers"></a>Receivers — short form, first letter of the type: `r *Repository`, `s *Service`, `h *Handler`
- <a id="initialisms"></a>Initialisms in names — all caps (tag `initialism-case`): `ID`, `URL`, `HTTP`, `DTO`, `JSON`. Examples: `createDTO` (not `createDto`), `userID` (not `userId`)

---

<a id="imports"></a>
## Format and imports

File — per `gofmt` (tag `imports-not-grouped`). Imports — three groups separated by a blank line: standard library, external modules, own module packages (path from `go.mod`):

```go
import (
	"context"
	"errors"

	"github.com/google/uuid"
	"gorm.io/gorm"

	tariffdomain "example.com/parking-service/internal/domains/billing/tariff"
)
```

---

## Code

- <a id="if-err"></a>`if err != nil` — right after the call, not at the end of the function
- <a id="direct-return"></a>Direct `return` without an intermediate variable where possible:
  ```go
  // good
  return repo.GetByID(ctx, id)

  // redundant
  result, err := repo.GetByID(ctx, id)
  return result, err
  ```
- <a id="if-err-idiom"></a>Shadowing (`core/style.md`, "Code form"): the idiom `if err := …; err != nil` with an outer `err` is not shadowing.
- <a id="no-else"></a>Early return instead of `else` (`core/style.md`, "Code form"; `else-after-return`): `if err != nil { return ..., err }`, then the main scenario without nesting; choice by value — `switch`. `else` after `return`/`continue`/`break` — analyzer (revive `indent-error-flow`, `superfluous-else`); a nested `if` instead of an early exit — by eye.

---

## Comments

One rule for all stacks — `core/style.md`, "Comments" and "Any text for people". Go specifics:

- <a id="doc-comment"></a>A doc comment starts with the identifier: `// GetTariff Tariff by ID: …`, `// GraceMinutes Extra time to exit (minutes). 0 = disabled`.
- <a id="class-header"></a>**Type header** (rule — `core/style.md`, «Comments» («Class header»); tag `comment-restates-name`): the main type of a file (entity, service, repository, handler, Command, workflow) — a doc comment: a line on its purpose that says more than the name (a rule, a boundary, the participants), then an empty `//` line and `// Author: First Last <name@example.com>` (the author's own name and email; the example is a placeholder):
  ```go
  // SetDefaultTariffCommand SetDefault transition: the active tariff becomes the default, the previous one's flag is cleared — a parking has only one.
  //
  // Author: First Last <name@example.com>
  type SetDefaultTariffCommand struct {
      repository Repository
  }
  ```
- <a id="exported-comment"></a>`golint`/`revive` require a comment on every exported identifier — do not restate the name: nothing to say — `// Name` alone, or do not export it.
