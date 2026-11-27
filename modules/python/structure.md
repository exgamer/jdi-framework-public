# Python project structure

What the language and its package manager dictate in any Python project. Layers and their dependencies — the direction (`../backend/architecture/layers.md`); the directory tree, layer paths and the new module checklist — from the framework module of the chain (slots `structure.layers`, `structure.paths`, `structure.new-module` — `replace` assembly, `core/contract.md`).

---

<a id="packaging"></a>
## Packaging

- One `pyproject.toml` (PEP 621): name, `requires-python` (the lowest supported version, e.g. `>=3.12`), runtime dependencies in `[project] dependencies`, dev tools in `[dependency-groups] dev`.
- The package manager — uv: `uv.lock` of an application (service) is in the repository; installs and runs — `uv sync --locked`, `uv run`. A library does not commit a lock. The project uses poetry or pip-tools — its own lock and commands; the framework's checks run what the project has.
- The interpreter version — `.python-version` next to `pyproject.toml`; the base image of the service — the same minor version.
- A new dependency — `uv add` (a stop before action, `core/guard.json`): `pyproject.toml` and `uv.lock` change in one commit.

<a id="src-layout"></a>
## Source layout

- Code of an installable package — `src/<package>/` with a `[build-system]`: tests import the package as production does, not from the working folder.
- A package folder has `__init__.py`; no namespace packages without a reason.
- Imports — absolute from the package root (`from tariff.billing import service`), no relative imports from a parent package.
- Entry point — one module that builds the application (the composition root); importing a module does no I/O.

<a id="tests"></a>
## Tests

- pytest. Tests — in the `tests/` tree next to `src/`, mirroring the package: `tests/unit/…`, `tests/integration/…`. A file — `test_<subject>.py`, a test — `test_<rule or scenario>` (`test-name-not-by-rule`).
- pytest config — in `pyproject.toml`, `[tool.pytest.ini_options]`: `addopts = "-ra --strict-markers --strict-config"`, every marker registered in `markers`, warnings as errors (`filterwarnings = ["error"]`) unless the project says otherwise.
- Unit tests run without Docker and network: in-memory fakes of repositories and clients.
- <a id="integration"></a>An integration test uses a real DB, a broker, a container or the network (`integration-test-unmarked`):
  - mark it `@pytest.mark.integration` (a whole module — `pytestmark = pytest.mark.integration`);
  - skip it with a reason when its environment is missing: `pytest.skip("TEST_DATABASE_URL is not set")` in a fixture;
  - the plain run (`verify.commands`) is `-m "not integration"`; integration tests run in slot `verify.integration`;
  - a skip shows in the `-ra` summary: it is never a silent pass.
- Async tests — the project's asyncio plugin; its loop scope is set in the pytest config. Do not create an own loop in a test.
- A test waits for a condition (polling with a deadline, an event), not `time.sleep`/`asyncio.sleep` (`test-fixed-sleep`).
- Test data — builder functions or factories next to the tests; no shared mutable module state between tests (`test-global-state-leak`).
