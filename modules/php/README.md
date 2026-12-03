# Module php: the PHP language

Language and Composer rules for any PHP project, with or without a framework. Framework and SDK — their own modules on top of `php` (`requires`). A role reads `layers` slots (checklist, conventions, style, tags, structure) down the chain from the language to the SDK; on conflict the more specific module wins.

| File | Contents |
|---|---|
| `checklist.md` | language **checklist**: hard rules one line each with anchors — developer and review use it with the core and upper module checklists |
| `structure.md` | Composer (PSR-4, extensions in `require`), language-level test layout |
| `conventions.md` | language rules: array key check, enum instead of constants, `@throws`, phpstan |
| `style.md` | file header, constructor, code form in PHP |
| `security.md` | vulnerability signs in PHP code (measure — core) |
| `review-checks.md` | mechanical review checks and what to look for beyond the diff |
| `lint/` | PHP analyzer engine (`tools/lint/lint.py php`, slot `lint.engine`: `lint/engine.py`): phpstan in the project container `lint/phpstan.py`, PHP container choice `lint/php_container.py` (a container that mounts the project, memory in the machine registry; otherwise the shared `php` service of `jdi/` — never a foreign container the project is not mounted in), shared rules `lint/php_rules.py` (layers and domains, transactions, repository, workflow, empty catch, debug output, structure metrics), line rules `lint/greps.json`, rule table `lint/RULES.md`; framework and SDK modules over `php` — profiles (their `lint.engine`); tools cache and work folders — under the project's `.jdi/` (`workdir.own_dir`): a project without the framework gets a `.jdi/.gitignore` of the framework's own (`UNMANAGED_MARK`, `*`) before the first write — its git status unchanged, cleanup by command (row `unmanaged-jdi` of `tools/data/registry.json`); a foreign folder there, a link on the path or anything under `.jdi` tracked by git — not run |
| `map.py` | part of the project map (slot `map.build`, schema — `tools/map/README.md`): classes, public methods, extends/implements, `use` — without a container; a file not read — "not parsed", not a failure of the part |
| `review-tags.md` | review finding tags whose mechanism is in PHP itself, with level; shared catalog — `approaches/process/review-tags.md` |

No pure PHP reference example: module level — "partial", a role takes code form from the project's neighboring module (SDK reference example) and writes "no reference example" in the result (`core/contract.md`).
