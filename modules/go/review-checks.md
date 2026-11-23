# Go review: checks beyond the rules

Review procedure — `approaches/process/review.md`; security — `security.md`; finding levels — tag catalog (`approaches/process/review-tags.md`, `review-tags.md`; O-24). The project's SDK module (slot `review.checks`) is read after this file and adds its checks.

## Beyond the diff

1. <a id="beyond-diff"></a>**Diverging lists, a new status without a consumer, MR hygiene** — rules are shared, `approaches/process/review.md`, "Beyond the diff"; what to look for in Go: `map` on the status type, string literals of values (`switch` — analyzer `exhaustive`); `go.sum` changes together with `go.mod`.
2. <a id="tools"></a>**Tools.** Run per `approaches/process/self-check.md`: `go build`, `go vet`, `go test` (`-race` for changed packages with goroutines — the gate adds it), `gofmt -l` (checklist item 23).
