#!/usr/bin/env bash
# Run of the fastapi reference example (modules/fastapi/examples/tariff) in a Python container: the environment from
# uv.lock, then the tests — unit and API (`-m "not integration"`), then integration on a database of this run in the
# shared Postgres service of the machine (compose project jdi, `modules/software/run_env.py`).
# The rules (ruff, mypy strict, import-linter contracts, line rules) — `tools/lint/lint.py python <example>` on the host:
# one config for the stand, a project and the review (maintain/tools/check/all.py runs it right after this script).
#
#   run.sh              — environment (sync only when pyproject.toml or uv.lock changed), unit + API tests, integration
#   run.sh --unit       — without integration (no Postgres)
#
# Variables:
#   DF_PY_PLATFORM — the container platform (linux/amd64, linux/arm64); unset — the host's; a native image whose compiled
#                    wheels stop with «Illegal instruction» (an old Docker VM without the CPU features the wheels need) —
#                    the run says so and repeats under linux/amd64 emulation
#   DF_FASTAPI_PROJECT — another FastAPI project folder instead of the example (its own volume jdi_py-check-<folder name>)
#   DF_CPUS        — CPUs of the container (default — a quarter of host cores)
#
# The example is copied into the docker volume jdi_py-check (sources replaced on every run; the environment /work/venv and
# the uv cache stay there): after the first run the environment is synced offline. Network — for the first sync and the
# first pull of the images; the tests run without network, integration — on the network jdi_default of the shared services.
# The database of the run is removed on any exit (success, failure, INT, TERM); the Postgres service stays for the next run.
# Nothing is written to the repository. Exit: 0 — passed, 1 — a test failed, 2 — environment not ready (no docker, no
# Docker folder chosen — `run_env.py docker-dir <folder>`, no image or network on the first run).
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
EXAMPLE="${DF_FASTAPI_PROJECT:-$HERE/../examples/tariff}"
PY_DOCKER="$HERE/../../python/py_docker.py"  # the image and the Python version — one source with the coverage slot
RUN_ENV="$HERE/../../software/run_env.py"    # the shared services and the spaces of a run
PY_VERSION="$(python3 "$PY_DOCKER" version "$EXAMPLE" || echo 3.14)"
PG_SERVICE=postgres18
PG_IMAGE=postgres:18
PG_DATA=/var/lib/postgresql  # the VOLUME of postgres:18 — a named volume of the service
NETWORK=jdi_default
VOLUME=jdi_py-check
LABEL=(--label jdi.run=py-check)  # the framework's run mark: `tools/machine/containers.py clean` removes the leftovers by it
slug() {  # a folder name in a volume name: [a-z0-9_-], up to 20 characters
    printf '%s' "$1" | tr 'A-Z' 'a-z' | tr -c 'a-z0-9_-' '-' | cut -c1-20
}
[ -n "${DF_FASTAPI_PROJECT:-}" ] && VOLUME="$VOLUME-$(slug "$(basename "$DF_FASTAPI_PROJECT")")"
CPUS="${DF_CPUS:-$(python3 -c 'import os; print(max(1, (os.cpu_count() or 4) // 4))')}"
UNIT=
case "${1:-}" in
    "") ;;
    --unit) UNIT=1 ;;
    *) echo "unknown argument: $1 (run.sh [--unit])" >&2; exit 2 ;;
esac

command -v docker >/dev/null && docker info >/dev/null 2>&1 || { echo "docker is not available" >&2; exit 2; }

stand_image() {  # python:<the example's version>-slim with uv of the pinned version; built once per platform
    python3 "$PY_DOCKER" image "$PY_VERSION" "$1"
}

copy_example() {
    (cd "$EXAMPLE" && COPYFILE_DISABLE=1 tar --no-xattrs --exclude=./.venv --exclude=./.pytest_cache --exclude=./.mypy_cache \
        --exclude=./.ruff_cache --exclude='*/__pycache__' -cf - .)
}

