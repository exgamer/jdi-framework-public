# Tests of a web client

What to test at which level. The test process — `approaches/process/testing.md`; proportions, shape of a test, no fixed sleeps, flaky tests — slot `patterns` (`code-testing`); UI autotests — slot `test.ui`; runner and libraries — the stack's slot `conventions`. Run — the narrowest (`core/principles.md#mechanics-first`).

---

## <a id="levels"></a>Levels

| Level | What | Tools (examples) |
|---|---|---|
| **Unit** | pure logic: formatters, mappers, validation schemas, rank calculation, permission rules, store actions | Vitest, Jest |
| **Component** | a component with behavior: renders states, emits events, handles input; the API is mocked at the network level | Testing Library (Vue/React/Svelte), Vitest browser mode |
| **E2E** | a key user scenario through the real app: login, create, edit, move, permissions | Playwright |

Proportions — slot `patterns` (`code-testing`), `#pyramid`: on the web most tests are unit and component; e2e — create an issue, move a card, log in.

## <a id="how"></a>How

- <a id="queries"></a>Query the UI as the user sees it: by role and accessible name (`getByRole('button', {name: 'Save'})`), by label; text — for checking content and non-interactive elements, not for finding what to act on; a test attribute (`data-testid` or the project's attribute) — when role and name are not unique or stable (repeated items — on the container; several locales or changing copy; canvas, third-party widgets, elements without a role). Not by CSS classes or DOM structure. A project or organization standard for UI tests takes precedence. UI autotests of the project's test module follow the same order.
- <a id="test-attributes"></a>**Test attributes on UI-test paths.** A client task changing a screen that UI tests cover (the design's UI-test scenarios; tests written later or by QA) adds a test attribute only where role and name do not find the element uniquely and stably, and lists those elements in the task; a button or field with an accessible name needs none.
- Mock the network, not the API client internals (MSW or the e2e runner's route mocking); the mock data follows the API contract types and its meaning: paging, empty and boundary values as the server returns them (e.g. the last page's `next_page` — from the contract or a real response), not values that only fit the type.
- Each component test covers the states it has: loading, empty, error, no permission, data.
- Assert what the user sees or what is sent (`code-testing`, `#shape`); waiting — auto-waiting assertions, not sleeps.
- Snapshot tests — only small and stable output; a large DOM snapshot is approved without reading.

## <a id="e2e"></a>E2E

- Runs against a started app (local or a stand) with seeded test data; independent tests — each creates its own data.
- Selectors are found in the running app (Playwright inspector / browser), not guessed from code.
- «Theme applied before the bundle» — an init script captures the first frame's theme (computed style of the root) with the bundle request blocked; a screenshot after load proves nothing.
- Covers the changed scenario at a mobile and a desktop width when the layout differs; an axe check on new screens (`a11y.md#check`).

## <a id="no-tests"></a>A project without tests

"Done" — linter, type check, build and a browser pass of the changed scenario (`done.md`); in the result — what was checked and what was not (`ui-not-verified`). No UI autotests — the offer to set them up: `approaches/process/testing.md#ui-suite-missing`.
