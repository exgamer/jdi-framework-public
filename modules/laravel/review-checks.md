# Laravel review: checks beyond the rules

Review procedure — `approaches/process/review.md`; security — `security.md`; finding levels — tag catalog (`approaches/process/review-tags.md`, `review-tags.md`; O-24). Language checks — `../php/review-checks.md` (read earlier); the project's SDK module (slot `review.checks`) is read after this file and adds its checks.

## Beyond the diff

1. <a id="beyond-diff"></a>**Diverging lists, a new status without a consumer** — shared rules, `approaches/process/review.md`, «Beyond the diff»; what to look for in Laravel: `in:a,b`/`Rule::in`/`Rule::enum` in other Requests; the PHP form — [#beyond-diff](../php/review-checks.md#beyond-diff).
2. <a id="migration-data"></a>**Data under a behavior migration** (rule — same place): a new model cast (`$casts` to enum), an enum value, `NOT NULL`, a check constraint —
   ```
   docker exec <pg-container> psql -U <user> -d <db> -tAc \
     "select coalesce(col::text,'<NULL>'), count(*) from tbl group by 1 order by 2 desc;"
   ```
   A value outside the enum → `ValueError` on model hydration and 500 on **read**.
