# Analysis checklist

Each entry: what to look for, how to confirm it's real (the scanner only gives leads), and what the fix usually looks like. Severity guidance assumes a typical business dashboard; adjust for the data sizes you actually see.

## Contents
- Performance: P1–P9
- Reuse and structure: R1–R7

---

## Performance

### P1. Method calls in the template that recompute on every render
**Look for:** `{{ formatX(item) }}`, `:class="getClass(x)"`, `v-for="x in filtered()"` — functions called from the template.
**Confirm:** Cheap pure formatters per item (string formatting, a class lookup) are fine and idiomatic — don't flag them. Flag when the function iterates a collection, sorts, filters, aggregates, or is called with no per-item argument (so it returns the same thing every render).
**Fix:** move to `computed`. For per-item derived values over large lists, precompute an enriched array in one `computed`.
**Severity:** high when it loops over a large list and the component re-renders often (inputs, filters, timers); otherwise low.

### P2. Filtering or sorting inside `v-for`, or `v-if` with `v-for` on the same element
**Look for:** `v-for="x in items.filter(...)"`, `v-for="x in [...items].sort(...)"`, `<li v-for v-if>`.
**Confirm:** read the template. In Vue 3 `v-if` has higher priority than `v-for` on the same element, so `v-if` referencing the loop variable is actually a bug, not just slow.
**Fix:** a `computed` that returns the filtered/sorted list; or wrap with `<template v-for>`.

### P3. Unstable or index `:key` in `v-for`
**Look for:** `:key="index"`, `:key="i"`, `:key="idx"`, missing `:key`, `:key="Math.random()"`.
**Confirm:** index keys only cause trouble when the list can reorder, be filtered, or have items inserted/removed, *or* when items hold local state (inputs, child components with state, transitions). A static list rendered once is harmless — mention it as minor at most. Check whether the data has a natural id (sku, id, month, code).
**Fix:** key by the stable id. If the list has none, a composite (`${month}-${category}`) is fine.

### P4. Over-broad or redundant watchers
**Look for:** `watch(x, ..., { deep: true })` on large objects/arrays; `watch` that only assigns a derived value to another ref; several watchers each triggering the same fetch; `watchEffect` that reads more than it needs.
**Confirm:** a watcher that sets `b = f(a)` is a `computed` in disguise. A deep watcher is justified when nested mutation must be observed and the object is small.
**Fix:** `computed` for derivations; watch a specific getter `() => obj.field`; combine sources into one `watch([a, b], ...)`; debounce fetches triggered by typing.

### P5. Deep reactivity on large, read-only data
**Look for:** large arrays of records from an API stored in `ref()`/`reactive()` and never mutated item-by-item; chart datasets; static lookup tables declared inside `setup`.
**Confirm:** check whether code mutates nested fields. If data is only replaced wholesale, deep proxies are wasted work.
**Fix:** `shallowRef` (replace `.value` to update), `markRaw` for third-party instances, or move static constants to module scope outside `setup`.
**Severity:** usually low-to-medium; only high with thousands of records.

### P6. Eager route components / heavy imports
**Look for:** router importing every view statically (`import Dashboard from './views/Dashboard.vue'`); large modals or chart code imported into a view but shown rarely.
**Confirm:** check the router file and how big the views are. With a handful of small views, this barely matters.
**Fix:** `component: () => import('./views/X.vue')`; `defineAsyncComponent` for rarely opened modals.

### P7. Missing cleanup
**Look for:** `addEventListener`, `setInterval`, `setTimeout` loops, `ResizeObserver`, global subscriptions inside components without a matching `onUnmounted`/`onBeforeUnmount`.
**Confirm:** read the lifecycle hooks. Listeners on the component's own element are cleaned up automatically; listeners on `window`/`document` are not.
**Fix:** remove in `onBeforeUnmount`, or extract a composable (`useEventListener`) that handles it — which is also a reuse win if it appears more than once.
**Severity:** medium-high — it's a leak and causes duplicated work after navigation.

### P8. Expensive work rerun by unrelated state
**Look for:** large components where one piece of state (a hover, a dropdown open flag, a modal toggle) lives next to a big table or chart in the same component.
**Confirm:** the expensive part must actually be in the same render function (same component) as the frequently-changing state.
**Fix:** split the expensive part into a child component with props, so its render is skipped when its props don't change; `v-memo` only for genuinely hot lists.

### P9. Duplicate requests
**Look for:** the same API function called in several components that mount together, or called on mount *and* by an immediate watcher; fetches in `watch` without guarding against stale responses.
**Fix:** fetch once in a parent or composable and share; drop the redundant trigger; ignore out-of-order responses (request id or AbortController).

---

## Reuse and structure

### R1. Duplicated helper functions
**Look for:** same-named functions in several files (the scanner lists them), and differently named ones with the same body (`formatMoney` vs `formatCurrency`).
**Confirm:** read every copy. Group into *identical*, *same intent / different output* (e.g. one formats `Jan 5`, another `01/05/2025`), and *coincidental name*. Only the first two are findings. For the second group, list the variants explicitly — merging them needs a parameter or a decision from the user.
**Fix:** a shared module — `utils/format.js` for pure functions, a composable if it needs reactive state or i18n. Point at existing utils/composables first.

### R2. Near-duplicate components
**Look for:** several components with the same skeleton — modals with overlay/header/close/footer, stat cards, status badges, data tables with the same sort/empty-state logic. The scanner's repeated-class-roots list and similar line counts are good leads.
**Confirm:** diff two of them mentally or with `diff`. Note what varies (title, size, footer buttons, content) — that's the new component's props and slots.
**Fix:** a base component (`BaseModal.vue` with `title` prop, default and `footer` slots, `close` emit, shared Escape/overlay-click handling) and migrate the copies. Mention accessibility gains you get for free by fixing it once (focus trap, Escape, aria attributes).
**Severity:** high when 3+ copies exist; the duplicated CSS usually adds up to hundreds of lines.

### R3. Repeated data-loading logic in views
**Look for:** views that each do `loading/error refs → watch filters → call api → assign` with the same shape.
**Fix:** a composable (`useApiData(fetcher, deps)` returning `{ data, loading, error, reload }`) — or extend an existing one. Keep view-specific transforms in the view.

### R4. Duplicated constants and maps
**Look for:** the same status→color/class maps, category lists, month name arrays, thresholds, defined in multiple places.
**Fix:** one exported constant module. Flag mismatches between copies — those are latent bugs (a status colored green in one view and blue in another).

### R5. Oversized components with mixed responsibilities
**Look for:** files far above the codebase's median size (the scanner reports both), especially with several independent sections (KPI cards + charts + tables + modals) in one template, or a script with many unrelated refs.
**Confirm:** size alone isn't a finding; the finding is *several separable responsibilities*. Identify the seams: each visual section with its own state is a candidate child component; each cluster of related refs+computed+functions is a candidate composable.
**Fix:** propose the split concretely — names of new components/composables, which props/emits cross the seam. Recommend doing it incrementally, one section per change.

### R6. Repeated CSS
**Look for:** the same blocks (card, badge, table, modal styles) copied into many scoped `<style>` sections; hard-coded values where the project has design tokens/CSS variables.
**Fix:** shared component (preferred — styles move with markup) or a global utility class; use existing tokens. Don't turn this into a restyle.

### R7. Options API / `setup()` vs `<script setup>` inconsistencies
**Look for:** mixed styles across files.
**Confirm:** this is only worth mentioning if it blocks a reuse fix (e.g. extracting composables) or the user asked about consistency. Otherwise it's a minor note at most — rewrites for style alone are churn.
