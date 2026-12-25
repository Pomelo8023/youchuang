import { ref, computed } from 'vue'

const THEME_MODES = ['system', 'light', 'dark'] as const
type ThemeMode = (typeof THEME_MODES)[number]

const THEME_ICON_PATHS: Record<ThemeMode, string> = {
  system: 'M8 4h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Zm-3 12h14',
  light: 'M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M18.4 5.6L17 7M7 17l-1.4 1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z',
  dark: 'M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8Z',
}

const THEME_LABELS: Record<ThemeMode, string> = {
  system: '已切换跟随系统',
  light: '已切换亮色主题',
  dark: '已切换暗色主题',
}

const storedMode = ref<ThemeMode>('system')

function themeResolved(mode: ThemeMode): 'dark' | 'light' {
  if (mode === 'system') {
    try {
      return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
    } catch {
      return 'dark'
    }
  }
  return mode
}

function themeStored(): ThemeMode {
  try {
    const v = localStorage.getItem('theme')
    if (v === 'light' || v === 'dark' || v === 'system') return v
  } catch {
    /* ignore */
  }
  return 'system'
}

function themeApply(mode: ThemeMode) {
  storedMode.value = mode
  try {
    localStorage.setItem('theme', mode)
  } catch {
    /* ignore */
  }
  const resolved = themeResolved(mode)
  document.documentElement.setAttribute('data-theme', resolved)

  // 更新主题色变量
  if (resolved === 'light') {
    document.documentElement.style.setProperty('--yc-bg', '#F5F5F7')
    document.documentElement.style.setProperty('--yc-card', '#FFFFFF')
    document.documentElement.style.setProperty('--yc-surface', '#F0F0F2')
    document.documentElement.style.setProperty('--yc-input-bg', '#E8E8EA')
    document.documentElement.style.setProperty('--yc-text-primary', '#1A1A1A')
    document.documentElement.style.setProperty('--yc-text-secondary', '#666666')
    document.documentElement.style.setProperty('--yc-text-tertiary', '#999999')
    document.documentElement.style.setProperty('--yc-border', 'rgba(0, 0, 0, 0.08)')
    document.documentElement.style.setProperty('--yc-glass', 'rgba(245, 245, 247, 0.7)')
  } else {
    document.documentElement.style.setProperty('--yc-bg', '#121212')
    document.documentElement.style.setProperty('--yc-card', '#1C1C1E')
    document.documentElement.style.setProperty('--yc-surface', '#242424')
    document.documentElement.style.setProperty('--yc-input-bg', '#2A2A2A')
    document.documentElement.style.setProperty('--yc-text-primary', '#E0E0E0')
    document.documentElement.style.setProperty('--yc-text-secondary', '#9CA3AF')
    document.documentElement.style.setProperty('--yc-text-tertiary', '#6B7280')
    document.documentElement.style.setProperty('--yc-border', 'rgba(255, 255, 255, 0.08)')
    document.documentElement.style.setProperty('--yc-glass', 'rgba(26, 26, 26, 0.5)')
  }
}

const themeIcon = computed(() => THEME_ICON_PATHS[storedMode.value])

const themeLabel = computed(() => THEME_LABELS[storedMode.value])

function cycleTheme() {
  const idx = THEME_MODES.indexOf(storedMode.value)
  const next = THEME_MODES[(idx + 1) % THEME_MODES.length]
  themeApply(next)
}

function initThemeListener() {
  // 初始加载
  const saved = themeStored()
  themeApply(saved)

  if (window.matchMedia) {
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
      if (storedMode.value === 'system') themeApply('system')
    })
  }
}

export function useTheme() {
  return {
    storedMode,
    themeIcon,
    themeLabel,
    themeResolved,
    themeStored,
    themeApply,
    cycleTheme,
    initThemeListener,
  }
}