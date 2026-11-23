#!/usr/bin/env bash
# Go SDK reference from sources in the module cache.
#   ./go.sh [--maintainer] <out-dir> --gomod path/to/go.mod     — versions from the project go.mod (the ones actually used)
#   ./go.sh [--maintainer] <out-dir> --latest [module-prefix]   — the latest versions in the cache (default github.com/exgamer; only gosdk-* modules)
# Packages must be in the cache (go mod download in the project). No network is used.
set -euo pipefail

# The framework's own reference (`sdk/reference/` of its modules) — only its maintainer (`--maintainer`); a project's reference —
# into the project, `<project root>/.jdi/sdk-ref/` (not into the framework clone, not into its copy `.jdi/framework/`)
MAINT=; [ "${1:-}" = "--maintainer" ] && { MAINT=1; shift; }

OUT="$1"; MODE="$2"; ARG="${3:-github.com/exgamer}"
HERE="$(cd "$(dirname "$0")" && pwd)"
CACHE="$(go env GOMODCACHE)"
case "$(python3 -I -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$OUT")/" in
  */.jdi/framework/*) echo "refused: $OUT is inside the framework copy .jdi/framework/ — a project reference goes to <project root>/.jdi/sdk-ref/" >&2; exit 2 ;;
  "$(cd "$HERE/../.." && pwd -P)"/*) [ -n "$MAINT" ] || { echo "refused: $OUT is inside the framework repository — a project reference goes to <project root>/.jdi/sdk-ref/; the framework's own — --maintainer first" >&2; exit 2; } ;;
esac
mkdir -p "$OUT"

dirs=()
if [ "$MODE" = "--gomod" ]; then
  while read -r mod ver; do
    d="$CACHE/$mod@$ver"
    [ -d "$d" ] && dirs+=("$d") || echo "not in cache: $mod@$ver" >&2
  done < <(grep -E '^\s*[^ ]*/gosdk-[a-z-]+ v' "$ARG" | grep -v gosdk-generator | awk '{print $1, $2}')
else
  for m in $(ls "$CACHE/$ARG" | sed 's/@.*//' | sort -u | grep '^gosdk-' | grep -v gosdk-generator); do
    dirs+=("$(ls -d "$CACHE/$ARG/$m"@* | sort -V | tail -1)")
  done
fi

for d in "${dirs[@]}"; do
  name="$(basename "$d" | sed 's/@.*//')"
  (cd "$HERE/goref" && GOWORK=off GOFLAGS= go run . "$d") > "$OUT/$name.md"
  echo "$OUT/$name.md  ← $(basename "$d")"
done
