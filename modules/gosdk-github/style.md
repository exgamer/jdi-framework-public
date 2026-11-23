# Go SDK code style

Go language formatting — `../go/style.md` (module `go`, read before this file); here — team rules and code form on the SDK. A rule moved to the language stays as a pointer line `→ language`.

---

## Naming

- Receivers, initialisms → language: [#receivers](../go/style.md#receivers), [#initialisms](../go/style.md#initialisms)
- Interfaces — by role, no `-er` suffix: `Repository`, `Service`, `Handler`. Narrow dependency interfaces (`conventions.md` item 12) — by action or role, `-er` allowed: `Publisher`, `Clock`, `TemplateReader`, `TokenVerifier`

---

## Imports

→ language: [#imports](../go/style.md#imports). Own module — the path from the project's `go.mod`; SDK packages (`github.com/exgamer/gosdk-*`) — external, second group.

---

## Code style

- `if err != nil` immediately, direct `return` → language: [#if-err](../go/style.md#if-err), [#direct-return](../go/style.md#direct-return)
- Blank line between logical blocks inside a function
- Blank line before `return`, `continue`, `break`. Exception: the first line inside `if`, `for` and similar constructs:
  ```go
  // good — first line in if
  if err != nil {
      return nil, err
  }

  // good — blank line before return
  result := compute()

  return result, nil

  // bad — no blank line
  result := compute()
  return result, nil
  ```
- Several structs in one file — only if package-internal and related in meaning:
  ```go
  // good — model.go with two related models
  type tariff struct { ... }
  type tariffPeriod struct { ... }

  // bad — unrelated structs in one file
  type tariff struct { ... }
  type session struct { ... }
  ```
- A chain of 3+ calls (builder, fluent style) — one call per line:
  ```go
  // bad — merges into one unreadable line
  b := builder.NewPostHttpRequestBuilder[Response](ctx, url).SetRequestHeaders(headers).SetJSONBody(body).SetRequestTimeout(timeout).SetThrowUnmarshalError(false)

  // good
  b := builder.NewPostHttpRequestBuilder[Response](ctx, url).
      SetRequestHeaders(headers).
      SetJSONBody(body).
      SetRequestTimeout(timeout).
      SetThrowUnmarshalError(false)
  ```
- Reads top to bottom (`core/style.md`, «Code form»; `nested-call-chain`): a call is not nested in a call and not indexed in place, a closure does not pass behavior into its function, a function literal is short and does not shadow meaningful outer names (a data variable the code below still reads: `tariff`, `scope`, `result`), block depth ≤ 2. One level with a short argument — allowed. A function value in a dependency struct the bootstrap fills (`healthcheck.Dependency{Probe: …}`) is a dependency, not a behavior closure. Library idioms — not a nested call: go-redis `.Err()`/`.Result()` on a command (`r.client.Unlink(ctx, keys...).Err()`) and redis-core `rediscore.NewHelper[…](…).GetStruct(…)`. Not shadowing (idioms): `if err := …; err != nil` with an outer `err` (language [#if-err-idiom](../go/style.md#if-err-idiom)) and the `ctx` parameter of an SDK transaction `fn` (`txManager.Exec(ctx, func(ctx context.Context, …) error {…})`) — inside `fn` its own `ctx` is required.

  ```go
  // allowed: the argument is one mapper call on the input
  result, err := h.workflow.Exec(ctx, mapper.ToInput(req))

  // bad: call in an argument and index on the result
  return toResponse(s.withMedia(ctx, []*Tariff{tariff})[0]), nil

  // good
  tariffs := s.withMedia(ctx, []*Tariff{tariff})
  response := toResponse(tariffs[0])

  return response, nil
  ```
- Early exit instead of `else` (`core/style.md`, «Code form»; `else-after-return`) → language: [#no-else](../go/style.md#no-else)

---

## Comments

One rule for all stacks — `core/style.md`, «Comments» and «Any text for people» (what to write, what not, levels, tags `ai-style-comment`/`comment-restates-name`/`ai-style-text`). Go specifics — language [#doc-comment](../go/style.md#doc-comment), [#exported-comment](../go/style.md#exported-comment); here — SDK:

- Swagger `@Summary`/`@Description` on a handler — same text rules as comments.
