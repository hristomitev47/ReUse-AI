// Чиста мрежова логика (без Vite/React), за да се тества с `npm test`.

const BLOCKED_KEYS = new Set(['__proto__', 'constructor', 'prototype'])

/** JSON.parse, който изхвърля ключове, способни да замърсят прототип. */
export function safeJsonParse<T>(text: string): T {
  return JSON.parse(text, (key, value) => (BLOCKED_KEYS.has(key) ? undefined : value)) as T
}

export class TimeoutError extends Error {}

/** fetch + прочитане на тялото под общ краен срок (AbortController). */
export async function fetchWithTimeout<T>(
  url: string,
  init: RequestInit,
  timeoutMs: number,
  read: (res: Response) => Promise<T>,
  fetchImpl: typeof fetch = fetch,
): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    return await read(await fetchImpl(url, { ...init, signal: controller.signal }))
  } catch (e) {
    if (controller.signal.aborted) throw new TimeoutError('timeout')
    throw e
  } finally {
    clearTimeout(timer)
  }
}

/** Кеш в паметта за повтарящи се GET заявки. Всеки запис го изчиства изцяло. */
export class TtlCache {
  private entries = new Map<string, { until: number; value: Promise<unknown> }>()
  private ttlMs: number
  private now: () => number

  constructor(ttlMs: number, now: () => number = Date.now) {
    this.ttlMs = ttlMs
    this.now = now
  }

  get<T>(key: string, load: () => Promise<T>): Promise<T> {
    const hit = this.entries.get(key)
    if (hit && hit.until > this.now()) return hit.value as Promise<T>
    const value = load() // паралелни заявки за същия ключ споделят един promise
    const entry = { until: this.now() + this.ttlMs, value }
    this.entries.set(key, entry)
    value.catch(() => {
      if (this.entries.get(key) === entry) this.entries.delete(key) // грешките не се кешират
    })
    return value
  }

  clear() {
    this.entries.clear()
  }
}

/** Готово за показване съобщение от отговор с грешка. */
export function errorMessage(status: number, bodyText: string, retryAfter: string | null): string {
  let message = `Грешка ${status}`
  try {
    const body = safeJsonParse<{ detail?: unknown; errors?: { field?: string; message?: string }[] }>(bodyText)
    const detail = body.detail
    if (typeof detail === 'string') message = detail
    else if (detail && typeof (detail as { message?: unknown }).message === 'string') message = (detail as { message: string }).message
    if (Array.isArray(body.errors) && body.errors.length) {
      message += ' ' + body.errors.map((e) => `${e.field ?? ''}: ${e.message ?? ''}`).join('; ')
    }
  } catch {
    /* празно или не-JSON тяло */
  }
  const seconds = Number(retryAfter)
  if (status === 429 && Number.isFinite(seconds) && seconds > 0) message += ` (опитай след ${seconds} s)`
  return message
}
