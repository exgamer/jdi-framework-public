# Lists

Long lists, feeds, grids, pull to refresh. A tag's finding level — `review-tags.md`; loading pages from the network — `architecture/data.md#pagination`.

---

## <a id="lazy"></a>Lazy rendering

- A list longer than a screen — a lazy container that builds only visible rows: `LazyColumn`, `RecyclerView`, `List`/`UICollectionView`, `ListView.builder`, `FlatList`/`FlashList`. A `Column`/`ScrollView`/`VStack` with all items — no (`mobile-list-performance`).
- Each item has a stable key from its id (`key = item.id`, `Identifiable`, `keyExtractor`). An index as key breaks animations, state of rows and scroll position on insert or delete.
- Different row kinds — declared view types / content types, so the recycler reuses the right rows.
- `RecyclerView` — `ListAdapter` with `DiffUtil`, not `notifyDataSetChanged()`. iOS — diffable data source.

## <a id="row-cost"></a>Row cost

- A row does no I/O and no heavy work in bind/build: formatting, parsing, image decoding happen before (model or mapper) or off the main thread.
- A row is a light, flat layout. Deep nesting and measuring passes per row cause jank.
- Row models are immutable and comparable, so unchanged rows are skipped (Compose stability, `const` widgets, `React.memo`).
- Fixed or estimated row heights where possible (`getItemLayout`, `estimatedItemSize`, `itemExtent`).

## <a id="paging"></a>Paging and refresh

- Load the next page before the end (prefetch distance of a few rows), not when the user hits the bottom.
- Footer states: loading more, error with retry, end of list.
- Pull to refresh keeps current items until new ones arrive.
- Scroll position survives rotation, process death and returning from a detail screen.
- A filter change resets to the first page and scrolls to top.

## <a id="states"></a>States

First load (skeleton), empty without filters (explanation + action), empty with filters (reset filters), error with retry, offline with cached items and their age (`missing-screen-states`).

## <a id="actions"></a>Row actions

- Swipe actions have a visible alternative (a menu or a button) and a screen reader custom action (`patterns/a11y.md`).
- A destructive action — undo (snackbar) or a confirmation.
- A row is one accessibility element with a combined label, not five separate focus stops.
