# Vue component analysis: modals in `client/src/components`

## Summary

You're right. Six modals share the same shell almost line for line: Teleport, Transition, overlay, container, header with a close button, scrollable body, a footer with one "Close" button, and about 110 lines of scoped CSS for that shell. Those files are `InventoryDetailModal`, `CostDetailModal`, `BacklogDetailModal`, `ProductDetailModal`, `ProfileDetailsModal` and `TasksModal`. Together they hold about 2,450 lines, and 1,510 of them are CSS. My plan is **one `BaseModal.vue` for the shell, plus three small parts for the detail layout that four of the modals repeat** (header row, stat cards, label/value grid). The six files stay as thin wrappers, and the content that really differs stays where it is. I don't recommend one generic, config-driven "DetailModal". Cost and Tasks don't fit that shape, and forcing them in would make the code harder to read.

Rough effort: M overall, done in 4 small change sets. It should remove about 700–800 lines. You also get Escape-to-close and dialog ARIA in all six modals, which none of them has today.

## Findings

| # | Priority | Area | Finding | Where |
|---|----------|------|---------|-------|
| 1 | High | Reuse | Same modal shell (markup + ~110 lines of CSS) copied into 6 files | all 6 modals, lines 1–13 and the `.modal-*` / `.btn-secondary` / transition CSS |
| 2 | High | Reuse | Shell copies have drifted: z-index, width, padding, transitions and button styles differ | TasksModal.vue:258, 267, 272, 280, 604, 619 vs the other five |
| 3 | Medium | Reuse / a11y | No Escape key, no `role="dialog"`/`aria-modal`, close button has no accessible name, in any modal | all 6, e.g. InventoryDetailModal.vue:4–8 |
| 4 | Medium | Reuse | Detail-header row (icon + title + SKU + badge), summary cards and `info-grid` repeated in 4 modals | Inventory:16–95, Backlog:16–75, Product:16–76, Profile:25–55 |
| 5 | Medium | Reuse | `formatDate` copied 3 times with different behavior | Backlog:115, Product:115, Profile:88 |
| 6 | Medium | Reuse / bug risk | Stock status → color mapping disagrees between copies | InventoryDetailModal.vue:144–174, ProductDetailModal.vue:125, Inventory.vue:178, Dashboard.vue:598 |
| 7 | Medium | Reuse / bug risk | `currencySymbol` computed copied 5 times; the shared `utils/currency.js` (which converts amounts) is not used | Inventory modal:113, Cost:104, Product:94, views/Inventory.vue:101, Orders.vue:139, Spending.vue:383 |
| 8 | Low | i18n | Four data modals hard-code English titles and "Close"; Profile/Tasks use `t()` | Inventory:7, 99; Cost:7, 90; Backlog:7, 79; Product:7, 80 |

---

### 1. Same modal shell copied into six files (High · Reuse)
**Evidence:** Lines 1–13 (Teleport → Transition → `.modal-overlay @click="close"` → `.modal-container @click.stop` → header with the same 20×20 close SVG) are the same in all six files. So is the footer (`<button class="btn-secondary" @click="close">`): InventoryDetailModal.vue:98–100, CostDetailModal.vue:89–91, BacklogDetailModal.vue:78–80, ProductDetailModal.vue:79–81, ProfileDetailsModal.vue:59–61, TasksModal.vue:112–114. The `<style scoped>` blocks repeat `.modal-overlay`, `.modal-container`, `.modal-header`, `.modal-title`, `.close-button`, `.modal-body`, `.modal-footer`, `.btn-secondary` and the `modal-*` transition classes, for example InventoryDetailModal.vue:178–241 and 404–449, and BacklogDetailModal.vue:127–190 and 334–379. Each file also has its own `emit('close')` wrapper and an `isOpen` prop.
**Why it matters:** About 650 lines of CSS and 100 lines of template exist only to draw the same box six times. Any fix to modal behavior has to be made six times, and finding #2 shows that this hasn't been happening.
**Suggested change:** Create `client/src/components/base/BaseModal.vue`. It sits alongside the existing `components/layout/` folder; use `components/ui/` if you prefer that name.

