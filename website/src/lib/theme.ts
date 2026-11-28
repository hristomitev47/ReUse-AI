// Чиста логика за светла („Дневен лен“) и тъмна („Нощен мъх“) тема.

export type ThemeMode = 'light' | 'dark'

export const THEME_STORAGE_KEY = 'reuse_theme'

export const THEME_COLORS: Record<ThemeMode, string> = {
  light: '#f9faf8',
  dark: '#111613',
}

export function parseTheme(raw: unknown): ThemeMode | null {
  return raw === 'light' || raw === 'dark' ? raw : null
}

export function resolveInitialTheme(
  saved: unknown,
  prefersDark: boolean,
): ThemeMode {
  const parsed = parseTheme(saved)
  if (parsed) return parsed
  return prefersDark ? 'dark' : 'light'
}

export function nextTheme(current: ThemeMode): ThemeMode {
  return current === 'dark' ? 'light' : 'dark'
}

export function loadSavedTheme(): ThemeMode {
  if (typeof window === 'undefined') return 'light'
  try {
    const saved = window.localStorage.getItem(THEME_STORAGE_KEY)
    const parsed = parseTheme(saved)
    if (parsed) return parsed
  } catch {
    // Игнорирай, ако localStorage не е достъпен.
  }
  const prefersDark =
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-color-scheme: dark)').matches
  return resolveInitialTheme(null, prefersDark)
}

export function applyThemeToDocument(theme: ThemeMode): void {
  if (typeof document === 'undefined') return
  const root = document.documentElement
  root.classList.toggle('dark', theme === 'dark')
  root.style.colorScheme = theme
  const meta = document.querySelector('meta[name="theme-color"]')
  if (meta) meta.setAttribute('content', THEME_COLORS[theme])
}

export function persistTheme(theme: ThemeMode): void {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme)
  } catch {
    // Игнорирай, ако localStorage не е достъпен.
  }
}
