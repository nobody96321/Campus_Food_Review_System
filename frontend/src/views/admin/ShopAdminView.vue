<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { api } from '../../api.js'

const shopStatuses = {
  draft: '草稿',
  published: '已上架',
  hidden: '已下架',
}

const reviewStatuses = {
  published: '公开',
  deleted: '作者删除',
  removed: '违规下架',
}

const shopPageSize = 10
const reviewPageSize = ref(10)
const categoryOptions = ref([])
const categoryLoading = ref(true)
const categoryError = ref('')
const shopLoading = ref(true)
const shopError = ref('')
const shopRows = ref([])
const shopTotal = ref(0)
const shopPage = ref(1)
const keyword = ref('')
const categoryId = ref('')
const shopStatus = ref('')
let shopFilters = {}
let categoryRequest
let shopRequest
let reviewRequest

const selectedShop = ref(null)
const reviewHeading = ref(null)
const reviewLoading = ref(false)
const reviewError = ref('')
const reviewRows = ref([])
const reviewTotal = ref(0)
const reviewPage = ref(1)
const reviewStatus = ref('')

const dialog = ref(null)
const dialogKind = ref('')
const selectedReview = ref(null)
const editedShop = ref(null)
const shopForm = ref({})
const reason = ref('')
const dialogError = ref('')
const reviewConflict = ref(false)
const saving = ref(false)
const success = ref('')

const shopPages = computed(() => pageCount(shopTotal.value, shopPageSize))
const reviewPages = computed(() => pageCount(reviewTotal.value, reviewPageSize.value))
const newStatus = computed(() => editedShop.value?.status === 'published' ? 'hidden' : 'published')
const statusAction = computed(() => newStatus.value === 'hidden' ? '下架店铺' : '上架店铺')
const dialogTitle = computed(() => {
  if (dialogKind.value === 'status') return statusAction.value
  if (dialogKind.value === 'review') return '下架违规点评'
  return editedShop.value ? '编辑店铺' : '新增店铺'
})

function pageCount(total, pageSize) {
  return Math.max(1, Math.ceil(total / pageSize))
}

function formatScore(shop) {
  return shop.avg_rating == null ? '暂无评分' : Number(shop.avg_rating).toFixed(1)
}

const dateFormat = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' })

function formatDate(value) {
  if (!value) return '—'
  const iso = value.replace(' ', 'T')
  const date = new Date(/(?:Z|[+-]d{2}:?d{2})$/i.test(iso) ? iso : iso + 'Z')
  return Number.isNaN(date.getTime()) ? '—' : dateFormat.format(date)
}

async function loadCategories() {
  categoryRequest?.abort()
  const request = new AbortController()
  categoryRequest = request
  categoryLoading.value = true
  categoryError.value = ''
  try {
    const categories = await api('/categories', { signal: request.signal })
    if (!request.signal.aborted) categoryOptions.value = categories
  } catch (error) {
    if (!request.signal.aborted) categoryError.value = error.message
  } finally {
    if (!request.signal.aborted) categoryLoading.value = false
  }
}

async function loadShops() {
  shopRequest?.abort()
  const request = new AbortController()
  shopRequest = request
  shopLoading.value = true
  shopError.value = ''
  try {
    const result = await api('/admin/shops', {
      query: { ...shopFilters, page: shopPage.value, page_size: shopPageSize },
      signal: request.signal,
    })
    if (request.signal.aborted) return

    shopTotal.value = result.total
    if (shopPage.value > shopPages.value) {
      shopPage.value = shopPages.value
      return loadShops()
    }
    shopRows.value = result.items
    const currentShop = shopRows.value.find(shop => shop.id === selectedShop.value?.id)
    if (currentShop) selectedShop.value = currentShop
  } catch (error) {
    if (!request.signal.aborted) shopError.value = error.message
  } finally {
    if (!request.signal.aborted) shopLoading.value = false
  }
}

function applyShopFilters() {
  shopFilters = {
    q: keyword.value.trim() || undefined,
    category_id: categoryId.value || undefined,
    status: shopStatus.value || undefined,
  }
  shopPage.value = 1
  return loadShops()
}

function changeShopPage(offset) {
  shopPage.value += offset
  return loadShops()
}