```vue
<!-- usage -->
<BaseModal :open="isOpen && !!inventoryItem" :title="t('inventoryDetail.title')" size="lg" @close="$emit('close')">
  ...body content...
  <!-- optional: <template #footer>...</template>; default footer = one Close button -->
</BaseModal>
```
Props: `open`, `title`, `size` (`sm` = 600px, `md` = 700px, `lg` = 900px), and maybe `closeOnOverlay` (default `true`). Slots: default (body), `header` (falls back to the `title` h3), `footer` (falls back to a Close button using `t('common.close')`, which already exists in en.js:357). Emits: `close`. All shell CSS moves into BaseModal, and each modal keeps only its content CSS.
**Effort / risk:** M. The parents (App.vue:23–35, Dashboard.vue:277–287, Inventory.vue:78, Spending.vue:166) don't change, because every modal keeps its public props and events. One risk: the `v-if="isOpen && item"` guard (InventoryDetailModal.vue:4) has to stay. If it moves into BaseModal as plain `open`, the body would render with a `null` item and crash. Pass the combined condition, or keep a `v-if` on the slot content.

### 2. The copies have drifted, so merging means making choices (High · Reuse)
**Evidence:** These are the differences between the copies. I'd keep a few of them as options and decide the rest with you rather than silently picking one:

| Property | Inventory / Backlog / Product | Cost / Profile | TasksModal |
|---|---|---|---|
| `max-width` | 700px (Inventory:196, Backlog:145, Product:152) | 600px (Cost:171, Profile:118) | 900px via `.tasks-modal-container` (:272) |
| `z-index` | 2000, hard-coded (Inventory:188) | 2000 | 1000 (:258); the token `--z-modal: 1000` exists in styles/tokens.css:26 |
| Overlay padding | `1rem` | `1rem` | none; container uses `width: 90%` |
| `max-height` / overflow | 90vh, `overflow: hidden` | same | 85vh (:267), no `overflow: hidden` |
| Header / footer padding | 1.5rem, 1px border | same | 1.5rem 2rem, 2px border (:280) |
| Title | 1.25rem / 700 | same | 1.5rem / 600 |
| Transition | 0.2s, scale(0.95) | same | 0.3s, scale(0.9) (:604, :619) |
| `.btn-secondary` | bordered, 500 weight | same | borderless, 600 weight, bigger padding |
| Footer gap | 0.75rem | Cost: none | 1rem |

**Why it matters:** These differences are where the refactor can visibly break things. TasksModal is the outlier, and it is probably the accidental one rather than a deliberate design.
**Suggested change:** Keep width as the `size` prop. Standardize everything else on the five-modal variant, but use `var(--z-modal)` instead of the hard-coded 2000. Note that 2000 vs 1000 doesn't matter today, because both are above `--z-drawer: 60`. TasksModal will then look slightly tighter, with a smaller title, 1px borders and a faster animation. **Decision for you:** is that acceptable, or should Tasks keep its look through a `variant` prop? I'd standardize.
**Effort / risk:** S once #1 exists. The risk is a visual change to TasksModal only.

### 3. No keyboard or screen-reader support in any modal (Medium · Reuse / a11y)
**Evidence:** No modal listens for Escape. None sets `role="dialog"`, `aria-modal` or `aria-labelledby`. The close buttons contain only an SVG and have no `aria-label` (e.g. InventoryDetailModal.vue:8). The only Escape handler in the client is the drawer's in App.vue:109–111.
**Why it matters:** Fixing this once in BaseModal fixes all six at no extra cost, and it's a good reason to consolidate before anyone adds a seventh modal.
**Suggested change:** In BaseModal, add a `keydown` Escape listener while open, registered and removed in `onMounted`/`onBeforeUnmount` the way App.vue does it. Also add `role="dialog" aria-modal="true" :aria-labelledby="titleId"` and `aria-label` on the close button, then move focus into the dialog on open and back to the trigger on close. A full focus trap is optional.
**Effort / risk:** S. Escape now closes modals; check that TasksModal's inputs don't need Escape for anything else. They don't today.

