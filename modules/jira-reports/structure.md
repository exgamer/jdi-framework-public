# Jira reports: layout

Analysis scripts read a snapshot of the board (fields, flow — slot `tracker.api` (`snapshot`)), not Jira: a rerun of the report gives the same numbers (the data checklist, «reproduce»), a refetch is a separate step with its own date. Which report to build from these fields — the data direction's report catalog (`{DF}/modules/data/agile-reports.md`).

<a id="layout"></a>
## Layout

```text
docs/tasks/<key>/
  data-analysis.md                 report (data result form)
  analysis/
    <report>.py                    scripts: read data/jira-snapshot.json, print «metric: value»
    data/jira-snapshot.json        snapshot by fetch.py (one per refetch; the old one — replaced)
```

Fetch: `python3 {DF}/modules/jira/fetch.py --board <id | name> --out docs/tasks/<key>/analysis/data --jql "<filter>"`, access — slot `tracker.api` (`api`), «Access». The «Reproduce:» line of the report — `fetched_at`, the board, the JQL and the printed sha256. The JQL takes the period with a margin (`updated >= <start>`): an issue created before the period and closed inside it is in the sample.
