export const apiBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim() || 'http://127.0.0.1:8000'

export function apiUrl(path: string) {
  const url = new URL(path, apiBaseUrl)
  if (url.protocol !== 'http:' && url.protocol !== 'https:') {
    throw new Error('Invalid API URL protocol')
  }
  return url.href
}

type ErrorDetail = string | { message?: string; status?: string } | { msg?: string }[]

export class HttpError extends Error {
  constructor(readonly status: number, readonly detail: ErrorDetail | undefined) {
    super(`HTTP ${status}`)
    this.name = 'HttpError'
  }
}

export async function request(path: string, init: RequestInit) {
  const response = await fetch(apiUrl(path), init)
  if (response.ok) return response

  const body: { detail?: ErrorDetail } | null = await response.json().catch(() => null)
  init.signal?.throwIfAborted()
  throw new HttpError(response.status, body?.detail)
}
