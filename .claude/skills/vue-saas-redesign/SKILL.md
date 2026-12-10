---
name: vue-saas-redesign
description: Redesign an existing Vue 3 app's UI into a modern SaaS-style interface. It moves the top navigation into a collapsible left sidebar (a slide-out drawer on mobile), adds design tokens with CSS variables for spacing, color, radius and shadow, adds a light/dark theme, and polishes the whole app shell while keeping the app's own brand palette. Use this skill whenever someone wants to modernize, restyle or "make professional" a Vue 3 or Vite + Vue app. That includes swapping a top nav bar or tabs for a side nav, adding a sidebar layout, making spacing consistent, adding dark mode across the app, or making it look like a SaaS dashboard (Linear, Vercel, Stripe style), even if they don't say "redesign". Not for a single component tweak, React or Angular apps, or building a new app from scratch.
---

# Vue 3 SaaS redesign

Turn an existing Vue 3 app into a polished SaaS-style interface. The app gets these things:
- A left sidebar for navigation, which can collapse to icons only.
- A slim top bar for page-level utilities.
- One set of design tokens that every style uses.
- A light theme and a dark theme.

The goal is a redesign of the *shell and visual system*, not a rewrite of the app. Routes, data loading, i18n, emitted events and business logic should behave exactly as before. A redesign that looks great but breaks a filter or a modal is a failure, so preserving behavior comes before visual ambition.

## Workflow

### 1. Survey before touching anything

Read enough to answer these questions. Write the answers down briefly, because they drive every later step.

- **Shell:** Which component renders the nav? It is usually `App.vue` or a `layouts/` component. What sits in the header besides the links: logo, language switcher, profile menu, search, a global filter bar?
- **Navigation items:** Where do they come from: hard-coded `<router-link>`s, a nav config array, or the router's `routes`? Record each item's label expression exactly, such as `t('nav.orders')` or a literal string. Labels must keep using the same i18n keys.
- **Routes:** Find the router file, usually `main.js` or `router/index.js`. Some routes may not be in the nav. Don't add them, but mention them in the report.
- **Styles:** Where do the global styles live: an unscoped `<style>` in App.vue, or `main.css` / `style.css`? Count the hard-coded colors with `grep -rhoE "#[0-9a-fA-F]{3,8}\b" src | sort | uniq -c | sort -rn`. The most frequent ones *are* the brand palette: primary, text, muted, border, surface, background, status colors.
- **Overlays:** Find modals, dropdowns and toasts. Note their `z-index` and whether they `Teleport` to body. The new sidebar must not cover them.
- **Constraints:** Read the project's CLAUDE.md or contributing notes and follow them. Typical examples: delegating .vue work to a specific agent, no emojis, how v-for keys are chosen, a required component style. Check `package.json` too. Don't add dependencies (icon packs, UI kits, Tailwind) unless the user asks. Inline SVG icons are enough and keep the change self-contained.

### 2. Create the design tokens

Create `src/styles/tokens.css`, or follow the project's existing styles folder, and import it once from the entry file (`main.js` / `main.ts`) before other styles. **Derive the light theme from the palette you found in the survey.** The user's brand colors stay, and only the system around them becomes consistent. Then build the dark theme by mapping each role to a dark equivalent, not by inverting colors.

Use `references/tokens-and-shell.md` for the token set, the theme switching snippet and the shell markup. Copy it and adapt the values.

Token principles, and why they matter:
- **Name tokens by role, not by value.** Use `--color-text-muted`, not `--slate-500`. Dark mode only works if components ask for a role.
- **Use a 4px spacing scale:** `--space-1` = 4px up to `--space-12` = 48px. "Consistent spacing" in practice means every margin, padding and gap uses this scale. Odd values like 0.625rem or 1.25rem are what make an app feel slightly off.
- **Keep the sets small:** about 3 radii, 3 shadows and one type scale. More options bring the inconsistency back.

### 3. Build the shell

Replace the top nav with this layout:

