export const API_PREFIX = '/api/v1'

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

const statusMessages = {
  400: '请求有误，请检查输入。',
  401: '请登录后继续。',
  403: '当前账号没有操作权限。',
  404: '请求的内容已不可用。',
  409: '内容已发生变化，请刷新后重试。',
  413: '上传内容超过大小限制。',
  422: '请检查填写的内容。',
}

export async function api(path, { method = 'GET', query, body, signal, quietAuth = false } = {}) {
  const params = new URLSearchParams()
  for (const [name, value] of Object.entries(query || {})) {
    if (value !== null && value !== undefined && value !== '') params.set(name, value)
  }
  const search = params.size ? '?' + params.toString() : ''
  const multipart = body instanceof FormData
  const headers = { Accept: 'application/json' }
  if (body !== undefined && !multipart) headers['Content-Type'] = 'application/json'

  let response
  try {
    response = await fetch(API_PREFIX + path + search, {
      method,
      headers,
      body: multipart ? body : JSON.stringify(body),
      credentials: 'same-origin',
      cache: 'no-store',
      signal,
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError(0, 'NETWORK_ERROR', '暂时无法连接服务，请稍后重试。')
  }

  if (response.status === 204) return null
  const payload = await response.json().catch(() => null)
  if (response.ok && payload !== null) return payload

  const details = typeof payload?.detail === 'object' ? payload.detail : payload
  const message = details?.message || (typeof payload?.detail === 'string' && payload.detail)
    || statusMessages[response.status] || '服务暂时不可用，请稍后重试。'
  if (response.status === 401 && !quietAuth) {
    window.dispatchEvent(new Event('campus:session-expired'))
  }
  throw new ApiError(response.status, details?.code || 'REQUEST_FAILED', message)
}