async function selectShop(shop) {
  selectedShop.value = shop
  reviewPage.value = 1
  reviewStatus.value = ''
  const loading = loadReviews()
  await nextTick()
  reviewHeading.value?.focus({ preventScroll: true })
  reviewHeading.value?.scrollIntoView({ block: 'nearest' })
  return loading
}

async function loadReviews() {
  if (!selectedShop.value) return
  reviewRequest?.abort()
  const request = new AbortController()
  reviewRequest = request
  reviewLoading.value = true
  reviewError.value = ''
  try {
    const result = await api('/admin/shops/' + encodeURIComponent(selectedShop.value.id) + '/reviews', {
      query: {
        status: reviewStatus.value || undefined,
        page: reviewPage.value,
        page_size: reviewPageSize.value,
      },
      signal: request.signal,
    })
    if (request.signal.aborted) return

    reviewTotal.value = result.total
    reviewPageSize.value = result.page_size ?? reviewPageSize.value
    if (reviewPage.value > reviewPages.value) {
      reviewPage.value = reviewPages.value
      return loadReviews()
    }
    reviewRows.value = result.items
  } catch (error) {
    if (!request.signal.aborted) reviewError.value = error.message
  } finally {
    if (!request.signal.aborted) reviewLoading.value = false
  }
}

function applyReviewFilter() {
  reviewPage.value = 1
  return loadReviews()
}

function changeReviewPage(offset) {
  reviewPage.value += offset
  return loadReviews()
}

function openShopForm(shop = null) {
  editedShop.value = shop
  shopForm.value = {
    name: shop?.name ?? '',
    category_id: shop?.category_id ?? shop?.category?.id ?? '',
    address: shop?.address ?? '',
    business_hours: shop?.business_hours ?? '',
    lng: shop?.lng ?? '',
    lat: shop?.lat ?? '',
    status: shop?.status ?? 'draft',
  }
  return openDialog('shop')
}

function confirmStatus(shop) {
  editedShop.value = shop
  return openDialog('status')
}

function openModeration(review) {
  selectedReview.value = review
  reason.value = ''
  reviewConflict.value = false
  return openDialog('review')
}

async function openDialog(kind) {
  dialogError.value = ''
  success.value = ''
  dialogKind.value = kind
  await nextTick()
  if (!dialog.value?.open) dialog.value?.showModal()
}

function closeDialog() {
  if (!saving.value) dialog.value?.close()
}

function parseCoordinate(value) {
  return value === '' ? null : Number(value)
}

async function writeShop() {
  const id = editedShop.value?.id
  const path = id == null ? '/admin/shops' : '/admin/shops/' + encodeURIComponent(id)
  const body = dialogKind.value === 'status' ? { status: newStatus.value } : {
    ...shopForm.value,
    name: shopForm.value.name.trim(),
    address: shopForm.value.address.trim(),
    business_hours: shopForm.value.business_hours.trim() || null,
    lng: parseCoordinate(shopForm.value.lng),
    lat: parseCoordinate(shopForm.value.lat),
  }

  if (dialogKind.value === 'shop') {
    if (!body.name || !body.address) throw new Error('请填写店铺名称和地址。')
    if ((body.lng == null) !== (body.lat == null)) {
      throw new Error('请同时填写经度和纬度，或同时留空。')
    }
  }
  const shop = await api(path, { method: id == null ? 'POST' : 'PATCH', body })
  if (id != null && id === selectedShop.value?.id) {
    selectedShop.value = { ...selectedShop.value, ...body, ...shop }
  }
  if (dialogKind.value === 'status') return statusAction.value + '成功。'
  if (id == null) {
    shopPage.value = 1
    return '店铺已新增。'
  }
  return '店铺信息已保存。'
}

async function moderateReview() {
  const text = reason.value.trim()
  if (!text) throw new Error('请填写下架原因。')
  const { id, version } = selectedReview.value
  await api('/admin/reviews/' + encodeURIComponent(id) + '/moderation', {
    method: 'PATCH',
    body: { version, reason: text },
  })
  return '点评已下架，公开评分和点评数已更新。'
}

