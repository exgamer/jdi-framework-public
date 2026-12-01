# py-check — running the fastapi reference example (fastapi module stand)

Runs the reference example `modules/fastapi/examples/tariff` in a Python container: the environment from `uv.lock`, the unit and API tests, then the integration tests on a database of this run in the shared Postgres service of the machine. Run after every edit of the example or of the module's analyzer rules; the framework's own check runs it, then `tools/lint/lint.py python` on the example.

## Run

```bash
modules/fastapi/py-check/run.sh            # environment, unit + API tests, integration (Postgres service postgres18 of jdi/)
modules/fastapi/py-check/run.sh --unit     # without integration
DF_PY_PLATFORM=linux/amd64 modules/fastapi/py-check/run.sh   # the platform of the container
```

- Image — `python:<.python-version>-slim` with `uv` of a pinned version (`jdi_py-check:<version>-uv<version>`, built once). The example is copied into the docker volume `jdi_py-check` (labels `jdi.run`, `jdi.shared`; `modules/software/run_env.py volume`) on every run; the environment (`/work/venv`) and the uv cache stay there: after the first run the sync is offline. Unit and API tests run without network (`--network none`); integration — on the network `jdi_default` of the shared services.
- Postgres — the service `postgres18` (`postgres:18`, data in the volume `jdi_postgres18`) of the compose project `jdi` in the chosen Docker folder (`python3 modules/software/run_env.py docker-dir <folder>` once; not chosen — exit 2 naming the command). Started once and kept for the next runs (stopped when idle, `machine.service_idle_h`); every run gets an empty database `jdi_<task>_<run>_test` (`run_env.py space postgres`), removed on any exit — success, failure, INT, TERM (the tests apply the migrations, roll every test back, the migration test goes down to base and up again).
- Volumes stay between runs (the cache); removed only by `python3 modules/software/run_env.py prune <volume>` (one exact name).
- Rules — not in the stand: `python3 tools/lint/lint.py python modules/fastapi/examples/tariff` on the host (ruff and mypy strict at the engine's pins, the fastapi profile — import-linter contracts and line rules). One config for the stand, a project and the review.
- A native image whose compiled wheels stop with «Illegal instruction» (an old Docker VM on Apple silicon lacks a CPU feature the `cryptography` wheels need) — the run says so and repeats under `linux/amd64` emulation (volume `jdi_py-check-linux-amd64`); slower, the same result.
- `DF_FASTAPI_PROJECT=<folder>` — another FastAPI project instead of the example (its own volume `jdi_py-check-<folder name>`); `DF_CPUS` — CPUs of the container.
- Exit code: `0` — passed, `1` — a test failed, `2` — environment not ready (no docker; no Docker folder chosen; no network for the first image pull or sync).

Nothing is written to the repository. Not checked here: the `Dockerfile` image (built separately, `docker build`).
