You're right: they're copy-pasted. I read all six and haven't changed any code. Here's the plan.

## What's there

| Modal | Lines | Used in | Notes |
|---|---|---|---|
| `ProductDetailModal.vue` | 335 | Dashboard | header card + info grid |
| `BacklogDetailModal.vue` | 380 | Dashboard | header card + 2 summary cards + info grid |
| `InventoryDetailModal.vue` | 450 | Inventory | header card + 2 summary cards + info grid |
| `CostDetailModal.vue` | 384 | Spending | summary card + 4 cost rows |
| `ProfileDetailsModal.vue` | 280 | App.vue | avatar + info grid, uses i18n |
| `TasksModal.vue` | 621 | App.vue | form + list, Options API, no footer |

About 2,450 lines in total. Each file repeats the same frame:

- **Template:** `Teleport` > `Transition name="modal"` > overlay that closes on click > container with `@click.stop` > header (title and the same close-icon SVG) > body > footer with a single "Close" button.
- **Script:** an `isOpen` prop, `emit('close')`, and a `close()` wrapper. Three files also share the same `formatDate`, and three share the same `currencySymbol` computed.
- **CSS:** about 120 lines repeated in every file: `.modal-overlay`, `.modal-container`, `.modal-header/title/body/footer`, `.close-button`, `.btn-secondary` and the `modal-*` transition classes. Four of them also repeat a "detail header" block (64px gradient icon, name, monospace SKU, pill badge), an `.info-grid/.info-item/.info-label/.info-value` block and a `.summary-card` block.

So the duplication is mostly the frame and the CSS, not the content. Each modal's body is fairly specific to it.

## Problems that come with the duplication

Fixing these is the real payoff of consolidating:

1. **No accessibility in any of them.** There's no Escape-to-close, no `role="dialog"`/`aria-modal`, no `aria-label` on the icon-only close button, no focus management and no body scroll lock. Today you'd have to add all of that six times.
2. **They've already drifted apart.** `TasksModal` uses `z-index: 1000`; the others hard-code `2000`. `styles/tokens.css` already defines `--z-modal: 1000` and none of them use it. Widths are 600, 700 and 900px. `TasksModal` is Options API; the rest are `<script setup>`.
3. **Currency is wrong in yen.** Product, Inventory and Cost print `currencySymbol + value.toLocaleString()`. In JPY that puts a `¥` in front of the USD figure without converting it. `utils/currency.js` already has `formatCurrency` / `formatCurrencyWithDecimals`, which do the conversion; the modals should use them.
4. **i18n is inconsistent.** Profile and Tasks use `t()`. Product, Backlog, Inventory and Cost hard-code English labels and `'en-US'` dates.
5. **Smaller bugs found while reading:**
   - `InventoryDetailModal` shows the same `location` field twice ("Location" raw and "Warehouse" translated).
   - It hard-codes `#ef4444`/`#10b981` instead of status tokens.
   - `Dashboard.vue:289` renders `<PurchaseOrderModal>`, but that component isn't imported, isn't registered and isn't in the repo, so the "Create PO" / "View PO" buttons do nothing.

## The plan

### Step 1: `BaseModal.vue` (the frame)
A new `client/src/components/ui/BaseModal.vue` that holds the Teleport, Transition, overlay, container, header, scrollable body and footer, plus all the frame CSS (written once, using tokens).

- **Props:** `open` (boolean, used with `v-model:open` or `@close`), `title`, `size` (`'sm' | 'md' | 'lg'` = 600, 700 and 900px), `closeOnBackdrop` (default true).
- **Slots:** `header` (optional; defaults to the title plus the close button), the default slot for the body, and `footer` (defaults to a translated "Close" button; pass an empty slot to hide it, which Tasks needs).
- **Behaviour added once for every modal:** Escape closes it, `role="dialog"` + `aria-modal="true"` + `aria-labelledby` pointing at the title, `aria-label` on the close button, focus moves into the dialog on open and returns to the trigger on close, the body is scroll-locked while open, and `z-index: var(--z-modal)`.

The current pattern `v-if="isOpen && product"` should stay in the parent, e.g. `<BaseModal :open="isOpen && !!product">`, so detail modals still never render with a null record.

### Step 2: small pieces for the detail content
The four "detail" modals share more than the frame, so pull those parts out too. Keep them small; don't build a config-driven mega-component.

