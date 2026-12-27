<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, ArrowRight, Soup } from 'lucide-vue-next'
import { api } from '../api.js'
import { login, safeReturn } from '../auth.js'

const props = defineProps({ register: Boolean })
const route = useRoute()
const router = useRouter()
const username = ref('')
const password = ref('')
const confirmation = ref('')
const pending = ref(false)
const error = ref('')
const redirect = computed(() => safeReturn(route.query.redirect))
const otherRoute = computed(() => ({ name: props.register ? 'login' : 'register', query: { redirect: redirect.value } }))
const notice = computed(() => !props.register && route.query.registered === '1')

async function submit() {
  if (pending.value) return
  error.value = ''
  const name = username.value.trim()
  if (!name || Array.from(name).length > 32 || !password.value) {
    error.value = '请输入用户名（1～32 字）和密码。'
    return
  }
  if (props.register && password.value !== confirmation.value) {
    error.value = '两次输入的密码不一致。'
    return
  }

  pending.value = true
  try {
    const credentials = { username: name, password: password.value }
    if (props.register) {
      await api('/auth/register', { method: 'POST', body: { ...credentials, password_confirmation: confirmation.value }, quietAuth: true })
      await router.replace({ name: 'login', query: { redirect: redirect.value, registered: '1' } })
    } else {
      const user = await login(credentials)
      const fallback = user.role === 'admin' ? '/admin/shops' : '/'
      await router.replace(safeReturn(route.query.redirect, fallback))
    }
  } catch (failure) {
    error.value = failure.message
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <main id="main-content" class="shell auth-page">
    <RouterLink :to="redirect" class="auth-back"><ArrowLeft :size="16" aria-hidden="true" /> 返回浏览</RouterLink>
    <section class="panel auth-card" aria-labelledby="auth-title">
      <span class="auth-mark"><Soup :size="31" aria-hidden="true" /></span>
      <div>
        <h1 id="auth-title">{{ register ? '注册账号' : '登录山城食笺' }}</h1>
        <p class="auth-intro">{{ register ? '注册后即可记录你的用餐体验。' : '登录后可以发布和管理自己的点评。' }}</p>
      </div>
      <p v-if="notice" class="notice" role="status">注册成功，请使用新账号登录。</p>
      <form class="auth-form" @submit.prevent="submit">
        <label class="field"><span>用户名</span><input v-model="username" name="username" type="text" autocomplete="username" maxlength="32" required /></label>
        <label class="field"><span>密码</span><input v-model="password" name="password" type="password" :autocomplete="register ? 'new-password' : 'current-password'" required /></label>
        <label v-if="register" class="field"><span>确认密码</span><input v-model="confirmation" name="password_confirmation" type="password" autocomplete="new-password" required /></label>
        <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
        <button type="submit" class="button button-primary" :disabled="pending">{{ pending ? '提交中…' : register ? '注册' : '登录' }} <ArrowRight v-if="!pending" :size="16" aria-hidden="true" /></button>
      </form>
      <p class="auth-switch">{{ register ? '已有账号？' : '还没有账号？' }} <RouterLink class="text-link" :to="otherRoute">{{ register ? '去登录' : '去注册' }}</RouterLink></p>
    </section>
  </main>
</template>

<style scoped>
.auth-page { max-width: 488px; padding-block: 28px 55px; }
.auth-back { display: inline-flex; gap: 7px; align-items: center; min-height: 44px; color: var(--muted); font-weight: 650; font-size: 14px; margin-bottom: 13px; }
.auth-back:hover { color: var(--accent); }
.auth-card { display: grid; gap: 19px; padding: clamp(22px, 5vw, 38px); }
.auth-mark { color: var(--accent); background: var(--accent-soft); width: 54px; height: 54px; border-radius: 15px; display: grid; place-items: center; }
h1 { font-size: clamp(25px, 5vw, 33px); letter-spacing: -.03em; }
.auth-intro { color: var(--muted); line-height: 1.65; margin-top: 5px; font-size: 14px; }
.auth-form { display: grid; gap: 15px; }
.auth-form .button { margin-top: 5px; }
.auth-switch { font-size: 14px; color: var(--muted); }
</style>