async function saveDialog() {
  if (saving.value || (dialogKind.value === 'review' && reviewConflict.value)) return
  const moderating = dialogKind.value === 'review'
  saving.value = true
  dialogError.value = ''
  try {
    success.value = await (moderating ? moderateReview() : writeShop())
    dialog.value?.close()
    if (moderating) await Promise.all([loadShops(), loadReviews()])
    else await loadShops()
  } catch (error) {
    if (moderating && error.status === 409) {
      reviewConflict.value = true
      dialogError.value = '这条点评已更新。请关闭窗口，核对列表中的最新记录后再处理。'
      await Promise.all([loadShops(), loadReviews()])
    } else {
      dialogError.value = error.message
    }
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  loadCategories()
  loadShops()
})

onUnmounted(() => {
  categoryRequest?.abort()
  shopRequest?.abort()
  reviewRequest?.abort()
})
</script>

<template>
  <main class="shell admin-page" id="main-content" tabindex="-1">
    <header class="admin-intro">
      <div>
        <p class="eyebrow">管理后台</p>
        <h1>店铺与点评管理</h1>
        <p>维护公开店铺信息，按店铺处理用户点评。</p>
      </div>
      <button
        class="button button-primary"
        type="button"
        :disabled="categoryLoading || Boolean(categoryError) || saving"
        @click="openShopForm()"
      >新增店铺</button>
    </header>

    <p v-if="success" class="notice admin-success" role="status">{{ success }}</p>

    <section class="panel admin-panel" aria-labelledby="admin-shops-title">
      <div class="section-heading">
        <h2 id="admin-shops-title">店铺列表</h2>
        <span v-if="!shopLoading && !shopError" class="result-count">{{ shopTotal }} 家店铺</span>
      </div>

      <form class="shop-filters" aria-label="筛选店铺" @submit.prevent="applyShopFilters">
        <label class="field">
          <span>店名关键词</span>
          <input v-model="keyword" type="search" placeholder="输入店铺名称" maxlength="100">
        </label>
        <label class="field">
          <span>分类</span>
          <select v-model="categoryId" :disabled="categoryLoading || Boolean(categoryError)">
            <option value="">全部分类</option>
            <option v-for="category in categoryOptions" :key="category.id" :value="category.id">
              {{ category.name }}
            </option>
          </select>
        </label>
        <label class="field">
          <span>状态</span>
          <select v-model="shopStatus">
            <option value="">全部状态</option>
            <option v-for="(label, status) in shopStatuses" :key="status" :value="status">{{ label }}</option>
          </select>
        </label>
        <button type="submit" class="button" :disabled="shopLoading">筛选</button>
      </form>
      <div v-if="categoryError" class="notice notice-error state-message" role="alert">
        <span>分类加载失败。{{ categoryError }}</span>
        <button class="button" type="button" @click="loadCategories">重试分类</button>
      </div>

      <div v-if="shopLoading" class="state-message" role="status">正在加载店铺…</div>
      <div v-else-if="shopError" class="notice notice-error state-message" role="alert">
        <span>{{ shopError }}</span>
        <button class="button" type="button" @click="loadShops">重试</button>
      </div>
      <div v-else-if="shopRows.length === 0" class="state-message" role="status">没有符合条件的店铺。</div>
      <template v-else>
        <div class="shop-columns" aria-hidden="true">
          <span>店铺 / 地址</span><span>分类</span><span>状态</span><span>公开评分</span><span>操作</span>
        </div>
        <ul class="data-list shop-list" aria-label="店铺">
          <li v-for="shop in shopRows" :key="shop.id" class="shop-row">
            <div class="shop-identity">
              <h3>{{ shop.name }}</h3>
              <p>{{ shop.address }}</p>
            </div>
            <span class="shop-category">{{ shop.category?.name || categoryOptions.find(category => category.id === shop.category_id)?.name || '—' }}</span>
            <span class="status-pill" :data-status="shop.status">{{ shopStatuses[shop.status] ?? shop.status }}</span>
            <div class="shop-score">
              <strong>{{ formatScore(shop) }}</strong>
              <span>{{ shop.review_count ?? 0 }} 条点评</span>
            </div>
            <div class="row-actions">
              <button
                class="button"
                type="button"
                :disabled="categoryLoading || Boolean(categoryError) || saving"
                @click="openShopForm(shop)"
              >编辑</button>
              <button class="button" type="button" :disabled="saving" @click="confirmStatus(shop)">
                {{ shop.status === 'published' ? '下架' : '上架' }}
              </button>
              <button
                class="button review-select"
                type="button"
                :aria-pressed="selectedShop?.id === shop.id"
                @click="selectShop(shop)"
              >查看点评</button>
            </div>
          </li>
        </ul>
        <nav v-if="shopPages > 1" class="pager" aria-label="店铺分页">
          <button class="button" type="button" :disabled="shopPage === 1" @click="changeShopPage(-1)">上一页</button>
          <span>第 {{ shopPage }} / {{ shopPages }} 页</span>
          <button class="button" type="button" :disabled="shopPage === shopPages" @click="changeShopPage(1)">下一页</button>
        </nav>
      </template>
    </section>

    <section class="panel admin-panel" aria-labelledby="admin-reviews-title">
      <div class="section-heading review-section-heading">
        <div>
          <h2 id="admin-reviews-title" ref="reviewHeading" tabindex="-1">点评管理</h2>
          <p v-if="selectedShop" class="current-shop">{{ selectedShop.name }}</p>
        </div>
        <label v-if="selectedShop" class="field review-filter">
          <span>点评状态</span>
          <select v-model="reviewStatus" @change="applyReviewFilter">
            <option value="">全部状态</option>
            <option v-for="(label, status) in reviewStatuses" :key="status" :value="status">{{ label }}</option>
          </select>
        </label>
      </div>
      <div v-if="!selectedShop" class="state-message">在上方选择一家店铺查看点评。</div>
      <div v-else-if="reviewLoading" class="state-message" role="status">正在加载点评…</div>
      <div v-else-if="reviewError" class="notice notice-error state-message" role="alert">
        <span>{{ reviewError }}</span>
        <button class="button" type="button" @click="loadReviews">重试</button>
      </div>
      <div v-else-if="reviewRows.length === 0" class="state-message" role="status">没有符合条件的点评。</div>
      <template v-else>
        <ul class="data-list" aria-label="店铺点评">
          <li v-for="review in reviewRows" :key="review.id" class="review-row">
            <div class="review-content">
              <div class="review-meta">
                <strong>{{ review.author?.username ?? review.author_name ?? '用户' }}</strong>
                <span class="review-stars" :aria-label="review.rating + ' 星'" role="img">★ {{ review.rating }}</span>
                <span class="status-pill" :data-status="review.status">{{ reviewStatuses[review.status] ?? review.status }}</span>
                <span v-if="review.is_demo" class="status-pill">演示点评</span>
              </div>
              <time v-if="review.published_at" :datetime="review.published_at">{{ formatDate(review.published_at) }}</time>
              <p class="review-text">{{ review.content }}</p>
              <p v-if="review.moderation_reason" class="moderation-reason">
                <strong>下架原因</strong> {{ review.moderation_reason }}
              </p>
            </div>
            <button
              v-if="review.status === 'published'"
              class="button moderate-button"
              type="button"
              :disabled="saving"
              @click="openModeration(review)"
            >下架点评</button>
          </li>
        </ul>
        <nav v-if="reviewPages > 1" class="pager" aria-label="点评分页">
          <button class="button" type="button" :disabled="reviewPage === 1" @click="changeReviewPage(-1)">上一页</button>
          <span>第 {{ reviewPage }} / {{ reviewPages }} 页</span>
          <button class="button" type="button" :disabled="reviewPage === reviewPages" @click="changeReviewPage(1)">下一页</button>
        </nav>
      </template>
    </section>

    <dialog ref="dialog" class="admin-dialog" aria-labelledby="admin-dialog-title" @cancel.prevent="closeDialog">
      <form class="dialog-form" @submit.prevent="saveDialog">
        <h2 id="admin-dialog-title">{{ dialogTitle }}</h2>
        <template v-if="dialogKind === 'shop'">
          <div class="shop-form">
            <label class="field">
              <span>店铺名称</span>
              <input v-model="shopForm.name" type="text" required maxlength="100" autofocus>
            </label>
            <label class="field">
              <span>分类</span>
              <select v-model="shopForm.category_id" required>
                <option value="" disabled>选择餐饮分类</option>
                <option v-for="category in categoryOptions" :key="category.id" :value="category.id">
                  {{ category.name }}
                </option>
              </select>
            </label>
            <label class="field wide-field">
              <span>地址</span>
              <input v-model="shopForm.address" type="text" required maxlength="255">
            </label>
            <label class="field">
              <span>营业时间</span>
              <input v-model="shopForm.business_hours" type="text" maxlength="120" placeholder="例如 10:00–21:00">
            </label>
            <label class="field">
              <span>状态</span>
              <select v-model="shopForm.status" required>
                <option v-for="(label, status) in shopStatuses" :key="status" :value="status">{{ label }}</option>
              </select>
            </label>
            <p id="admin-coordinate-hint" class="form-hint wide-field">坐标采用高德地图坐标系，经纬度同时填写或同时留空。</p>
            <label class="field">
              <span>经度</span>
              <input v-model="shopForm.lng" type="number" min="-180" max="180" step="0.000001" inputmode="decimal" aria-describedby="admin-coordinate-hint">
            </label>
            <label class="field">
              <span>纬度</span>
              <input v-model="shopForm.lat" type="number" min="-90" max="90" step="0.000001" inputmode="decimal" aria-describedby="admin-coordinate-hint">
            </label>
          </div>
        </template>
        <template v-else-if="dialogKind === 'status'">
          <p class="dialog-copy">
            <strong>{{ editedShop?.name }}</strong>
            {{ newStatus === 'hidden' ? '下架后将隐藏公开页面并暂停接收新点评。' : '上架后将出现在公开查询结果中。' }}
          </p>
        </template>
        <template v-else-if="dialogKind === 'review'">
          <p class="dialog-copy">下架后，这条点评及图片将从公开页面隐藏，作者在该店的发布资格将被取消。</p>
          <label class="field">
            <span>下架原因</span>
            <textarea v-model="reason" required maxlength="255" rows="3" placeholder="说明点评下架的原因" autofocus></textarea>
          </label>
        </template>
        <p v-if="dialogError" class="notice notice-error" role="alert">{{ dialogError }}</p>
        <div class="dialog-actions">
          <button class="button" type="button" :disabled="saving" @click="closeDialog">
            {{ reviewConflict && dialogKind === 'review' ? '关闭' : '取消' }}
          </button>
          <button
            class="button"
            :class="dialogKind === 'review' || (dialogKind === 'status' && newStatus === 'hidden') ? 'button-danger' : 'button-primary'"
            type="submit"
            :disabled="saving || (dialogKind === 'review' && reviewConflict)"
          >{{ saving ? '正在提交…' : dialogKind === 'shop' ? '保存店铺' : '确认' + (dialogKind === 'status' ? statusAction : '下架点评') }}</button>
        </div>
      </form>
    </dialog>
  </main>
