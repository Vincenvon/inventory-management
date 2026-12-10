# Tokens and shell reference

These are starting points: copy them, then adapt them. Replace each hex value with the matching color from the app's own palette, which you found in the survey. The values shown are a neutral slate and blue fallback.

## Contents
1. tokens.css
2. useTheme composable
3. App shell (App.vue)
4. AppSidebar.vue
5. Inline icon set

---

## 1. tokens.css

```css
:root {
  /* Spacing: 4px scale. Use only these values for margin, padding and gap. */
  --space-1: 4px;  --space-2: 8px;  --space-3: 12px; --space-4: 16px;
  --space-5: 20px; --space-6: 24px; --space-8: 32px; --space-10: 40px; --space-12: 48px;

  /* Radius, shadow and motion */
  --radius-sm: 6px; --radius-md: 8px; --radius-lg: 12px;
  --shadow-sm: 0 1px 2px rgb(15 23 42 / 0.05);
  --shadow-md: 0 4px 12px rgb(15 23 42 / 0.08);
  --shadow-lg: 0 12px 32px rgb(15 23 42 / 0.16);
  --ease: cubic-bezier(0.2, 0, 0, 1);
  --duration: 180ms;

  /* Type */
  --font-sans: 'Inter', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;
  --text-xs: 0.75rem; --text-sm: 0.875rem; --text-base: 0.9375rem;
  --text-lg: 1.125rem; --text-xl: 1.375rem; --text-2xl: 1.75rem;

  /* Layout */
  --sidebar-width: 240px;
  --sidebar-width-collapsed: 64px;
  --topbar-height: 56px;
  --content-max-width: 1440px;

  /* Layers: sidebar < topbar < drawer < modal */
  --z-sidebar: 40; --z-topbar: 50; --z-drawer: 60; --z-modal: 1000;

  /* Color roles (light). Replace these with the app's own palette. */
  --color-bg: #f8fafc;
  --color-surface: #ffffff;
  --color-surface-muted: #f1f5f9;
  --color-sidebar-bg: #ffffff;
  --color-border: #e2e8f0;
  --color-text: #0f172a;
  --color-text-muted: #64748b;
  --color-primary: #2563eb;
  --color-primary-soft: #eff6ff;
  --color-primary-contrast: #ffffff;
  --color-focus-ring: rgb(37 99 235 / 0.45);
  --color-success: #16a34a; --color-success-soft: #dcfce7;
  --color-warning: #ca8a04; --color-warning-soft: #fef9c3;
  --color-danger:  #dc2626; --color-danger-soft:  #fee2e2;
  --color-info:    #2563eb; --color-info-soft:    #dbeafe;
  color-scheme: light;
}

/* Dark theme: map each role to a dark equivalent rather than inverting colors. */
:root[data-theme='dark'] {
  --color-bg: #0b1120;
  --color-surface: #111827;
  --color-surface-muted: #1e293b;
  --color-sidebar-bg: #0f172a;
  --color-border: #1f2937;
  --color-text: #e2e8f0;
  --color-text-muted: #94a3b8;
  --color-primary: #60a5fa;
  --color-primary-soft: rgb(96 165 250 / 0.14);
  --color-primary-contrast: #0b1120;
  --color-focus-ring: rgb(96 165 250 / 0.5);
  --color-success: #4ade80; --color-success-soft: rgb(74 222 128 / 0.14);
  --color-warning: #facc15; --color-warning-soft: rgb(250 204 21 / 0.14);
  --color-danger:  #f87171; --color-danger-soft:  rgb(248 113 113 / 0.14);
  --color-info:    #60a5fa; --color-info-soft:    rgb(96 165 250 / 0.14);
  --shadow-sm: 0 1px 2px rgb(0 0 0 / 0.4);
  --shadow-md: 0 4px 12px rgb(0 0 0 / 0.5);
  --shadow-lg: 0 12px 32px rgb(0 0 0 / 0.6);
  color-scheme: dark;
}

@media (prefers-reduced-motion: reduce) {
  :root { --duration: 0ms; }
}
```

## 2. useTheme composable

