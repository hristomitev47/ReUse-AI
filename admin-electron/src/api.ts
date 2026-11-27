export const API_URL = (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://127.0.0.1:8000'

const KEY = 'reuseai_admin_token'

// sessionStorage: токенът живее само докато прозорецът е отворен и не се пази на диска.
export const session = {
  get: () => sessionStorage.getItem(KEY),
  set: (t: string) => sessionStorage.setItem(KEY, t),
  clear: () => sessionStorage.removeItem(KEY),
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

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const token = session.get()
  let res: Response
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        ...(init.body && !(init.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...init.headers,
      },
    })
  } catch {
    throw new ApiError(0, `Няма връзка с бекенда (${API_URL}). Стартирай start-backend.bat и натисни „Обнови“.`)
  }
  if (!res.ok) {
    let msg = `Грешка ${res.status}`
    try {
      const j = await res.json()
      msg = typeof j.detail === 'string' ? j.detail : (j.detail?.message ?? msg)
    } catch {
      /* празно тяло */
    }
    if (res.status === 401 && token) onUnauthorized()
    throw new ApiError(res.status, msg)
  }
  return res
}

export const api = {
  get: async <T,>(path: string): Promise<T> => (await request(path)).json(),
  send: async <T,>(method: 'POST' | 'PUT' | 'PATCH', path: string, body: unknown): Promise<T> =>
    (await request(path, { method, body: JSON.stringify(body) })).json(),
  blob: async (path: string): Promise<Blob> => (await request(path)).blob(),
}

export async function adminLogin(email: string, password: string) {
  const data = await api.send<{ access_token: string; role: string; profile: { display_name: string } }>('POST', '/api/auth/login', {
    email,
    password,
  })
  if (data.role !== 'admin') throw new ApiError(403, 'Този акаунт няма администраторски права.')
  session.set(data.access_token)
  return data.profile.display_name
}

export const photoUrl = (p: string | null) => (p ? `${API_URL}${p}` : null)
