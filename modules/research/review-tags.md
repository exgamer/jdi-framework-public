# Tag catalog of the "research and comparison" direction

Direction tags are form cases of core tags (`approaches/process/review-tags.md`, «Sources and conclusions») at the same level: `research-no-source` — `source-missing`, `research-stale` — `source-stale`, `research-unsupported-conclusion` — `conclusion-unsupported`; a finding in the research form gets the direction tag.

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `research-no-source` | [ERROR] | A fact cell without a listed source or data date, a check date as the data date, a date in the future | `checklist.md`, «source», «date» |
| `research-stale` | [WARNING] | Data older than the data age without a `stale` mark | `checklist.md`, «fresh» |
| `research-unsupported-conclusion` | [ERROR] | A finding, its number or its confidence does not follow from the table and the decision rule | `checklist.md`, «conclusion», «numbers», «confidence» |
| `research-benchmark-unequal` | [ERROR] | Measurements under different conditions compared as equal | `checklist.md`, «benchmark» |
| `research-secondary-source` | [WARNING] | A secondary source without the primary named | `checklist.md`, «primary» |
| `research-uneven-criteria` | [WARNING] | No decision rule or weights, a criterion without a measure, options compared under different versions or conditions, licences mixed | `checklist.md`, «criteria-rule», «criteria», «version», «license» |
| `research-hidden-gap` | [WARNING] | A gap filled with a guess or not named with the search | `checklist.md`, «gaps» |
| `research-biased-source` | [WARNING] | A source's conflict of interest not marked | `checklist.md`, «bias» |
| `research-conditions` | [INFO] | Conditions under which the finding changes are not named | `checklist.md`, «conditions» |