- **`DetailHeader.vue`:** icon slot, `tone` (`primary/danger/warning/success`, which sets the gradient), `title`, `subtitle` (SKU) and a badge slot. Used by Product, Backlog and Inventory.
- **`InfoGrid.vue` + `InfoItem.vue`:** `<InfoItem label="Category">{{ ... }}</InfoItem>`, with an optional `mono` flag for IDs and SKUs. Used by Product, Backlog, Inventory and Profile.
- **`SummaryCard.vue`:** `label`, `value`, optional `subtitle`, `tone`. Used by Backlog, Inventory and Cost.
- Move the `.badge` usage onto the global `.badge` already in `App.vue`, and drop the local `.stock-badge` / `.priority-badge` copies where they look the same.

### Step 3: shared helpers
- `utils/format.js`: `formatDate(value, locale)` with an invalid-date guard (CLAUDE.md "Common Issues" #2), replacing the three copies.
- Use `formatCurrency(amount, currentCurrency.value)` from `utils/currency.js` everywhere instead of the per-file `currencySymbol`. This fixes the JPY bug.
- Optional: a `stockStatus(item)` helper. Product maps a backend `stockLevel` string while Inventory derives status from `quantity_on_hand` vs `reorder_point`, so one shared helper keeps them from disagreeing.

### Step 4: migrate one modal at a time
Each step is its own small PR or commit and gets checked visually before the next one:

1. `ProductDetailModal` (simplest; proves out BaseModal, DetailHeader and InfoGrid)
2. `BacklogDetailModal` (adds SummaryCard)
3. `InventoryDetailModal` (also removes the duplicate Location/Warehouse row)
4. `CostDetailModal` (BaseModal + SummaryCard; the cost-breakdown rows stay local, but the four `get*Percentage` functions become one `percentOf(key)`)
5. `ProfileDetailsModal` (BaseModal + InfoGrid, `size="sm"`)
6. `TasksModal` (BaseModal with `size="lg"` and no footer; convert to `<script setup>` while there. It keeps its form and list CSS, which really is unique.)

The public API of each modal stays the same (`is-open`, the item prop, `@close`), so `Dashboard.vue`, `Inventory.vue`, `Spending.vue` and `App.vue` don't change during the migration. Renaming to `v-model:open` can be a separate follow-up.

### Step 5 (separate decision): the missing `PurchaseOrderModal`
Either build it on BaseModal (it would be the first modal with a real form footer: Cancel and Create) or remove the dead buttons and `showPOModal` state from Dashboard. This is a product decision, so I'd keep it out of the refactor PR.

### What I would *not* do
- **One generic `DetailModal` driven by a `fields` array.** The bodies differ enough (Cost's breakdown rows, Tasks' form, Profile's avatar) that a config schema would become harder to read than the six files are now. Composition (frame + slots + a few small blocks) handles the variation better.
- **A third-party modal library.** The frame is about 80 lines of our own code and already fits the design tokens.
- **Native `<dialog>`.** It's tempting, but it changes how backdrop clicks and transitions behave. It can be revisited inside BaseModal later without touching the callers.

## Expected outcome
- About 2,450 lines down to roughly 1,300–1,400 (most of the drop is the repeated frame and detail CSS).
- Accessibility (Escape, ARIA, focus, scroll lock) works in all six modals and in any future one.
- The z-index, widths, currency handling and date formatting match everywhere.

## How to verify each step
- Playwright against `http://localhost:3000`, for each modal: it opens from its trigger, shows the right data, and closes via the X, the backdrop, Escape and the footer button. Check light and dark theme, and USD vs JPY (the JPY values *will* change on purpose, since they're currently unconverted).
- Before/after screenshots at desktop and phone width.
- `npm run build` passes, with no Vue "unknown component" or prop warnings in the console.

## Open questions before starting
1. JPY: is fixing the conversion in the modals in scope, or should it be a separate bug-fix PR first? (I'd do it first, so the refactor PR has no visible changes apart from accessibility.)
2. Do you want the four hard-coded-English modals moved to `t()` as part of this, or later?
3. `PurchaseOrderModal`: build it or remove the buttons?

Once you sign off, Step 1 plus the Product migration would go to the `vue-expert` agent, per CLAUDE.md.
