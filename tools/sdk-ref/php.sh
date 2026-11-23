#!/usr/bin/env bash
# Reference of PHP packages from the project vendor (versions — from the project composer.lock).
#   ./php.sh [--maintainer] <out-dir> <project-dir> <package> [package ...]   (packages — e.g. <vendor>/<package>; the SDK module passes its own)
set -euo pipefail

# The framework's own reference (`sdk/reference/` of its modules) — only its maintainer (`--maintainer`); a project's reference —
# into the project, `<project root>/.jdi/sdk-ref/` (not into the framework clone, not into its copy `.jdi/framework/`)
MAINT=; [ "${1:-}" = "--maintainer" ] && { MAINT=1; shift; }

[ $# -ge 3 ] || { echo "usage: php.sh [--maintainer] <out-dir> <project-dir> <package> [package ...]" >&2; exit 2; }
OUT="$1"; PROJECT="$2"; shift 2
PACKAGES=("$@")
HERE="$(cd "$(dirname "$0")" && pwd)"
case "$(python3 -I -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$OUT")/" in
  */.jdi/framework/*) echo "refused: $OUT is inside the framework copy .jdi/framework/ — a project reference goes to <project root>/.jdi/sdk-ref/" >&2; exit 2 ;;
  "$(cd "$HERE/../.." && pwd -P)"/*) [ -n "$MAINT" ] || { echo "refused: $OUT is inside the framework repository — a project reference goes to <project root>/.jdi/sdk-ref/; the framework's own — --maintainer first" >&2; exit 2; } ;;
esac
mkdir -p "$OUT"

for pkg in "${PACKAGES[@]}"; do
  dir="$PROJECT/vendor/$pkg"
  [ -d "$dir" ] || { echo "no $dir (composer install?)" >&2; continue; }
  version="$(python3 -I -c 'import json,sys; print(next((p["version"] for p in json.load(open(sys.argv[1]))["packages"] if p["name"]==sys.argv[2]), ""))' "$PROJECT/composer.lock" "$pkg")"
  name="$(echo "$pkg" | tr '/' '-')-$version"
  PHPREF_VERSION="$version" python3 -I "$HERE/phpref.py" "$dir" > "$OUT/$name.md"
  echo "$OUT/$name.md  ← $pkg $version"
done
