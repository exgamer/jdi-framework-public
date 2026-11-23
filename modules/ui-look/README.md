# ui-look

Visual check of screens for roles without browser tools: `look.py` on Python Playwright (the same dependency as the `playwright` module, no MCP). It starts the app, opens pages or a step scenario at 375/768/1280 in a clean headless Chromium, saves screenshots the role reads as images, and prints mechanical findings.

- `look.md` — when each role runs it, how to read the result (slot `ui.look`).
- `look.py` — the check; arguments and findings — its docstring.
- `review-tags.md` — tags of its findings (slot `review.tags`).
- The app start — slot `ui.app` (the frontend direction reads `package.json`), overridden by `ui_app` of `.jdi/settings.json`.

Connected by the project list only (`default: false`): the installer's extras step or a line `{"name": "ui-look", "source": "{DF}/modules/ui-look"}` in `.jdi/modules.json`. Needs Chromium: `python3 -m playwright install chromium` (`install.sh --doctor` checks it).
