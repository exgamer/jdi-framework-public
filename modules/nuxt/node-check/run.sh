#!/usr/bin/env bash
# Run of the nuxt reference example (modules/nuxt/examples/tariff) in a Node container: install from the lock, then
# nuxt prepare, eslint, nuxi typecheck, vitest — one after another; exit non-zero on any failure.
#
#   run.sh            — checks (install only when package.json, pnpm-lock.yaml or pnpm-workspace.yaml changed)
#   run.sh --build    — checks, then nuxt build (a change in server/, nuxt.config.ts or app/plugins/ needs it)
#   run.sh --lock     — resolve dependencies and write pnpm-lock.yaml back to the example (after a package.json edit)
#   run.sh --serve    — dev server with the mock API on http://localhost:${PORT:-3000} (foreground; for ui-look)
#   run.sh --prepare  — install and `nuxt prepare` only: the volume's /work/app is ready for eslint (proof lint-proof/vue.py)
#
# Variables:
#   DF_CPUS — CPUs of the container and vitest workers (default — a quarter of host cores); the checks run under nice
#   PORT    — host port of --serve (default 3000)
#   DF_NUXT_PROJECT — another Nuxt project folder instead of the example (A/B copies, maintain/tools/ab/ab.py); its own
#             volume jdi_nuxt-check-<folder name>, removed by `ab.py cleanup`
#
# The example is copied into the docker volume jdi_nuxt-check (labels jdi.run and jdi.shared — `modules/software/run_env.py
# volume`; sources replaced on every run; node_modules, the pnpm store and pnpm itself stay there; removed only by
# `run_env.py prune <volume>`). Network — only for installing; the checks run with --network none. Every container is
# `--rm`. Nothing is written to the repository except pnpm-lock.yaml by --lock.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
EXAMPLE="${DF_NUXT_PROJECT:-$HERE/../examples/tariff}"
RUN_ENV="$HERE/../../software/run_env.py"  # the volumes of the shared kind
IMAGE=node:24.22.3-slim
PNPM_VERSION=12.19.0
VOLUME=jdi_nuxt-check
LABEL=(--label jdi.run=node-check)  # the framework's run mark: `tools/machine/containers.py clean` removes the leftovers by it
CPUS="${DF_CPUS:-$(python3 -c 'import os; print(max(1, (os.cpu_count() or 4) // 4))')}"
slug() {  # a folder name in a volume name: [a-z0-9_-], up to 20 characters
    printf '%s' "$1" | tr 'A-Z' 'a-z' | tr -c 'a-z0-9_-' '-' | cut -c1-20
}
[ -n "${DF_NUXT_PROJECT:-}" ] && VOLUME="$VOLUME-$(slug "$(basename "$DF_NUXT_PROJECT")")"
MODE=check
BUILD=
case "${1:-}" in
    "") ;;
    --build) BUILD=1 ;;
    --lock) MODE=lock ;;
    --serve) MODE=serve ;;
    --prepare) MODE=prepare ;;
    *) echo "unknown argument: $1 (run.sh [--build|--lock|--serve|--prepare])" >&2; exit 2 ;;
esac

command -v docker >/dev/null && docker info >/dev/null 2>&1 || { echo "docker is not available" >&2; exit 2; }
python3 "$RUN_ENV" volume "${VOLUME#jdi_}" >/dev/null || exit 2

ENV_PATH='export PATH=/work/tools/node_modules/.bin:$PATH CI=1 NO_COLOR=1 NUXT_TELEMETRY_DISABLED=1'
PNPM_TOOL="test -x /work/tools/node_modules/.bin/pnpm || npm install --silent --prefix /work/tools pnpm@$PNPM_VERSION"
SYNC='mkdir -p /work/app && cd /work/app && find . -mindepth 1 -maxdepth 1 ! -name node_modules ! -name .deps.sum -exec rm -rf {} + && tar -xf -'
PNPM_FLAGS="--store-dir /work/store --ignore-scripts --reporter=append-only"

copy_example() {
    (cd "$EXAMPLE" && COPYFILE_DISABLE=1 tar --no-xattrs --no-mac-metadata --exclude=./node_modules --exclude=./.nuxt --exclude=./.output \
        --exclude=./coverage --exclude=./.data -cf - .)
}

if [ "$MODE" = lock ]; then
    copy_example | docker run --rm -i "${LABEL[@]}" -v "$VOLUME:/work" "$IMAGE" sh -c "$ENV_PATH && $PNPM_TOOL && $SYNC \
        && pnpm install $PNPM_FLAGS >&2 && rm -f .deps.sum && cat pnpm-lock.yaml" > "$EXAMPLE/pnpm-lock.yaml.new"
    mv "$EXAMPLE/pnpm-lock.yaml.new" "$EXAMPLE/pnpm-lock.yaml"
    echo "pnpm-lock.yaml written"
    exit 0
fi

# Install stage — the only one with network; skipped when the dependency files did not change
copy_example | docker run --rm -i "${LABEL[@]}" -v "$VOLUME:/work" "$IMAGE" sh -c "$ENV_PATH && $PNPM_TOOL && $SYNC \
    && test -f pnpm-lock.yaml || { echo 'no pnpm-lock.yaml — run.sh --lock' >&2; exit 2; } \
    && SUM=\$(cat package.json pnpm-lock.yaml pnpm-workspace.yaml | sha1sum | cut -d' ' -f1) \
    && if [ \"\$SUM\" != \"\$(cat .deps.sum 2>/dev/null)\" ] || [ ! -d node_modules ]; then \
         pnpm install --frozen-lockfile $PNPM_FLAGS && echo \$SUM > .deps.sum; fi"

if [ "$MODE" = serve ]; then
    exec docker run --rm -i "${LABEL[@]}" --init -p "${PORT:-3000}:3000" --cpus "$CPUS" -v "$VOLUME:/work" "$IMAGE" sh -c \
        "$ENV_PATH && cd /work/app && pnpm exec nuxt dev --dotenv .env.mock --host 0.0.0.0 --port 3000"
fi

if [ "$MODE" = prepare ]; then
    exec docker run --rm "${LABEL[@]}" --network none --cpus "$CPUS" -v "$VOLUME:/work" "$IMAGE" sh -c \
        "$ENV_PATH && cd /work/app && pnpm exec nuxt prepare >/dev/null && echo 'prepared'"
fi

docker run --rm "${LABEL[@]}" --network none --cpus "$CPUS" -v "$VOLUME:/work" "$IMAGE" sh -c "$ENV_PATH && cd /work/app \
    && N='nice -n 10' && STATUS=0 \
    && echo '== nuxt prepare' && \$N pnpm exec nuxt prepare >/dev/null \
    && echo '== eslint' && { \$N pnpm run --silent lint || STATUS=1; } \
    && echo '== nuxi typecheck' && { \$N pnpm run --silent typecheck || STATUS=1; } \
    && echo '== vitest' && { \$N pnpm exec vitest run --maxWorkers=$CPUS || STATUS=1; } \
    && if [ -n '$BUILD' ]; then echo '== nuxt build' && { \$N pnpm run --silent build >/dev/null || STATUS=1; }; fi \
    && exit \$STATUS"
