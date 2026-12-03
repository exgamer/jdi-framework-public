#!/usr/bin/env bash
# Installs JDI into a project: a copy of what the project needs in <project>/.jdi/framework (core, the project's modules
# with their chains, the runtime module; without maintain/ and other modules) and copies of roles in
# <project>/.claude/skills|agents (and modules' own roles — slot roles) — tools/install/install.py; version and file hashes
# — .jdi/framework/VERSION. Only into the project, not ~/.claude: skill and agent descriptions load into every session.
# ~/.claude/dev-framework (the previous version) is not touched. Source — this repository; --update refreshes the copy:
# shows what will change, does not overwrite local edits of the copy without --force. Symlinks (to the clone, edits
# visible at once) — --link (--maintainer — the same, plus the maintainer's tools in --doctor). A previous symlink installation becomes a copy on a normal run.
# Also — the runtime (slot runtime.install of the runtime module, tools/modules/runtime.py): hooks, stops before action,
# resume after a session restart and the /jdi-intro tour hint. Project modules (.jdi/modules.json, core/contract.md), language (.jdi/settings.json)
# and models — setup wizard tools/install/wizard.py.
# The project's .gitignore is not written: local state — in <project>/.jdi/.gitignore; whether to commit or ignore .jdi/
# and roles is the human's call (not ignored by the project's git — a short hint).
# Does not remove others' files: a target exists and is not from a JDI installation — skipped with a message.
# Moving from the old names: `.claude/df-*`, `.claude/dev-rules.md`, `.claude/models/` — into `.jdi/` (if the new ones do not
# exist yet); task folders and /jdi-parallel programs of the old layout — into `.jdi/` (tools/install/move_tasks.py);
# removes symlinks of old commands and agents (`.claude/skills/dev*`, `.claude/agents/df-*.md`) and old hooks.
#   ./install.sh [--link | --maintainer] <project folder>   — in a terminal: setup wizard (tools/install/wizard.py)
#   ./install.sh --yes [--lang L] [--runtime a,b|all] [--directions a,b] [--stack x,y] [--extras a,b] [--org NAME|none]
#                [--model N --model-url U] <folder>
#                [--hybrid --local-roles a,b --cloud-model NAME]   — hybrid: the roles on the local model, the rest on NAME
#                [--role-models r=m,… --default-model NAME --ladder a,b] — cloud per role: own model per role, own ladder
#                [--pick]                                          — cloud by task size: sonnet → opus → human, pick on
#                [--cloud]                                         — no model config: the runtime default (removes it)
#                [--session-model]                                 — every role on the environment's model ({"mode": "session"})
#                [--stats-dir DIR]   — shared task statistics folder (.jdi/settings.local.json, not in git; empty — off)
#                [--pack SRC]...     — a module pack: folder or git URL (pack.json, core/modules.md «Module packs»); its
#                                      modules join the wizard lists and are copied into the project; the source is kept
#                                      in .jdi/settings.json (packs) — --update fetches it again (tools/install/packs.py)
#                [--drop-pack NAME]  — disconnect a saved pack (its modules unselected first)
#                                                          — no questions: flags, else current, else detect
#   ./install.sh --update [--force] <project folder>   — update the copy (and the module list) from this clone
#   ./install.sh --remove <project folder>   — remove the JDI copy and roles, hooks, stops and the project map
#   ./install.sh --doctor [--yes] [--maintainer] <project folder>   — only the machine requirements of the project's modules
#                (tools/install/doctor.py --fix: install per tool on «y» in a terminal; --yes — the commands only)
#   ./install.sh --ui [--port N] [--no-open] [<project>]   — installer page in the browser (tools/install/ui.py): projects, the wizard's
#                steps as a form, module packs, update; runs this script with the flags the form shows
set -euo pipefail

DF_SRC="$(cd "$(dirname "$0")" && pwd -P)"   # -P: the same path as in --link symlinks