### 4. Detail layout repeated in four modals (Medium · Reuse)
**Evidence:**
- **Header row** (64px gradient icon, h4 name, mono SKU line, uppercase badge): InventoryDetailModal.vue:16–31 (`.item-*`, `.stock-badge`), BacklogDetailModal.vue:16–30 (`.shortage-*`, `.priority-badge`), ProductDetailModal.vue:16–30 (`.product-*`, `.stock-badge`). The CSS is the same apart from the class names (e.g. Inventory:243–301 vs Backlog:192–239).
- **Summary cards** (2-column grid, label + big value): InventoryDetailModal.vue:33–43, BacklogDetailModal.vue:32–41. CostDetailModal.vue:16–21 uses the same class names but a different style (one centered card with a blue gradient), so leave Cost out.
- **`info-grid` of label/value pairs**: Inventory:45–95, Backlog:43–75, Product:32–76, Profile:25–55. The CSS is the same in all four (e.g. Inventory:372–396 vs Backlog:302–326).

**Suggested change:** Add three small presentational components next to BaseModal:
- `DetailHeader.vue`: props `title`, `subtitle` (the SKU line), `tone` (`success|warning|danger|info`, which drives the icon gradient); slots `icon` and `badge`.
- `StatCard.vue`: props `label`, `value`, `subtitle`, `tone`. Backlog colors the value (Backlog:294–300) and Inventory doesn't, so add a `colorValue` boolean.
- `InfoGrid.vue` + `InfoItem.vue` (prop `label`; default slot for the value, so badges, colored spans and mono IDs still work). `InfoItem` also takes `mono` for Backlog's `.order-id`/`.sku` (Backlog:328–332) and `emphasis` for Inventory's `.total-value` (Inventory:398–402).

For the header badges, use the global `.badge` from App.vue:391 with a size modifier. `.stock-badge` and `.priority-badge` are copies of it with larger padding.
**Why not one config-driven modal:** CostDetailModal (four colored breakdown rows) and TasksModal (form + task list) share only the shell. A `fields: [{label, key, format}]` API would need escape hatches for half the fields: Inventory's colored "Units Remaining" (:64), the badges, Profile's `CC-00001` employee ID (:53). Slots handle those cases cleanly.
**Effort / risk:** M. Purely presentational. Do one modal per change set.

### 5. `formatDate` copied three times, with different behavior (Medium · Reuse)
**Evidence:**
- BacklogDetailModal.vue:115 and ProductDetailModal.vue:115 are identical: `'N/A'` when empty, always `en-US`, long month.
- ProfileDetailsModal.vue:88 is locale-aware (`ja-JP` when `currentLocale === 'ja'`) but has **no** empty-value guard.
- TasksModal.vue:170 `formatDueDate` is a relative "today / in 3 days" formatter. It's a different function and should stay where it is.

**Suggested change:** Add `client/src/utils/format.js` → `formatDate(value, locale)`. It should combine Profile's locale handling with the `'N/A'` guard, and also check for an invalid date as CLAUDE.md asks (`isNaN(date.getTime())`). **Behavior change to confirm:** Backlog and Product would start showing Japanese dates in the `ja` locale. That's probably what you want, but it is a visible change.
**Effort / risk:** S.

### 6. Stock-status colors disagree (Medium · bug risk)
**Evidence:** The Inventory modal and the Inventory view map "Low Stock" to **danger (red)** (InventoryDetailModal.vue:155–160, Inventory.vue:178–186). The Product modal and the Dashboard map "Low Stock" to **warning (yellow)** (ProductDetailModal.vue:125–130, Dashboard.vue:598–602). The thresholds are also different: Inventory has three levels (≤ reorder point, ≤ 1.5×, above) and Dashboard has two (Dashboard.vue:517). So the same SKU can show a red badge on one page and a yellow one on another.
**Suggested change:** While building `DetailHeader`'s `tone`, add `client/src/utils/stockStatus.js` with one `getStockStatus(qty, reorderPoint)` → `{ key, tone }`, used by both modals and both views. **Decision for you:** which mapping is correct? The decision is about behavior, not code, so I won't pick one.
**Effort / risk:** S, but visible.

