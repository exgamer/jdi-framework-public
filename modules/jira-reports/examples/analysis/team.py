"""Training analysis script: velocity of sprint S1 and flow per developer from the board snapshot; prints «metric: value»."""
import json
import math
import statistics
from pathlib import Path

snap = json.loads((Path(__file__).parent / "data" / "jira-snapshot.json").read_text(encoding="utf-8"))
issues = [i for i in snap["issues"] if not i["subtask"]]
done = [i for i in issues if i["flow"]["done_at"] and "2026-01-01" <= i["flow"]["done_at"] < "2026-02-01"]

s1 = [i["flow"]["sprints"]["S1"] for i in issues if "S1" in i["flow"]["sprints"]]
committed = sum(s["sp_at_start"] or 0 for s in s1 if s["at_start"])
completed = sum(s["sp_at_end"] or 0 for s in s1 if s["done_in_sprint"])
kept = sum(s["sp_at_end"] or 0 for s in s1 if s["at_start"] and s["done_in_sprint"])
print(f"S1 committed, SP: {committed:g}")
print(f"S1 completed, SP: {completed:g}")
print(f"S1 say/do, %: {kept / committed * 100:.1f}")

print(f"issues done: {len(done)}")
by_dev = {}
for i in done:
    by_dev.setdefault(i["flow"]["developer"], []).append(i)
for dev in sorted(by_dev):
    print(f"done by {dev}: {len(by_dev[dev])}")
print(f"done by developers, sum: {sum(len(v) for v in by_dev.values())}")
print(f"cycle time median, h: {statistics.median(i['flow']['cycle_hours'] for i in done):g}")
for dev in sorted(by_dev):
    print(f"cycle time median {dev}, h: {statistics.median(i['flow']['cycle_hours'] for i in by_dev[dev]):g}")


def p85(values):
    """Nearest-rank p85; n < 5 gives the maximum."""
    v = sorted(values)
    return v[-1] if len(v) < 5 else v[math.ceil(0.85 * len(v)) - 1]


groups = {"all": done}
for t in sorted({i["type"] for i in done}):
    groups[t] = [i for i in done if i["type"] == t]
for name, grp in groups.items():
    hours = [i["flow"]["cycle_hours"] for i in grp]
    label = "" if name == "all" else f" {name}"
    print(f"cycle time n{label}: {len(hours)}")
    print(f"cycle time p85{label}, h: {p85(hours):g}")
    if name != "all":
        print(f"cycle time median{label}, h: {statistics.median(hours):g}")
print(f"reopen rate, %: {sum(1 for i in done if i['flow']['reopened']) / len(done) * 100:.1f}")
print(f"incomplete histories: {len(snap['meta']['changelog_incomplete'])}")