```js
// composables/useTheme.js
import { ref, watchEffect } from 'vue'

const STORAGE_KEY = 'theme'

// Storage can throw (private mode, blocked site data), so every access is guarded.
function readStored() {
  try { return localStorage.getItem(STORAGE_KEY) } catch { return null }
}

const systemDark = typeof window !== 'undefined' &&
  window.matchMedia?.('(prefers-color-scheme: dark)').matches

// Module-level so every caller shares one theme state.
const theme = ref(readStored() || (systemDark ? 'dark' : 'light'))

watchEffect(() => {
  document.documentElement.dataset.theme = theme.value
  try { localStorage.setItem(STORAGE_KEY, theme.value) } catch { /* not persisted */ }
})

export function useTheme() {
  const toggleTheme = () => { theme.value = theme.value === 'dark' ? 'light' : 'dark' }
  return { theme, toggleTheme }
}
```

To avoid a flash of the light theme on load, you can add a one-line inline script in `index.html` that sets `data-theme` before the app mounts.

## 3. App shell (App.vue)

```vue
<template>
  <div class="app-shell" :class="{ 'is-collapsed': collapsed, 'drawer-open': drawerOpen }">
    <AppSidebar
      :collapsed="collapsed"
      :drawer-open="drawerOpen"
      @toggle-collapse="collapsed = !collapsed"
      @close-drawer="drawerOpen = false"
    />
    <div class="drawer-backdrop" v-if="drawerOpen" @click="drawerOpen = false" />
    <div class="app-main">
      <header class="topbar">
        <button class="icon-btn menu-btn" :aria-label="'Open navigation'" @click="drawerOpen = true">
          <!-- menu icon -->
        </button>
        <div class="topbar-spacer" />
        <!-- header utilities moved from the old nav: language switcher, theme toggle, profile menu -->
      </header>
      <!-- global bars that used to sit under the header, e.g. <FilterBar /> -->
      <main class="content"><router-view /></main>
    </div>
    <!-- modals unchanged -->
  </div>
</template>
```

```css
.app-shell {
  display: grid;
  grid-template-columns: var(--sidebar-width) minmax(0, 1fr);
  min-height: 100vh;
  transition: grid-template-columns var(--duration) var(--ease);
}
.app-shell.is-collapsed { grid-template-columns: var(--sidebar-width-collapsed) minmax(0, 1fr); }
.app-main { display: flex; flex-direction: column; min-width: 0; }
.topbar {
  position: sticky; top: 0; z-index: var(--z-topbar);
  height: var(--topbar-height);
  display: flex; align-items: center; gap: var(--space-3);
  padding: 0 var(--space-6);
  background: var(--color-surface); border-bottom: 1px solid var(--color-border);
}
.topbar-spacer { flex: 1; }
.content {
  width: 100%; max-width: var(--content-max-width);
  margin: 0 auto; padding: var(--space-6) var(--space-8);
}
.menu-btn { display: none; }

@media (max-width: 767px) {
  .app-shell, .app-shell.is-collapsed { grid-template-columns: minmax(0, 1fr); }
  .menu-btn { display: inline-flex; }
  .content { padding: var(--space-4); }
  .drawer-backdrop {
    position: fixed; inset: 0; z-index: calc(var(--z-drawer) - 1);
    background: rgb(15 23 42 / 0.45);
  }
}
```

Keep `collapsed` in localStorage with try/catch. Close the drawer on route change with `watch(() => route.fullPath, () => { drawerOpen.value = false })`, and on Escape with a keydown listener.

## 4. AppSidebar.vue

