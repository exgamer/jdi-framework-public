"""Analyzer profile of module gosdk-github for the Go engine (`tools/lint/lint.py go`, the module's profile — by the project's modules; slot `lint.engine`).

The engine is module `go`'s (`modules/go/lint/engine.py`): it takes golangci config parts, domain bans and gocheck rule
sources from here. The profile's rules table — `RULES.md` next to it, example — `examples/tariff/` (`.golangci.yml` — output
of `lint.py go examples/tariff --render`), proof — `maintain/tools/check/lint-proof/go.py modules/gosdk-github/examples/tariff`.
"""

# golangci config parts (template — the engine's `HEADER`/`FOOTER`)
PARTS = {
    "nlreturn": "    - nlreturn # blank line before return/continue/break (core/style.md, «Code form»)\n",
    "errcheck_sdk": """      # CaptureSoft/CaptureError/Capture return the same error already sent to the tracker — a call on its own line (conventions.md items 8, 19);
      # each entry carries its own reason: a new entry in this old list needs one (diff_silence, `#check-silenced`)
      exclude-functions:
        - github.com/exgamer/gosdk-core/pkg/errorreporter.CaptureSoft # returns the error already sent to the tracker
        - github.com/exgamer/gosdk-core/pkg/errorreporter.CaptureError # returns the error already sent to the tracker
        - github.com/exgamer/gosdk-core/pkg/errorreporter.Capture # returns the error already sent to the tracker
""",
    "debug_msg": "debug output — use the SDK logger (logger.*), in tests — t.Log",
    "nlreturn_settings": "    nlreturn:\n      block-size: 1\n",
    "entry_comment": "main, cmd/, console, app", "entry_sdk": "|internal/console/|internal/app/"}

# Domain bans (depguard rule domain-no-infra) — before net/http
DOMAIN_DENY = [("github.com/gin-gonic", "domain without HTTP")]

# SDK storage packages: like raw drivers — only in infrastructure, bootstrap and console (rule no-storage-client and the
# domain rule); the SDK's DB types (gosdk-db-core: pagination, transaction port) stay allowed
STORAGE_DENY = [("github.com/exgamer/gosdk-postgres-core", "SDK Postgres client outside infrastructure — a repository behind a domain interface"),
                ("github.com/exgamer/gosdk-redis-core", "SDK Redis client outside infrastructure — a cache repository behind a domain interface")]

# gocheck rules of the profile — built together with the engine's gocheck, enabled by `-sdk gosdk-github` (tests — the engine's
# `gocheck_tree` with tests=True, then `go test` in the dir)
GOCHECK = ["gocheck/gosdk.go", "gocheck/gosdk_test.go"]
