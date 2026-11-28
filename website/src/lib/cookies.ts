// Чиста логика и браузърни помощници за управление на бисквитките (cookies).

export const COOKIE_CONSENT_NAME = 'reuse_cookie_consent'
export const COOKIE_CONSENT_VERSION = 1
export const COOKIE_MAX_AGE_SECONDS = 60 * 60 * 24 * 180 // 180 дни
export const SCREEN_PREFERENCE_KEY = 'reuse_preferred_screen'

export interface CookiePreferences {
  version: number
  essential: true
  functional: boolean
  analytics: boolean
  updatedAt: string
}

export function createCookiePreferences(
  options: { functional: boolean; analytics: boolean },
  now: Date = new Date(),
): CookiePreferences {
  return {
    version: COOKIE_CONSENT_VERSION,
    essential: true,
    functional: Boolean(options.functional),
    analytics: Boolean(options.analytics),
    updatedAt: now.toISOString(),
  }
}

export function acceptAllPreferences(now: Date = new Date()): CookiePreferences {
  return createCookiePreferences({ functional: true, analytics: true }, now)
}

export function essentialOnlyPreferences(now: Date = new Date()): CookiePreferences {
  return createCookiePreferences({ functional: false, analytics: false }, now)
}

export function serializeCookieConsent(prefs: CookiePreferences): string {
  return encodeURIComponent(
    JSON.stringify({
      version: COOKIE_CONSENT_VERSION,
      essential: true,
      functional: Boolean(prefs.functional),
      analytics: Boolean(prefs.analytics),
      updatedAt: prefs.updatedAt,
    }),
  )
}

export function parseCookieConsent(raw: string | null | undefined): CookiePreferences | null {
  if (!raw || typeof raw !== 'string') return null
  try {
    const decoded = raw.startsWith('%7B') || raw.includes('%22') ? decodeURIComponent(raw) : raw
    const data = JSON.parse(decoded) as Record<string, unknown>
    if (typeof data !== 'object' || data === null) return null
    if (data.version !== COOKIE_CONSENT_VERSION) return null
    if (typeof data.functional !== 'boolean' || typeof data.analytics !== 'boolean') return null
    if (typeof data.updatedAt !== 'string' || !data.updatedAt) return null
    return {
      version: COOKIE_CONSENT_VERSION,
      essential: true,
      functional: data.functional,
      analytics: data.analytics,
      updatedAt: data.updatedAt,
    }
  } catch {
    return null
  }
}

export function readCookieFromHeader(cookieHeader: string, name: string): string | null {
  if (!cookieHeader) return null
  const prefix = `${name}=`
  const parts = cookieHeader.split(';')
  for (const part of parts) {
    const trimmed = part.trim()
    if (trimmed.startsWith(prefix)) {
      return trimmed.slice(prefix.length)
    }
  }
  return null
}

export function buildSetCookieString(
  prefs: CookiePreferences,
  maxAgeSeconds: number = COOKIE_MAX_AGE_SECONDS,
): string {
  return `${COOKIE_CONSENT_NAME}=${serializeCookieConsent(prefs)}; Path=/; Max-Age=${maxAgeSeconds}; SameSite=Lax`
}

export function canUseFunctionalStorage(prefs: CookiePreferences | null): boolean {
  return Boolean(prefs?.functional)
}

export function loadSavedConsent(): CookiePreferences | null {
  if (typeof document === 'undefined') return null
  const fromCookie = parseCookieConsent(readCookieFromHeader(document.cookie, COOKIE_CONSENT_NAME))
  if (fromCookie) return fromCookie
  try {
    return parseCookieConsent(window.localStorage.getItem(COOKIE_CONSENT_NAME))
  } catch {
    return null
  }
}

export function persistConsent(prefs: CookiePreferences): void {
  if (typeof document !== 'undefined') {
    document.cookie = buildSetCookieString(prefs)
  }
  try {
    window.localStorage.setItem(COOKIE_CONSENT_NAME, JSON.stringify(prefs))
    if (!prefs.functional) {
      window.localStorage.removeItem(SCREEN_PREFERENCE_KEY)
    }
  } catch {
    // Игнорирай, ако браузърът блокира localStorage (напр. в поверителен режим).
  }
}
