/**
 * Thin client for the Nexora FastAPI backend.
 * By default all calls use relative `/api/*` URLs — in dev, Vite proxies them to the backend
 * (see vite.config.ts), so the browser never talks to localhost directly.
 * For a split deployment (e.g. frontend on Vercel, backend on a container host) set
 * `VITE_API_BASE=https://api.example.com` at build time; the backend must then allow the
 * frontend origin via `NEXORA_CORS_ORIGINS`.
 */
const BASE = ((import.meta.env.VITE_API_BASE as string | undefined) ?? '').replace(/\/+$/, '') + '/api'


export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message)
  }
}

/** Supabase access token when accounts are enabled (set by the auth store). */
let accessToken: string | null = null
let onUnauthorized: (() => void) | null = null
export function setAccessToken(token: string | null) {
  accessToken = token
}
export function setUnauthorizedHandler(fn: (() => void) | null) {
  onUnauthorized = fn
}
function authHeaders(extra?: Record<string, string>): Record<string, string> {
  return { ...(extra ?? {}), ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}) }
}
/** URL for links/EventSource that can't send headers: the token goes in the query string. */
export function apiUrl(path: string): string {
  if (!accessToken) return `${BASE}${path}`
  return `${BASE}${path}${path.includes('?') ? '&' : '?'}access_token=${encodeURIComponent(accessToken)}`
}
/** URL of a file inside a task's sandbox (artifacts, screenshots). */
export function taskFileUrl(taskId: string, path: string): string {
  return apiUrl(`/tasks/${taskId}/files/${path.split('/').map(encodeURIComponent).join('/')}`)
}
/** Absolute URL for an API path the backend returned (e.g. a published site, `/api/sites/x/`). */
export function absoluteApiUrl(url: string): string {
  if (/^https?:\/\//.test(url)) return url
  const origin = ((import.meta.env.VITE_API_BASE as string | undefined) ?? '').replace(/\/+$/, '') || window.location.origin
  return origin + url
}
/** Direct URL of a stored file (task output, upload or project file). */
export function fileUrl(fileId: string, download = false): string {
  return apiUrl(`/files/${encodeURI(fileId)}/content${download ? '?download=1' : ''}`)
}

async function request<T>(method: string, path: string, body?: unknown, timeoutMs = 15000): Promise<T> {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), timeoutMs)
  try {
    const isForm = body instanceof FormData
    const res = await fetch(`${BASE}${path}`, {
      method,
      headers: authHeaders(body === undefined || isForm ? undefined : { 'Content-Type': 'application/json' }),
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
      signal: ctrl.signal,
    })
    if (res.status === 401) onUnauthorized?.()
    if (!res.ok) {
      let msg = res.statusText
      try {
        msg = (await res.json()).detail ?? msg
      } catch {
        /* non-JSON error */
      }
      throw new ApiError(res.status, String(msg))
    }
    return res.status === 204 ? (undefined as T) : ((await res.json()) as T)
  } finally {
    clearTimeout(timer)
  }
}

export const api = {
  get: <T>(path: string, timeoutMs?: number) => request<T>('GET', path, undefined, timeoutMs),
  post: <T>(path: string, body?: unknown, timeoutMs?: number) => request<T>('POST', path, body ?? {}, timeoutMs),
  put: <T>(path: string, body: unknown) => request<T>('PUT', path, body),
  patch: <T>(path: string, body: unknown) => request<T>('PATCH', path, body),
  del: (path: string) => request<void>('DELETE', path),
}

export interface Uploaded {
  id: string
  name: string
  type: string
  size: string
}

/** Upload one file (multipart). Returns the attachment to send with chat messages and tasks. */
export function upload(file: File): Promise<Uploaded> {
  const form = new FormData()
  form.append('file', file, file.name)
  return request<Uploaded>('POST', '/uploads', form, 120_000)
}

export type SseHandler = (event: string, data: any) => void

/** POST that returns `text/event-stream` (chat replies). EventSource can't POST, so parse the stream by hand. */
export async function postStream(path: string, body: unknown, onEvent: SseHandler, signal?: AbortSignal): Promise<void> {
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json', Accept: 'text/event-stream' }),
    body: JSON.stringify(body),
    signal,
  })
  if (!res.ok || !res.body) throw new ApiError(res.status, res.statusText)
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    let i: number
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const frame = buf.slice(0, i)
      buf = buf.slice(i + 2)
      let event = 'message'
      const data: string[] = []
      for (const line of frame.split('\n')) {
        if (line.startsWith('event:')) event = line.slice(6).trim()
        else if (line.startsWith('data:')) data.push(line.slice(5).trimStart())
      }
      if (data.length) onEvent(event, JSON.parse(data.join('\n')))
    }
  }
}

/** Long-lived GET stream with automatic reconnect (EventSource handles retry). */
export function subscribe(path: string, handlers: Record<string, (data: any) => void>): () => void {
  const es = new EventSource(apiUrl(path))
  for (const [event, fn] of Object.entries(handlers)) es.addEventListener(event, (e) => fn(JSON.parse((e as MessageEvent).data)))
  return () => es.close()
}