# python3 and git — before anything else: the wizard, the requirements check and the page are Python, so a missing or old
# python3 is reported here in plain words, not as «command not found» (min version — core/tools.json, as in INSTALL.md)
base_need() {
  local min miss=() hint
  min="$(sed -n 's/.*"name": "python3".*"min": "\([0-9][0-9.]*\)".*/\1/p' "$DF_SRC/core/tools.json" | head -1)"
  min="${min:-3.9}"
  case "$(uname -s)" in
    Darwin) hint="macOS: brew install python3 git  (no brew — https://brew.sh; git also: xcode-select --install)" ;;
    Linux) hint="Linux: sudo apt-get install -y python3 git  (or your distribution's package manager)" ;;
    *) hint="Windows: run JDI in WSL (https://learn.microsoft.com/windows/wsl/install), then: sudo apt-get install -y python3 git" ;;
  esac
  if ! command -v python3 >/dev/null 2>&1; then
    miss+=("python3 >= $min — not found")
  elif ! python3 -c "import sys; sys.exit(sys.version_info < tuple(int(x) for x in '$min'.split('.')))" 2>/dev/null; then
    miss+=("python3 >= $min — found $(python3 --version 2>&1)")
  fi
  command -v git >/dev/null 2>&1 || miss+=("git — not found")
  [ ${#miss[@]} -eq 0 ] && return 0
  echo "JDI needs before installing:" >&2
  printf '  %s\n' "${miss[@]}" >&2
  echo "Install: $hint" >&2
  echo "Then rerun this command. The rest (go, docker, claude…) the installer checks per chosen module — INSTALL.md, «Requirements»." >&2
  exit 2
}
base_need
if [ "${1:-}" = "--ui" ]; then shift; exec python3 "$DF_SRC/tools/install/ui.py" "$@"; fi
if [ "${1:-}" = "--projects" ]; then shift; exec python3 "$DF_SRC/tools/install/registry.py" "$@"; fi
if [ "${1:-}" = "--logs" ]; then shift; exec python3 "$DF_SRC/tools/data/jdi_logs.py" "$@"; fi
if [ "${1:-}" = "--systems" ]; then shift; exec python3 "$DF_SRC/tools/systems/systems.py" local "$@"; fi
remove=0
update=0
doctor=0
sync_args=()
pack_args=()   # module packs (tools/install/packs.py): fetched into a temp folder for this run, copied into the project
wiz_args=()   # setup wizard (tools/install/wizard.py): no flags in a terminal — questions; --yes or values — none
project=""
usage="usage: $0 [--link | --maintainer | --update [--force] | --remove | --doctor] [--yes] [--lang L] [--runtime a,b|all]
       [--directions a,b] [--stack x,y] [--extras a,b] [--org NAME|none] [--model NAME --model-url URL] [--hybrid --local-roles a,b --cloud-model NAME] [--role-models r=m,… --default-model NAME --ladder a,b] [--pick] [--cloud] [--session-model] [--warn-line on|off]
       [--stats-dir DIR] [--pack SRC]... [--drop-pack NAME]... <project folder>"
while [ $# -gt 0 ]; do
  case "$1" in
    --remove) remove=1 ;;
    --doctor) doctor=1 ;;
    --update) update=1; sync_args+=(--update) ;;
    --force|--link|--maintainer) sync_args+=("$1") ;;
    --yes|--hybrid|--pick|--cloud|--session-model) wiz_args+=("$1") ;;
    --pack) [ $# -ge 2 ] || { echo "$1 needs a value" >&2; exit 2; }; pack_args+=("$2"); shift ;;
    --pack=*) pack_args+=("${1#--pack=}") ;;
    --drop-pack) [ $# -ge 2 ] || { echo "$1 needs a value" >&2; exit 2; }; pack_args+=(--drop "$2"); shift ;;
    --lang|--runtime|--directions|--stack|--extras|--org|--model|--model-url|--local-roles|--cloud-model|--role-models|--default-model|--ladder|--stats-dir|--warn-line)
      [ $# -ge 2 ] || { echo "$1 needs a value" >&2; exit 2; }
      wiz_args+=("$1" "$2"); shift ;;
    --lang=*|--runtime=*|--directions=*|--stack=*|--extras=*|--org=*|--model=*|--model-url=*|--local-roles=*|--cloud-model=*|--role-models=*|--default-model=*|--ladder=*|--stats-dir=*|--warn-line=*) wiz_args+=("$1") ;;
    -*) echo "unknown flag $1" >&2; echo "$usage" >&2; exit 2 ;;
    *) [ -z "$project" ] || { echo "$usage" >&2; exit 2; }; project="$1" ;;
  esac
  shift
done
[ -n "$project" ] || { echo "$usage" >&2; exit 2; }
PROJECT="$(cd "$project" && pwd)"
[ "$PROJECT" = "$HOME" ] && { echo "the project folder cannot be the home folder (that would install into every project)" >&2; exit 2; }
SKILLS_DIR="${PROJECT}/.claude/skills"
AGENTS_DIR="${PROJECT}/.claude/agents"
WORK="${PROJECT}/.jdi"

