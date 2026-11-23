# Template: README

Type `readme`. Rules — slot `docs.guides` (`doc-readme`). Delete a section that does not apply; keep the order.

````markdown
# <name>

<One sentence: what it does and for whom.>

Status: <maintained | deprecated — use <replacement>>. Owner: <team>, <channel>.

## Install

Requirements: <runtime and version>, <tool and version>.

```bash
<install command>
```

## Usage

```bash
<shortest working command>
```

```text
<its output>
```

## Configuration

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `<NAME>` | yes | — | <meaning, units> |

All options — [configuration reference](<path>.md).

## Help

Questions — <channel>. Bugs — <tracker link>. Security issues — <contact>.

## License

<license name> — [LICENSE](LICENSE).
````

Service — add «Local run», «Tests», «Operations» (runbooks, dashboards, on-call); library — «Supported versions», «Versioning», «API reference» (`doc-readme`, «Service README», «Library README»).
