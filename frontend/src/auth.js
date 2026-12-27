import { reactive } from 'vue'
import { api } from './api.js'

export const session = reactive({ user: null, ready: false, notice: '', error: '' })
let pendingRestore

window.addEventListener('campus:session-expired', () => {
  session.user = null
  session.notice = '会话已过期，请重新登录后继续。'
})

export function restoreSession() {
  if (session.ready) return Promise.resolve()
  if (pendingRestore) return pendingRestore
  pendingRestore = api('/auth/me', { quietAuth: true })
    .then((user) => { session.user = user })
    .catch((error) => {
      if (error.status !== 401) session.error = '暂时无法确认登录状态。'
    })
    .finally(() => {
      session.ready = true
      pendingRestore = null
    })
  return pendingRestore
}

export async function login(credentials) {
  await restoreSession()
  session.user = await api('/auth/login', { method: 'POST', body: credentials, quietAuth: true })
  session.notice = ''
  session.error = ''
  return session.user
}

export async function logout() {
  try {
    await api('/auth/logout', { method: 'POST', quietAuth: true })
  } catch (error) {
    if (error.status !== 401) throw error
  }
  session.user = null
  session.notice = ''
  session.error = ''
  window.dispatchEvent(new Event('campus:logout'))
}

export function safeReturn(value, fallback = '/') {
  if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//') || value.charCodeAt(1) === 92) return fallback
  try {
    const target = new URL(value, window.location.origin)
    if (target.origin !== window.location.origin || ['/login', '/register'].includes(target.pathname)) return fallback
    return target.pathname + target.search + target.hash
  } catch {
    return fallback
  }
}
