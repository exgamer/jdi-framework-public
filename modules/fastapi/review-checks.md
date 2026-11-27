# FastAPI review: checks beyond the rules

Review procedure — `approaches/process/review.md`; security — `security.md`; finding levels — tag catalog (`approaches/process/review-tags.md`, `review-tags.md`). Language checks — `../python/review-checks.md` (read earlier).

## Mechanical checks over diff files

`lint.py python` with profile `fastapi` prints candidates («candidate — verify»); each is decided here:
1. <a id="candidates"></a>`grep:commit-after-yield` — the dependency is used with `Depends(..., scope="function")` everywhere — not a finding; the default scope — `dependency-commits-after-response`. `grep:text-fstring` — the interpolated part is a constant or an allowlisted identifier — not a finding; a value from input — `sql-injection`. `grep:model-dump-unpacked` — into an ORM model or an entity — `mass-assignment`; a response schema built from another schema — not. `grep:client-per-call` — a one-off script or a test — not; a request path — `http-client-per-call`.
2. <a id="layout"></a>«layout not recognized» — the project has no `src/<package>/domains/`: the layer contracts did not run. Check layers by `structure.md#layers` by eye; not a finding by itself.

## Beyond the diff

3. <a id="routes"></a>**Routes and permissions.** For a new or changed route check:
    - its audience router has the authentication dependency;
    - the route has the permission dependency of its siblings;
    - the return annotation is a `Read` schema, `responses=` lists its error codes;
    - `python3 {DF}/tools/map/map.py show <project> <module>` lists the routes with their `auth`.
4. <a id="migration-data"></a>**Data under a behavior change** (rule — `approaches/process/review.md`, «Beyond the diff»). Cases: a new `StrEnum` value read from a column, `nullable=False`, a check constraint. Count the values in the table before the merge. A value outside the enum fails on read.
5. <a id="revision"></a>**Alembic revision.** One change per revision. `down_revision` is the current head; two heads — a merge revision or a rebase. Autogenerate output is edited (renames, data). Constraint names come from the naming convention.
