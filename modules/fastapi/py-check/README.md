# py-check — running the fastapi reference example (fastapi module stand)

Runs the reference example `modules/fastapi/examples/tariff` in a Python container: the environment from `uv.lock`, the unit and API tests, then the integration tests on a Postgres container of the stand. Run after every edit of the example or of the module's analyzer rules; the framework's own check runs it, then `tools/lint/lint.py python` on the example.

## Run

```bash
modules/fastapi/py-check/run.sh            # environment, unit + API tests, integration (Postgres container df-py-check-pg)
modules/fastapi/py-check/run.sh --unit     # without integration
DF_PY_PLATFORM=linux/amd64 modules/fastapi/py-check/run.sh   # the platform of the container
```

- Image — `python:<.python-version>-slim` with `uv` of a pinned version (`df-py-check:<version>-uv<version>`, built once). The example is copied into the docker volume `df-py-check` on every run; the environment (`/work/venv`) and the uv cache stay there: after the first run the sync is offline. Unit and API tests run without network (`--network none`); integration — only on the stand network `df-py-check` with the Postgres container.
- Postgres — container `df-py-check-pg` (`postgres:18-alpine`), started once and kept; every run creates an empty `tariff_test` (the tests apply the migrations, roll every test back, the migration test goes down to base and up again).
- Rules — not in the stand: `python3 tools/lint/lint.py python modules/fastapi/examples/tariff` on the host (ruff and mypy strict at the engine's pins, the fastapi profile — import-linter contracts and line rules). One config for the stand, a project and the review.
- A native image whose compiled wheels stop with «Illegal instruction» (an old Docker VM on Apple silicon lacks a CPU feature the `cryptography` wheels need) — the run says so and repeats under `linux/amd64` emulation (volume `df-py-check-linux-amd64`); slower, the same result.
- `DF_FASTAPI_PROJECT=<folder>` — another FastAPI project instead of the example (its own volume); `DF_CPUS` — CPUs of the container.
- Exit code: `0` — passed, `1` — a test failed, `2` — environment not ready (no docker; no network for the first image pull or sync).

Nothing is written to the repository. Not checked here: the `Dockerfile` image (built separately, `docker build`).
