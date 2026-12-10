# Vue component analysis: Demand page (`client/src/views/Demand.vue` and its dependencies)

## Summary
The lag isn't from rendering work. The page has 9 forecasts, so the template is cheap even though it's written wastefully. What you're feeling is that **every warehouse/category change makes two network requests and tears the whole page down to a "Loading..." screen until both come back**. One of those requests (`/api/demand`) returns the same data every time.

Looking into this turned up a correctness bug too. The filter matches forecasts against inventory SKUs, but 8 of the 9 forecast SKUs aren't in `inventory.json`. So any filter shows 0 or 1 rows. The forecasts already carry their own `warehouse` and `category`, so the fix is to load them once and filter on the client. That fixes the lag and the wrong results together. It's a small change (S), confined to `Demand.vue`.

## Findings
| # | Priority | Area | Finding | Where |
|---|----------|------|---------|-------|
| 1 | High | Performance | Every filter change refetches static forecasts plus inventory | views/Demand.vue:147-153, 165-167 |
| 2 | High | Correctness | Filtering by inventory SKU drops almost every forecast | views/Demand.vue:132-140 |
| 3 | High | Performance / UX | `loading = true` unmounts the whole page on each filter change | views/Demand.vue:8-10, 144 |
| 4 | Medium | Correctness | No guard against stale responses; `error` is never reset | views/Demand.vue:142-167 |
| 5 | Low | Performance | `getForecastsByTrend()` re-filters 12 times per render | views/Demand.vue:17-64, 169-171 |
| 6 | Low | Performance | `translatePeriod` calls `useI18n()` once per row on every render | views/Demand.vue:192-208 |

### 1. Every filter change refetches static forecasts plus inventory (High, Performance)
**Evidence:** The watcher at `Demand.vue:165-167` calls `loadForecasts()`. That function runs `Promise.all([api.getDemandForecasts(), api.getInventory({ warehouse, category })])` (`Demand.vue:147-153`). `/api/demand` takes no filters and always returns the same list (`server/main.py:201-204`, `api.js:36-39`). The inventory call exists only to build a SKU set (`Demand.vue:138`).
**Why it matters:** Each change to the warehouse or category dropdown costs two HTTP round-trips before anything appears. The page itself has nothing left to compute. All the forecast data was already loaded on mount.
**Suggested change:** Fetch forecasts once in `onMounted`. Drop the watcher and the inventory request. Filter in the `forecasts` computed using each forecast's own `warehouse`/`category` fields. The `DemandForecast` model has both (`server/main.py`, `class DemandForecast`). Filter changes then update the page instantly with no network call:
```js
const { selectedLocation, selectedCategory } = useFilters()

const forecasts = computed(() => {
  const loc = selectedLocation.value
  const cat = selectedCategory.value
  return allForecasts.value.filter(f =>
    (loc === 'all' || f.warehouse === loc) &&
    // Filter values are lowercase ('circuit boards') but data is Title Case
    // ('Circuit Boards'); compare case-insensitively like the backend's apply_filters does.
    (cat === 'all' || f.category.toLowerCase() === cat.toLowerCase())
  )
})

onMounted(async () => {
  try {
    allForecasts.value = await api.getDemandForecasts()
  } catch (err) {
    error.value = 'Failed to load demand forecasts: ' + err.message
  } finally {
    loading.value = false
  }
})
```
**Effort / risk:** S. Behavior changes on purpose: results now match the forecast's own warehouse/category (see #2). Matching mirrors the backend's `apply_filters`, with exact warehouse and case-insensitive category.

### 2. Filtering by inventory SKU drops almost every forecast (High, Correctness)
**Evidence:** `Demand.vue:137-139` keeps only forecasts whose `item_sku` shows up in the filtered `/api/inventory` result. I compared the two data files. Only `PSU-501` of the 9 SKUs in `server/data/demand_forecasts.json` exists in `server/data/inventory.json`. `WDG-001`, `BRG-102`, `GSK-203`, `MTR-304`, `FLT-405`, `VLV-506`, `SNR-420` and `CTL-330` are missing.
**Why it matters:** Pick Warehouse = London and the page shows **0** forecasts, though 3 forecasts are tagged London (BRG-102, MTR-304, CTL-330). Pick Category = Actuators and it shows 0 instead of 5. The best any filter can do is show the single PSU-501 row. That makes the page look broken, and it's probably part of why switching filters feels bad.
**Suggested change:** The same change as #1. Filtering on `f.warehouse` / `f.category` gives the right counts.
**Effort / risk:** S. It changes what users see. Filtered views will show more rows than today, and those are the correct ones.