ENV='export UV_PROJECT_ENVIRONMENT=/work/venv UV_CACHE_DIR=/work/uv-cache UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0 NO_COLOR=1'
SYNC='mkdir -p /work/app && cd /work/app && find . -mindepth 1 -maxdepth 1 -exec rm -rf {} + && tar -xf -'
# offline first: the cache of a previous run has every wheel of the lock; a changed lock — online once
UV_SYNC='uv sync --frozen --offline --quiet 2>/dev/null || uv sync --frozen --quiet'

run_in() {  # run_in <platform> <volume> <network> <command>
    local platform="$1" volume="$2" network="$3" cmd="$4" image
    image="$(stand_image "$platform")" || return 2
    copy_example | docker run --rm -i "${LABEL[@]}" -v "$volume:/work" ${platform:+--platform "$platform"} --cpus "$CPUS" \
        --network "$network" -e TEST_DATABASE_URL="${TEST_DATABASE_URL:-}" "$image" \
        sh -c "$ENV && $SYNC && $UV_SYNC && $cmd"
}

own_volume() {  # the volume jdi_<name> with the labels of the shared kind (`run_env.py volume`), created once
    python3 "$RUN_ENV" volume "${1#jdi_}" >/dev/null || exit 2
}

field() {  # field <JSON line> <key>
    printf '%s' "$1" | python3 -c 'import json, sys; print(json.load(sys.stdin)[sys.argv[1]])' "$2"
}

PLATFORM="${DF_PY_PLATFORM:-}"
VOL="$VOLUME${PLATFORM:+-${PLATFORM//\//-}}"
own_volume "$VOL"

echo "== environment and import check (python $PY_VERSION${PLATFORM:+, $PLATFORM})"
set +e
OUT="$(run_in "$PLATFORM" "$VOL" bridge 'uv run --frozen --no-sync pytest -q -p no:cacheprovider --collect-only >/dev/null' 2>&1)"
code=$?
set -e
[ "$code" = 132 ] || [ -z "$OUT" ] || printf '%s\n' "$OUT"
if [ "$code" = 132 ] && [ -z "$PLATFORM" ]; then
    echo "native image: «Illegal instruction» in a compiled wheel (the Docker VM lacks a CPU feature) — repeating under linux/amd64 emulation"
    PLATFORM=linux/amd64
    VOL="$VOLUME-linux-amd64"
    own_volume "$VOL"
    run_in "$PLATFORM" "$VOL" bridge 'uv run --frozen --no-sync pytest -q -p no:cacheprovider --collect-only >/dev/null' || exit 1
elif [ "$code" = 2 ]; then
    exit 2
elif [ "$code" != 0 ]; then
    echo "environment sync or test collection failed (exit $code)" >&2
    exit 1
fi

STATUS=0
echo "== pytest: unit and API"
run_in "$PLATFORM" "$VOL" none 'uv run --frozen --no-sync pytest -p no:cacheprovider -ra -q -m "not integration"' || STATUS=1

if [ -z "$UNIT" ]; then
    echo "== pytest: integration (Postgres service $PG_SERVICE of jdi/, a database of this run)"
    # the database lives for this run only: removed on any exit (success, failure, INT, TERM); the service stays
    SPACE_ID=
    trap '[ -z "$SPACE_ID" ] || python3 "$RUN_ENV" drop --id "$SPACE_ID" >/dev/null || true' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    python3 "$RUN_ENV" service "$PG_SERVICE" --kind postgres --image "$PG_IMAGE" --volume "$PG_SERVICE:$PG_DATA" >/dev/null \
        || exit 2
    # `exec`: the tool's parent is this script — the owner of the record lives as long as the run
    SPACE="$(exec python3 "$RUN_ENV" space postgres --service "$PG_SERVICE" --project "$EXAMPLE")" || exit 2
    SPACE_ID="$(field "$SPACE" record)"
    # a fresh empty database on every run: the tests apply the migrations themselves
    TEST_DATABASE_URL="$(field "$SPACE" url)" \
        run_in "$PLATFORM" "$VOL" "$NETWORK" 'uv run --frozen --no-sync pytest -p no:cacheprovider -ra -q -m integration' || STATUS=1
fi
exit $STATUS
