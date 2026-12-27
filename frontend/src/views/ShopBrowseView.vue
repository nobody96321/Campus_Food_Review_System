<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ArrowRight, ArrowUpRight, ChevronLeft, ChevronRight, Compass, List, MapPin, MapPinned, Search, Soup, Star } from 'lucide-vue-next'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api.js'
import CampusMap from '../components/CampusMap.vue'

const route = useRoute()
const router = useRouter()
const keyword = computed(() => typeof route.query.q === 'string' ? route.query.q : '')
const category = computed(() => typeof route.query.category_id === 'string' ? route.query.category_id : '')
const view = computed(() => route.query.view === 'map' ? 'map' : 'list')
const page = computed(() => Math.max(1, parseInt(route.query.page, 10) || 1))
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
  const next = { q: keyword.value, category_id: category.value, view: view.value, page: 1, ...changes }
  return Object.fromEntries(Object.entries(next).filter(([key, value]) => value && !(key === 'view' && value === 'list') && !(key === 'page' && value === 1)))
}

function navigate(changes) {
  return router.push({ name: 'browse', query: browseQuery(changes) })
}

function openShop(shop) {
  return { name: 'shop', params: { id: shop.id }, query: { from: route.fullPath } }
}

function showRating(shop) {
  return shop.avg_rating == null || !Number(shop.review_count) ? '暂无评分' : Number(shop.avg_rating).toFixed(1)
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
    <section class="hero" aria-labelledby="hero-title">
      <div class="hero-body">
        <p class="hero-location"><MapPin :size="16" aria-hidden="true" /> 重庆邮电大学 · 正门周边 2 公里</p>
        <h1 id="hero-title">今天吃点什么？</h1>
        <p class="hero-description">查找重邮附近的店铺、营业时间和校园点评。</p>
        <form class="hero-search" role="search" @submit.prevent="navigate({ q: searchText.trim() })">
          <label for="shop-search" class="sr-only">店铺名称</label>
          <div class="search-input"><Search :size="20" aria-hidden="true" /><input id="shop-search" v-model="searchText" type="search" placeholder="搜索店铺名称" maxlength="100" /></div>
          <button type="submit" class="button button-primary">搜索 <ArrowRight :size="17" aria-hidden="true" /></button>
        </form>
      </div>
      <div class="hero-visual" aria-hidden="true"><img src="/images/chongqing-hotpot.webp" alt="" fetchpriority="high" width="1440" height="1000" /></div>
    </section>

    <section class="results" aria-labelledby="results-heading">
      <div class="results-heading">
        <div>
          <h2 id="results-heading">探索周边店铺</h2>
          <p v-if="!loading && !error" aria-live="polite">{{ view === 'map' ? '有坐标的店铺 ' : '找到店铺 ' }}<strong>{{ total }}</strong> 家</p>
        </div>
        <div class="view-toggle" role="group" aria-label="显示方式">
          <button type="button" :aria-pressed="view === 'list'" @click="navigate({ view: 'list' })"><List :size="17" aria-hidden="true" /> 列表</button>
          <button type="button" :aria-pressed="view === 'map'" @click="navigate({ view: 'map' })"><MapPinned :size="17" aria-hidden="true" /> 地图</button>
        </div>
      </div>
      <div class="category-bar" role="group" aria-label="餐饮分类">
        <button type="button" :aria-pressed="!category" @click="navigate({ category_id: '' })">全部分类</button>
        <button v-for="entry in categories" :key="entry.id" type="button" :aria-pressed="String(entry.id) === category" @click="navigate({ category_id: String(entry.id) })">{{ entry.name }}</button>
      </div>
      <p v-if="categoryError" class="notice notice-error" role="alert">分类加载失败。<button class="button" type="button" @click="loadCategories">重新获取</button></p>
      <div v-if="loading" class="panel empty-state" role="status"><Compass :size="28" aria-hidden="true" /><p>正在查找店铺…</p></div>
      <div v-else-if="error" class="panel empty-state" role="alert"><h3>店铺加载失败</h3><p>{{ error }}</p><button class="button" type="button" @click="loadShops">重新加载</button></div>
      <div v-else-if="!total" class="panel empty-state"><Search :size="29" aria-hidden="true" /><h3>{{ view === 'map' ? '没有可标记的店铺' : '没有找到符合条件的店铺' }}</h3><p>{{ view === 'map' ? '可在列表中查看没有坐标的店铺。' : '试试其他店名或餐饮分类。' }}</p><button v-if="view === 'map'" type="button" class="button" @click="navigate({ view: 'list' })">查看列表</button><button v-else-if="keyword || category" type="button" class="button" @click="navigate({ q: '', category_id: '' })">清空筛选</button></div>
      <CampusMap v-else-if="view === 'map'" :shops="shops" @select="shop => router.push(openShop(shop))" />
      <template v-else>
        <ul class="shop-grid">
          <li v-for="shop in shops" :key="shop.id">
            <RouterLink :to="openShop(shop)" class="shop-card panel">
              <div class="card-top"><span class="shop-icon"><Soup :size="22" :stroke-width="1.6" aria-hidden="true" /></span><span class="category-label">{{ shop.category?.name || '餐饮店铺' }}</span><ArrowUpRight class="card-arrow" :size="19" aria-hidden="true" /></div>
              <h3>{{ shop.name }}</h3>
              <p class="address"><MapPin :size="15" aria-hidden="true" /> <span>{{ shop.address }}</span></p>
              <div class="card-bottom"><strong :class="{ rated: Number(shop.review_count) > 0 }"><Star :size="16" aria-hidden="true" /> {{ showRating(shop) }}</strong><span>{{ shop.review_count ?? 0 }} 条点评</span></div>
            </RouterLink>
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
.hero { display: grid; grid-template-columns: 53% minmax(0, 1fr); min-height: 318px; border: 1px solid #e7deca; border-radius: 22px; overflow: hidden; background: #f2ebdb; }
.hero-body { display: flex; flex-direction: column; align-items: flex-start; justify-content: center; padding: 42px clamp(28px, 5vw, 62px); }
.hero-location { display: flex; gap: 7px; align-items: center; color: var(--accent); font-size: 14px; font-weight: 700; }
.hero h1 { font-family: 'Songti SC', 'SimSun', 'Noto Serif SC', serif; color: #173e30; font-weight: 800; font-size: clamp(36px, 5.25vw, 68px); line-height: 1.17; letter-spacing: -.075em; margin: 14px 0 10px; }
.hero-description { color: #526657; line-height: 1.6; font-size: 15px; }
.hero-search { display: flex; gap: 8px; min-width: 0; width: 100%; margin-top: 24px; }
.search-input { display: flex; align-items: center; gap: 9px; flex: 1 1 210px; min-width: 0; padding: 0 12px; border: 1px solid #d7d6ca; color: var(--muted); background: #fffdf9; border-radius: 10px; }
.search-input:focus-within { outline: 3px solid #ad671f; outline-offset: 2px; }
.search-input svg { flex: 0 0 auto; }
.search-input input { width: 100%; min-width: 0; height: 100%; padding: 10px 0; border: 0; background: transparent; color: var(--ink); outline: none; font-size: 16px; }
.hero-search .button { min-height: 50px; flex: 0 0 auto; }
.hero-visual { min-width: 0; position: relative; background: #603a22; }
.hero-visual img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: 50% 54%; }
.results { display: grid; gap: 19px; margin-top: 35px; }
.results-heading { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.results-heading h2 { font-size: clamp(22px, 3vw, 30px); letter-spacing: -.04em; }
.results-heading p { margin-top: 4px; color: var(--muted); font-size: 14px; }
.view-toggle { display: flex; align-items: center; padding: 3px; border: 1px solid var(--border); border-radius: 11px; background: #ecefe7; }
.view-toggle button, .category-bar button { display: flex; align-items: center; justify-content: center; gap: 6px; min-height: 40px; border: 1px solid transparent; border-radius: 8px; background: transparent; padding: 5px 12px; color: var(--accent); white-space: nowrap; font-size: 14px; font-weight: 650; }
.view-toggle button[aria-pressed='true'] { background: var(--surface); box-shadow: 0 1px 3px #1d362d1a; }
.category-bar { display: flex; flex-wrap: wrap; gap: 7px; }
.category-bar button { border-radius: 25px; background: var(--surface); border-color: var(--border); }
.category-bar button:hover, .view-toggle button:hover { border-color: #aebeb2; }
.category-bar button[aria-pressed='true'] { background: var(--accent); color: #fff; border-color: var(--accent); }
.shop-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 15px; margin: 0; padding: 0; list-style: none; }
.shop-card { display: flex; height: 100%; flex-direction: column; padding: 17px; transition: border-color .15s, box-shadow .15s; }
.shop-card:hover { border-color: #a3b6a6; box-shadow: 0 7px 21px #1d362d0d; }
.card-top { display: flex; align-items: center; gap: 9px; }
.shop-icon { display: grid; place-items: center; width: 40px; height: 40px; border-radius: 10px; background: var(--accent-soft); color: var(--accent); flex: 0 0 auto; }
.category-label { background: #f5eee1; color: #765525; border-radius: 5px; padding: 4px 7px; font-size: 12px; font-weight: 650; overflow-wrap: anywhere; }
.card-arrow { margin-left: auto; color: var(--accent); flex: 0 0 auto; }
.shop-card h3 { font-size: 21px; margin: 12px 0 5px; overflow-wrap: anywhere; }
.address { display: flex; gap: 6px; margin-bottom: 12px; color: var(--muted); font-size: 14px; line-height: 1.55; overflow-wrap: anywhere; }
.address svg { flex: 0 0 auto; margin-top: 3px; }
.card-bottom { display: flex; align-items: center; gap: 11px; flex-wrap: wrap; border-top: 1px solid var(--border); padding-top: 12px; margin-top: auto; color: var(--muted); font-size: 13px; }
.card-bottom strong { display: flex; gap: 6px; align-items: center; font-size: 14px; }
.card-bottom .rated { color: #8e4c17; }
.rated svg { fill: #df9c44; stroke: #8e4c17; }
.pager { display: flex; justify-content: center; align-items: center; gap: 12px; flex-wrap: wrap; font-size: 14px; }
.notice .button { margin-left: 8px; }
@media (max-width: 850px) { .shop-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .hero-body { padding-inline: 24px; } }
@media (max-width: 620px) {
  .browse-page { padding-block: 15px 38px; }
  .hero { grid-template-columns: 1fr; border-radius: 15px; min-height: initial; }
  .hero-body { padding: 25px 16px 21px; }
  .hero h1 { margin-top: 10px; }
  .hero-location { font-size: 12px; }
  .hero-description { font-size: 13px; }
  .hero-visual { min-height: 124px; }
  .hero-search { margin-top: 15px; }
  .hero-search .button { padding-inline: 10px; }
  .hero-search .button svg { display: none; }
  .results { margin-top: 23px; gap: 12px; }
  .view-toggle button { padding-inline: 8px; min-height: 38px; }
  .category-bar button { padding-inline: 10px; }
  .shop-grid { grid-template-columns: minmax(0, 1fr); gap: 10px; }
  .shop-card { padding: 14px; }
}
</style>
