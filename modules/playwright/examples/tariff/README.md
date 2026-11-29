# Playwright reference example: tariff admin UI autotests

UI autotests written strictly per `../../conventions.md` (Python + Playwright + pytest, Page Object Model). It is a
**sample of form**: when unsure how to shape a page object, a component, a wait or a test, look here; the screens and
data — from the project. The application under test — a static stand-in of the tariff admin (`../tariff-site/`, the
same domain as the stack reference examples): login, the tariff list with search, add and delete with a confirmation,
an optional cookie banner. The stand imitates backend delays, so a test that does not wait fails.

## Run

```sh
python3 -m pip install -r requirements.txt && python3 -m playwright install chromium
python3 -m http.server 8765 --bind 127.0.0.1 -d ../tariff-site &   # the stand
cp .env.example .env && python3 -m pytest                          # all; -m smoke — the smoke set
```

In the framework the example is checked by the module's own checks (slot `module.selfcheck`): its lint has no findings,
its tests pass on the stand and fail on a broken copy of it.

## What is where and which rule it shows

| File | Rule (`conventions.md`) |
|---|---|
| `pytest.ini` | «Project structure»: browser, screenshots and traces on failure, artifacts folder, markers |
| `config/settings.py`, `.env.example` | «Project structure»: all settings from `.env`, the file is not committed |
| `data/constants.py` | «Anti-patterns»: URL paths, timeouts and test values — no literals in pages and tests |
| `conftest.py` | «Project structure»: `base_url` (pytest-playwright resolves `goto("/path")`), `configure_page` timeouts |
| `framework/base_page.py` | «Page rules»: the base of every page object |
| `components/header.py` | «Component rules»: an element on several pages, locators in `__init__`, actions in methods, no asserts |
| `components/cookie_banner.py` | «Optional modals»: `try/except PlaywrightTimeoutError` only around the wait for appearance |
| `components/confirm_modal.py` | «Waits after actions»: a click closing a modal — `wait_for(state="hidden")` |
| `pages/login_page.py` | «Page rules»: `open()` with `wait_until="domcontentloaded"` and a key element; «Selectors»: label, role and name |
| `pages/tariffs_page.py` | «Selectors»: a test attribute on repeated rows, role and name inside a row; «Absence checks»: `wait_loaded` anchors the list |
| `tests/smoke/test_tariffs.py` | «Test rules»: self-contained (login in the body), numbered steps, `expect()`, `expect.soft()` |
| `tests/regression/test_auth.py` | «Test naming»: `test_<subject>_<condition>_<expected result>` |
| `tests/regression/test_tariff_delete.py` | «Test rules»: the test creates its data and removes it; «Absence checks»: rows shown, then `to_have_count(0)` |
| `tests/**/__init__.py` | «Project structure»: `__init__.py` in every test folder (lint) |