</template>

<style scoped>
.admin-page {
  display: grid;
  gap: 1.25rem;
  padding-top: clamp(1.75rem, 5vw, 4.5rem);
  padding-bottom: 4rem;
}
.admin-intro, .section-heading {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
}
.admin-intro { align-items: flex-end; margin-bottom: .5rem; }
.admin-intro h1 { margin: .25rem 0 .5rem; font-size: clamp(1.8rem, 4vw, 3rem); }
.admin-intro p:last-child, .current-shop { color: var(--muted); margin: 0; }
.admin-intro > button { flex-shrink: 0; }
.admin-panel { padding: clamp(1rem, 3.3vw, 1.8rem); min-width: 0; }
.section-heading { margin-bottom: 1rem; }
.section-heading h2, .dialog-form h2 { margin: 0; font-size: 1.25rem; }
.result-count, .shop-category, .shop-identity p, .shop-score span, .review-content time, .form-hint {
  color: var(--muted);
  font-size: .875rem;
}
.shop-filters {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 1fr) minmax(0, 1fr) auto;
  align-items: end;
  gap: .75rem;
  margin-bottom: 1.25rem;
}
.admin-page :is(.field, input, select, textarea) { min-width: 0; }
.admin-page :is(input, select, textarea) { width: 100%; font-size: 1rem; }
.admin-page .field { display: grid; gap: .35rem; }
.admin-page .field > span { font-size: .85rem; font-weight: 650; }
.admin-page :is(input, select, textarea) {
  padding: .6rem .7rem;
  color: var(--ink);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: .55rem;
}
.admin-page :is(button, input, select) { min-height: 2.75rem; }
.admin-page textarea { resize: vertical; }
.state-message {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: .65rem;
  padding: .85rem .95rem;
  border-radius: .65rem;
  color: var(--muted);
  background: var(--background);
}
.state-message + .state-message { margin-top: .5rem; }
.state-message.notice-error { color: #8f3325; background: #fff0eb; }
.admin-success { margin: 0; }
.data-list { list-style: none; margin: 0; padding: 0; }
.shop-columns, .shop-row {
  display: grid;
  grid-template-columns: minmax(0, 2.4fr) minmax(0, .8fr) minmax(0, .75fr) minmax(0, .95fr) minmax(13.5rem, 1fr);
  gap: .65rem;
  align-items: center;
}
.shop-columns {
  padding: .6rem .75rem;
  border-radius: .55rem;
  color: var(--muted);
  background: var(--background);
  font-size: .83rem;
  font-weight: 700;
}
.shop-row, .review-row { padding: .85rem .75rem; border-bottom: 1px solid var(--border); overflow-wrap: anywhere; }
.shop-identity h3 { font-size: 1rem; margin: 0; }
.shop-identity p { margin: .2rem 0 0; }
.status-pill {
  display: inline-flex;
  justify-self: start;
  align-items: center;
  width: fit-content;
  padding: .15rem .5rem;
  border-radius: 999px;
  color: var(--muted);
  background: var(--background);
  white-space: nowrap;
  font-size: .78rem;
  font-weight: 700;
}
.status-pill[data-status="published"] { color: #205e42; background: #e5f2e7; }
.status-pill[data-status="removed"], .status-pill[data-status="hidden"] { color: #923c2d; background: #faebe5; }
.shop-score { display: grid; gap: .1rem; font-size: .9rem; }
.row-actions, .review-meta, .pager, .dialog-actions { display: flex; flex-wrap: wrap; align-items: center; gap: .45rem; }
.row-actions .button, .moderate-button { font-size: .82rem; padding-inline: .65rem; }
.review-select[aria-pressed="true"] { color: var(--accent); border-color: var(--accent); }
.current-shop { margin-top: .3rem; overflow-wrap: anywhere; }
.review-section-heading { align-items: center; }
.review-filter { flex: 0 1 10rem; }
.review-row { display: flex; justify-content: space-between; align-items: flex-start; gap: .75rem; }
.review-content { min-width: 0; }
.review-content time { display: block; margin-top: .2rem; }
.review-stars { color: #88571d; white-space: nowrap; }
.review-text { margin: .45rem 0 0; white-space: pre-wrap; }
.moderation-reason { margin: .45rem 0 0; color: #8f3325; font-size: .9rem; }
.moderation-reason strong { margin-right: .25rem; }
.moderate-button { color: #8f3325; flex: none; }
.pager { justify-content: center; margin-top: 1rem; font-size: .9rem; }
.admin-dialog {
  width: min(36rem, calc(100vw - 2rem));
  max-height: calc(100vh - 2rem);
  max-height: calc(100dvh - 2rem);
  padding: 0;
  border: 1px solid var(--border);
  border-radius: 1rem;
  background: var(--surface);
  color: var(--ink);
  box-shadow: 0 12px 48px #172a2538;
}
.admin-dialog::backdrop { background: #182e28a0; }
.dialog-form { display: grid; padding: clamp(1rem, 4vw, 1.65rem); gap: 1rem; }
.dialog-form p { margin: 0; }
.dialog-copy { color: var(--muted); overflow-wrap: anywhere; }
.shop-form { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .75rem; }
.wide-field { grid-column: 1 / -1; }
.dialog-actions { justify-content: flex-end; }

@media (max-width: 840px) {
  .shop-columns { display: none; }
  .shop-row { grid-template-columns: minmax(0, 2fr) minmax(0, 1fr) auto; }
  .row-actions { grid-column: 1 / -1; }
}
@media (max-width: 570px) {
  .admin-intro, .review-row { align-items: flex-start; flex-direction: column; }
  .shop-filters { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .shop-filters > :first-child, .shop-filters > button { grid-column: 1 / -1; }
  .shop-row, .review-row { padding-inline: 0; }
  .shop-row { grid-template-columns: minmax(0, 1fr) auto; }
  .shop-identity { grid-column: 1 / -1; }
  .shop-score { grid-column: 1 / -1; display: flex; align-items: baseline; column-gap: .45rem; }
  .dialog-actions .button { flex: 1; }
}
</style>
