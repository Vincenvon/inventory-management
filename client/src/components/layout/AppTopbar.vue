<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from '../../composables/useI18n'
import { useTheme } from '../../composables/useTheme'
import { buildNavItems, ICONS } from './navItems'
import LanguageSwitcher from '../LanguageSwitcher.vue'
import ProfileMenu from '../ProfileMenu.vue'

defineEmits(['open-drawer', 'show-profile-details', 'show-tasks'])

const { t } = useI18n()
const { theme, toggleTheme } = useTheme()
const route = useRoute()

// Breadcrumb page title comes from the same nav config as the sidebar.
const pageTitle = computed(() => {
  const item = buildNavItems(t).find(i => i.to === route.path)
  return item ? item.label() : ''
})
</script>

<template>
  <header class="topbar">
    <button class="icon-btn menu-btn" type="button" aria-label="Open navigation" @click="$emit('open-drawer')">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75"
           stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="ICONS.menu" /></svg>
    </button>

    <nav class="breadcrumb" aria-label="Breadcrumb">
      <span class="crumb-root">{{ t('nav.companyName') }}</span>
      <template v-if="pageTitle">
        <svg class="crumb-sep crumb-root" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18l6-6-6-6" /></svg>
        <span class="crumb-current" aria-current="page">{{ pageTitle }}</span>
      </template>
    </nav>

    <div class="topbar-spacer" />

    <LanguageSwitcher />
    <button
      class="icon-btn"
      type="button"
      :aria-label="theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'"
      :title="theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'"
      @click="toggleTheme"
    >
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75"
           stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path :d="theme === 'dark' ? ICONS.sun : ICONS.moon" />
      </svg>
    </button>
    <ProfileMenu
      @show-profile-details="$emit('show-profile-details')"
      @show-tasks="$emit('show-tasks')"
    />
  </header>
</template>

<style scoped>
.topbar {
  position: sticky;
  top: 0;
  /* Above the sidebar and filter bar; the profile/language dropdowns (z 1000) live inside it. */
  z-index: var(--z-topbar);
  height: var(--topbar-height);
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: 0 var(--space-6);
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
}

.topbar-spacer { flex: 1; }

.breadcrumb {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-size: var(--text-sm);
  min-width: 0;
  white-space: nowrap;
}
.crumb-root { color: var(--color-text-muted); }
.crumb-sep { color: var(--color-text-subtle); }
.crumb-current {
  color: var(--color-text);
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
}

.icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: var(--space-10);
  height: var(--space-10);
  flex-shrink: 0;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  color: var(--color-text-muted);
  cursor: pointer;
  transition: background var(--duration) var(--ease), color var(--duration) var(--ease);
}
.icon-btn:hover { background: var(--color-surface-sunken); color: var(--color-text); }
.icon-btn:focus-visible { outline: 2px solid var(--color-focus-ring); outline-offset: 2px; }

/* Hamburger only exists below 768px, where the sidebar becomes a drawer */
.menu-btn { display: none; }

@media (max-width: 767px) {
  .topbar { padding: 0 var(--space-4); gap: var(--space-2); }
  .menu-btn { display: inline-flex; }
  /* Keep only the page name; the company name is already in the drawer */
  .crumb-root { display: none; }
}
</style>
