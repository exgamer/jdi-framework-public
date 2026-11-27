# Python review: checks beyond the rules

Review procedure — `approaches/process/review.md`; security — `security.md`; finding levels — tag catalog (`approaches/process/review-tags.md`, `review-tags.md`). The project's framework module (slot `review.checks`) is read after this file and adds its checks.

## Mechanical checks over diff files

`lint.py python` prints candidates («candidate — verify»); each is decided here:
1. <a id="candidates"></a>`ruff:S311` (`random`) — a token, code, password or id an attacker can guess — `weak-crypto`; jitter, sampling, test data — not. `ruff:S105`–`S107` — a real secret literal — `hardcoded-secret`; a placeholder, a key name, a test value — not. `ruff:ERA001` — commented-out code — `dead-code-left`; an example in a comment — not. `grep:gather-unbounded` — the list comes from input or storage without a size bound — `async-task-unmanaged`; a fixed short list — not. `grep:env-default` — a required setting with a default — `config-missing-validation`; an optional one with a documented default inside the settings module — not.
2. <a id="metrics"></a>Structure metrics `ruff:C901`, `ruff:PLR0913`, `ruff:PLR0911` — by `core/style.md`, «Code form»: a flat `match` over values, a constructor, a dataclass — not findings.

## Beyond the diff

3. <a id="beyond-diff"></a>**Diverging lists, a new status without a consumer, MR hygiene** — rules are shared, `approaches/process/review.md`, "Beyond the diff". What to look for in Python:
    - `match` and dict maps over an enum, string literals of its values;
    - `uv.lock` changes together with `pyproject.toml` (`mr-hygiene-lockfile-drift`);
    - `.venv/`, `__pycache__/`, `.mypy_cache/`, `.ruff_cache/`, `.coverage` in the MR (`mr-hygiene`).
4. <a id="tools"></a>**Tools.** Run per `approaches/process/self-check.md`: tests (`uv run --frozen pytest`, slot `verify.commands`), framework rules (`lint.py python`: ruff, the form, mypy strict). The project's own `ruff`/`mypy` config — its commands from `pyproject.toml` or the CI file, on the diff files. A tool did not run (no `uv.lock`, no network for uvx) — write it and the reason in the report. «Not run» is not «passed».
