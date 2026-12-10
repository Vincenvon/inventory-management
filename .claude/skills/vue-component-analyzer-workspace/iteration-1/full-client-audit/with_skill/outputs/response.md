# Vue component analysis — `client/src` (20 .vue files)

## Summary
The client is in reasonable shape for a dashboard of this size. The datasets are small (250 orders, 32 inventory items, 9 forecasts), so there are no serious render bottlenecks. There's lots of repetition, though. Six modals copy the same shell and about 110 lines of CSS each. Currency, date, category and stock-status helpers are re-implemented per file, and the copies have drifted apart into real inconsistencies: in Japanese mode some amounts are converted to yen and some only get a `¥` stuck on the USD number, and the same item can show "In Stock" on the Dashboard but "Adequate" on Inventory. Most of the value is in four extractions (`BaseModal`, a currency/format module, i18n label helpers, a stock-status util), each S–M effort. The performance items are real but low-impact at the current data sizes. While reading I also found two bugs that aren't optimizations: a modal that doesn't exist (#11) and a modal showing `undefined` (Minor list).

## Findings
| # | Priority | Area | Finding | Where |
|---|----------|------|---------|-------|
| 1 | High | Reuse | 6 modals copy the same shell markup and ~110 lines of CSS; none handle Escape or ARIA | components/*Modal.vue |
| 2 | High | Reuse / bug | Currency display reimplemented 6x via `currencySymbol` + raw `toLocaleString()`. In JA mode, USD values show with `¥` and no conversion | Orders.vue:117, Inventory.vue:63-64, Spending.vue:115,157, 3 modals |
| 3 | High | Reuse | Category/priority/month/period translation helpers and month-name arrays duplicated across views | Dashboard.vue:604,623,455; Inventory.vue:188; Spending.vue:411,429,313; TasksModal.vue:223; Demand.vue:192 |
| 4 | Medium | Reuse / bug | Stock-status logic in 4 places with **different thresholds** | Inventory.vue:121,178; InventoryDetailModal.vue:144-174; Dashboard.vue:517,598; ProductDetailModal.vue:125 |
| 5 | Medium | Reuse | `formatDate` defined in 6 files, 4 different output formats | Dashboard.vue:635, Orders.vue:200, Spending.vue:396,403, Product/BacklogDetailModal.vue:115, ProfileDetailsModal.vue:88 |
| 6 | Medium | Reuse / perf | Same load/error/watch-filters boilerplate in 6 views; errors never cleared; no stale-response guard | Dashboard.vue:561,676; Orders.vue:156,182; Inventory.vue:152,169; Demand.vue:142,165; Spending.vue:350 |
| 7 | Medium | Structure | Dashboard.vue is 1,281 lines with 5 independent sections; Spending.vue is 852 | Dashboard.vue, Spending.vue |
| 8 | Medium | Perf | Reports.vue: O(n²) bar heights, `console.log` in per-cell template helpers, sequential requests, bypasses `api.js` | Reports.vue:156-164,215,243,255 |
| 9 | Low | Perf / reuse | Demand.vue calls `getForecastsByTrend()` 12x per render in a template copy-pasted 3 times | Demand.vue:11-67,169 |
| 10 | Low | Perf | Dashboard `topProducts` does a linear `inventoryItems.find` inside a nested loop; 3 unused computeds | Dashboard.vue:501,352,453,482 |
| 11 | Low | Bug (found in passing) | `<PurchaseOrderModal>` is used but doesn't exist, so the Create PO / View PO buttons do nothing | Dashboard.vue:289 |
| 12 | Low | Reuse (CSS) | Views re-declare global styles from App.vue in scoped CSS | Inventory.vue:228-330, Reports.vue:324-490, Dashboard.vue:730 |
| 13 | Low | Perf | Router imports all 7 views eagerly | main.js:5-11 |

---

### 1. Six modals duplicate the same shell — High · Reuse
**Evidence:** These files open with the same 13 lines (`Teleport` → `Transition name="modal"` → `.modal-overlay @click="close"` → `.modal-container @click.stop` → `.modal-header` with an identical close-button SVG) and end with the same `.modal-footer` / `btn-secondary` "Close":
- ProductDetailModal.vue:1-13, 79-85
- BacklogDetailModal.vue:1-13, 78-84
- CostDetailModal.vue:1-13, 89-95
- InventoryDetailModal.vue:1-13, 98-104
- ProfileDetailsModal.vue
- TasksModal.vue:1-13, 112-118

The scoped CSS repeats too: `.modal-overlay`, `.modal-container`, `.modal-header`, `.close-button`, `.modal-footer`, `.btn-secondary` and the `.modal-enter-*` transition appear in every file (e.g. ProductDetailModal.vue:134-335, BacklogDetailModal.vue:127-380, TasksModal.vue:248-620). `diff` of Product and Backlog styles shows only the header-section class names and icon colors differ. `grep` finds no `Escape`, `keydown`, `role=` or `aria-` in any of them.

**Why it matters:** About 650 lines of duplicated CSS. Every modal fix (dark-mode color, mobile width, focus handling) has to be made six times, and the modals can't be closed with the keyboard.

**Suggested change:** Create `client/src/components/BaseModal.vue` with props `isOpen`, `title`, `size` (`'sm'` = 600px for Cost/Profile, `'md'` = 700px, `'lg'` = 900px for Tasks), a default slot, a `footer` slot that defaults to the Close button, and a `close` emit. Put the Escape listener (added on open, removed on close/unmount), `role="dialog"`, `aria-modal` and `aria-labelledby` in that one place. Each modal keeps its own body and body-specific CSS.
```vue
<BaseModal :is-open="isOpen && !!product" :title="t('...')" @close="emit('close')">
  ...body...
</BaseModal>
```
Differences to keep:
- The open guard differs: Tasks is `isOpen` only, the others are `isOpen && <data>`.
- Tasks uses `tasks-modal-container` for its wider layout.
- Cost's title is dynamic (`{{ costData.month }} Cost Breakdown`).

**Effort / risk:** M. Watch for transitions breaking if `<Transition>` ends up wrapping a component root instead of the overlay `div`. Check each modal visually in light and dark mode.

### 2. Currency formatting reimplemented, with a conversion bug — High · Reuse
**Evidence:** `utils/currency.js` already has `formatCurrency` and `formatCurrencyWithDecimals`, which convert USD→JPY. But six files define their own `currencySymbol` computed and print the raw USD number:
- Orders.vue:139 (used at :105, :117)
- Inventory.vue:101 (:63-64)
- Spending.vue:382 (:50-60, :93-96, :115, :157)
- ProductDetailModal.vue:94 (:50)
- CostDetailModal.vue:104 (:19, :34-81)
- InventoryDetailModal.vue:113 (:72, :78)

On the same Orders row, `ro.total_cost` goes through `formatCurrency` (Orders.vue:65, converted) while `order.total_value` is `{{ currencySymbol }}{{ order.total_value.toLocaleString() }}` (Orders.vue:117, not converted). In Japanese mode a $1,200 order shows as "¥1,200" instead of "¥180,000". Spending.vue:378 also wraps the util in its own `formatCurrency`. Reports.vue hard-codes `$` and has a 27-line hand-rolled `formatNumber` (Reports.vue:214-240).

**Why it matters:** This is a user-visible bug in JA mode, and it comes straight from the duplication.

**Suggested change:** Add a `client/src/composables/useCurrency.js` that reads `currentCurrency` from `useI18n` and returns `money(amount, { decimals })` on top of the existing util. Replace every `currencySymbol + toLocaleString` pair with it. Spending's chart axis labels (`{{ currencySymbol }}{{ maxRevenueValue }}K`, Spending.vue:50-54, 83-87) need a compact variant, e.g. `money(v, { compact: true })`.

**Effort / risk:** S–M. This changes the numbers shown in JA mode on purpose; confirm that's the intended behavior.

### 3. Translation helpers and month lists duplicated per view — High · Reuse
**Evidence:**
- `translateCategory`: Dashboard.vue:604 and Inventory.vue:188 are identical. Spending.vue:429 is a superset that also maps spending categories (Raw Materials, Components, …).
- `translatePriority`: Dashboard.vue:623 handles both `high` and `High`; TasksModal.vue:223 handles lowercase only.
- `translateMonth`: Spending.vue:411. `translatePeriod`: Demand.vue:192, which also calls `useI18n()` inside the function.
- Month-name arrays and maps: Dashboard.vue:455, Spending.vue:216, Spending.vue:313, Reports.vue:249.

**Why it matters:** `useI18n.js` already owns `translateProductName`, `translateCustomerName` and `translateWarehouse`. These belong next to them, so adding a category or locale is a one-file change.

**Suggested change:** Add `translateCategory` (the Spending superset), `translatePriority` (case-insensitive), `translateMonth` and `translatePeriod` to `client/src/composables/useI18n.js`. Export `MONTH_ABBR` from a new `client/src/utils/constants.js`.

**Effort / risk:** S. Low risk; the Spending superset is backward-compatible with the other two copies.

### 4. Stock-status rules disagree between pages — Medium · Reuse
**Evidence:**
- Inventory.vue:121 (`getStockStatusKey`) and Inventory.vue:178 (`getStockStatusClass`) each repeat the same 3-tier thresholds: `<= reorder_point` → low, `<= 1.5x` → adequate, otherwise in stock.
- InventoryDetailModal.vue:144-174 repeats the same 3 tiers in four functions, with hard-coded English labels.
- Dashboard.vue:517 uses **2 tiers** (`> reorder_point` → "In Stock", else "Low Stock"), with its own badge mapper at Dashboard.vue:598.
- ProductDetailModal.vue:125 has a third mapper that also knows "Out of Stock".

**Why it matters:** An item at 1.2x its reorder point shows "In Stock" in Dashboard → Top Products and "Adequate" on the Inventory page.

**Suggested change:** Add `client/src/utils/stockStatus.js` exporting `getStockStatus(item) → { key: 'lowStock'|'adequate'|'inStock', badge: 'danger'|'warning'|'success' }`. Labels come from `t('status.' + key)`. You'll need to decide whether the Dashboard should switch to 3 tiers; I'd assume yes.

**Effort / risk:** S. The Dashboard badge colors will change for items between 1x and 1.5x the reorder point.

### 5. `formatDate` six times, four formats — Medium · Reuse
**Evidence:**

| Variant | Where | Output | Locale-aware | Empty value |
|---|---|---|---|---|
| A | Dashboard.vue:635, Orders.vue:200 | short month (`Jan 5, 2025`) | yes, but calls `useI18n()` on every call | Dashboard returns `-`; Orders returns `-` via an `isNaN` guard |
| B | ProductDetailModal.vue:115, BacklogDetailModal.vue:115 (identical) | long month | no, always en-US | `N/A` |
| C | ProfileDetailsModal.vue:88 | long month | yes | – |
| D | Spending.vue:403 `formatDateShort` | `MM/DD/YY` | – | – |

Spending.vue:396 is a fifth copy (`formatDate`), returned from setup but **never used** in the template.

**Suggested change:** Add `client/src/utils/format.js` with `formatDate(value, { style: 'short' | 'long' | 'numeric', locale })`, and have `useI18n` supply the locale. Merging B into the locale-aware version means the modals will start showing Japanese dates in JA mode, which looks like the intended behavior. Delete the unused Spending copy.

**Effort / risk:** S.

### 6. Repeated data-loading boilerplate — Medium · Reuse / Perf
**Evidence:** Each view has the same `loading`/`error` refs, a `try`/`catch`/`finally`, and a `watch([...filters], load)`:
- Dashboard.vue:561/676
- Orders.vue:156/182
- Inventory.vue:152/169
- Demand.vue:142/165
- Spending.vue:350
- Restocking.vue:193

Only Restocking.vue:196 resets `error.value = null`. In the other five, one failed request leaves the page stuck on the error message even after a later successful refetch, because the template checks `v-else-if="error"` first. None of them ignore out-of-order responses, so switching filters quickly can let an older, slower response overwrite a newer one.

**Suggested change:** Add `client/src/composables/useAsyncData.js`:
```js
export function useAsyncData(fetcher, { watchSources = [] } = {}) {
  const data = shallowRef(null), loading = ref(true), error = ref(null)
  let requestId = 0
  const load = async () => {
    const id = ++requestId
    loading.value = true; error.value = null
    try { const r = await fetcher(); if (id === requestId) data.value = r }
    catch (e) { if (id === requestId) error.value = e.message }
    finally { if (id === requestId) loading.value = false }
  }
  if (watchSources.length) watch(watchSources, load)
  onMounted(load)
  return { data, loading, error, reload: load }
}
```
It works with the existing `useFilters().getCurrentFilters()`. View-specific transforms, such as the Orders sort at Orders.vue:169, stay in each view.

**Effort / risk:** M across six views. Do one view at a time.

### 7. Dashboard.vue and Spending.vue are oversized — Medium · Structure
**Evidence:** Dashboard.vue is 1,281 lines (295 template / 427 script / 551 style); the median file is 358. It contains five independent sections:
- KPI grid (:11-69), with the KPI card markup repeated 5 times
- order-health donut (:79-138)
- inventory-by-category bars (:141-158)
- shortages table (:161-231)
- top products table (:234-273)

…plus three modals. Spending.vue (852 lines) has KPI cards, two bar charts, a category list and a transactions table.

**Suggested change:** Split incrementally, one section per change:
- `components/dashboard/KpiCard.vue`, with props `label`, `value`, `goal`, `percent` and `variant`. This also removes the 5x repeated markup.
- `OrderHealthCard.vue`, with prop `orders`. The `statusData`/`orderHealthMetrics` computeds move with it.
- `InventoryShortagesTable.vue`, which emits `select` and `create-po`.
- `TopProductsTable.vue`.
- In Spending, extract the KPI stat card and the two charts the same way. The KPI card could be shared with the Dashboard if the markup is aligned.

Because a child component's render is skipped when its props don't change, this also stops modal open/close from re-rendering the whole dashboard. That's a minor benefit at this data size.

**Effort / risk:** L overall, S–M per section.

### 8. Reports.vue is the performance and consistency outlier — Medium · Perf
**Evidence:**
- `getBarHeight` (Reports.vue:255) re-scans all months to find the max **for every bar**, which is O(n²) per render.
- `formatNumber`, `formatMonth` and `getBarHeight` each call `console.log` (Reports.vue:215, 243, 256). They're called per cell, so every render floods the console with roughly 100 log lines.
- The two requests run sequentially (Reports.vue:156, 162) instead of in parallel.
- It uses raw `axios` with a hard-coded URL instead of `api.js`.
- Summary stats are computed imperatively into `data()` instead of `computed`.
- All labels are hard-coded English, and amounts are always `$`, so it ignores the JA locale.
- It's the only Options API component.

**Suggested change:**
- Add `getQuarterlyReport` and `getMonthlyTrends` to `api.js` and fetch them with `Promise.all`.
- Turn `maxRevenue`, the totals and `bestQuarter` into `computed`.
- Remove the logs and use the shared currency formatter from #2.
- Precompute the month-over-month rows in one `computed` instead of calling `getChangeClass`/`getChangeValue`/`getGrowthRate` twice per row (:87-94).
- Converting to `<script setup>` makes the shared composables usable here.

**Effort / risk:** M. i18n keys need adding if you want Reports translated.

### 9. Demand.vue recomputes filters in the template — Low · Perf / Reuse
**Evidence:** `getForecastsByTrend(trend)` (Demand.vue:169) filters the whole list, and the template calls it 4 times per card: count (:17), `v-for` (:21), `v-if` (:25), remainder (:26). That's 12 full passes per render. The three trend cards (:12-67) are the same markup with a different trend, icon and class. With 9 forecasts the cost is negligible, which is why this is Low.

**Suggested change:** One `computed` that groups by trend (`{ increasing: [...], stable: [...], decreasing: [...] }`), and a single `v-for` over a `[{ trend, icon, labelKey }]` config. Demand.vue:192 can also use the shared `translatePeriod` from #3.

**Effort / risk:** S.

### 10. Dashboard `topProducts` lookup and dead computeds — Low · Perf
**Evidence:**
- Dashboard.vue:501 runs `inventoryItems.value.find(i => i.sku === sku)` inside the `orders × items` loop. That's about 250 orders × ~3 items × 32 inventory rows per recompute, which is fine today but scales badly.
- `orderTrendData` (:453), `maxOrderCount` (:482) and `revenueGoalDisplay` (:352) are returned from setup but never used in the template. Probably a chart was removed.
- `@click="showBacklogDetail(item)"` with `style="cursor: pointer;"` is repeated on 8 `<td>`s (:191-206) instead of once on the `<tr>`.

**Suggested change:** Build `const invBySku = new Map(inventoryItems.value.map(i => [i.sku, i]))` once at the top of the computed. Delete the three dead computeds. Move the click handler to the `<tr>`; the Actions cell already uses `@click.stop`.

**Effort / risk:** S.

### 11. `PurchaseOrderModal` doesn't exist — Low · Bug (found in passing)
**Evidence:** Dashboard.vue:289 renders `<PurchaseOrderModal>`, but it isn't imported or registered (Dashboard.vue:305-313), there's no such file in `components/`, and it never existed in git history. Clicking "Create PO" / "View PO" (:212-225) sets `showPOModal` and nothing appears; Vue logs "Failed to resolve component". `api.js:107-115` already has the PO endpoints.

**Suggested change:** Either build the modal (on `BaseModal` from #1) or remove the buttons and the PO state until it exists. This needs your decision.

### 12. Scoped CSS re-declaring global styles — Low · Reuse
**Evidence:** App.vue's global styles already define `.page-header`, `.card`, `.card-header`, `.card-title`, `.stats-grid`, `.stat-card`, `.badge.*`, `.loading` and `.error`. These files redefine them locally:
- Inventory.vue:228-330 (`.page-header`, `.card-header`, `.card-title`, `.loading`, `.error`)
- Reports.vue:324-490 (`.card`, `.stats-grid`, `.stat-card`, `.badge.*`, `.loading`, `.error`)
- Dashboard.vue:730 (`.page-header`)

**Why it matters:** Local overrides drift from the shared design tokens and dark-mode values.

**Suggested change:** Delete the local copies that match the globals, and keep only real differences. Check each page visually.

**Effort / risk:** S.

### 13. All routes imported eagerly — Low · Perf
**Evidence:** main.js:5-11 statically imports all 7 views. There are no lazy routes.

**Suggested change:** `component: () => import('./views/Spending.vue')` and the same for the other non-landing views. Keep Dashboard eager, since it's `/`. With 7 small views the gain is modest; it mostly helps first load as the app grows.

**Effort / risk:** S.

### Minor
- **Index keys, harmless here:** Reports.vue:28, 51, 82 and Orders.vue:103 key by index. The lists come straight from the API and never reorder or hold local state, so nothing breaks. Switching to `q.quarter`, `month.month` and `item.sku` is a free cleanup.
- **Spending.vue dead code:** an empty watcher (:374-376), two pass-through computeds that just return the ref (`monthlySpending` :205, `categorySpending` :225), and a hard-coded chart max `25000` (:387).
- **ProductDetailModal shows `undefined`:** it renders `product.quantityOnHand` and `product.reorderPoint` (ProductDetailModal.vue:55, 60), but the Dashboard's `topProducts` objects don't include them (Dashboard.vue:510-519). The modal shows "undefined units".
- **Duplicated dropdown logic:** ProfileMenu.vue and LanguageSwitcher.vue:74-83 have identical open/close/blur-with-200ms-timeout logic. A small `useDropdown()` composable would cover both. LanguageSwitcher.vue:65 also duplicates the locale-name map already in useI18n.js:72.
- **Unused file:** `views/Backlog.vue` (152 lines) isn't routed or imported anywhere. Delete it, or route it if it's meant to exist.
- **Lost task edits:** App.vue:145 and :164 mutate `currentUser.value.tasks`, but `currentUser` is a `computed` (useAuth.js:16). Edits to the mock tasks are lost whenever the locale changes.

## Already in good shape
- **No deep watchers.** Every watcher targets specific refs.
- **Listeners are cleaned up.** App.vue's `window` and `matchMedia` listeners are removed in `onBeforeUnmount` (App.vue:90-91, 110-111).
- **No `v-if` + `v-for` on the same element** anywhere.
- **Keys use stable ids** (`id`, `sku`, `month`) everywhere except the harmless cases under Minor.
- **Restocking.vue is a good model** for the rest: `<script setup>`, a clean `computed` chain, integer-cents math, and it resets `error`.
- **Inventory search** uses a `computed` and sorts a copy, not the original array.
- **Filters** are a proper singleton composable (`useFilters`). Views that can't use a filter (inventory/demand vs month) correctly don't watch it.
- **Deep reactivity is fine at this size** (≤250 records per list), so `shallowRef` isn't worth it yet, apart from inside the new `useAsyncData` in #6.
- **Parallel loading:** Dashboard, Orders, Demand and Spending already load in parallel with `Promise.all`.

## Proposed fix order
1. **Shared utilities, no UI change except the fixes:** #4 `stockStatus.js`, #5 `format.js`, #3 i18n helpers, #2 `useCurrency` (this one fixes the JA currency bug). Small, self-contained, and they unblock the rest.
2. **`BaseModal`:** #1, migrating the 6 modals one at a time. Decide #11 here (build PurchaseOrderModal on it, or remove the buttons).
3. **`useAsyncData`:** #6, rolled out view by view. Fixes the sticky-error and stale-response problems.
4. **Reports.vue cleanup:** #8, using the pieces from steps 1 and 3.
5. **Small perf/cleanup pass:** #9, #10, #12, #13 and the Minor list.
6. **Split Dashboard and Spending:** #7, last, because it's easiest once steps 1–3 have shrunk them.

Nothing has been changed yet. Which of these should I apply: specific numbers, or "the fix order up to step N"? Also tell me how you want two decisions handled: whether the Dashboard should switch to the 3-tier stock status (#4), and whether to build or remove the Purchase Order modal (#11).
