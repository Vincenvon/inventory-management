// Single source of truth for sidebar links and breadcrumb titles.
// To add a page: add its route in main.js, then one line here.
// `label` is a function so it re-evaluates when the locale changes.
const svg = (d) =>
  `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg>`

export const ICONS = {
  menu: 'M4 6h16M4 12h16M4 18h16',
  chevronLeft: 'M15 18l-6-6 6-6',
  sun: 'M12 17a5 5 0 100-10 5 5 0 000 10zM12 1v2M12 21v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M1 12h2M21 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4',
  moon: 'M21 12.8A9 9 0 1111.2 3a7 7 0 009.8 9.8z'
}

export const iconSvg = svg

export function buildNavItems(t) {
  return [
    { to: '/', label: () => t('nav.overview'), icon: svg('M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z') },
    { to: '/inventory', label: () => t('nav.inventory'), icon: svg('M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v8') },
    { to: '/orders', label: () => t('nav.orders'), icon: svg('M6 2h12v20l-3-2-3 2-3-2-3 2zM9 7h6M9 11h6M9 15h4') },
    { to: '/spending', label: () => t('nav.finance'), icon: svg('M3 7h18v12H3zM3 7l3-4h12l3 4M16 13h2') },
    { to: '/demand', label: () => t('nav.demandForecast'), icon: svg('M3 17l6-6 4 4 8-8M15 7h6v6') },
    { to: '/restocking', label: () => t('nav.restocking'), icon: svg('M3 4h2l2.4 11h11L21 7H6.2M9 20h.01M18 20h.01') },
    // Literal label on purpose: it was never translated in the original nav.
    { to: '/reports', label: () => 'Reports', icon: svg('M4 20V10M10 20V4M16 20v-7M22 20H2') }
  ]
}
