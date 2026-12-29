<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight, Compass, Search } from 'lucide-vue-next'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api.js'
import BrowseHero from '../components/browse/BrowseHero.vue'
import BrowseToolbar from '../components/browse/BrowseToolbar.vue'
import ShopCard from '../components/browse/ShopCard.vue'
import CampusMap from '../components/CampusMap.vue'

const route = useRoute()
const router = useRouter()
const heroTitle = '是啊，吃什么呢'
const keyword = computed(() => typeof route.query.q === 'string' ? route.query.q : '')
const category = computed(() => typeof route.query.category_id === 'string' ? route.query.category_id : '')
const page = computed(() => Math.max(1, parseInt(route.query.page, 10) || 1))
const view = computed(() => {
  const requested = route.query.view
  return requested === 'list' || (requested == null && page.value > 1) ? 'list' : 'map'
})
const searchText = ref(keyword.value)
const shops = ref([])
const categories = ref([])
const total = ref(0)
const pageSize = 9
const maxPage = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const loading = ref(true)
const error = ref('')
const categoryError = ref('')
let controller

function browseQuery(changes = {}) {
  const design = import.meta.env.DEV && route.query.design === '1' ? { design: '1' } : {}
  const next = { q: keyword.value, category_id: category.value, view: view.value, page: 1, ...design, ...changes }
  return Object.fromEntries(Object.entries(next).filter(([key, value]) => value && !(key === 'view' && value === 'map') && !(key === 'page' && value === 1)))
}

function navigate(changes) {
  return router.push({ name: 'browse', query: browseQuery(changes) })
}

function openShop(shop) {
  return { name: 'shop', params: { id: shop.id }, query: { from: route.fullPath } }
}

async function loadCategories() {
  categoryError.value = ''
  try {
    categories.value = await api('/categories')
  } catch (failure) {
    categoryError.value = failure.message
  }
}

async function loadShops() {
  controller?.abort()
  const signal = (controller = new AbortController()).signal
  loading.value = true
  error.value = ''
  try {
    const query = { q: keyword.value, category_id: category.value, view: view.value }
    if (view.value === 'list') Object.assign(query, { page: page.value, page_size: pageSize })
    const result = await api('/shops', { query, signal })
    if (signal.aborted) return
    shops.value = result.items
    total.value = result.total
    if (view.value === 'list' && page.value > maxPage.value) {
      await router.replace({ name: 'browse', query: browseQuery({ page: maxPage.value }) })
    }
  } catch (failure) {
    if (!signal.aborted) error.value = failure.message
  } finally {
    if (!signal.aborted) loading.value = false
  }
}

watch(keyword, (value) => { searchText.value = value })
watch([keyword, category, view, page], loadShops, { immediate: true })
onBeforeUnmount(() => controller?.abort())
loadCategories()
</script>

<template>
  <main id="main-content" class="shell browse-page">
    <BrowseHero v-model="searchText" :title="heroTitle" @search="navigate({ q: searchText.trim() })" />

    <section
      class="results"
      :class="{ 'results--map': view === 'map' }"
      :aria-labelledby="view === 'list' ? 'results-heading' : null"
      :aria-label="view === 'map' ? '周边店铺地图' : null"
    >
      <div v-if="view === 'list'" class="results-heading">
        <div>
          <h2 id="results-heading">探索周边店铺</h2>
          <p v-if="!loading && !error" aria-live="polite">找到店铺 <strong>{{ total }}</strong> 家</p>
        </div>
      </div>
      <BrowseToolbar
        :categories="categories"
        :category="category"
        :view="view"
        @update:category="value => navigate({ category_id: value })"
        @update:view="value => navigate({ view: value })"
      />
      <p v-if="categoryError" class="notice notice-error" role="alert">分类加载失败。<button class="button" type="button" @click="loadCategories">重新获取</button></p>
      <div v-if="loading" class="panel empty-state" role="status"><Compass :size="28" aria-hidden="true" /><p>正在查找店铺…</p></div>
      <div v-else-if="error" class="panel empty-state" role="alert"><h3>店铺加载失败</h3><p>{{ error }}</p><button class="button" type="button" @click="loadShops">重新加载</button></div>
      <div v-else-if="!total" class="panel empty-state"><Search :size="29" aria-hidden="true" /><h3>{{ view === 'map' ? '没有可标记的店铺' : '没有找到符合条件的店铺' }}</h3><p>{{ view === 'map' ? '可在列表中查看没有坐标的店铺。' : '试试其他店名或餐饮分类。' }}</p><button v-if="view === 'map'" type="button" class="button" @click="navigate({ view: 'list' })">查看列表</button><button v-else-if="keyword || category" type="button" class="button" @click="navigate({ q: '', category_id: '' })">清空筛选</button></div>
      <CampusMap v-else-if="view === 'map'" :shops="shops" view-mode="3D" @select="shop => router.push(openShop(shop))" />
      <template v-else>
        <ul class="shop-grid">
          <li v-for="shop in shops" :key="shop.id">
            <ShopCard :shop="shop" :to="openShop(shop)" />
          </li>
        </ul>
        <nav v-if="maxPage > 1" class="pager" aria-label="店铺分页">
          <button class="button" type="button" :disabled="page <= 1" @click="navigate({ page: page - 1 })"><ChevronLeft :size="17" aria-hidden="true" /> 上一页</button>
          <span>第 {{ page }} / {{ maxPage }} 页</span>
          <button class="button" type="button" :disabled="page >= maxPage" @click="navigate({ page: page + 1 })">下一页 <ChevronRight :size="17" aria-hidden="true" /></button>
        </nav>
      </template>
    </section>
  </main>
</template>

<style scoped>
.browse-page { padding-block: 20px 56px; }
.results { display: grid; gap: 19px; margin-top: var(--home-section-gap, 8px); }
.results--map { gap: 14px; }
.results-heading { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.results-heading h2 { font-size: clamp(22px, 3vw, 30px); letter-spacing: -.04em; }
.results-heading p { margin-top: 4px; color: var(--muted); font-size: 14px; }
.shop-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--card-gap, 11px); margin: 0; padding: 0; list-style: none; }
.pager { display: flex; justify-content: center; align-items: center; gap: 12px; flex-wrap: wrap; font-size: 14px; }
.notice .button { margin-left: 8px; }
@media (max-width: 850px) { .shop-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 620px) {
  .browse-page { padding-block: 15px 38px; }
  .results { margin-top: var(--home-section-gap-mobile, 5px); gap: 12px; }
  .shop-grid { grid-template-columns: minmax(0, 1fr); gap: var(--card-gap-mobile, 7px); }
}
</style>
