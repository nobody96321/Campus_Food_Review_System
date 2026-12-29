<script setup>
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, Compass, LayoutDashboard, LogOut, Soup } from 'lucide-vue-next'
import { logout, session } from './auth.js'

const route = useRoute()
const router = useRouter()
const demo = import.meta.env.MODE === 'demo'
const DesignTuner = import.meta.env.DEV ? defineAsyncComponent(() => import('./design/DesignTuner.vue')) : null
const showDesignTuner = computed(() => import.meta.env.DEV && route.name === 'browse' && route.query.design === '1')
const busy = ref(false)
const error = ref('')
const authQuery = computed(() => ['login', 'register'].includes(route.name) ? { redirect: route.query.redirect } : { redirect: route.fullPath })

watch(() => session.notice, (notice) => {
  if (notice && route.meta.admin) router.replace({ name: 'login', query: { redirect: route.fullPath } })
})

async function signOut() {
  error.value = ''
  busy.value = true
  try {
    await logout()
    if (route.meta.admin) await router.replace({ name: 'browse' })
  } catch (failure) {
    error.value = failure.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <a class="skip-link" href="#main-content">跳至主要内容</a>
  <header class="site-header">
    <div class="shell site-header-inner">
      <RouterLink class="brand" :to="{ name: 'browse' }" aria-label="山城食笺首页">
        <span class="brand-mark"><Soup :size="22" aria-hidden="true" /></span>
        <span>山城食笺</span>
      </RouterLink>
      <nav class="main-nav" aria-label="主导航">
        <RouterLink :to="{ name: 'browse' }" :class="{ active: ['browse', 'shop'].includes(route.name) }">
          <Compass :size="17" aria-hidden="true" /> <span>探索店铺</span>
        </RouterLink>
        <RouterLink v-if="session.user?.role === 'admin'" :to="{ name: 'admin' }" :class="{ active: route.meta.admin }">
          <LayoutDashboard :size="17" aria-hidden="true" /> <span>管理后台</span>
        </RouterLink>
      </nav>
      <div class="account-nav" v-if="session.ready">
        <template v-if="session.user">
          <span class="account-name" :title="session.user.username">{{ session.user.username }}</span>
          <button class="account-action" type="button" :disabled="busy" @click="signOut"><LogOut :size="16" aria-hidden="true" /> 退出</button>
        </template>
        <RouterLink v-else class="account-action sign-in" :to="{ name: 'login', query: authQuery }">登录 <ArrowRight :size="15" aria-hidden="true" /></RouterLink>
      </div>
    </div>
  </header>
  <div v-if="demo || session.notice || session.error || error" class="shell site-notices">
    <p v-if="demo" class="demo-note">演示模式 · 店铺和点评均为模拟数据</p>
    <p v-if="session.notice" class="notice" role="status">{{ session.notice }}</p>
    <p v-if="session.error || error" class="notice notice-error" role="alert">{{ error || session.error }}</p>
  </div>
  <RouterView />
  <footer class="site-footer">
    <div class="shell footer-inner">
      <span><strong>山城食笺</strong>　重庆邮电大学周边美食</span>
      <span>校园周边美食与店铺点评系统</span>
    </div>
  </footer>
  <component :is="DesignTuner" v-if="showDesignTuner && DesignTuner" />
</template>

<style scoped>
.site-header { background: var(--surface); border-bottom: 1px solid var(--border); }
.site-header-inner { min-height: 68px; display: flex; align-items: center; gap: clamp(16px, 4vw, 48px); }
.brand { display: inline-flex; align-items: center; gap: 10px; font-size: 21px; font-weight: 800; letter-spacing: .04em; white-space: nowrap; }
.brand-mark { background: var(--accent); color: #fff8e8; width: 38px; height: 38px; border-radius: 11px; display: grid; place-items: center; }
.main-nav { display: flex; align-self: stretch; gap: 20px; min-width: 0; }
.main-nav a { color: var(--muted); display: flex; gap: 7px; align-items: center; min-height: 44px; border-block: 2px solid transparent; font-size: 14px; white-space: nowrap; }
.main-nav a.active { color: var(--accent); border-bottom-color: var(--accent); font-weight: 750; }
.account-nav { margin-left: auto; display: flex; align-items: center; gap: 12px; min-width: 0; }
.account-name { max-width: 14ch; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: 14px; color: var(--muted); }
.account-action { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 42px; padding: 0 12px; color: var(--accent); background: transparent; border: 1px solid var(--border); border-radius: 9px; font-weight: 700; font-size: 14px; white-space: nowrap; }
.account-action:hover { background: var(--accent-soft); }
.site-notices { display: grid; gap: 8px; margin-top: 12px; }
.demo-note { width: fit-content; color: #785019; background: #f7ecd6; padding: 5px 10px; border-radius: 6px; font-size: 12px; line-height: 1.5; }
.site-footer { background: var(--surface); border-top: 1px solid var(--border); padding-block: 22px; margin-top: auto; font-size: 13px; color: var(--muted); }
.footer-inner { display: flex; justify-content: space-between; gap: 7px; flex-wrap: wrap; }
.footer-inner strong { color: var(--ink); }
.skip-link { position: fixed; top: -120px; left: 16px; z-index: 10; padding: 12px; background: #fff; border-radius: 8px; }
.skip-link:focus { top: 12px; }
@media (max-width: 620px) {
  .site-header-inner { min-height: 58px; gap: 11px; flex-wrap: wrap; column-gap: 13px; row-gap: 0; }
  .brand { gap: 6px; font-size: 16px; }
  .brand-mark { width: 32px; height: 32px; border-radius: 8px; }
  .brand-mark svg { width: 19px; height: 19px; }
  .main-nav { gap: 8px; }
  .main-nav a { font-size: 12px; gap: 0; }
  .main-nav svg, .account-name { display: none; }
  .account-action { min-height: 40px; padding: 0 7px; font-size: 12px; }
  .account-action svg { display: none; }
}
</style>
