# Module python: the Python language

Language, packaging and test rules for any Python project, with or without a framework. Stands on `backend` (`requires`); a framework module stands on it (`requires: ["python"]`) and adds the layout, the reference example and its own analyzer profile. A role reads `layers` slots (checklist, conventions, style, tags, security, structure) down the chain `software` → `backend` → `python` → framework; on conflict the more specific module wins. Enabled by `pyproject.toml`, `uv.lock` or `requirements.txt`; on the host only `uv` is needed.

| File | Contents |
|---|---|
| `checklist.md` | language **checklist**: hard rules one line each with anchors — developer and review use it with the core and upper module checklists |
| `conventions.md` | language rules with reasons and examples: typing, `Any`, data between layers, exceptions, async, timeouts, enums, module state, defaults, config, `assert`, datetimes |
| `structure.md` | packaging (uv, `pyproject.toml`, lock), source layout, test layout (`#tests`: pytest, markers, integration tests marked and skipped with a reason) |
| `style.md` | names (PEP 8), format and imports (ruff), file and class header, docstrings, modern syntax |
| `security.md` | vulnerability signs in Python code (`pickle`, `eval`, `shell=True`, string SQL, `mktemp`, `random`, SSRF, paths, `assert`, logs, `verify=False`) and the audit perimeter |
| `review-tags.md`, `tag-names.json` | finding tags whose mechanism is in Python, with level; their report names |
| `review-checks.md` | what to decide on analyzer candidates, what to look for beyond the diff |
| `lint/` | analyzer engine (`tools/lint/lint.py python`, slot `lint.engine`: `lint/engine.py`): ruff with the framework's config, the form with the project's config, mypy strict in the project environment, line rules `lint/greps.json`, silence profile `lint/python_silence.py`; tool pins — in the engine; rule table — `lint/RULES.md`; a framework module adds a profile (hook — the engine docstring) |
| `affected.py` | what a change affects (slot `verify.affected`): tests importing the changed modules, directly or through other modules |
| `guard.json`, `eol.json`, `scanners.json` | stops (dependency code is not edited), Python end of support, bandit for an audit |

No reference example yet: module level — "incomplete", a role takes code form from the project's neighbouring module and writes "no reference example" in the result (`core/contract.md`).
