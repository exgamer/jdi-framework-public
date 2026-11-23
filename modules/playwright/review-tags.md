# Finding tags (Playwright UI tests)

Levels, chain order — `approaches/process/review-tags.md`; checked by `lint.py playwright` (`lint/RULES.md`), `ui-absence-check-unanchored` — by the reviewer. Source — `conventions.md`.

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `ui-hard-wait` | [ERROR] | `time.sleep()`, `wait_for_timeout()` | «Never `time.sleep()`» |
| `ui-assert-without-retry` | [ERROR] | `assert` on a page value instead of `expect()` | «`expect()` instead of `assert`» |
| `ui-assert-in-page-object` | [WARNING] | `assert`/`expect()` in `pages/`, `components/` | «Page rules» |
| `ui-broad-except` | [ERROR] | bare `except:`, `except Exception` | «Optional modals» |
| `ui-goto-without-wait` | [WARNING] | `goto` without `wait_until="domcontentloaded"` | «Waits after actions» |
| `ui-unstable-selector` | [WARNING] | selector below priority ✅3 without `# TODO`; text to find what to act on; `data-v-*` — always | «Selectors — priority» |
| `ui-test-package-missing` | [ERROR] | test folder without `__init__.py` | «Project structure» |
| `ui-force-action` | [WARNING] | `force=True`, `dispatch_event("click")` without a reason comment on the line | «Anti-patterns» |
| `ui-absence-check-unanchored` | [INFO] | An absence check (`to_have_count(0)`, `to_be_hidden()`, «no request») without proof the screen is ready: no check of the rendered container first, or no network quiet before «no request» | «Absence checks» |
