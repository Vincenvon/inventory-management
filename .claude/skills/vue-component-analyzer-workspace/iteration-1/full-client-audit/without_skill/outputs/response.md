I went through all 18 `.vue` files in `client/src`, plus the composables, `api.js` and `utils/currency.js` they rely on. I haven't changed anything. Paths below are relative to `client/src`. Within each section the items are ordered by how much they matter.

## Fix these first: bugs I found along the way

These aren't optimizations, but you'll hit them while making the changes below:

1. **`views/Dashboard.vue:289`**: `<PurchaseOrderModal>` is used in the template but never imported or registered (only `ProductDetailModal` and `BacklogDetailModal` are, lines 305-313). No such file exists in `components/`. Vue logs a "Failed to resolve component" warning, and the "Create PO" / "View PO" buttons (lines 212-225) do nothing.
2. **`components/ProductDetailModal.vue:55,60`**: it shows `product.quantityOnHand` and `product.reorderPoint`, but the objects Dashboard builds in `topProducts` (`Dashboard.vue:510-519`) never set those fields. The modal shows "undefined units".
3. **Mock tasks are edited through a computed.** `useAuth.js` returns `currentUser` as a `computed` that builds a new object each time. `App.vue:145` (`splice`) and `App.vue:164` (status toggle) change that object directly. Those changes aren't reactive and are lost whenever the computed recalculates (for example on a locale switch). `ProfileMenu.vue:87` also counts pending tasks from the mock list only and ignores tasks from the API.
4. **`error` never resets on reload** in Dashboard, Inventory, Orders, Demand, Spending and Reports: their `loadData` functions never set `error.value = null`. After one failed request the page stays on the error message even when a later filter change succeeds. `Restocking.vue:196` handles this correctly.

## Performance

| # | Where | Issue | Suggested fix |
|---|-------|-------|---------------|
| P1 | `main.js:4-10` | All 7 views are imported eagerly, so Dashboard (1281 lines) and Spending (852) end up in the first bundle. | Use route-level lazy loading: `component: () => import('./views/Dashboard.vue')`. |
| P2 | `Reports.vue:215, 243, 256` | `formatNumber`, `formatMonth` and `getBarHeight` each call `console.log`. They run for every cell on every render, about 60+ log calls per render. `loadData` also logs 8 times. | Remove the logging. |
| P3 | `Reports.vue:255-271` | `getBarHeight` loops over all of `monthlyData` to find the max for every single bar (O(n²) per render). | Move the max into a `computed`. |
| P4 | `Reports.vue:155-163` | The quarterly and monthly requests run one after the other. | `Promise.all`, as the other views do. |
| P5 | `Demand.vue:17-64` | `getForecastsByTrend(...)` is called 12 times in the template. Each call filters the whole forecasts list again. | Add one `computed` that groups by trend (`{ increasing, stable, decreasing }`) and derive the top 5 and the counts from it. |
| P6 | `Orders.vue:14-26` | `getOrdersByStatus(...)` is called 4 times per render, and each call filters all orders. | One `computed` of counts by status. Dashboard's `statusData` already does exactly this. |
| P7 | `Dashboard.vue:501` | `topProducts` calls `inventoryItems.value.find(...)` for every line item of every order (orders × items × inventory). | Build a `Map` from SKU to item once, before the loop. |
| P8 | `Dashboard.vue:90-102` | The donut chart calls `getCircleSegment` 10 times per render and repeats the cumulative-offset sums by hand. | One `computed` that returns `[{ color, dash, offset }]`, rendered with `v-for`. This also removes 4 copies of the same `<circle>` (see D8). |
| P9 | `Dashboard.vue:191-206` | 8 `<td>` elements per backlog row each get their own `@click="showBacklogDetail(item)"` and inline `style="cursor: pointer;"`. | Put one handler on the `<tr>` and use the existing `.clickable-row` class. The Actions cell already uses `.stop`. |
| P10 | `Dashboard.vue:637`, `Orders.vue:201`, `Demand.vue:194` | `formatDate` / `translatePeriod` call `useI18n()` inside the function, so a new composable instance is created for every table cell. | Destructure `currentLocale` once in `setup`. |
| P11 | `Inventory.vue:145-149` | The sort comparator calls `getStockStatusKey` twice per comparison, and `getStockStatus` / `getStockStatusClass` repeat the same threshold check for each row. | Map each item to `{ ...item, statusKey }` once in the computed, then sort and render from that field. |
| P12 | `Spending.vue:373-376` | An empty `watch([selectedPeriod], () => {})` that does nothing. | Delete it. |
| P13 | `Spending.vue:234-237, 272-275` | `new Date(x).toISOString()` for every row on each period change. It also throws a `RangeError` on an invalid date, and is UTC-based, so it can put a row in the wrong month. | Compare `date.slice(0, 7)` on the ISO string, or validate first (per the CLAUDE.md date rule). |
| P14 | `Dashboard.vue:453-487, 352-357` | `orderTrendData`, `maxOrderCount` and `revenueGoalDisplay` are computed and returned, but the template never uses them. Neither does it use `translateWarehouse` or `Math`. | Delete them. |
| P15 | `Dashboard.vue` styles, around lines 830-870, 1003-1080 and 1118-1240 | Large blocks of unused CSS: `.donut-chart`, `.donut-svg`, `.donut-legend`, `.line-chart*`, `.tasks-*` and `.task-*` (left over from charts and a tasks card that were removed). | Delete them. That's roughly 200 lines of the 1281. |

