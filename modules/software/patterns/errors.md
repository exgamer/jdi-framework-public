# Errors in code

Any development — server, client, mobile app, CLI. Core rules: errors are not swallowed, a non-propagated error goes to the tracker, technical errors get context — `core/style.md`, «Errors», and `core/checklist.md`, «Errors»; not repeated here. Server translation to a response — slot `architecture` (`rest-api`); a web client's UI states — slot `patterns` (`web-errors`). A finding's level with a tag — in the tag catalog (slot `review.tags`).

---

## <a id="kinds"></a>Four kinds of errors

| Kind | Example | Who handles it |
|---|---|---|
| **Expected business** | "session already closed", "limit reached" | the scenario returns it as a typed error or result; the edge shows it to the user |
| **Input** | wrong format, value out of range | the edge, before the scenario; the answer names the field |
| **External failure** | timeout, connection drop, 503 of a partner | the adapter turns it into own error type; retry — only per `external-calls.md#retries` |
| **Bug** | a broken invariant, an impossible branch | nobody catches it on purpose: it goes up to the top handler, the tracker and a generic answer |

- Name the kind in the type, not in the text: the caller branches on a type or code, never on message text. Why: text changes with translation and edits.
- A business error is not an exception for a bug and not a generic error with a string — its own type or code.

## <a id="catch"></a>Catch only where you can act

- Catch an error only where the code does something with it: retry, translate to another kind, show to the user, use a fallback. Otherwise let it go up.
- Catch the narrowest error kind, not "everything". A catch-all — only at the top handler of a process, a request, a job or a screen.
- Log or report an error once — at the place that handles it, not at every level it passes (`logging.md#once`).
- A fallback is a decision with a reason: write it next to the code, report the error (`core/style.md`, «Errors», `#error-reported`).

```
// bad: catch, log, rethrow on every level; the caller gets a string
try { repo.save(x) } catch (e) { log.error(e); throw new Error("save failed") }
// good: wrap once with context, handle at the edge
try { repo.save(x) } catch (e) { throw new StorageError("save tariff id=" + x.id, cause = e) }
```

## <a id="boundaries"></a>Translate at boundaries

- Each boundary translates errors into its own terms: storage or external error → domain error → transport answer (HTTP code, CLI exit code, a screen message).
- An inner detail does not cross the outer boundary: no SQL text, stack trace, file path, partner response or library name in an answer to a user or client (server — slot `security`, `#leaks`).
- One error format per contract: the same fields for every error of one API, CLI or screen (server — slot `architecture` (`rest-api`), «Response format»).
- The original error stays as the cause for the log and the tracker; the answer gets a short text and an id to find it (request id — `logging.md#request-id`).

## <a id="no-panic"></a>Panic and exceptions — for bugs

- Panic, `assert` or an unchecked exception — only for a bug or a broken start (missing required config — `config.md#fail-fast`). An expected error is a return value or a checked/typed error of the stack.
- No exception as normal control flow: "not found" from a lookup is an empty result, the caller decides (server — slot `architecture` (`layers`), «Layer rules shared by stacks»).

## <a id="timeouts"></a>Every wait has a limit

- Every external call, lock wait and queue read has a timeout — `external-calls.md#timeouts`. A hang is an error the user cannot see and the tracker does not get.