### 3. `loading = true` unmounts the whole page on each filter change (High, Performance / UX)
**Evidence:** `Demand.vue:144` sets `loading.value = true` on every reload. The template's `v-if="loading"` / `v-else` (`Demand.vue:8-10`) then destroys the three trend cards and the table, renders "Loading...", and rebuilds everything when the requests finish.
**Why it matters:** This is the visible lag. The layout collapses to one line and pops back, so even a fast response feels like a page reload. The DOM is rebuilt from scratch on every change instead of being patched.
**Suggested change:** Once #1 is done, filter changes never touch `loading`, so this goes away on the Demand page. If a refetch-on-filter flow comes back later, keep the full-page loader for the first load only. After that, use a separate `refreshing` flag that dims the existing content (`:class="{ 'is-refreshing': refreshing }"`) instead of unmounting it.
**Effort / risk:** S. The same `loading.value = true` + `v-if/v-else` pattern exists in Inventory, Orders, Dashboard, Spending, Backlog and Restocking (for example `Inventory.vue:154`, `Orders.vue:158`). Those pages probably flash the same way. It's out of scope here, but a shared `useApiData` composable in `client/src/composables/` with `initialLoading` / `refreshing` would fix all of them in one place.

### 4. No guard against stale responses; `error` is never reset (Medium, Correctness)
**Evidence:** `loadForecasts` (`Demand.vue:142-162`) has no request id or AbortController. If you switch filters quickly, an older response can arrive last and overwrite newer data. `error.value` is set at line 158 but never cleared. After one failed request, `v-else-if="error"` (line 9) keeps showing the error even when later loads succeed.
**Why it matters:** The page can show results for a filter that's no longer selected, and one network blip leaves it stuck on an error.
**Suggested change:** #1 removes the filter-driven refetch, which ends the race. Still clear `error.value = null` at the start of any load function. If refetching ever comes back, ignore responses whose request id isn't the latest.
**Effort / risk:** S.

### 5. `getForecastsByTrend()` re-filters 12 times per render (Low, Performance)
**Evidence:** The template calls `getForecastsByTrend(...)` four times per trend card (count, `v-for` with `.slice(0, 5)`, the `v-if`, and the "+N more" text) across three cards (`Demand.vue:17, 21, 25, 26, 36, 40, 44, 45, 55, 59, 63, 64`). Each call runs `forecasts.value.filter(...)` (`Demand.vue:169-171`). `getChangePercent` is also called in the template per item.
**Why it matters:** With 9 forecasts this costs microseconds and **isn't what's making the page slow**. It grows with the data, though, and it makes the template harder to read.
**Suggested change:** Group once in a computed and use it in the template:
```js
const byTrend = computed(() => {
  const groups = { increasing: [], stable: [], decreasing: [] }
  for (const f of forecasts.value) groups[f.trend]?.push(f)
  return groups
})
// template: byTrend.increasing.length, byTrend.increasing.slice(0, 5), ...
```
**Effort / risk:** S. Purely mechanical.

### 6. `translatePeriod` calls `useI18n()` once per row on every render (Low, Performance)
**Evidence:** `Demand.vue:194` runs `const { currentLocale } = useI18n()` inside `translatePeriod`, which the template calls for every table row (`Demand.vue:103`). Each `useI18n()` call allocates new closures and three new `computed` objects (`composables/useI18n.js:67-75, 120`).
**Why it matters:** It's small at 9 rows, but it's wasted allocation on every render, and calling a composable outside `setup` is a pattern to avoid.
**Suggested change:** Take `currentLocale` from the `useI18n()` call already made at `Demand.vue:122` and use it inside `translatePeriod`.
**Effort / risk:** S.

## Already in good shape
- `v-for` keys are stable (`item.id` / `forecast.id`), and there are no index keys on this page.
- The watcher listens only to location and category (`Demand.vue:165`). Changing Time Period or Order Status correctly doesn't reload this page.
- No deep watchers, and no window or document listeners or intervals that need cleanup.
- The data is tiny (9 forecasts, 32 inventory items), so deep reactivity on `allForecasts` isn't a concern and `shallowRef` isn't needed.
- The router imports all 8 views up front (`main.js`). That affects first load, not filter switching, so it doesn't explain this symptom.
- `useFilters` is a clean module-level singleton, and `FilterBar.vue` does no extra work.

## Proposed fix order
1. **#1 + #2 (+ #3 and #4 for this page):** load forecasts once, filter client-side on the forecast's own warehouse/category, remove the watcher and the inventory request, and reset `error`. This alone should make filter switching instant and the results correct.
2. **#5 + #6:** a `byTrend` computed in the template, and reuse the `currentLocale` from setup in `translatePeriod`.
3. **Optional, separate change:** a `useApiData` composable with initial-load vs refresh states, rolled out to the other views that flash on filter change.

Per the project's CLAUDE.md, the `.vue` edits would go through the vue-expert subagent, and I'd run `npm run build` afterwards.

Should I apply fix sets 1 and 2, just set 1, or go further and include the shared composable (set 3)?
