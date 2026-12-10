# Why the Demand page feels slow

I read `client/src/views/Demand.vue` and everything it depends on: `useFilters.js`, `useI18n.js`, `api.js`, `FilterBar.vue`, the `/api/demand` and `/api/inventory` handlers in `server/main.py`, and the JSON data. I didn't change any code.

**The short answer:** rendering isn't what's slow. There are only 9 forecasts. The lag comes from how the page reacts to a filter change. It goes back to the network and tears down the whole page every time. While checking that, I also found that the filtering itself gives wrong results.

## What's making it slow (most important first)

### 1. Every filter change makes two network calls, and one of them always returns the same data
`Demand.vue:165-167` watches `selectedLocation` and `selectedCategory` and calls `loadForecasts()` on every change. That function (`Demand.vue:147-153`) does two things:
- It fetches `api.getDemandForecasts()` again. `/api/demand` takes no filters (`server/main.py:201-204`), so the answer is identical every time.
- It fetches `/api/inventory?warehouse=…&category=…`, but only to build a set of SKUs.

So every dropdown change waits for two HTTP round-trips before anything updates, even though the forecast data is already in memory.

### 2. The whole page is destroyed and rebuilt on each change
`loadForecasts()` sets `loading.value = true` (`Demand.vue:144`). The template is `v-if="loading"` / `v-else` (`Demand.vue:8-10`), so on every filter change:
- the 3 trend cards and the table are unmounted and replaced with "Loading…",
- the page height collapses and jumps back (layout shift),
- then everything is mounted again from scratch.

This flash is most of the "sluggish" feeling. A filter change that should be instant looks like a full page reload.

### 3. The filtering is wrong, so the work it costs is wasted
The `forecasts` computed (`Demand.vue:132-140`) keeps only forecasts whose `item_sku` appears in the filtered inventory list. But the forecast SKUs mostly don't exist in `inventory.json`. Of the 9 forecasts, only `PSU-501` matches an inventory item. So with any warehouse or category filter selected, the page shows 0 or 1 rows, whatever the filter is.

Every forecast already has its own `warehouse` and `category` fields (see the `DemandForecast` model in `server/main.py`, and `demand_forecasts.json`). The inventory request isn't needed at all.

### 4. Repeated, uncached work in the template
These cost very little with 9 rows, but they grow with the data and are easy to fix:
- `getForecastsByTrend(trend)` is a plain function. The template calls it 4 times per trend card (`Demand.vue:17, 21, 25, 26` and the matching lines in the other two cards). That is 12 full passes over the list on every render, and none of them are cached.
- `getChangePercent` and `getChangeColor` run for every row on every render. The table computes the same subtraction and division twice per row.
- `translatePeriod` calls `useI18n()` inside the function, once per row (`Demand.vue:194`). That builds a new set of closures and computeds on each call. In Japanese it also runs 9 regex replaces per row. The function should use `currentLocale` from the single `useI18n()` call at the top of `setup`.

### 5. Problems with stale results (correctness, but they look like lag)
- **No guard against out-of-order responses.** If you change warehouse and then category quickly, two `loadForecasts()` calls run at the same time. Whichever finishes last wins, so the page can briefly show, or stay on, results for the wrong filter.
- **`error` is never cleared.** After one failed request, the page stays on the error message even after later requests succeed.

## What I'd change

The main fix is simple: **load forecasts once, then filter in memory with a computed.** That removes both network calls from filter changes, removes the "Loading…" flash, and fixes the wrong results.

```js
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { useFilters } from '../composables/useFilters'
import { useI18n } from '../composables/useI18n'

setup() {
  const { t, currentLocale } = useI18n()
  const loading = ref(true)
  const error = ref(null)
  const allForecasts = ref([])
  const { selectedLocation, selectedCategory } = useFilters()

  // Forecasts don't depend on the filters, so load them once.
  const loadForecasts = async () => {
    try {
      loading.value = true
      error.value = null
      allForecasts.value = await api.getDemandForecasts()
    } catch (err) {
      error.value = 'Failed to load demand forecasts: ' + err.message
    } finally {
      loading.value = false
    }
  }

  // Filter on the forecast's own warehouse/category fields. FilterBar's category
  // values are lowercase ("circuit boards") but the data is title case, so compare
  // case-insensitively, the same way the backend's apply_filters does.
  const forecasts = computed(() => {
    const wh = selectedLocation.value
    const cat = selectedCategory.value.toLowerCase()
    return allForecasts.value
      .filter(f => wh === 'all' || f.warehouse === wh)
      .filter(f => cat === 'all' || f.category.toLowerCase() === cat)
      // Work out the change % and color once per item, not on every render.
      .map(f => {
        const diff = f.forecasted_demand - f.current_demand
        const pct = f.current_demand ? (diff / f.current_demand) * 100 : 0
        return {
          ...f,
          changePercent: pct > 0 ? `+${pct.toFixed(1)}` : pct.toFixed(1),
          changeColor: Math.abs(pct) <= 2 ? '#3b82f6' : diff > 0 ? '#10b981' : '#ef4444'
        }
      })
  })

  // Group by trend in one pass, so the template doesn't call a filter function 12 times.
  const byTrend = computed(() => {
    const groups = { increasing: [], stable: [], decreasing: [] }
    for (const f of forecasts.value) groups[f.trend]?.push(f)
    return groups
  })

  const translatePeriod = (period) => {
    if (currentLocale.value !== 'ja') return period
    return period.replace(/Next\s+/i, '次の') /* ...rest unchanged... */
  }

  onMounted(loadForecasts)
  return { t, loading, error, forecasts, byTrend, translatePeriod }
}
```

Template changes:
- Replace `getForecastsByTrend('increasing')` with `byTrend.increasing` (and the same for the others).
- Replace `getChangePercent(item)` with `item.changePercent`, and `getChangeColor(forecast)` with `forecast.changeColor`.
- Optionally, draw the 3 cards with one `v-for` over `['increasing', 'stable', 'decreasing']` instead of three copies of the same markup.
- Keep `v-if="loading"` only for the first load. Filter changes no longer set `loading`, so the content stays mounted and updates in place.

Optional extras:
- **Backend:** if you'd rather filter on the server, like the other pages do, add `warehouse` and `category` query params to `GET /api/demand` that use the existing `apply_filters()`. Then pass the filters from `api.getDemandForecasts(filters)`. If you do that, keep the content visible during a refetch (for example, dim it with a `refreshing` flag instead of swapping in "Loading…"), and ignore stale responses with a request counter. For 9 rows, filtering on the client is simpler and faster.
- **Caching:** `Restocking.vue` also calls `getDemandForecasts()`. A small shared cache for that data would make moving between the two pages instant too.

## Expected result
After the change, a filter change triggers no network requests and no unmount/remount. It's one cheap computed pass and a small DOM update, so it should feel instant. As a side effect, the Demand page will show the correct forecasts for each warehouse and category, where today it shows an almost empty list.

These changes rewrite most of `Demand.vue`, so the project rules say they should go through the vue-expert agent. I can do that if you want me to go ahead.