# symlinks of old commands and agents (/dev*, df-*) — to any framework repository (the previous version has its own path)
remove_old_links() {
  local dst target
  for dst in "$SKILLS_DIR"/dev "$SKILLS_DIR"/dev-* "$AGENTS_DIR"/df-*.md; do
    [ -L "$dst" ] || continue
    target="$(readlink "$dst")"
    if [[ "$target" == */skills/dev || "$target" == */skills/dev-* || "$target" == */maintain/skills/dev-rule \
          || "$target" == */agents/df-*.md ]]; then
      rm "$dst"; echo "removed $dst — old name (now commands /jdi*, agents jdi-*)"
    fi
  done
}

# Module packs: given (--pack) and kept in .jdi/settings.json — fetched for this run (git URL — cloned into a temp folder,
# removed on exit); the wizard, the copy and the requirements see their modules through JDI_PACKS
if [ $remove = 0 ]; then
  PACK_TMP="$(mktemp -d)"
  trap 'rm -rf "$PACK_TMP"' EXIT
fi
if [ $doctor = 0 ]; then
  operation=install
  [ $update = 0 ] || operation=update
  [ $remove = 0 ] || operation=remove
  log_tool="$DF_SRC/tools/data/jdi_logs.py"
  before="$(python3 "$log_tool" version "$PROJECT")"
  stage=packs
  log_exit() {
    local status=$?
    python3 "$log_tool" install-event "$PROJECT" "$before" "$stage" "$status" "$operation" ||
      echo "warning: JDI installation event was not recorded" >&2
    [ -z "${PACK_TMP:-}" ] || rm -rf "$PACK_TMP"
    return "$status"
  }
  trap log_exit EXIT
fi
if [ $remove = 0 ]; then
  JDI_PACKS="$(python3 "$DF_SRC/tools/install/packs.py" fetch "$PROJECT" "$PACK_TMP" ${pack_args[@]+"${pack_args[@]}"})" || exit 2
  export JDI_PACKS
fi

if [ $doctor = 1 ]; then
  dargs=(--fix)
  [[ " ${wiz_args[*]-} " == *" --yes "* ]] && dargs+=(--yes)
  [[ " ${sync_args[*]-} " == *" --maintainer "* ]] && dargs+=(--maintainer)
  python3 "$DF_SRC/tools/install/doctor.py" "$PROJECT" "${dargs[@]}"
  exit $?
fi

if [ $remove = 1 ]; then
  stage=remove
  remove_old_links
  python3 "$DF_SRC/tools/resume/resume.py" uninstall "$PROJECT" || true
  python3 "$DF_SRC/tools/modules/runtime.py" uninstall "$PROJECT" || true
  python3 "$DF_SRC/tools/install/install.py" remove "$PROJECT" || exit $?
  if [ ! -L "$WORK/framework" ] && [ ! -f "$WORK/framework/VERSION" ]; then
    python3 "$DF_SRC/tools/install/registry.py" remove "$PROJECT" || echo "warning: JDI project registry was not updated" >&2
  fi
  for m in "$WORK/map" "$PROJECT/.claude/df-map"; do
    [ ! -d "$m" ] || { rm -rf "$m"; echo "removed $m — project map"; }
  done
  stage=complete
  exit 0
fi

mkdir -p "$WORK"
stage=setup
# ~/.claude/dev-framework — location of the previous version (v1): not created and not changed
if [ -L "${HOME}/.claude/dev-framework" ] && [ "$(cd "${HOME}/.claude/dev-framework" 2>/dev/null && pwd -P)" = "$DF_SRC" ]; then
  echo "note    ~/.claude/dev-framework (location of the previous version) points to JDI — to point it back: ln -sfn <its repository> ~/.claude/dev-framework"
fi

# Moving from the old names: project working files — into .jdi/ (the new one exists — the old one is not touched)
migrate() {
  local old="$1" new="$2"
  [ -e "$old" ] || [ -L "$old" ] || return 0
  if [ -e "$new" ]; then
    echo "skip    $old — $new already exists, the old one was not moved (compare and delete by hand)"
    return 0
  fi
  mv "$old" "$new"
  echo "moved   $old -> $new"
}
for f in "$PROJECT"/.claude/df-*; do
  [ -e "$f" ] || continue
  name="$(basename "$f")"
  migrate "$f" "$WORK/${name#df-}"
