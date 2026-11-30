#!/usr/bin/env bash
# Run of the fastapi reference example (modules/fastapi/examples/tariff) in a Python container: the environment from
# uv.lock, then the tests — unit and API (`-m "not integration"`), then integration on a Postgres container of the stand.
# The rules (ruff, mypy strict, import-linter contracts, line rules) — `tools/lint/lint.py python <example>` on the host:
# one config for the stand, a project and the review (maintain/tools/check/all.py runs it right after this script).
#
#   run.sh              — environment (sync only when pyproject.toml or uv.lock changed), unit + API tests, integration
#   run.sh --unit       — without integration (no Postgres container)
#
# Variables:
#   DF_PY_PLATFORM — the container platform (linux/amd64, linux/arm64); unset — the host's; a native image whose compiled
#                    wheels stop with «Illegal instruction» (an old Docker VM without the CPU features the wheels need) —
#                    the run says so and repeats under linux/amd64 emulation
#   DF_FASTAPI_PROJECT — another FastAPI project folder instead of the example (its own volume df-py-check-<folder name>)
#   DF_CPUS        — CPUs of the container (default — a quarter of host cores)
#
# The example is copied into the docker volume (sources replaced on every run; the environment /work/venv and the uv
# cache stay there): after the first run the environment is synced offline. Network — for the first sync and the first
# pull of the images; the tests run with the stand network only (the Postgres container). Nothing is written to the
# repository. Exit: 0 — passed, 1 — a test failed, 2 — environment not ready (no docker, no image or network on the
# first run).
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
EXAMPLE="${DF_FASTAPI_PROJECT:-$HERE/../examples/tariff}"
PY_DOCKER="$HERE/../../python/py_docker.py"  # the image and the Python version — one source with the coverage slot
PY_VERSION="$(python3 "$PY_DOCKER" version "$EXAMPLE" || echo 3.14)"
PG_IMAGE=postgres:18-alpine
NETWORK=df-py-check
PG=df-py-check-pg
VOLUME=df-py-check
LABEL=(--label jdi.run=py-check)  # the framework's run mark: `tools/machine/containers.py clean` removes the leftovers by it
[ -n "${DF_FASTAPI_PROJECT:-}" ] && VOLUME="$VOLUME-$(basename "$DF_FASTAPI_PROJECT")"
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
    copy_example | docker run --rm -i "${LABEL[@]}" ${platform:+--platform "$platform"} --cpus "$CPUS" --network "$network" \
        -v "$volume:/work" -e TEST_DATABASE_URL="${TEST_DATABASE_URL:-}" "$image" \
        sh -c "$ENV && $SYNC && $UV_SYNC && $cmd"
}

PLATFORM="${DF_PY_PLATFORM:-}"
VOL="$VOLUME${PLATFORM:+-${PLATFORM//\//-}}"
docker network inspect "$NETWORK" >/dev/null 2>&1 || docker network create "$NETWORK" >/dev/null

echo "== environment and import check (python $PY_VERSION${PLATFORM:+, $PLATFORM})"
set +e
OUT="$(run_in "$PLATFORM" "$VOL" "$NETWORK" 'uv run --frozen --no-sync pytest -q -p no:cacheprovider --collect-only >/dev/null' 2>&1)"
code=$?
set -e
[ "$code" = 132 ] || [ -z "$OUT" ] || printf '%s\n' "$OUT"
if [ "$code" = 132 ] && [ -z "$PLATFORM" ]; then
    echo "native image: «Illegal instruction» in a compiled wheel (the Docker VM lacks a CPU feature) — repeating under linux/amd64 emulation"
    PLATFORM=linux/amd64
    VOL="$VOLUME-linux-amd64"
    run_in "$PLATFORM" "$VOL" "$NETWORK" 'uv run --frozen --no-sync pytest -q -p no:cacheprovider --collect-only >/dev/null' || exit 1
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
    echo "== pytest: integration (Postgres $PG_IMAGE, container $PG)"
    # the container lives for this run only: removed on any exit (success, failure, INT, TERM)
    trap 'docker rm -f "$PG" >/dev/null 2>&1 || true' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    docker rm -f "$PG" >/dev/null 2>&1 || true
    docker run -d --name "$PG" "${LABEL[@]}" --network "$NETWORK" -e POSTGRES_PASSWORD=postgres "$PG_IMAGE" >/dev/null \
        || { echo "Postgres container: start failed (image $PG_IMAGE — network on the first run)" >&2; exit 2; }
    for _ in $(seq 1 60); do
        docker exec "$PG" pg_isready -U postgres -q 2>/dev/null && break
        sleep 1
    done
    # a fresh empty DB on every run: the tests apply the migrations themselves
    docker exec "$PG" psql -U postgres -q -c 'DROP DATABASE IF EXISTS tariff_test' -c 'CREATE DATABASE tariff_test' >/dev/null \
        || { echo "Postgres container $PG does not answer" >&2; exit 2; }
    TEST_DATABASE_URL="postgresql://postgres:postgres@$PG:5432/tariff_test" \
        run_in "$PLATFORM" "$VOL" "$NETWORK" 'uv run --frozen --no-sync pytest -p no:cacheprovider -ra -q -m integration' || STATUS=1
fi
exit $STATUS
