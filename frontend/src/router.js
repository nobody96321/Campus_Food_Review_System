import { createRouter, createWebHistory } from 'vue-router'
import { restoreSession, session } from './auth.js'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'browse', component: () => import('./views/ShopBrowseView.vue'), meta: { title: '重邮周边美食' } },
    { path: '/shops/:id(\\d+)', name: 'shop', component: () => import('./views/ShopDetailView.vue'), meta: { title: '店铺详情' } },
    { path: '/login', name: 'login', component: () => import('./views/LoginView.vue'), meta: { title: '登录' } },
    { path: '/register', name: 'register', component: () => import('./views/RegisterView.vue'), meta: { title: '注册' } },
    { path: '/admin/shops', name: 'admin', component: () => import('./views/admin/ShopAdminView.vue'), meta: { title: '管理后台', admin: true } },
    { path: '/:pathMatch(.*)*', name: 'missing', component: () => import('./views/MissingView.vue'), meta: { title: '页面不可用' } },
  ],
  scrollBehavior(to, from, saved) {
    if (saved) return saved
    if (to.path !== from.path) return { top: 0 }
  },
})

router.beforeEach(async (to) => {
  if (!to.meta.admin) return true
  await restoreSession()
  if (!session.user) return { name: 'login', query: { redirect: to.fullPath } }
  if (session.user.role !== 'admin') return { name: 'missing', params: { pathMatch: ['admin', 'shops'] } }
  return true
})

router.afterEach((to) => { document.title = (to.meta.title || '重邮周边美食') + ' · 山城食笺' })

export default router