Smaller items:
- `Reports.vue:28, 51, 82` and `Orders.vue:103` use the array index as the `v-for` key. Use `q.quarter`, `month.month` and `item.sku` instead (this is in CLAUDE.md's Common Issues).
- `TasksModal.vue:146-149`: `sortedTasks` only copies `props.tasks` and doesn't sort. Use `tasks` directly.
- `AppTopbar.vue:18` rebuilds the whole nav array, including the SVG strings, every time the route changes, just to look up one title. It could share the memoized list with `AppSidebar`. This is a minor cost.

## Repetition: shared code to extract

| # | What's repeated | Where | Suggested home |
|---|-----------------|-------|----------------|
| D1 | `currencySymbol = computed(() => currentCurrency === 'JPY' ? '¥' : '$')` | Inventory:101, Orders:139, Spending:382, CostDetailModal:104, InventoryDetailModal:113, ProductDetailModal:94 (6 copies) | Expose it from `useI18n()`, or better, add a `useCurrency()` that returns `currencySymbol` and a bound `money(amount, decimals)` (Restocking's `money()` at line 124 is the right pattern). Many templates build strings like `{{ currencySymbol }}{{ x.toLocaleString() }}` by hand, and that skips the USD→JPY conversion in `utils/currency.js`. In Japanese, those spots show a ¥ sign on a dollar amount (Inventory:63-64, Orders:105/117, Spending:59-60/93-96/115/157, all three detail modals). |
| D2 | `translateCategory` with the same 5-entry map | Dashboard:604, Inventory:188, Spending:439 | `useI18n().translateCategory` (next to `translateProductName`). |
| D3 | `translatePriority` | Dashboard:623, TasksModal:223 | `useI18n().translatePriority`, lower-casing the input once so the duplicate capitalized keys go away. |
| D4 | `formatDate`, 6 variants that differ slightly | Dashboard:635, Orders:200, Spending:396 (unused), BacklogDetailModal:115, ProductDetailModal:115, ProfileDetailsModal:88 | One `formatDate(date, style = 'medium')` in `utils/` that uses the locale and returns `'-'` for invalid dates. The two modals that hard-code `'en-US'` would then also follow the selected locale. |
| D5 | Stock-status thresholds (`<= reorder_point` / `<= 1.5 ×`) | Inventory:121-129 and 178-186, InventoryDetailModal:144-174 (4 functions with the same branches), Dashboard:517 (a different 2-level rule), plus badge-class helpers in Dashboard:598 and ProductDetailModal:125 that disagree ("Low Stock" is `warning` in one and `danger` in the other) | `utils/stock.js` with `getStockStatus(item)` returning a key like `lowStock`, `adequate` or `inStock`, and one map from status key to badge class. |
| D6 | "Filter list by SKUs present in the filtered inventory" | Dashboard:551-559, Demand:132-140, Backlog:101-109 (identical) | A `filterBySkus(list, inventory, skuKey)` helper, or a small `useInventoryScopedList` composable. |
| D7 | Data-loading boilerplate (`loading` / `error` refs, try/catch/finally, `watch` on filters, `onMounted`) | All 6 filtered views | A `useAsyncData(loader, { watch: [...] })` composable. It would also fix bug 4 in one place. |
| D8 | Modal shell (Teleport, Transition, overlay, header with close-X SVG, footer with Close button) plus about 80 lines of the same scoped CSS (`.modal-overlay`, `.modal-container`, `.modal-header`, `.close-button`, `.btn-secondary`, `.modal-enter-*`, `.info-grid`) | BacklogDetail, CostDetail, InventoryDetail, ProductDetail, ProfileDetails, TasksModal (6 files) | A `BaseModal.vue` with `title`, a body slot and a footer slot. Each modal keeps only its body, which cuts roughly 300+ lines of CSS. None of the modals close on Escape today, so the shared modal could handle that once. |
| D9 | `CostDetailModal.vue:24-85, 127-145`: 4 identical cost blocks and 4 `getXPercentage()` functions | One file | Use a `computed` array of `{ key, label, icon, amount, pct }` and a `v-for`. |
| D10 | Dropdown that opens on click and closes on blur after a 200 ms `setTimeout` | ProfileMenu:91-100, LanguageSwitcher:74-83 (identical) | A `useDropdown()` composable, or a click-outside directive. |
| D11 | Stat-card grid markup (`stat-card` / `stat-label` / `stat-value` ×4) | Orders, Backlog, Restocking, Reports, Spending, and Dashboard's `kpi-card` ×5 (Dashboard:14-67, with the same header, value, goal and progress-bar structure) | A `StatCard.vue` (`label`, `value`, `variant`, and optional `goal`/`progress`), driven by a `v-for` over an array. |
| D12 | Month lists / month maps | Dashboard:455, Spending:217 and 313, Spending's `translateMonth` (412-425, 12 hand-written entries), Reports:249, FilterBar:9-20 (12 hard-coded `<option>`s) | A `MONTHS` constant in `utils/`. `translateMonth` becomes `t('months.' + m.toLowerCase())`, and FilterBar renders its options with `v-for`. |
| D13 | `api.js:7-9, 21-25, 57-61`: the same query-param building in 3 methods | api.js | A `buildParams(filters, keys)` helper. |
| D14 | `languageNames` map | LanguageSwitcher:65 duplicates `useI18n.js` `localeName`'s `names` | Export it from `useI18n` once. |

## Consistency and cleanup

- **Two API styles.** Reports.vue uses the Options API with `axios` and a hard-coded `http://localhost:8001` URL (lines 128, 156, 162), outside `api.js`. Dashboard, Inventory, Orders, Demand, Spending, Backlog, App, FilterBar and TasksModal use `setup()` returning large objects (Dashboard returns 40 keys). Restocking, the modals and the layout components use `<script setup>`. Converting to `<script setup>` removes all the `return { ... }` blocks, and Reports needs `getQuarterlyReport` / `getMonthlyTrends` added to `api.js`.
- **Reports.vue `formatNumber` (lines 214-240)** reimplements comma grouping by hand, and Reports always shows `$`. Use the shared currency formatter. Reports.vue and Backlog.vue also have no i18n at all.
- **`views/Backlog.vue` is never routed** (`main.js` has no `/backlog`, and nothing imports it). Delete it, or add the route back.
- **Hard-coded colors:** 82 hex values across views and components, for example the donut colors at Dashboard:88-111, the inline `color:` styles at Dashboard:202, Demand:184-189 and InventoryDetailModal:64, and Backlog:34-35. These don't respond to the new dark theme. Move them to the tokens in `styles/tokens.css` (`--color-success` and so on) and use classes instead of inline styles.
- **`Spending.vue:450-453`** uses `alert()` and `console.log` for transaction details, while `useAuth.logout` uses `alert()`. Spending already has `CostDetailModal`, so a small detail modal (via `BaseModal`) would fit.
- **Untranslated strings:** "Actions", "Create PO" and "View PO" (Dashboard:183, 217, 224), all modal labels in the 4 detail modals, and the English/Japanese ternaries in TasksModal:182-220 (these belong in `locales/*.js`).
- **Dashboard.vue is 1281 lines.** Once the dead CSS and code are removed (P14 and P15) and the KPI, donut and table sections become components (`KpiCard`, `OrderHealthCard`, `CategoryBarChart`, `ShortagesTable`, `TopProductsTable`), it would be a page around 200 lines long.

## Suggested order

1. Fix bugs 1-4.
2. Quick, low-risk wins: P1, P2, P12, P14, P15, the `v-for` keys, and deleting Backlog.vue.
3. Shared utilities: D1 (this also fixes the JPY display), D2, D3, D4, D5 and D12 as `useI18n` additions plus `utils/format.js` and `utils/stock.js`.
4. `BaseModal` (D8 and D9) and `StatCard` (D11).
5. `useAsyncData` (D7) and moving to `<script setup>`, then splitting Dashboard into components.

Tell me which groups you want and I'll make the changes. Under this repo's rules, the `.vue` edits go through the vue-expert agent.
