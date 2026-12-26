import { idbGet, idbSet } from '@/db/indexedDb'

export class ApiError extends Error {
  status: number
  code: string
  data: any
  constructor(message: string, status: number, code = 'error', data: any = null) {
    super(message)
    this.status = status
    this.code = code
    this.data = data
  }
}

export function getCsrfToken(): string {
  if (typeof document === 'undefined') return ''
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)
  return match ? decodeURIComponent(match[1]) : ''
}

const API_BASE = '/api/v1'

export async function apiFetch<T = any>(
  path: string,
  options: {
    method?: string
    body?: any
    isFormData?: boolean
    etag?: string | null
  } = {}
): Promise<{ status: number; data: T | null; etag: string | null }> {
  const method = (options.method || 'GET').toUpperCase()
  const headers: Record<string, string> = {
    Accept: 'application/json',
  }
  if (options.etag) {
    headers['If-None-Match'] = options.etag
  }
  let body: BodyInit | undefined
  if (options.body !== undefined) {
    if (options.isFormData) {
      body = options.body
    } else {
      headers['Content-Type'] = 'application/json'
      body = JSON.stringify(options.body)
    }
  }
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = getCsrfToken()
    if (csrf) headers['X-CSRFToken'] = csrf
  }

  const resp = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body,
    credentials: 'same-origin',
    cache: 'no-store',
  })

  if (resp.status === 304) {
    return { status: 304, data: null, etag: resp.headers.get('ETag') || options.etag || null }
  }
  if (resp.status === 204) {
    return { status: 204, data: null, etag: null }
  }

  const text = await resp.text()
  let parsed: any = null
  if (text) {
    try {
      parsed = JSON.parse(text)
    } catch {
      parsed = { detail: text }
    }
  }

  if (!resp.ok) {
    throw new ApiError(
      parsed?.detail || `Request failed (${resp.status}).`,
      resp.status,
      parsed?.code || 'error',
      parsed
    )
  }

  return {
    status: resp.status,
    data: parsed as T,
    etag: resp.headers.get('ETag'),
  }
}

/**
 * Fetch a read-only resource using IndexedDB cache + resource version check + ETag.
 * Skips network request completely when cached resourceVersion matches server meta version.
 */
export async function cachedGet<T = any>(
  cacheKey: string,
  path: string,
  serverResourceVersion: number,
  forceRefresh = false
): Promise<{ data: T; fromCache: boolean; savedAt: string }> {
  const cached = await idbGet<T>(cacheKey)
  if (cached && !forceRefresh && serverResourceVersion > 0 && cached.resourceVersion === serverResourceVersion) {
    return { data: cached.data, fromCache: true, savedAt: cached.savedAt }
  }

  try {
    const res = await apiFetch<T>(path, {
      etag: !forceRefresh ? cached?.etag || null : null,
    })
    const nowIso = new Date().toISOString()
    if (res.status === 304 && cached) {
      await idbSet<T>({
        ...cached,
        resourceVersion: serverResourceVersion,
        savedAt: nowIso,
      })
      return { data: cached.data, fromCache: true, savedAt: nowIso }
    }
    const payload = res.data as T
    await idbSet<T>({
      key: cacheKey,
      data: payload,
      etag: res.etag,
      resourceVersion: serverResourceVersion,
      savedAt: nowIso,
    })
    return { data: payload, fromCache: false, savedAt: nowIso }
  } catch (err) {
    if (cached) {
      return { data: cached.data, fromCache: true, savedAt: cached.savedAt }
    }
    throw err
  }
}
