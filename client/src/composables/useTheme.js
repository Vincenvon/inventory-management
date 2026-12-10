import { ref, watchEffect } from 'vue'

const STORAGE_KEY = 'theme'

// Storage can throw (private mode, blocked site data), so every access is guarded
// and the theme simply isn't remembered in that case.
function readStored() {
  try {
    const v = localStorage.getItem(STORAGE_KEY)
    return v === 'dark' || v === 'light' ? v : null
  } catch {
    return null
  }
}

const systemDark = typeof window !== 'undefined' &&
  !!window.matchMedia?.('(prefers-color-scheme: dark)').matches

// Module-level so every caller shares one theme state. Falls back to the OS preference.
const theme = ref(readStored() || (systemDark ? 'dark' : 'light'))

watchEffect(() => {
  document.documentElement.dataset.theme = theme.value
  try { localStorage.setItem(STORAGE_KEY, theme.value) } catch { /* not persisted */ }
})

export function useTheme() {
  const toggleTheme = () => { theme.value = theme.value === 'dark' ? 'light' : 'dark' }
  return { theme, toggleTheme }
}
