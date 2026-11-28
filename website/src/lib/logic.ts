// Чиста логика без React/Vite — тества се с `npm test`.

export const CONTACT_EMAIL = 'reuseai.project@gmail.com'

export interface Stats {
  items_scanned: number
  co2_saved_kg: number
  hub_ideas: number
}

/** Приема само трите очаквани числа; всичко друго означава „статистиката не е достъпна“. */
export function parseStats(data: unknown): Stats | null {
  if (typeof data !== 'object' || data === null) return null
  const { items_scanned, co2_saved_kg, hub_ideas } = data as Record<string, unknown>
  const ok = (n: unknown): n is number => typeof n === 'number' && Number.isFinite(n) && n >= 0
  return ok(items_scanned) && ok(co2_saved_kg) && ok(hub_ideas) ? { items_scanned, co2_saved_kg, hub_ideas } : null
}

export interface Application {
  full_name: string
  email: string
  city: string
  reason: string
  experience: string
}

export const LIMITS = { full_name: 80, email: 254, city: 80, reason: 1000, experience: 1000 } as const

/** Същите граници като на сървъра (той проверява отново). Без регулярни изрази. */
export function validateApplication(a: Application): string | null {
  const name = a.full_name.trim()
  if (name.length < 2) return 'Напиши името си (поне 2 знака).'
  if ([name, a.city].some((v) => v.includes('<') || v.includes('>'))) return 'Името и градът не може да съдържат < или >.'
  const email = a.email.trim()
  const at = email.indexOf('@')
  if (at < 1 || email.indexOf('.', at) < 0 || email.endsWith('.') || email.includes(' ')) return 'Провери имейл адреса.'
  if (a.city.trim().length === 1) return 'Градът е твърде кратък.'
  if (a.reason.trim().length < 10) return 'Разкажи защо искаш да станеш админ (поне 10 знака).'
  return null
}

/** Разбираемо българско съобщение за неуспешна заявка. status 0 = мрежа/таймаут. */
export function requestErrorText(status: number, retryAfter: string | null): string {
  if (status === 0) return 'Няма връзка със сървъра. Провери интернета и опитай пак.'
  if (status === 429) {
    const seconds = Number(retryAfter)
    const wait = Number.isFinite(seconds) && seconds > 0 ? ` Опитай след ${seconds < 120 ? `${seconds} сек.` : `${Math.ceil(seconds / 60)} мин.`}` : ''
    return `Твърде много опити.${wait}`
  }
  if (status === 400) return 'Невалиден или повреден линк.'
  if (status === 403) return 'Проверката „не съм робот“ не мина. Опитай пак.'
  if (status === 422) return 'Провери полетата — сървърът не прие някоя стойност.'
  return 'Сървърът не отговаря в момента. Опитай пак след малко.'
}

export interface ApkInfo {
  builtAt: string
  sizeBytes: number
  sha256: string
  apiUrl: string
}

/** Липсващ файл често връща index.html със статус 200 — не бива да се предлага като .apk. */
export function isApkResponse(status: number, contentType: string | null): boolean {
  return status === 200 && !(contentType ?? '').toLowerCase().includes('text/html')
}

export function parseApkInfo(data: unknown): ApkInfo | null {
  if (typeof data !== 'object' || data === null) return null
  const d = data as Record<string, unknown>
  return typeof d.builtAt === 'string' && typeof d.sizeBytes === 'number' && typeof d.sha256 === 'string' && typeof d.apiUrl === 'string'
    ? { builtAt: d.builtAt, sizeBytes: d.sizeBytes, sha256: d.sha256, apiUrl: d.apiUrl }
    : null
}

/** Билд, сочещ към адрес, който съществува само при разработка. */
export function isLocalOnlyApi(apiUrl: string): boolean {
  return ['10.0.2.2', '127.0.0.1', 'localhost', '.example'].some((part) => apiUrl.includes(part))
}

/** Официалният тестов ключ на Cloudflare (винаги минава) — само в режим за разработка. */
export const TURNSTILE_TEST_SITE_KEY = '1x00000000000000000000AA'
export function turnstileSiteKey(configured: string | undefined, dev: boolean): string | null {
  return configured?.trim() || (dev ? TURNSTILE_TEST_SITE_KEY : null)
}

export const formatBytes = (bytes: number) => `${(bytes / 1024 / 1024).toLocaleString('bg-BG', { maximumFractionDigits: 1 })} MB`
