#!/usr/bin/env bash
# Run of a PHP example in a docker container with PHP: phpunit, then phpstan; routes and line rules — the module's
# lint/php_routes.py and tools/lint/greps.py (rows — lint/greps.json of the module chain) on the host.
#
#   run.sh [--install]                     — example laravel: modules/laravel/examples/tariff (Laravel app without SDK);
#                                            the stand set is the example's own files (composer.json, phpstan.neon, phpunit.xml,
#                                            tests/TestCase.php), work dir /tmp/df-php-check-laravel, Packagist only,
#                                            no token needed; plus pint --test
#   run.sh --stand <dir> [--install]       — example of a module built on laravel: its stand dir with stand.sh
#                                            (example, work dir, subproject, routes profile, copying, composer auth —
#                                            functions stand_copy and stand_auth); that module's run.sh calls it this way;
#                                            CSFIX_PATHS in stand.sh (the module's verify.commands has csfix) — also
#                                            php-cs-fixer @PSR12 --dry-run (tool in /tmp/df-csfix, Packagist, no token)
#   run.sh [--stand <dir>] --project <dir> — a project not mounted into the container (tools/selfcheck/selfcheck.py, slot
#                                            verify.stand): its sources (no vendor, .git, node_modules, storage, docs/tasks,
#                                            .jdi) into /tmp/df-php-project/<name>-<hash> in the container, vendor — a copy
#                                            of the stand's installed vendor (copied again when the stand's changes),
#                                            autoload — by the project's composer.json; runs nothing, prints
#                                            «stand dir: <dir>». Exit 3 — the stand's vendor does not fit the project's
#                                            composer.json (compat.py: a package missing or its version outside the constraint).
#                                            No composer.json in the project (an app fragment shaped like an SDK module example) —
#                                            the stand set (STAND_SET: composer.json, phpunit.xml, phpstan.neon,
#                                            tests/TestCase.php; stand.sh may extend it) is copied in where the project lacks
#                                            a file, line «no composer.json in the project — the stand's: …»
#                                            CSFIX_PATHS set — the copy gets vendor/bin/php-cs-fixer: a wrapper over /tmp/df-csfix
#
# Variables:
#   PHP_CONTAINER  — name of a running container with PHP >= 8.3 and composer; unset — the remembered stand container,
#                    asked once and remembered (php_container.py of module php, per developer)
#   TEST_DATABASE_URL — laravel: a separate empty Postgres DB for integration tests (address — from inside the container);
#                    unset — integration tests are skipped with a reason
#   TESTS_ONLY=1 / PHPSTAN_ONLY=1 — only phpunit / only phpstan, routes and greps
#   SYNC_ONLY=1    — only refresh the stand from the example (sources, vendor by composer.json), run nothing
#                    (maintain/tools/ab/ab.py prepare copies PHP projects from the fresh stand)
#   DF_CPUS        — phpstan processes (default — a quarter of host cores); phpunit and phpstan — with nice if the container has it
#   The stand's own variables (package repository token) — in its stand.sh.
#
# --install — reinstall vendor. Without the flag vendor is installed only if missing or composer.json changed.
# The token is not written to stand files or the repository. vendor lives in the container work dir and is reused between runs.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
STAND=
FORCE_INSTALL=
PROJECT=
while [ $# -gt 0 ]; do
    case "$1" in
        --stand) STAND="$(cd "$2" && pwd)"; shift ;;
        --install) FORCE_INSTALL=1 ;;
        --project) PROJECT="$(cd "$2" && pwd)"; shift ;;
        *) echo "unknown argument: $1 (run.sh [--stand <dir>] [--install] [--project <dir>])" >&2; exit 2 ;;
    esac
    shift
done

CONTAINER="$(python3 "$HERE/../../php/lint/php_container.py" stand)" || exit 2
CPUS="${DF_CPUS:-$(python3 -c 'import os; print(max(1, (os.cpu_count() or 4) // 4))')}"

dexec() { docker exec "$CONTAINER" sh -c "$1"; }
NICE='$(command -v nice >/dev/null && echo nice -n 10)'

docker inspect -f '{{.State.Running}}' "$CONTAINER" 2>/dev/null | grep -q true \
    || { echo "Container $CONTAINER is not running (PHP_CONTAINER=<name>)" >&2; exit 2; }

OWNER="$(docker exec "$CONTAINER" id -u):$(docker exec "$CONTAINER" id -g)"

