<script setup>
import { computed } from 'vue'
import { useI18n } from '../../composables/useI18n'
import { buildNavItems, ICONS } from './navItems'

defineProps({
  collapsed: { type: Boolean, default: false },
  drawerOpen: { type: Boolean, default: false }
})
defineEmits(['toggle-collapse'])

const { t } = useI18n()
const navItems = computed(() => buildNavItems(t))
</script>

<template>
  <aside class="sidebar" :class="{ collapsed, open: drawerOpen }">
    <div class="sidebar-brand">
      <span class="brand-mark" aria-hidden="true">C</span>
      <div class="brand-text">
        <span class="brand-name">{{ t('nav.companyName') }}</span>
        <span class="brand-subtitle">{{ t('nav.subtitle') }}</span>
      </div>
    </div>

    <nav class="sidebar-nav" aria-label="Main">
      <!-- `/` uses exact matching: as a prefix it would match every route and always look active.
           Other items use the default prefix matching so future nested routes stay highlighted. -->
      <router-link
        v-for="item in navItems"
        :key="item.to"
        :to="item.to"
        class="nav-item"
        :exact-active-class="'is-active'"
        :active-class="item.to === '/' ? '' : 'is-active'"
        :title="collapsed ? item.label() : undefined"
        :aria-label="item.label()"
      >
        <span class="nav-icon" aria-hidden="true" v-html="item.icon" />
        <span class="nav-label">{{ item.label() }}</span>
      </router-link>
    </nav>

    <div class="sidebar-footer">
      <button
        class="collapse-btn"
        type="button"
        :aria-label="collapsed ? 'Expand sidebar' : 'Collapse sidebar'"
        :title="collapsed ? 'Expand sidebar' : 'Collapse sidebar'"
        :aria-expanded="!collapsed"
        @click="$emit('toggle-collapse')"
      >
        <svg class="collapse-icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path :d="ICONS.chevronLeft" />
        </svg>
        <span class="nav-label">{{ collapsed ? '' : 'Collapse' }}</span>
      </button>
    </div>
  </aside>
</template>

<style scoped>
.sidebar {
  position: sticky;
  top: 0;
  height: 100vh;
  z-index: var(--z-sidebar);
  display: flex;
  flex-direction: column;
  background: var(--color-sidebar-bg);
  border-right: 1px solid var(--color-border);
  padding: var(--space-4) var(--space-3);
  overflow: hidden;
}

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: var(--space-10);
  padding: 0 var(--space-2);
  flex-shrink: 0;
}

.brand-mark {
  width: 28px;
  height: 28px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--radius-md);
  background: var(--color-primary);
  color: var(--color-primary-contrast);
  font-weight: 700;
  font-size: var(--text-sm);
}

.brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.2;
}

.brand-name {
  font-size: var(--text-base);
  font-weight: 700;
  color: var(--color-text);
  letter-spacing: -0.025em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.brand-subtitle {
  font-size: var(--text-xs);
  color: var(--color-text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sidebar-nav {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  margin-top: var(--space-6);
  flex: 1;
}

.nav-item,
.collapse-btn {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: var(--space-10);
  padding: 0 var(--space-3);
  border-radius: var(--radius-md);
  color: var(--color-text-muted);
  text-decoration: none;
  font-family: inherit;
  font-size: var(--text-sm);
  font-weight: 500;
  white-space: nowrap;
  background: none;
  border: none;
  cursor: pointer;
  width: 100%;
  transition: background var(--duration) var(--ease), color var(--duration) var(--ease);
}

.nav-item:hover,
.collapse-btn:hover {
  background: var(--color-surface-muted);
  color: var(--color-text);
}

.nav-item.is-active {
  background: var(--color-primary-soft);
  color: var(--color-primary-text);
}

.nav-item:focus-visible,
.collapse-btn:focus-visible {
  outline: 2px solid var(--color-focus-ring);
  outline-offset: 2px;
}

.nav-icon {
  display: inline-flex;
  width: 20px;
  height: 20px;
  flex-shrink: 0;
}

.sidebar-footer {
  border-top: 1px solid var(--color-border);
  padding-top: var(--space-3);
}

.collapse-icon {
  flex-shrink: 0;
  transition: transform var(--duration) var(--ease);
}
.collapsed .collapse-icon { transform: rotate(180deg); }

/* Icon rail: desktop only. Labels are hidden with CSS (not v-show) so the mobile drawer,
   which ignores the collapsed state, can always show them. */
@media (min-width: 768px) {
  .sidebar.collapsed .nav-label,
  .sidebar.collapsed .brand-text { display: none; }
  .sidebar.collapsed .sidebar-brand { padding: 0; justify-content: center; }
  .sidebar.collapsed .nav-item,
  .sidebar.collapsed .collapse-btn { justify-content: center; padding: 0; }
}

@media (max-width: 767px) {
  /* Off-canvas drawer; sits above the topbar and its backdrop sits just below it. */
  .sidebar {
    position: fixed;
    inset: 0 auto 0 0;
    width: var(--sidebar-width);
    z-index: var(--z-drawer);
    transform: translateX(-100%);
    transition: transform var(--duration) var(--ease);
    box-shadow: none;
  }
  .sidebar.open {
    transform: translateX(0);
    box-shadow: var(--shadow-lg);
  }
  /* Collapse is a desktop-only concept */
  .sidebar-footer { display: none; }
}
</style>
