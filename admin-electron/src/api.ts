import { TimeoutError, TtlCache, errorMessage, fetchWithTimeout, safeJsonParse } from './net'

export const API_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? 'http://127.0.0.1:8000'

const TIMEOUT_MS = 60_000 // студен старт в облака
const EXPORT_TIMEOUT_MS = 60_000
const cache = new TtlCache(15_000)

// Токенът живее САМО в паметта: никога не се записва на диска. Презареждане/затваряне = нов вход.
let token: string | null = null
export const session = {
  get: () => token,
  set: (t: string) => {
    cache.clear()
    token = t
  },
  clear: () => {
    cache.clear() // чужди данни не остават след изход
    token = null
  },
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

let onUnauthorized: () => void = () => {}
export const setUnauthorizedHandler = (fn: () => void) => {
  onUnauthorized = fn
}

async function request<T>(path: string, init: RequestInit, read: (res: Response) => Promise<T>, timeoutMs = TIMEOUT_MS): Promise<T> {
  const token = session.get()
  try {
    return await fetchWithTimeout(
      `${API_URL}${path}`,
      {
        ...init,
        headers: {
          ...(init.body && !(init.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}),
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
          ...init.headers,
        },
      },
      timeoutMs,
      async (res) => {
        if (!res.ok) {
          const message = errorMessage(res.status, await res.text(), res.headers.get('Retry-After'))
          if (res.status === 401 && token) onUnauthorized()
          throw new ApiError(res.status, message)
        }
        return read(res)
      },
    )
  } catch (e) {
    if (e instanceof ApiError) throw e
    if (e instanceof TimeoutError) throw new ApiError(0, `Сървърът не отговори навреме (${timeoutMs / 1000} s). Опитай пак.`)
    if (e instanceof SyntaxError) throw new ApiError(0, 'Сървърът върна неразбираем отговор.')
    throw new ApiError(0, `Няма връзка с бекенда (${API_URL}). Стартирай scripts\\start-backend.bat (или провери облачния адрес) и натисни „Обнови“.`)
  }
}

const json = async <T,>(res: Response) => safeJsonParse<T>(await res.text())

export const api = {
  get: <T,>(path: string): Promise<T> => cache.get(path, () => request<T>(path, {}, json)),
  send: async <T,>(method: 'POST' | 'PUT' | 'PATCH' | 'DELETE', path: string, body?: unknown): Promise<T> => {
    cache.clear()
    try {
      return await request<T>(path, { method, ...(body === undefined ? {} : { body: JSON.stringify(body) }) }, json)
    } finally {
      cache.clear()
    }
  },
  blob: (path: string): Promise<Blob> => request(path, {}, (res) => res.blob(), EXPORT_TIMEOUT_MS),
  /** „Обнови“ — следващите GET заявки отиват до сървъра. */
  invalidate: () => cache.clear(),
}

export interface Page<T> {
  items: T[]
  total: number
  page: number
  limit: number
  pages: number
  has_next: boolean
}

interface Session {
  access_token: string
  role: string
  profile: { display_name: string }
}
interface CodeSent {
  requires_verification: true
  resend_after_seconds: number
}

function accept(data: Session): string {
  if (data.role !== 'admin') throw new ApiError(403, 'Този акаунт няма администраторски права.')
  session.set(data.access_token)
  return data.profile.display_name
}

/** name === null означава: изпратен е код и трябва втора стъпка. */
export async function adminLogin(email: string, password: string): Promise<{ name: string | null; resendAfter: number }> {
  const data = await api.send<Session | CodeSent>('POST', '/api/auth/login', { email, password })
  if ('requires_verification' in data) return { name: null, resendAfter: data.resend_after_seconds }
  return { name: accept(data), resendAfter: 0 }
}

export const adminVerifyCode = async (email: string, code: string) =>
  accept(await api.send<Session>('POST', '/api/auth/verify-login', { email, code }))

export const adminResendCode = async (email: string) =>
  (await api.send<CodeSent>('POST', '/api/auth/resend-code', { email, purpose: 'login' })).resend_after_seconds

// Само пътища към снимки на нашия бекенд: публични (/uploads/) или частни (изискват токена).
export const publicPhotoUrl = (p: string | null) => (p && (p.startsWith('/uploads/') || p.startsWith('/api/media/')) ? `${API_URL}${p}` : null)
export const isPrivatePhoto = (p: string | null): p is string => !!p && p.startsWith('/api/scans/')
