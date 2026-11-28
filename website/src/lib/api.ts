import { requestErrorText } from './logic'

// Празно = същият адрес (dev: Vite препраща /api; production: reverse proxy).
const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? ''
const TIMEOUT_MS = 15_000

export class RequestError extends Error {}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS)
  try {
    let response: Response
    try {
      response = await fetch(`${BASE}${path}`, {
        ...init,
        credentials: 'omit',
        signal: controller.signal,
      })
    } catch {
      throw new RequestError(requestErrorText(0, null))
    }
    if (!response.ok) {
      throw new RequestError(requestErrorText(response.status, response.headers.get('Retry-After')))
    }
    try {
      return (await response.json()) as T
    } catch {
      throw new RequestError(requestErrorText(502, null))
    }
  } finally {
    clearTimeout(timer)
  }
}

export const getJson = <T,>(path: string) => request<T>(path)

export const postJson = <T,>(path: string, body: unknown) =>
  request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