# Example laravel is a whole app: everything is copied except vendor and caches (not in git: the example's .gitignore)
ETALON=laravel
WORKDIR=/tmp/df-php-check-laravel
EXAMPLES="$HERE/../examples/tariff"
SUB=app
ROOT_NS='App'
ROUTES_PROFILE=(--profile laravel)
CSFIX_PATHS=
CSFIX=/tmp/df-csfix/vendor/bin/php-cs-fixer  # the stand's php-cs-fixer: outside vendor, Packagist, no token
csfix_tool() {
    dexec "test -x $CSFIX || (mkdir -p /tmp/df-csfix && cd /tmp/df-csfix && COMPOSER_NO_INTERACTION=1 composer require -q --no-progress friendsofphp/php-cs-fixer:^3)"
}
STAND_SET="composer.json phpunit.xml phpstan.neon tests/TestCase.php"  # --project without composer.json — the stand's
stand_copy() {
    dexec "mkdir -p $WORKDIR && cd $WORKDIR && find . -mindepth 1 -maxdepth 1 ! -name vendor ! -name composer.lock ! -name .composer.sum ! -name storage -exec rm -rf {} + && rm -rf storage/framework storage/logs"
    (cd "$EXAMPLES" && COPYFILE_DISABLE=1 tar --exclude=./vendor --exclude=./composer.lock --exclude=./storage/phpstan -cf - .) \
        | docker exec -i "$CONTAINER" sh -c "cd $WORKDIR && tar -xf - 2>/dev/null"
}
stand_auth() { export COMPOSER_AUTH="${COMPOSER_AUTH:-}"; }
# Another module's example — its stand.sh overrides the variables and functions above
if [ -n "$STAND" ]; then
    # shellcheck source=/dev/null
    . "$STAND/stand.sh"
fi

if [ -n "$PROJECT" ]; then
    dexec "test -f $WORKDIR/vendor/composer/installed.json && test -f $WORKDIR/.composer.sum" \
        || { echo "stand vendor ($ETALON) is not installed in $CONTAINER:$WORKDIR — run the stand once: ${STAND:-$HERE}/run.sh" >&2; exit 2; }
    OWN_COMPOSER=
    if [ -f "$PROJECT/composer.json" ]; then
        OWN_COMPOSER=1
        INSTALLED="$(dexec "cat $WORKDIR/vendor/composer/installed.json")"
        WHY="$(printf '%s' "$INSTALLED" | python3 "$HERE/compat.py" "$PROJECT/composer.json")" \
            || { echo "stand vendor ($ETALON, $CONTAINER:$WORKDIR) does not fit $PROJECT/composer.json: $WHY" >&2; exit 3; }
    fi
    PW="/tmp/df-php-project/$(basename "$PROJECT")-$(python3 -c 'import hashlib, sys; print(hashlib.sha1(sys.argv[1].encode()).hexdigest()[:8])' "$PROJECT")"
    dexec "mkdir -p $PW && cd $PW && find . -mindepth 1 -maxdepth 1 ! -name vendor ! -name .stand.sum -exec rm -rf {} +"
    (cd "$PROJECT" && COPYFILE_DISABLE=1 tar --exclude=./vendor --exclude=./.git --exclude=./node_modules --exclude=./storage \
        --exclude=./docs/tasks --exclude=./.jdi -cf - .) | docker exec -i "$CONTAINER" sh -c "cd $PW && tar -xf - 2>/dev/null"
    if [ -z "$OWN_COMPOSER" ]; then  # the project's own files win; only the missing ones come from the stand
        TAKEN="$(dexec "cd $PW && for f in $STAND_SET; do [ -e \$f ] || [ ! -e $WORKDIR/\$f ] || { mkdir -p \$(dirname \$f) && cp -a $WORKDIR/\$f \$f && printf '%s ' \$f; }; done")"
        echo "no composer.json in the project — the stand's ($ETALON): ${TAKEN:-none}"
    fi
    SUM="$ETALON $(dexec "cat $WORKDIR/.composer.sum")"
    if [ "$(dexec "cat $PW/.stand.sum 2>/dev/null || true")" != "$SUM" ] || ! dexec "test -d $PW/vendor"; then
        dexec "rm -rf $PW/vendor && cp -a $WORKDIR/vendor $PW/vendor && echo '$SUM' > $PW/.stand.sum"
    fi
    # verify.commands with csfix call vendor/bin/php-cs-fixer: the stand's vendor has none — a wrapper over the stand's tool;
    # no project config and no --config/--rules — the stand's rules over the project root (without them the tool runs its
    # interactive init and exits 0, or finds no files)
    if [ -n "$CSFIX_PATHS" ] && ! dexec "test -e $WORKDIR/vendor/bin/php-cs-fixer"; then
        if csfix_tool; then
            printf '#!/bin/sh\nfor a; do case $a in --config*|--rules*) exec php %s "$@" --no-interaction;; esac; done\n[ -e .php-cs-fixer.php ] || [ -e .php-cs-fixer.dist.php ] && exec php %s "$@" --no-interaction\np=.; for a; do case $a in -*|fix) ;; *) p=;; esac; done\nexec php %s "$@" $p --no-interaction --rules=@PSR12 --using-cache=no --allow-unsupported-php-version=yes\n' "$CSFIX" "$CSFIX" "$CSFIX" \
                | docker exec -i "$CONTAINER" sh -c "mkdir -p $PW/vendor/bin && cat > $PW/vendor/bin/php-cs-fixer && chmod +x $PW/vendor/bin/php-cs-fixer"
        else
            echo "php-cs-fixer: install failed (Packagist) — the project's php-cs-fixer command will not run" >&2
        fi
    fi
    if ! OUT="$(dexec "cd $PW && mkdir -p storage/framework/cache storage/framework/views storage/framework/sessions storage/logs \
        bootstrap/cache && COMPOSER_NO_INTERACTION=1 composer dump-autoload -q --no-scripts --no-plugins" 2>&1)"; then
        echo "composer dump-autoload failed in $CONTAINER:$PW: $OUT" >&2
        exit 2
    fi
    echo "stand dir: $PW"
    exit 0
