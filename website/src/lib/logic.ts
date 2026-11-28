// Чиста логика без React/Vite — тества се с `npx --yes tsx --test tests/logic.test.ts`.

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
  return ok(items_scanned) && ok(co2_saved_kg) && ok(hub_ideas)
    ? { items_scanned, co2_saved_kg, hub_ideas }
    : null
}

export interface Application {
  full_name: string
  email: string
  phone: string
  city: string
  reason: string
  experience: string
}

export const LIMITS = {
  full_name: 80,
  email: 254,
  phone: 30,
  city: 80,
  reason: 1000,
  experience: 1000,
} as const

/** Проверява телефонен номер (празната стойност е валидна, защото полето е по желание). */
export function validatePhone(raw: string): string | null {
  const phone = raw.trim()
  if (!phone) return null

  const allowed = '0123456789 +-()'
  let digits = 0
  for (let i = 0; i < phone.length; i += 1) {
    const ch = phone[i]
    if (!allowed.includes(ch)) return 'Провери телефонния номер (напр. +359 888 123 456).'
    if (ch === '+' && i !== 0) return 'Провери телефонния номер (напр. +359 888 123 456).'
    if (ch >= '0' && ch <= '9') digits += 1
  }

  if (digits < 7 || digits > 15) {
    return 'Провери телефонния номер (напр. +359 888 123 456).'
  }
  return null
}

/** Същите граници като на сървъра (той проверява отново). Без регулярни изрази. */
export function validateApplication(a: Application): string | null {
  const name = a.full_name.trim()
  if (name.length < 2) return 'Напиши името си (поне 2 знака).'
  if ([name, a.city].some((v) => v.includes('<') || v.includes('>'))) {
    return 'Името и градът не може да съдържат < или >.'
  }
  const email = a.email.trim()
  const at = email.indexOf('@')
  if (at < 1 || email.indexOf('.', at) < 0 || email.endsWith('.') || email.includes(' ')) {
    return 'Провери имейл адреса.'
  }
  const phoneError = validatePhone(a.phone)
  if (phoneError) return phoneError
  if (a.city.trim().length === 1) return 'Градът е твърде кратък.'
  if (a.reason.trim().length < 10) return 'Разкажи защо искаш да станеш админ (поне 10 знака).'
  return null
}

/** Разбираемо българско съобщение за неуспешна заявка. status 0 = мрежа/таймаут. */
export function requestErrorText(status: number, retryAfter: string | null): string {
  if (status === 0) return 'Няма връзка със сървъра. Провери интернета и опитай пак.'
  if (status === 429) {
    const seconds = Number(retryAfter)
    const wait =
      Number.isFinite(seconds) && seconds > 0
        ? ` Опитай след ${seconds < 120 ? `${seconds} сек.` : `${Math.ceil(seconds / 60)} мин.`}`
        : ''
    return `Твърде много опити.${wait}`
  }
  if (status === 400) return 'Невалиден или повреден линк.'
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
  return typeof d.builtAt === 'string' &&
    typeof d.sizeBytes === 'number' &&
    typeof d.sha256 === 'string' &&
    typeof d.apiUrl === 'string'
    ? { builtAt: d.builtAt, sizeBytes: d.sizeBytes, sha256: d.sha256, apiUrl: d.apiUrl }
    : null
}

/** Билд, сочещ към адрес, който съществува само при разработка. */
export function isLocalOnlyApi(apiUrl: string): boolean {
  return ['10.0.2.2', '127.0.0.1', 'localhost', '.example'].some((part) => apiUrl.includes(part))
}

export const formatBytes = (bytes: number) =>
  `${(bytes / 1024 / 1024).toLocaleString('bg-BG', { maximumFractionDigits: 1 })} MB`

/** Дял на рециклираните битови отпадъци в проценти, закръглен до 1 знак. */
export function calculateSharePercent(part: number, total: number): number {
  if (!Number.isFinite(part) || !Number.isFinite(total) || total <= 0 || part < 0) return 0
  return Math.round((part / total) * 1000) / 10
}

/** Форматира числа по български стандарт с интервал за хиляди (вкл. 4-цифрени). */
export function formatBgNumber(value: number): string {
  const formatted = value.toLocaleString('bg-BG', { maximumFractionDigits: 1 })
  const [intPart, decPart] = formatted.split(',')
  const digits = intPart.replace(/\s/g, '')
  const grouped = digits.replace(/\B(?=(\d{3})+(?!\d))/g, '\u00A0')
  return decPart !== undefined ? `${grouped},${decPart}` : grouped
}