```vue
<template>
  <aside class="sidebar" :class="{ collapsed, open: drawerOpen }">
    <div class="sidebar-brand">
      <span class="brand-mark" aria-hidden="true">A</span>
      <span class="brand-name" v-show="!collapsed">{{ t('nav.companyName') }}</span>
    </div>
    <nav class="sidebar-nav" aria-label="Main">
      <router-link
        v-for="item in navItems"
        :key="item.to"
        :to="item.to"
        class="nav-item"
        :exact-active-class="'is-active'"
        :active-class="item.to === '/' ? '' : 'is-active'"
        :title="collapsed ? item.label() : undefined"
        :aria-label="collapsed ? item.label() : undefined"
      >
        <span class="nav-icon" v-html="item.icon" aria-hidden="true" />
        <span class="nav-label" v-show="!collapsed">{{ item.label() }}</span>
      </router-link>
    </nav>
    <div class="sidebar-footer">
      <button class="icon-btn collapse-btn" @click="$emit('toggle-collapse')"
              :aria-label="collapsed ? 'Expand sidebar' : 'Collapse sidebar'"
              :aria-expanded="!collapsed">
        <!-- chevron icon, rotated when collapsed -->
      </button>
    </div>
  </aside>
</template>
```

Give each `label` as a function, for example `() => t('nav.orders')`, so that it re-evaluates when the locale changes.

```css
.sidebar {
  position: sticky; top: 0; height: 100vh; z-index: var(--z-sidebar);
  display: flex; flex-direction: column;
  background: var(--color-sidebar-bg); border-right: 1px solid var(--color-border);
  padding: var(--space-4) var(--space-3);
  overflow: hidden;
}
.sidebar-nav { display: flex; flex-direction: column; gap: var(--space-1); margin-top: var(--space-6); flex: 1; }
.nav-item {
  display: flex; align-items: center; gap: var(--space-3);
  height: 40px; padding: 0 var(--space-3);
  border-radius: var(--radius-md);
  color: var(--color-text-muted); text-decoration: none;
  font-size: var(--text-sm); font-weight: 500; white-space: nowrap;
  transition: background var(--duration) var(--ease), color var(--duration) var(--ease);
}
.nav-item:hover { background: var(--color-surface-muted); color: var(--color-text); }
.nav-item.is-active { background: var(--color-primary-soft); color: var(--color-primary); }
.nav-item:focus-visible { outline: 2px solid var(--color-focus-ring); outline-offset: 2px; }
.nav-icon { display: inline-flex; width: 20px; height: 20px; flex-shrink: 0; }

@media (max-width: 767px) {
  .sidebar {
    position: fixed; inset: 0 auto 0 0; width: var(--sidebar-width);
    z-index: var(--z-drawer);
    transform: translateX(-100%);
    transition: transform var(--duration) var(--ease);
    box-shadow: var(--shadow-lg);
  }
  .sidebar.open { transform: translateX(0); }
  /* On mobile the drawer always shows labels, whatever the desktop collapsed state is */
  .sidebar.collapsed .nav-label, .sidebar.collapsed .brand-name { display: inline !important; }
  .collapse-btn { display: none; }
}
```

## 5. Inline icon set

All icons are 24×24 viewBox, `fill="none"`, `stroke="currentColor"`, `stroke-width="1.75"`, `stroke-linecap="round"`, `stroke-linejoin="round"`. Wrap each path in `<svg width="20" height="20" viewBox="0 0 24 24" …>`.

| Meaning | Path data |
|---|---|
| Overview / dashboard | `M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z` |
| Inventory / box | `M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v8` |
| Orders / receipt | `M6 2h12v20l-3-2-3 2-3-2-3 2zM9 7h6M9 11h6M9 15h4` |
| Finance / wallet | `M3 7h18v12H3zM3 7l3-4h12l3 4M16 13h2` |
| Forecast / trend | `M3 17l6-6 4 4 8-8M15 7h6v6` |
| Restock / cart | `M3 4h2l2.4 11h11L21 7H6.2M9 20h.01M18 20h.01` |
| Reports / bar chart | `M4 20V10M10 20V4M16 20v-7M22 20H2` |
| Settings / cog | `M12 15a3 3 0 100-6 3 3 0 000 6zM19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z` |
| Menu | `M4 6h16M4 12h16M4 18h16` |
| Chevron left | `M15 18l-6-6 6-6` |
| Sun | `M12 17a5 5 0 100-10 5 5 0 000 10zM12 1v2M12 21v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M1 12h2M21 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4` |
| Moon | `M21 12.8A9 9 0 1111.2 3a7 7 0 009.8 9.8z` |
