# qa-playwright stack: UI autotests

UI autotests on Python + Playwright + pytest (Page Object Model). Read by `/jdi-qa` in mode `tests` (`skills/jdi-qa/SKILL.md`, Step 3); general code form rules — `core/style.md`.

<a id="other-runner"></a>Runner — by the project: `@playwright/test` in `package.json` of the UI tests folder or a parent — `conventions-ts.md` (the sections below it names apply in TS); `pytest.ini` or Python `playwright` — this file. Another runner — follow its form with the selector, wait and assertion rules below. No UI tests yet — the offer to set them up: `approaches/process/testing.md#ui-suite-missing`; the client is JS/TS — the same item asks the runner: TS by `conventions-ts.md` or Python by this file.

Reference example — `examples/tariff/`, map «file → rule» — `examples/tariff/README.md`.

Check before handing in: `python3 {DF}/tools/lint/lint.py playwright <UI tests root> [--base <base>]` — rules marked «(lint)» below and early exit; findings are fixed, the printed remainder — by eye.

---

## Project structure

```
project/
├── conftest.py               # Fixtures: base_url, configure_page (timeouts)
├── pytest.ini                # Config: browser, screenshots, traces, artifacts folder
├── requirements.txt
├── .env                      # Environment variables (do not commit)
├── config/settings.py        # All settings from .env
├── data/constants.py         # URL paths and timeouts — no magic values
├── framework/                # Helpers without asserts (below, «Helpers in `framework/`»)
│   └── base_page.py          # BasePage — base class for all page objects
├── components/               # Reusable UI elements
├── pages/                    # Page objects — one file per page
└── tests/
    ├── smoke/                # @pytest.mark.smoke
    └── regression/           # @pytest.mark.regression
```

`tests/smoke/`, `tests/regression/`, `tests/` each must contain `__init__.py` (lint) — otherwise pytest confuses same-named files in different folders.

<a id="framework"></a>
## Helpers in `framework/`

Test mechanics (not a scenario step) — one helper in `framework/` from its first use, not a copy per test (`core/style.md`, «Technical mechanics — as a component», O-27). A helper has no asserts; on its deadline it raises `AssertionError` with what did not happen.

| Helper | What it does |
|---|---|
| `intercept.py` | `page.route` on one API path (and method): fail, replace or hold the response; counts the caught requests; `remove()` |
| `network.py` | network quiet: counts the page's requests from its creation (without a realtime stream such as SSE or WebSocket — `networkidle` never comes with one) and waits until none is pending for a quiet period |
| `poll.py` | polls a condition the page cannot show (interception state, server data via API) until a deadline; the step goes through `page.wait_for_timeout` so Playwright handles events between checks |
| `visual.py` | a screenshot with masks compared to a stored reference; no reference — the test fails; the reference is updated only on purpose (an environment flag) |
| `*_factory.py` | test data through the API: required fields filled, ids and statuses from API responses, not literals |

A condition on the page — `expect()`, not `poll.py`.

---

## Component rules (`components/`)

- One file = one component
- Components — header/footer elements or ones on several pages
- Locators in `__init__`, actions in methods
- **No asserts** — only actions and waits (lint)
- Do not mix logic of different components

```python
from playwright.sync_api import Page, Locator

class MyComponent:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.button: Locator = page.locator("#some-id")

    def click(self) -> None:
        self.button.click()
```

---

## Page rules (`pages/`)

- One file = one page, inherits `BasePage`
- `open()` always with `wait_until="domcontentloaded"` (lint)
- **No asserts** — only navigation and actions (lint)

```python
from playwright.sync_api import Page, Locator
from framework.base_page import BasePage

class SomePage(BasePage):
    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.element: Locator = page.locator("#some-id")

    def open(self) -> "SomePage":
        self.page.goto("/path", wait_until="domcontentloaded")
        return self
```

---

## Test rules (`tests/`)

- Each test is **self-contained** — has all steps including authorization
- **Does not depend** on other tests
- Asserts only in tests, via `expect()`
- Steps are numbered in the docstring and comments
- A test leaves the system in its initial state (data cleanup)

```python
import pytest
from playwright.sync_api import Page, expect

from config.settings import settings
from data.constants import SOME_PATH
from pages.main_page import MainPage
from pages.some_page import SomePage


@pytest.mark.smoke
def test_subject_condition_expected_result(page: Page) -> None:
    """
    Test description.

    Steps:
      1. ...
      2. ...
    """
    # Step 1
    main = MainPage(page).open()

    # Step 2
    some_page = SomePage(page)
    expect(page).to_have_url(f"{settings.base_url}{SOME_PATH}")
```

---

## Test naming

Pattern: `test_<subject>_<condition>_<expected result>`

```python
# Good
def test_search_bar_with_query_navigates_to_search_page()
def test_auth_modal_submit_disabled_without_phone()
def test_logout_redirects_to_home_with_login_button()

# Bad
def test_search()
def test_auth_2()
```

---

## Selectors — priority

