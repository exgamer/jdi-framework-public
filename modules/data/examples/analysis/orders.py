"""Training analysis script: prints the report metrics as lines «metric: value»."""
orders = [("o1", "card", True), ("o2", "card", False), ("o3", "cash", True), ("o4", "card", True),
          ("o5", "cash", False), ("o6", "card", True), ("o7", "cash", True), ("o8", "card", False)]
paid = sum(1 for *_, p in orders if p)
by_channel = {ch: sum(1 for _, c, p in orders if c == ch and p) for ch in ("card", "cash")}
print(f"orders: {len(orders)}")
print(f"paid orders: {paid}")
print(f"payment conversion, %: {paid / len(orders) * 100:.2f}")
print(f"paid by channel, sum: {sum(by_channel.values())}")
print(f"top channel by paid orders: card {by_channel['card']}")
