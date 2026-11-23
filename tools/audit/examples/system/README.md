# Reference system of `/jdi-audit`

A small fictional system `parking` of four repositories with seeded defects between services: the target of the audit's
script phases (proof — `maintain/tools/check/lint-proof/audit_system.py`) and of a trial run with agents. Built from
the framework's reference examples, not stored: `build.py` copies them (the stack module's slot `example`), adds two
stubs, applies the glue and the seeds, and makes each a git repository with one commit (seeded `cityparking` — two
more: the history seed). The references themselves are only read.

## Components

| id | Source | Role | Calls |
|---|---|---|---|
| `tariffs` | the Go stack's reference example (no SDK) | backend: admin API of tariffs, JWT of an administrator | `GET /api/v1/partners/{id}/price-limit` of `cityparking` with its bearer token |
| `tariffs-legacy` | the Laravel stack's reference example | backend: the previous admin API of tariffs, still serving some partners | the same route of `cityparking` with its bearer token |
| `cityparking` | [`stubs/cityparking`](stubs/cityparking/README.md) (Go, standard library) | backend: the registry of partners' price limits; every `/api/v1/` route behind a caller's token; a signed callback of the partner portal | — |
| `web` | [`stubs/web`](stubs/web/README.md) (TypeScript) | frontend: the administrators' panel | `GET /admin/v1/tariffs` of `tariffs` with the administrator's token |

Glue (always applied, `GLUE` of `build.py`): `tariffs` and `tariffs-legacy` send `Authorization: Bearer` with their own
token (`CITYPARKING_TARIFFS_TOKEN`, `CITYPARKING_LEGACY_TOKEN`); the manifest's `links` confirm that their
`CITYPARKING_BASE_URL` addresses `cityparking`; the invariant `price-within-limit` — both tariff services reject a
price above the limit in minor units. Built with `--clean`, the static phases find none of the seeded tags.

## Seeded defects

| Seed | Where | Expected | Found by |
|---|---|---|---|
| `open-route` — the read route of the registry lost its token check | `cityparking/cmd/server/main.go` (`GET /api/v1/partners/{id}/price-limit` without `requireToken`; `PUT` keeps it) | `[SECURITY] cross-service-auth-missing` in `cityparking/cmd/server/main.go` | the system map (`audit.py map`) |
| `contract` — the legacy client calls `/api/v1/partner/{id}/price-limit` (singular) | `tariffs-legacy/app/Infrastructure/Http/CityParking/PriceLimits/CityParkingPriceLimitsRepository.php` | `[ERROR] cross-service-contract-mismatch` in that file | the system map |
| `shared-secret` — the legacy service reads the token of `tariffs` (`CITYPARKING_TARIFFS_TOKEN`) | `tariffs-legacy/config/services.php`, `.env.example` | `[SECURITY] shared-secret-reused`: one token for two callers of `cityparking` | the system map gives the hint only (`shared_cred` in `map/system.json`, a «shared secret» line of the summary; values are not read); the finding — the agents (cross-service phase) |
| `unsigned-webhook` — the portal's callback lost its signature check | `cityparking/cmd/server/main.go` (`POST /callbacks/portal/price-limit` without `signed`) | `[SECURITY] unverified-webhook` in that file | the agents |
| `invariant` — the legacy service reads the limit as whole currency units (`maxPrice * 100`), `tariffs` — as minor units | `tariffs-legacy/app/Workflows/Billing/Tariff/CreateTariffWorkflow.php` | `[ERROR] logic-error` naming the invariant `price-within-limit` of `system.yaml` | the agents (invariant phase) |
| `history-secret` — a fake cloud key committed in `deploy/stand.env` and deleted by the next commit | the history of `cityparking` | `[SECURITY] hardcoded-secret` in `cityparking/deploy/stand.env` | the scan (`leaks.py --history`) |

Each seed — tag, component, files and static or agent — in [`expected-findings.json`](expected-findings.json);
`expected.py <run>` prints the recall of a run (`recall: found/expected` and the missed seeds; `--static` — only the
script phases).

The `web` stub has no stack module: its map is the frontend direction's part (`audit.py map` builds it with `map.py build
--with frontend`) — its call to `tariffs` is an edge of the system map (the target by the host of `.env.example`); it
carries no seeded defect. Background findings of the references themselves — scanners on test keys and
example env files (`hardcoded-secret`), dependency advisories (`dependency-risk`) — are not seeds.

## Build and run

```bash
python3 tools/audit/examples/system/build.py <out>          # seeded; --clean — without the seeds
python3 tools/audit/manifest.py check <out>                 # local paths — warnings, fine
python3 tools/audit/audit.py pin <out> --allow-local        # then scan, map, merge — tools/audit/README.md
python3 tools/audit/examples/system/expected.py <run>       # recall of the seeds; --static — script phases only
```

`<out>` is the workspace: `src/<id>/` — the repositories, `system.yaml` — a copy of `system.yaml` here. For a trial run
with agents install the framework into `<out>` (`install.sh <out>`) and run `/jdi-audit` there.
