# qa-playwright stack: UI autotests in TypeScript

UI autotests on `@playwright/test` (TypeScript). Read when the runner is `@playwright/test` (`conventions.md#other-runner`). These `conventions.md` sections apply in TS syntax: selector priority, waits after actions, absence checks, optional modals, soft asserts, anti-patterns.

Check before handing in: `python3 {DF}/tools/lint/lint.py playwright <project root> [--base <base>]` — rules marked «(lint)» below; findings are fixed, the printed remainder — by eye. Needs only python3.

<a id="requirements"></a>Requirements: `@playwright/test` — a pinned devDependency of the project; a browser — `npx playwright install chromium`. Run: `npx playwright test --project ui`.

---

## Project structure

```
project/
├── playwright.config.ts
└── e2e/
    ├── helpers/      # session, route mocks, API client, data factories; no expect
    ├── api/          # project `api`: API scenarios, `request` fixture
    └── ui/           # project `ui`: screens, desktop and mobile
```

<a id="config"></a>
## Config

- `testDir` — the e2e folder only (lint). Why: the default is the config folder — Playwright also collects the unit runner's `*.test.ts`.
- Projects `api` and `ui` by `testMatch`; each has its own `baseURL` from env. A literal URL — only `localhost` of a `webServer` the config starts.
- `trace: 'retain-on-failure'`, `screenshot: 'only-on-failure'`. `on-first-retry` with no retries writes no trace (lint).
- Unit tests — the unit runner next to the file (slot `structure.paths`, `#paths`); no Playwright project for unit tests (lint).

```ts
export default defineConfig({
  testDir: './e2e',
  retries: process.env.CI ? 1 : 0,
  use: { trace: 'retain-on-failure', screenshot: 'only-on-failure' },
  projects: [
    { name: 'api', testMatch: /api\/.*\.spec\.ts/, use: { baseURL: process.env.E2E_API_BASE } },
    { name: 'ui', testMatch: /ui\/.*\.spec\.ts/, use: { baseURL: process.env.E2E_BASE_URL } },
  ],
})
```

<a id="helpers"></a>
## Helpers in `e2e/helpers/`

Mechanics two or more specs need — one helper, not a copy per spec. A helper has no `expect`; on failure it throws with what did not happen.

- Session — `page.addInitScript` writes the token into storage before the app scripts run, or `storageState` from a setup project. A UI login — only in the login spec.
- Permissions and roles — `page.route` on the permissions endpoint with the needed set: one spec covers each role without extra users.
- Token from the login API — cached in a file with a TTL under `test-results/`. Why: a login per test hits the login rate limit.
- Credentials — only from env; a missing variable — `throw` with its name. No literal and no literal fallback (lint, `hardcoded-secret`).

```ts
// Bad
await page.getByLabel('Password').fill('admin')
// Good
const password = process.env.E2E_PASSWORD
if (!password) throw new Error('set E2E_PASSWORD')
```

<a id="states"></a>
## States and widths

- Error state — `route.fulfill({ status: 500 })` on the endpoint; check the message and the retry button by role (slot `patterns` (`web-testing`), `#how`).
- A changed scenario — a desktop and a mobile spec or project when the layout differs (slot `patterns` (`web-testing`), `#e2e`).

<a id="independent"></a>
## Independent tests

- Each test creates its own data through the API and deletes it in `afterEach` (slot `patterns` (`code-testing`), `#independent`, `#test-data`).
- `test.describe.serial` — only steps of one scenario; no state shared between tests (lint, candidate). Why: one failure breaks the whole chain.
- No seed on a shared stand without cleanup. No silent skip (`if (res.status() === 201)`): `expect(res.status()).toBe(201)`.

<a id="waits"></a>
## Never `waitForTimeout`

Lint. Instead: auto-waiting `expect(locator)`, `expect.poll(fn)`, `expect(fn).toPass()`, `page.waitForResponse(…)`. Absence — anchored (`conventions.md#absence`).