Find an element the way the user does; a test attribute — where that is not unique or stable. The same order as the web client's tests (slot `patterns` (`web-testing`) of the frontend direction).

| Priority | Type | Example |
|---|---|---|
| ✅ 1 | Role + accessible name (buttons, links, fields, tabs, dialogs) | `page.get_by_role("button", name="Войти")` |
| ✅ 2 | Field label; placeholder, alt text — where there is no label | `page.get_by_label("Email")` |
| ✅ 3 | Test attribute: `data-testid` or the project's attribute (`data-qa`) | `page.get_by_test_id("issue-row")`, `[data-qa="submit-btn"]` |
| ⚠️ 4 | A stable `id` | `#header_profile` |
| ⚠️ 5 | Unique CSS class, `id` pattern | `.cabinet-menu-logout`, `[id^='card_']` |
| ❌ | Text to find what to act on (`has-text`, `text=`, `get_by_text(...).click()`) | `button:has-text('Войти')` |
| ❌ | Utility classes | `.ant-btn-primary` |
| ❌ | Structural | `div > li:nth-child(2)` |
| ❌ | `data-v-*` | `[data-v-6dc69163]` |

- Text (`get_by_text`) — for checking content and non-interactive elements (a message, a heading, a cell), not for finding what to click.
- A test attribute instead of role and name — when they are not unique or stable: repeated items (a list row, a board card — the attribute on the container, inside it role and name), several locales or often changing copy, canvas, third-party widgets, elements without a role.
- A project or organization standard (e.g. «QA locates only by `data-qa`») — in the project rules; it takes precedence over this order.
- No role and name, no test attribute fits — ask the frontend for a test attribute.

A selector below ✅3 — leave a comment (the lint catches the ❌ kinds without it):
```python
# TODO: ask to add a test attribute — temporary solution for now
self.button: Locator = page.locator("button:visible").first
```

---

## Waits after actions — mandatory

After **any** click or navigation, explicitly confirm it finished.

| Action | Check |
|---|---|
| `page.goto(path)` | `wait_until="domcontentloaded"` + a key element |
| Click opens a modal | `modal.wait_for(state="visible")` |
| Click closes a modal | `modal.wait_for(state="hidden")` |
| Click → navigation | `expect(page).to_have_url(...)` |
| Click → form | `wait_for_load_state("domcontentloaded")` or a result element |
| Click → state change | `expect(element).to_contain_text(...)` |

---

## `expect()` instead of `assert`

`expect(element).to_be_visible()` retries until timeout; `assert element.is_visible()`, `assert page.url == …` fail at once (lint).

---

## Never `time.sleep()`

Nor `wait_for_timeout()` (lint): `element.wait_for(state="visible")`, `page.wait_for_load_state("domcontentloaded")`, `page.wait_for_function(…)`. Allowed — the poll step right in the body of a `framework/` helper loop bounded by a deadline (`while time.monotonic() < end` or an exiting `if` on the clock; `poll.py`, `network.py`).

<a id="absence"></a>
## Absence checks

A check that something is not there passes on a screen that has not loaded yet. Anchor it (`ui-absence-check-unanchored`):
- an element is absent (`to_have_count(0)`, `to_be_hidden()`) — first check that its container is rendered with its data;
- a request was not sent — create `NetworkQuiet` before the action, wait for it after, then check the interception count; not a pause.

---

## Optional modals

`try/except` with a specific type (lint), only around waiting for appearance — do not swallow errors inside:

```python
def handle_if_visible(self, timeout: int = 3000) -> None:
    try:
        self.container.wait_for(state="visible", timeout=timeout)
    except PlaywrightTimeoutError:
        return  # did not appear — expected

    # appeared — errors here are a real failure
    self.button.click()
    self.container.wait_for(state="hidden")
```

---

## Soft asserts

Several independent checks — `expect.soft()`:

```python
expect.soft(page).to_have_url(...)
expect.soft(element).to_be_visible()
expect.soft(button).to_be_enabled()
# pytest collects all failures and shows them at once
```

---

## Anti-patterns

| Forbidden | Instead |
|---|---|
| Dependent tests — one fails, the chain breaks | Each test self-contained |
| Hardcoded URLs/texts | `data/constants.py` |
| `force=True`, `dispatch_event("click")` — skip actionability checks, a hidden or covered element passes | A real click after waiting for the state; needed — a reason comment on the line (lint candidate) |

---

## Before a new component or page

Check whether it already exists.

## New test checklist

1. The component or page already exists? — check first (above).
2. A new component or page — its own file.
3. Authorization — explicitly in the test body.
4. URL paths — only from `data/constants.py`.
5. Smoke or regression — the right folder.
6. Steps numbered in the docstring.
7. `expect()`, not `assert` (lint).
8. No `time.sleep()` / `wait_for_timeout()` (lint).
9. After every click or navigation — an explicit check.
10. An unstable selector — a `# TODO` asking for a test attribute (`data-v-*` — never, lint).
11. The test leaves the system in its initial state.
