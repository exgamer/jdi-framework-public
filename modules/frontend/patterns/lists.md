# Lists and tables

Lists, tables, filters, search, pagination, bulk actions. A tag's finding level — `review-tags.md`.

---

## <a id="url"></a>State in the URL

Filters, search text, sorting, page, page size, selected tab — in the query string: a reload, the back button and a shared link restore the same view.

- Parameters from the URL are strings: each is parsed and validated (number, enum, date, list) with a default for a wrong value (`route-param-unparsed`).
- A filter change resets the page to the first.
- A change of the global scope (tenant, site) resets filters — `architecture/state.md#scope`.
- The URL is updated with `replace` while typing in search, `push` for a deliberate navigation (a page click).

## <a id="fetch"></a>Loading

- The query key contains every filter, sort and page parameter (`architecture/data.md#query-keys`).
- Search — debounce + cancellation of the previous request (`response-race`).
- While the next page or filter loads, the previous data stays visible with a loading indicator (keep previous data), not an empty flash.
- A label of the applied period (dates, time zone) — from the value the server returns as applied, not from the client's input. Why: the server may clamp the range or shift it to its time zone.
- States: first load (skeleton), empty without filters ("no issues yet" + action), empty with filters ("nothing found" + reset filters), error with retry, no permission (`missing-ui-states`).

## <a id="return"></a>Back from a record

- Back from a record to its list keeps filters, scroll position and loaded rows. The data refreshes silently; the filters are checked against the URL. Why: a list rebuilt from zero loses the user's place.
- A create form is not kept in a page cache: each open starts empty (`stale-form-state`, `forms.md#reset`).
- The mechanism (a page cache, keep-alive) — the stack's slot `conventions`.

## <a id="pagination"></a>Pagination

| Kind | When |
|---|---|
| Pages (offset) | admin tables, the user jumps to a page, total count is cheap |
| Cursor / "load more" / infinite scroll | feeds, activity, large or changing sets; stable under inserts |

- Page size has a server maximum; the client does not request "all".
- Infinite scroll — a sentinel with an intersection observer, the position restored on back navigation; a "load more" button when the footer must be reachable.

## <a id="render"></a>Rendering

- Item key — a stable id, not the array index (`unstable-list-key`): with an index, reorder and delete reuse the wrong DOM and local state.
- Hundreds of rows or more on screen — virtualization (`web-performance-budget`).
- A row is a presentational component; row actions emit events with the id.
- Columns: sorting by a header click with `aria-sort`; resizable or hideable columns — preferences persisted locally (`architecture/state.md#persisted`).

## <a id="bulk"></a>Selection and bulk actions

- Selection — a set of ids, not row objects (rows change after refetch).
- "Select all" — explicit about the scope: this page or all matching the filter (then the action is sent with the filter, not with thousands of ids).
- A bulk change — one request when the API supports it; a confirmation for destructive actions with the count; the result reports partial failures by item.

## Boards (kanban)

- Columns are a grouping of one list by a field (status); a card move is a change of that field and of the order — `optimistic.md#reorder`.
- A column with many cards — its own pagination or virtualization; column counts come from the server, not from the loaded page.
