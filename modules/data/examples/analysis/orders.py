"""Training analysis script: prints the report metrics as lines «metric: value».

Records: (id, channel, paid, test). No randomness, no external source: the data is this list.
"""
records = [("o1", "card", True, False), ("o2", "card", False, False), ("o3", "cash", True, False),
           ("o4", "card", True, False), ("o5", "cash", False, False), ("o6", "card", True, False),
           ("o7", "cash", True, False), ("o8", "card", False, False),
           ("t1", "cash", True, True), ("t2", "cash", True, True)]
orders = [r for r in records if not r[3]]
paid = sum(1 for r in orders if r[2])
channels = sorted({r[1] for r in orders})
by_channel = {ch: sum(1 for r in orders if r[1] == ch and r[2]) for ch in channels}
# top channel: the most paid orders; a tie goes to the smallest name by plain string comparison
top = min(channels, key=lambda ch: (-by_channel[ch], ch))
print(f"records before filter: {len(records)}")
print(f"test records excluded: {sum(1 for r in records if r[3])}")
print(f"orders: {len(orders)}")
excluded = sum(1 for r in records if r[3])
print(f"after filter + excluded = all: {len(orders) + excluded}")
print(f"paid orders: {paid}")
print(f"payment conversion, %: {paid / len(orders) * 100:.2f}")
print(f"paid by channel, sum: {sum(by_channel.values())}")
print(f"top channel by paid orders: {top} {by_channel[top]}")
