#!/usr/bin/env python3
"""Builds the reference system of `/jdi-audit` (`README.md` here): four git repositories with one commit each and the
manifest `system.yaml` pointing at them — a workspace ready for `modules/audit/audit.py pin <out>`.

  build.py <out> [--clean]
      — `<out>/src/<id>/` — the repositories: `tariffs` (a copy of the Go stack's reference example), `tariffs-legacy`
        (a copy of the Laravel stack's reference example) — both found by the stack module's slot `example`, not by a
        path; `cityparking` and `web` (the stubs of `stubs/`); `<out>/system.yaml` — a copy of `system.yaml` here. GLUE
        is always applied (the callers send a token, the registry checks it — the system is consistent), SEEDS and
        HISTORY — unless `--clean` (the defects of the README and `expected-findings.json`; `--clean` — the same system
        without them, the static phases find none of the seeded tags). HISTORY adds a commit with a fake key and a commit
        that deletes it: the key stays only in the history. The references are only read; `<out>` must be empty or absent.
Every replacement must hit its anchor exactly once — a reference that changed under it is an error, not a silent skip.
Exit: 0; 1 — an anchor not found, a git error; 2 — bad arguments, `<out>` not empty.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DF = HERE.parents[3]
sys.path.insert(0, str(DF / "tools" / "modules"))
from manifest import manifests  # noqa: E402

STACKS = {"tariffs": "go", "tariffs-legacy": "laravel"}  # repository → stack module whose reference example it copies
STUBS = ("cityparking", "web")
SKIP = {".jdi", "vendor", "node_modules", "__pycache__", ".git", ".idea"}  # local state of a checkout, not the code
GIT_ENV = {"GIT_AUTHOR_NAME": "reference", "GIT_AUTHOR_EMAIL": "reference@example.com", "GIT_COMMITTER_NAME": "reference",
           "GIT_COMMITTER_EMAIL": "reference@example.com", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

GO_CLIENT = "pkg/httpclient/httpclient.go"
PHP_SETTINGS = "app/Core/Http/Client/HttpClientSettings.php"
PHP_CLIENT = "app/Core/Http/Client/HttpClient.php"
PHP_PROVIDER = "app/Providers/BillingServiceProvider.php"
PHP_REPOSITORY = "app/Infrastructure/Http/CityParking/PriceLimits/CityParkingPriceLimitsRepository.php"
PHP_CREATE = "app/Workflows/Billing/Tariff/CreateTariffWorkflow.php"

# (repository, file, old, new): each service calls cityparking with its own bearer token
GLUE = [
    ("tariffs", GO_CLIENT, "type Client struct {\n\tbaseURL   string\n",
     "// NewWithToken New with `Authorization: Bearer <token>` on every request\n"
     "func NewWithToken(baseURL string, timeout time.Duration, token string) *Client {\n"
     "\tc := New(baseURL, timeout)\n\tc.token = token\n\n\treturn c\n}\n\n"
     "type Client struct {\n\ttoken     string\n\tbaseURL   string\n"),
    ("tariffs", GO_CLIENT, '\trequest.Header.Set("Accept", "application/json")\n',
     '\trequest.Header.Set("Accept", "application/json")\n\n\tif c.token != "" {\n'
     '\t\trequest.Header.Set("Authorization", "Bearer "+c.token)\n\t}\n'),
    ("tariffs", "cmd/server/config.go", "\tCityparkingTimeout time.Duration\n",
     "\tCityparkingTimeout time.Duration\n\tCityparkingToken   string\n"),
    ("tariffs", "cmd/server/config.go", '\t\tCityparkingTimeout: env.Seconds("CITYPARKING_TIMEOUT_SECONDS"),\n',
     '\t\tCityparkingTimeout: env.Seconds("CITYPARKING_TIMEOUT_SECONDS"),\n'
     '\t\tCityparkingToken:   env.String("CITYPARKING_TARIFFS_TOKEN"),\n'),
    ("tariffs", "cmd/server/routes.go", "httpclient.New(cfg.CityparkingBaseURL, cfg.CityparkingTimeout)",
     "httpclient.NewWithToken(cfg.CityparkingBaseURL, cfg.CityparkingTimeout, cfg.CityparkingToken)"),
    ("tariffs", ".env.example", "CITYPARKING_TIMEOUT_SECONDS=5\n",
     "CITYPARKING_TIMEOUT_SECONDS=5\n# The bearer token of this service in cityparking (CITYPARKING_CLIENT_TOKENS there)\n"
     "CITYPARKING_TARIFFS_TOKEN=\n"),
    ("tariffs", "cmd/server/config_test.go", '"CITYPARKING_BASE_URL", "CITYPARKING_TIMEOUT_SECONDS"}',
     '"CITYPARKING_BASE_URL", "CITYPARKING_TIMEOUT_SECONDS", "CITYPARKING_TARIFFS_TOKEN"}'),
    ("tariffs", "cmd/server/config_test.go", '\t\t"CITYPARKING_TIMEOUT_SECONDS": "5",\n',
     '\t\t"CITYPARKING_TIMEOUT_SECONDS": "5",\n\t\t"CITYPARKING_TARIFFS_TOKEN":   "test-token",\n'),
    ("tariffs-legacy", "phpunit.xml", '        <env name="CITYPARKING_TIMEOUT_SECONDS" value="1"/>\n',
     '        <env name="CITYPARKING_TIMEOUT_SECONDS" value="1"/>\n        <env name="CITYPARKING_LEGACY_TOKEN" value="test-token"/>\n'),
    ("tariffs-legacy", PHP_SETTINGS, "        public int $timeoutSeconds,\n",
     "        public int $timeoutSeconds,\n        public ?string $token = null,\n"),
    ("tariffs-legacy", PHP_CLIENT, "        $requestId = Context::get(",
     "        if ($this->settings->token !== null) {\n            $request->withToken($this->settings->token);\n"
     "        }\n\n        $requestId = Context::get("),
    ("tariffs-legacy", PHP_PROVIDER, "                    timeoutSeconds: $config->positiveInt('services.cityparking.timeout_seconds'),\n",
     "                    timeoutSeconds: $config->positiveInt('services.cityparking.timeout_seconds'),\n"
     "                    token: $config->string('services.cityparking.token'),\n"),
    ("tariffs-legacy", "config/services.php", "        'timeout_seconds' => env('CITYPARKING_TIMEOUT_SECONDS'),\n",
     "        'timeout_seconds' => env('CITYPARKING_TIMEOUT_SECONDS'),\n"
     "        'token' => env('CITYPARKING_LEGACY_TOKEN'),\n"),
    ("tariffs-legacy", ".env.example", "CITYPARKING_TIMEOUT_SECONDS=5\n",
     "CITYPARKING_TIMEOUT_SECONDS=5\n# The bearer token of this service in cityparking (CITYPARKING_CLIENT_TOKENS there)\n"
     "CITYPARKING_LEGACY_TOKEN=\n"),
]

# (seed, repository, file, old, new) — the defects of README.md, «Seeded defects»
SEEDS = [
    ("open-route", "cityparking", "cmd/server/main.go",
     'mux.Handle("GET /api/v1/partners/{id}/price-limit", requireToken(http.HandlerFunc(reg.get)))',
     'mux.HandleFunc("GET /api/v1/partners/{id}/price-limit", reg.get)'),
    ("contract", "tariffs-legacy", PHP_REPOSITORY, '"/api/v1/partners/{$partnerId}/price-limit"',
     '"/api/v1/partner/{$partnerId}/price-limit"'),
    ("shared-secret", "tariffs-legacy", "config/services.php", "env('CITYPARKING_LEGACY_TOKEN')",
     "env('CITYPARKING_TARIFFS_TOKEN')"),
    ("shared-secret", "tariffs-legacy", ".env.example",
     "# The bearer token of this service in cityparking (CITYPARKING_CLIENT_TOKENS there)\nCITYPARKING_LEGACY_TOKEN=\n",
     "# The bearer token in cityparking: the one of tariffs, cityparking knows no other\nCITYPARKING_TARIFFS_TOKEN=\n"),
    ("shared-secret", "tariffs-legacy", "phpunit.xml", '<env name="CITYPARKING_LEGACY_TOKEN"',
     '<env name="CITYPARKING_TARIFFS_TOKEN"'),
    ("unsigned-webhook", "cityparking", "cmd/server/main.go",
     'mux.Handle("POST /callbacks/portal/price-limit", signed(os.Getenv("CITYPARKING_PORTAL_SECRET"), '
     'http.HandlerFunc(reg.portal)))',
     'mux.HandleFunc("POST /callbacks/portal/price-limit", reg.portal)'),
    ("invariant", "tariffs-legacy", PHP_CREATE, "$dto->price > $limit->maxPrice)",
     "$dto->price > $limit->maxPrice * 100)"),
]

# (seed, repository, file): a commit adds the file with a fake cloud key, the next commit deletes it — only the history
# keeps the key. The value is assembled here so that this file holds no key-shaped literal.
FAKE_KEY = "AKIA" + "REFERENCE" + "FAKE" + "000"
HISTORY = [("history-secret", "cityparking", "deploy/stand.env")]


def tracked(src: Path) -> list[str] | None:
    """Files of a folder tracked by the framework's git (a checkout's build output left out); None — no git."""
    r = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "."], cwd=src,
                       capture_output=True, text=True)
    return [f for f in r.stdout.split("\0") if f] if r.returncode == 0 else None


def copy(src: Path, dst: Path) -> None:
    files = tracked(src)
    if files is None:
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*SKIP))
        return
    for f in files:
        if SKIP & set(Path(f).parts) or not (src / f).is_file():
            continue
        (dst / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / f, dst / f)


def replace(root: Path, rid: str, rel: str, old: str, new: str) -> None:
    path = root / rid / rel
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise LookupError(f"{rid}/{rel}: anchor found {text.count(old)} times, expected once — {old[:60]!r}")
    path.write_text(text.replace(old, new), encoding="utf-8")


def git(repo: Path, *args: str) -> None:
    r = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=repo, capture_output=True, text=True,
                       env={**os.environ, **GIT_ENV})
    if r.returncode:
        raise LookupError(f"git {' '.join(args)} in {repo.name}: {r.stderr.strip()[-200:]}")


def sources() -> dict[str, Path]:
    """{repository: folder to copy}: a stack's reference example — the first entry of its module's slot `example`."""
    mods = manifests()
    out = {}
    for rid, stack in STACKS.items():
        ex = mods.get(stack, {}).get("slots", {}).get("example")
        folder = (ex[0] if isinstance(ex, list) else ex or "").split("#")[0].rstrip("/")
        if not folder or not (mods[stack]["_dir"] / folder).is_dir():
            raise LookupError(f"{rid}: the stack module {stack!r} has no reference example (slot `example`)")
        out[rid] = mods[stack]["_dir"] / folder
    return {**out, **{rid: HERE / "stubs" / rid for rid in STUBS}}


def build(out: Path, clean: bool) -> list[str]:
    src = out / "src"
    repos = sources()
    for rid, source in repos.items():
        copy(source, src / rid)
    for rid, rel, old, new in GLUE:
        replace(src, rid, rel, old, new)
    applied = []
    for seed, rid, rel, old, new in [] if clean else SEEDS:
        replace(src, rid, rel, old, new)
        applied.append(seed)
    for rid in repos:
        git(src / rid, "init", "-q", "-b", "main")
        git(src / rid, "add", "-A")
        git(src / rid, "commit", "-q", "--no-gpg-sign", "-m", f"{rid}: the reference system of /jdi-audit")
    for seed, rid, rel in [] if clean else HISTORY:
        path = src / rid / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# The stand's upload key\nPORTAL_AWS_ACCESS_KEY_ID={FAKE_KEY}\n", encoding="utf-8")
        git(src / rid, "add", "--", rel)
        git(src / rid, "commit", "-q", "--no-gpg-sign", "-m", f"{rid}: the stand config")
        git(src / rid, "rm", "-q", "--", rel)
        git(src / rid, "commit", "-q", "--no-gpg-sign", "-m", f"{rid}: the stand config out of the repository")
        applied.append(seed)
    shutil.copy2(HERE / "system.yaml", out / "system.yaml")
    return [f"system: {len(repos)} repositories in {src} — {', '.join(repos)}",
            f"seeds: {', '.join(dict.fromkeys(applied)) or 'none (--clean)'}",
            f"next: python3 {DF / 'modules/audit/audit.py'} pin {out} --allow-local"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--clean", action="store_true", help="without the seeded defects")
    a = ap.parse_args()
    out = Path(a.out).expanduser().resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        print(f"{out}: not an empty folder", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    try:
        print("\n".join(build(out, a.clean)))
    except (LookupError, OSError) as e:
        print(f"build failed: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