### 7. `currencySymbol` copied, and the modals don't convert amounts (Medium · bug risk)
**Evidence:** `currentCurrency.value === 'JPY' ? '¥' : '$'` appears in InventoryDetailModal.vue:113, CostDetailModal.vue:104 and ProductDetailModal.vue:94, plus views/Inventory.vue:101, Orders.vue:139 and Spending.vue:383. These copies only swap the symbol, so in JPY mode a $12.50 item shows as "¥12.50". `utils/currency.js` already has `formatCurrency` and `formatCurrencyWithDecimals`, which convert at 150 JPY/USD, and Dashboard.vue:262 uses them. So the Dashboard table and the Product modal opened from it show different numbers for the same product.
**Suggested change:** Use `formatCurrency` / `formatCurrencyWithDecimals` from `utils/currency.js` in the modals. Ideally the views should use them too, but that can be a separate change.
**Effort / risk:** S. This fixes a visible bug but changes the numbers shown in JPY mode, so call it out in the PR.

### 8. Four modals aren't translated (Low · i18n)
**Evidence:** Inventory, Cost, Backlog and Product hard-code their title, labels and "Close" (e.g. InventoryDetailModal.vue:7, 35–88, 99). Profile and Tasks use `t()`, and `common.close` already exists (locales/en.js:357).
**Suggested change:** BaseModal's default footer uses `t('common.close')`, so all six get a translated Close button for free. Translating titles and labels means adding keys to `en.js`/`ja.js`. That fits naturally with the migration, but it's optional.
**Effort / risk:** S per modal.

## Already in good shape
- All modals already use `Teleport to="body"` and the same `modal` transition name, so the base component can take that over directly.
- All `v-for` loops in the modals have stable keys (`TasksModal.vue:74` uses `task.id`). No deep watchers, and no leaked listeners or intervals.
- The public APIs (`isOpen` + one data prop + `close` emit; Tasks adds `add-task`/`delete-task`/`toggle-task`) are consistent. The consolidation can be done without touching any parent.
- TasksModal uses `setup()` while the others use `<script setup>`. That doesn't block anything, since BaseModal works from both, so I wouldn't rewrite it as part of this work.

## Proposed fix order
1. **BaseModal + Escape/ARIA (findings #1, #3, and #2 decided).** Create `components/base/BaseModal.vue` and migrate **CostDetailModal** first. It's the simplest and has no shared detail layout. Then migrate Backlog, Inventory, Product and Profile. Expected: about 650 lines of CSS removed.
2. **TasksModal onto BaseModal (#2).** Done separately because it's the only one whose look changes.
3. **Shared detail pieces (#4) + `utils/format.js` (#5).** Add `DetailHeader`, `StatCard`, `InfoGrid`/`InfoItem`, and migrate Inventory, Backlog, Product and Profile one at a time.
4. **Behavior fixes (#6, #7, #8).** Stock-status util, real currency formatting and i18n labels. Kept last and separate because these change what users see, so they should be reviewed as behavior changes rather than hidden inside a refactor.

For each set, I'd follow the repo rules: `.vue` edits go through the `vue-expert` subagent. There are no frontend unit tests, so verification is `npm run build` plus opening each modal at http://localhost:3000 with Playwright (Inventory row, Spending month, Dashboard product and backlog rows, profile menu, tasks). Checks: open, overlay-click close, Escape close, and JPY/ja switching.

**Two unrelated issues I noticed on the way, both outside this plan:**
- `ProductDetailModal.vue:55` and `:60` render `product.quantityOnHand` and `product.reorderPoint`, but the product objects built in Dashboard.vue:510–519 don't have those fields, so the modal shows "undefined units".
- Dashboard.vue:289 renders `<PurchaseOrderModal>`, but the component isn't imported or registered and no such file exists in `components/`, so Vue just logs a warning and renders nothing.

Which of these should I apply? I can do the whole fix order or stop after step N. I also need your answers on two decisions: should TasksModal adopt the standard look (#2), and is "Low Stock" red or yellow (#6)?
