# Python code style

Refines `core/style.md` for Python. Slot `style` is assembled down the module chain (language → framework): the framework's forms — in its style file; on conflict the more specific wins. The project's `ruff` config (line length, import sections) wins over the defaults here.

---

<a id="naming"></a>
## Names

PEP 8 (tag `python-naming`): modules and packages — `snake_case`; classes, exceptions, type aliases — `CapWords`; functions, methods, variables, arguments — `snake_case`; constants — `UPPER_SNAKE`; a private name — a leading `_`. Abbreviations in `CapWords` — `HttpClient` or `HTTPClient`, one form per project.

<a id="format"></a>
## Format and imports

- The file is in `ruff format` form; imports are sorted by ruff's isort rules: standard library, third party, own package — groups separated by a blank line (tag `python-format`). The `format` slot fixes the form before the checks; `lint.py python` checks it with the project's ruff config.
- One import per line for `import x`; `from x import a, b` — allowed. No `from x import *`.

<a id="header"></a>
## File and class header

Rule — `core/style.md`, «Comments» («Class header»); here — the Python form.

- The main class of a file (entity, service, repository, handler, workflow) has a docstring (`comment-restates-name`):
  - one line on its purpose that says more than the name: a rule, a boundary, the participants;
  - an empty line, then `Author: First Last <name@example.com>` — the author's own name and email (the example is a placeholder).

  ```python
  class SetDefaultTariff:
      """SetDefault transition: the active tariff becomes the default, the previous one's flag is cleared.

      Author: First Last <name@example.com>
      """
  ```
- A module without a main class (helpers, a composition root) — the same line as a module docstring.

<a id="docstrings"></a>
## Docstrings

- Write a function or method docstring only when it says more than the name and the signature. Examples: a unit, a format, a meaningful empty value, a side effect, an error the caller handles.
- No `Args:`/`Returns:` sections that repeat the type hints.
- Comment rules — `core/style.md`, «Comments» (why, not what; `# shortcut: <limit>; upgrade when <trigger>`).

<a id="modern"></a>
## Modern syntax

The project's Python version (`requires-python`) sets the form (tag `python-legacy-syntax`):
- `list[int]`, `dict[str, int]`, `X | None` — not `typing.List`, `Optional`;
- f-strings — not `%` or `.format()` for new code;
- `match` — a choice by value over several cases;
- `typing.Self`, `typing.override` where the version has them.

<a id="code-form"></a>
## Code form

- Early return instead of `else` after `return`/`raise`/`continue`/`break` (`core/style.md`, «Code form»; `else-after-return`, analyzer — ruff `RET505`–`RET508`).
- A comprehension — one level; a nested one or one with side effects — a loop.
- Keyword arguments for a call with 2+ arguments of the same type or a boolean flag.