```
.app-shell (CSS grid: sidebar | main)
├── AppSidebar   brand, nav sections, footer (collapse toggle, maybe theme toggle)
└── .app-main
    ├── AppTopbar  mobile menu button, page title or breadcrumb, header utilities
    ├── (global bars that sat under the old header, e.g. a filter bar)
    └── <main> <router-view/> </main>
```

Put the sidebar in its own component (`components/layout/AppSidebar.vue`), and the top bar too if it has real content. Drive the nav from a single array of items `{ to, labelKey or label, icon }` instead of repeated `<router-link>`s. That makes adding a page a one-line change. Keep each label expression exactly as it was, even an untranslated literal: changing it is out of scope.

Sidebar behavior:
- **Expanded / collapsed** on desktop: about 240px and about 64px. When collapsed, show only icons. Each link keeps an `aria-label` and a `title` so it still has a name.
  - Store the collapsed state in `localStorage`. Wrap the read and write in try/catch, because storage can throw in private mode.
  - Animate `grid-template-columns` or the width, and respect `prefers-reduced-motion`.
- **Mobile** (below 768px): the sidebar becomes an off-canvas drawer. Open it with a menu button in the top bar, and show a backdrop behind it. Close it on route change, on a backdrop click and on Escape.
- **Active state:** use `router-link`'s `exact-active-class` / `active-class`, or `aria-current="page"`, which Vue Router sets for you. Give the root route `/` exact matching, or it will look active everywhere.
- **Icons:** inline SVG, 20px, `stroke="currentColor"` so they follow the theme. Pick a plain metaphor for each page: grid for overview, box for inventory, receipt for orders, chart for reports. Don't use emoji: they don't theme and look unprofessional.
- **Layering:** order the layers as sidebar < top bar < drawer backdrop < modals. Check the z-indexes you recorded in step 1.

Theme: add a small composable (`useTheme`) that does the following:
- Sets `data-theme` on `<html>`.
- Defaults to the system preference.
- Saves the user's choice, again inside try/catch.
- Is exposed through a toggle button in the top bar or the sidebar footer, with an `aria-label`.

### 4. Move existing styles onto the tokens

This step is what makes the whole app feel redesigned and not just the nav, and it is what makes dark mode work inside pages. Work through it in this order:

1. **Global styles:** body, page headers, cards, tables, badges, buttons, form controls. Replace raw colors and spacing with `var(--…)`. Add focus styles with `:focus-visible` and `var(--color-focus-ring)`.
2. **Shared components:** filter bars, modals, menus.
3. **Views:** scoped styles. Replace colors and spacing that are clearly role-based, such as text, borders, surfaces and card padding.

Leave colors that carry *meaning* in data visualizations alone: chart series and per-category colors. Converting them doesn't help, and it risks breaking legends. Status colors (success, warning, danger, info) should become tokens with light and dark variants.

Keep existing class names that views depend on (`.card`, `.badge`, `.stat-card`, …). Restyle them instead of renaming them. That way views don't need template changes.

### 5. Verify

Do all of these before reporting. The ones that need a running app are the easiest to skip and the ones that catch the most problems.

1. **Build:** run `npm run build` (or `vite build`). It must pass.
2. **Every route:** open each route if you can run the app and have browser tools, for example Playwright. Check that it renders with no console errors and that data still loads.
3. **Four states:** check light expanded, dark expanded, desktop collapsed, and mobile at 375px wide with the drawer open. Take screenshots when you have browser tools.
4. **Behaviors:** a global filter still filters, a modal still opens above the sidebar, and the language switcher and other header utilities still work.
5. **Leftover colors:** grep for hard-coded hex colors in the files you touched. Any that remain should be on purpose, such as chart colors.

If you can't run the app, say so plainly in the report. Don't claim visual checks you didn't do.

### 6. Report

End with a short summary for the user:
- **Files:** new files and changed files.
- **Design system:** the palette you kept, the token file's location, and how to add a nav item.
- **What was verified and how:** build, routes, screenshots.
- **What was not verified.**
- **Follow-ups:** anything you deliberately left out of scope, such as chart colors not themed or a route that isn't in the nav.