done
migrate "$PROJECT/.claude/dev-rules.md" "$WORK/rules.md"
migrate "$PROJECT/.claude/models" "$WORK/models"
# project model cards moved — their paths in the config (field cards) follow
if [ -f "$WORK/models.json" ] && grep -q '\.claude/models/' "$WORK/models.json"; then
  sed -i.bak 's#\.claude/models/#.jdi/models/#g' "$WORK/models.json" && rm -f "$WORK/models.json.bak"
  echo "moved   card paths in $WORK/models.json: .claude/models/ -> .jdi/models/"
fi
# task folders and /jdi-parallel programs of the old layout — into .jdi/ (tools/install/move_tasks.py; a failure does not stop the install)
python3 "$DF_SRC/tools/install/move_tasks.py" "$PROJECT" || echo "warning: task folders not moved — run install.sh --update again"
# the old in-project location (.claude/dev-framework) linking to this repository — remove it: the location is now .jdi/framework
if [ -L "$PROJECT/.claude/dev-framework" ] && [ "$(cd "$PROJECT/.claude/dev-framework" 2>/dev/null && pwd -P)" = "$DF_SRC" ]; then
  rm "$PROJECT/.claude/dev-framework"; echo "removed $PROJECT/.claude/dev-framework — the location is now .jdi/framework"
fi
remove_old_links

# Setup wizard: language (.jdi/settings.json), environment, directions, stack, extras (.jdi/modules.json — committed),
# models (.jdi/models.json, cards; address — .jdi/models.local.json), shared task statistics folder (.jdi/settings.local.json).
# --update — no questions, keeps them; with values — applies them
if [ $update = 0 ] || [ ${#wiz_args[@]} -gt 0 ]; then
  wyes=()
  [ $update = 0 ] || wyes=(--yes)
  python3 "$DF_SRC/tools/install/wizard.py" "$PROJECT" ${wyes[@]+"${wyes[@]}"} ${wiz_args[@]+"${wiz_args[@]}"} || exit $?
fi

# Framework copy and roles (or --link symlinks); local edits of the copy without --force — stop, nothing changes
stage=sync
python3 "$DF_SRC/tools/install/install.py" sync "$PROJECT" ${sync_args[@]+"${sync_args[@]}"} || exit 1
python3 "$DF_SRC/tools/install/registry.py" register "$PROJECT" || echo "warning: JDI project registry was not updated" >&2

# Runtime (slot runtime.install of the runtime module): stops before action (core/contract.md, «Stops before action»): commit,
# push, DB, dependency code, writing to hosting, secrets — a "yes" prompt or a denial with a reason; after context compaction —
# a restart reminder; resuming the command after a session restart and the /jdi-intro tour hint — the runtime's own way
stage=runtime
python3 "$DF_SRC/tools/modules/runtime.py" install "$PROJECT" || {
  stage=runtime-setup
  echo "hook    stops not added — installation continues"
}
# Installed runtime actually works: hooks in place and current, test inputs answered (read-only; failures printed, not fatal)
if ! runtime_check="$(python3 "$DF_SRC/tools/modules/runtime.py" check "$PROJECT")"; then
  [ "$stage" != runtime ] || stage=runtime-check
fi
printf '%s\n' "$runtime_check" | grep -vE '^ok |^$' || true
[ "$stage" != runtime ] || stage=complete
# Checks: modules of the project (stack without a module — core/contract.md, «No stack module»), model config
slots_out="$(python3 "$DF_SRC/tools/modules/slots.py" --project "$PROJECT" 2>&1 || true)"
echo "modules $(printf '%s\n' "$slots_out" | head -1)"
printf '%s\n' "$slots_out" | grep '^no stack module' | sed 's/^/        /' || true
if [ -f "$WORK/models.json" ]; then
  python3 "$DF_SRC/tools/models/models.py" check --project "$PROJECT" 2>&1 | head -8 | sed 's/^/models  /' || true
fi
[ $update = 0 ] || exit 0

# Machine requirements (tools/install/doctor.py) — the wizard's «Requirements» step; the PHP project's container is
# per developer: found by the project mount, else the jdi/ php service; remembered in the machine registry (tools/lint/lint.py php --setup)
if [ -f "$PROJECT/composer.json" ] && command -v docker >/dev/null 2>&1; then
  python3 "$DF_SRC/tools/lint/lint.py" php "$PROJECT" --setup || true
  echo "        framework tools (phpstan, phpat, disallowed-calls) — lint.py installs them on first run: into <project>/.jdi/state/php-tools through the container mount, not the project code"
fi

echo
echo "Next: restart the runtime (Claude Code, opencode…) in the project and take the feature tour — /jdi-intro"
