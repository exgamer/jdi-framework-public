# Optimistic updates and reordering

Instant UI for changes the user expects to succeed: a status change, a drag-and-drop move, a like, an inline edit. A tag's finding level — `review-tags.md`.

---

## <a id="when"></a>When

| Optimistic | Pessimistic (wait for the server) |
|---|---|
| frequent small changes, success is the norm, easy to undo (status, order, assignee, title) | money, irreversible actions, deletes of important data, changes the server may reject by business rules the client cannot predict |

## <a id="flow"></a>Flow

```
onAction:
  cancel in-flight refetches of the affected keys
  snapshot = current cached value
  apply the change to the cache (list and item)
  send the request
  on error   → restore snapshot; show a message with the reason
  on success → replace with the server response (ids, timestamps, computed fields)
  finally    → invalidate the affected keys (not awaited: the mutation settles at once — the control unlocks and an error reason shows; tag `mutation-awaits-refetch`)
```

- Rollback is mandatory: without it a failed change stays on screen as if saved (`stale-after-mutation`).
- Several fast changes of one record — serialized or merged; a stale response does not overwrite a newer optimistic state (`response-race`).
- Rollback is skipped when the session ended meanwhile (401, cache cleared on logout): otherwise it restores the previous user's data (`state-not-reset-on-logout`).
- A toggle's next value comes from the latest pending intent, not the rendered cache: a fast double click otherwise sends the same value twice (`response-race`).
- A temporary id for a created item is replaced by the server id; keys of rendered items change only once.
- Undo for destructive-but-recoverable actions (a toast with "Undo" before the request is sent or with a revert request) — preferable to a confirmation dialog for frequent actions.

## <a id="reorder"></a>Reordering (drag and drop)

- Order is stored as a **rank** the server understands: fractional / lexicographic rank between neighbours (LexoRank-style), or "move after id X". Not a full re-numbering of the list sent from the client.
- A move between columns changes two fields at once (status and rank) in one request.
- The drop target is computed from neighbours in the **current** cached list, not from indices on a filtered or paginated view.
- Conflicts: the server is the source of truth; after a move — the server's rank replaces the optimistic one, a rejected move rolls back.
- Drag and drop has a keyboard alternative (move up/down, "move to…" menu) and an accessible announcement (`a11y-violation`).
- Libraries: a maintained DnD library of the stack (dnd-kit, SortableJS, Pragmatic drag and drop) — not hand-rolled pointer math.