fi

# Sources — fresh on every run, vendor and the phpstan cache stay
stand_copy
docker exec -u root "$CONTAINER" chown -R "$OWNER" "$WORKDIR"
# Number of phpstan processes — on top of the stand config, the config itself is unchanged
dexec "printf 'includes:\n    - phpstan.neon\nparameters:\n    parallel:\n        maximumNumberOfProcesses: %s\n' $CPUS > $WORKDIR/phpstan.cpus.neon"

SUM="$(dexec "md5sum $WORKDIR/composer.json | cut -d' ' -f1")"
if [ -n "$FORCE_INSTALL" ] || [ "$(dexec "cat $WORKDIR/.composer.sum 2>/dev/null || true")" != "$SUM" ] || ! dexec "test -d $WORKDIR/vendor"; then
    stand_auth
    # The token goes via the docker exec environment (-e without a value), not in command arguments
    # Old vendor is moved aside, not deleted: if the install fails (no network, no access to the package repository) it is restored
    dexec "cd $WORKDIR && rm -rf vendor.prev && if [ -d vendor ]; then mv vendor vendor.prev; fi; rm -f composer.lock"
    if docker exec -e COMPOSER_AUTH -e COMPOSER_NO_INTERACTION=1 "$CONTAINER" \
        sh -c "cd $WORKDIR && composer update --no-progress --no-scripts -q"; then
        dexec "rm -rf $WORKDIR/vendor.prev && echo $SUM > $WORKDIR/.composer.sum"
    else
        dexec "cd $WORKDIR && rm -rf vendor && if [ -d vendor.prev ]; then mv vendor.prev vendor; fi"
        echo "vendor install failed — the previous vendor is restored (if any); check access to the package repository" >&2
        exit 2
    fi
else
    dexec "cd $WORKDIR && composer dump-autoload -q"
fi
[ "$ETALON" = laravel ] && dexec "cd $WORKDIR && mkdir -p storage/framework/cache storage/framework/views storage/logs storage/phpstan bootstrap/cache"
[ -n "${SYNC_ONLY:-}" ] && exit 0

STATUS=0
if [ -z "${PHPSTAN_ONLY:-}" ]; then
    echo "== phpunit"
    docker exec -e TEST_DATABASE_URL="${TEST_DATABASE_URL:-}" "$CONTAINER" sh -c "cd $WORKDIR && $NICE php vendor/bin/phpunit --no-progress" 2>&1 | grep -Ev 'Deprecated: +PHP Startup' || STATUS=1
fi
if [ -z "${TESTS_ONLY:-}" ]; then
    echo "== phpstan"
    dexec "cd $WORKDIR && $NICE php -d memory_limit=2G vendor/bin/phpstan analyse -c phpstan.cpus.neon --no-progress" 2>&1 | grep -Ev 'Deprecated: +PHP Startup' || STATUS=1
fi
if [ -z "${TESTS_ONLY:-}" ] && [ "$ETALON" = laravel ]; then
    echo "== pint"
    dexec "cd $WORKDIR && php vendor/bin/pint --test" 2>&1 | grep -Ev 'Deprecated: +PHP Startup' || STATUS=1
fi
if [ -z "${TESTS_ONLY:-}" ] && [ -n "$CSFIX_PATHS" ]; then
    echo "== php-cs-fixer"
    csfix_tool || { echo "php-cs-fixer: install failed (Packagist) — not run" >&2; STATUS=1; }
    for d in $CSFIX_PATHS; do
        dexec "cd $WORKDIR && php $CSFIX fix --dry-run --diff --rules=@PSR12 --using-cache=no --allow-unsupported-php-version=yes --show-progress=none $d" 2>&1 \
            | grep -Ev 'Deprecated: +PHP Startup|^$|^PHP (CS Fixer|runtime)|running PHP CS Fixer on PHP|ask at https|Loaded config|Running analysis|have been overridden' || STATUS=1
    done
fi
if [ -z "${TESTS_ONLY:-}" ]; then
    echo "== routes"
    python3 "$HERE/../lint/php_routes.py" "$EXAMPLES/$SUB" "$ROOT_NS" ${ROUTES_PROFILE[@]+"${ROUTES_PROFILE[@]}"} || STATUS=1
    echo "== greps"
    python3 "$HERE/../../../tools/lint/greps.py" "$EXAMPLES/$SUB" "${ROUTES_PROFILE[1]}" || STATUS=1
fi
exit $STATUS
