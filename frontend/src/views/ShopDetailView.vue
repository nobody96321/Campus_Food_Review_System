<script>
let suspendedDraft = null
</script>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { api } from '../api.js'
import { session } from '../auth.js'
import CampusMap from '../components/CampusMap.vue'
import ReviewComposer from '../components/ReviewComposer.vue'

const route = useRoute()
const router = useRouter()
const shopId = computed(() => String(route.params.id ?? ''))
const accountId = computed(() => session.user?.id ?? null)
const normalUser = computed(() => session.user?.role === 'user')
const sameId = (first, second) => first != null && second != null && String(first) === String(second)
const own = (review) => normalUser.value && (sameId(myReview.value?.id, review.id) || sameId(review.author?.id, accountId.value))
const backLink = computed(() => {
  const from = route.query.from
  if (typeof from === 'string' && from.startsWith('/') && !from.startsWith('//') && router.resolve(from).name === 'browse') {
    return from
  }
  return { name: 'browse' }
})
const loginLink = computed(() => ({ name: 'login', query: { redirect: route.fullPath } }))

const shop = ref(null)
const loadingShop = ref(true)
const shopError = ref('')
const missingShop = ref(false)
const reviews = ref([])
const loadingReviews = ref(true)
const reviewsError = ref('')
const total = ref(0)
const page = ref(1)
const pageSize = 6
const pages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const myReview = ref(null)
const canReview = ref(null)
const ownReview = computed(() => normalUser.value ? myReview.value ?? reviews.value.find(own) : null)
const hasLocation = computed(() => shop.value?.lng != null && shop.value?.lat != null)
const score = computed(() => shop.value?.avg_rating == null ? null : Number(shop.value.avg_rating).toFixed(1))

function emptyDraft(ownerId = accountId.value) {
  return { ownerId, editId: null, version: null, rating: 0, content: '', retainedImages: [], files: [] }
}

const draft = ref(emptyDraft())
const composer = ref(null)
const saving = ref(false)
const notice = ref('')
const formError = ref('')
const conflict = ref(false)
const pendingDelete = ref(null)
const deleteDialog = ref(null)
const photoDialog = ref(null)
const enlarged = ref(null)
const photoError = ref(false)
let shopRequest
let reviewsRequest
let currentMutation

const hasDraft = computed(() => Boolean(draft.value.editId != null || draft.value.rating
  || draft.value.content || draft.value.files.length))
const hasRights = computed(() => normalUser.value && (draft.value.editId != null
  || (!ownReview.value && canReview.value !== false)))
const showComposer = computed(() => hasDraft.value || hasRights.value)
const imageUrl = (image) => '/api/v1/review-images/' + encodeURIComponent(image.id)
const shopPath = (id = shopId.value) => '/shops/' + encodeURIComponent(id)
const reviewPath = (id) => '/reviews/' + encodeURIComponent(id)

function formatDate(date) {
  if (!date) return ''
  const hasZone = /(?:Z|[+-]\d\d:?\d\d)$/i.test(date)
  const value = new Date(hasZone ? date : date.replace(' ', 'T') + 'Z')
  return Number.isNaN(value.getTime()) ? '' : new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium' }).format(value)
}

function stars(rating) {
  return Array.from({ length: 5 }, (_, index) => index < Math.round(rating) ? '★' : '☆').join('')
}

async function refreshShop() {
  shopRequest?.abort()
  const request = new AbortController()
  shopRequest = request
  loadingShop.value = true
  shopError.value = ''
  missingShop.value = false
  try {
    const result = await api(shopPath(), { signal: request.signal })
    if (!request.signal.aborted) shop.value = result
  } catch (error) {
    if (request.signal.aborted) return
    missingShop.value = error.status === 404
    if (missingShop.value) shop.value = null
    shopError.value = missingShop.value ? '这家店铺可能已下架，或链接已失效。' : error.message
  } finally {
    if (!request.signal.aborted) loadingShop.value = false
  }
}

async function refreshReviews(nextPage = page.value) {
  reviewsRequest?.abort()
  const request = new AbortController()
  reviewsRequest = request
  loadingReviews.value = true
  reviewsError.value = ''
  try {
    const result = await api(shopPath() + '/reviews', {
      query: { page: nextPage, page_size: pageSize },
      signal: request.signal,
    })
    if (request.signal.aborted) return
    total.value = result.total
    if (nextPage > pages.value) {
      await refreshReviews(pages.value)
      return
    }
    reviews.value = result.items
    page.value = result.page ?? nextPage
    myReview.value = result.my_review ?? null
    canReview.value = result.can_review ?? null
  } catch (error) {
    if (!request.signal.aborted) reviewsError.value = error.message
  } finally {
    if (!request.signal.aborted) loadingReviews.value = false
  }
}

function refreshDetail(nextPage = page.value) {
  return Promise.all([refreshShop(), refreshReviews(nextPage)])
}

function preserveDraft() {
  if (hasDraft.value && draft.value.ownerId != null) {
    suspendedDraft = { shopId: shopId.value, draft: { ...draft.value } }
  }
}

function restoreDraft() {
  if (!normalUser.value) return
  if (suspendedDraft?.shopId === shopId.value && sameId(suspendedDraft.draft.ownerId, accountId.value)) {
    draft.value = suspendedDraft.draft
    suspendedDraft = null
    notice.value = '已恢复刚才填写的点评。'
  } else if (!sameId(draft.value.ownerId, accountId.value)) {
    clearDraft()
  }
}

watch([shopId, accountId], ([id, user], [previousShop, previousUser] = []) => {
  if (id !== previousShop) {
    shop.value = null
    reviews.value = []
    total.value = 0
    myReview.value = null
    canReview.value = null
    page.value = 1
    deleteDialog.value?.close()
    photoDialog.value?.close()
    currentMutation = null
    saving.value = false
    notice.value = ''
    clearDraft()
    restoreDraft()
    void refreshDetail(1)
  } else if (user !== previousUser && user != null) {
    myReview.value = null
    canReview.value = null
    restoreDraft()
    void refreshReviews()
  }
}, { immediate: true })

function handleVisibility() {
  if (document.visibilityState === 'visible' && shop.value && !saving.value) void refreshDetail()
}

function handleLogout() {
  suspendedDraft = null
  myReview.value = null
  canReview.value = null
  clearDraft()
}

onMounted(() => {
  document.addEventListener('visibilitychange', handleVisibility)
  window.addEventListener('campus:logout', handleLogout)
})
onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', handleVisibility)
  window.removeEventListener('campus:logout', handleLogout)
  currentMutation = null
  shopRequest?.abort()
  reviewsRequest?.abort()
})

function clearDraft() {
  draft.value = emptyDraft()
  formError.value = ''
  conflict.value = false
}

function updateDraft(field, value) {
  draft.value = { ...draft.value, [field]: value }
  if (!conflict.value) formError.value = ''
}

async function startEdit(review) {
  notice.value = ''
  clearDraft()
  draft.value = {
    ...emptyDraft(),
    editId: review.id,
    version: review.version,
    rating: review.rating,
    content: review.content,
    retainedImages: [...(review.images ?? [])],
  }
  await nextTick()
  composer.value?.focus()
}

function adoptLatestVersion() {
  if (!ownReview.value || !sameId(ownReview.value.id, draft.value.editId)) return
  const latestImages = ownReview.value.images ?? []
  draft.value = {
    ...draft.value,
    version: ownReview.value.version,
    retainedImages: draft.value.retainedImages.filter((image) => latestImages.some((latest) => sameId(latest.id, image.id))),
  }
  conflict.value = false
  formError.value = ''
}

async function saveReview() {
  if (saving.value || conflict.value || !hasRights.value) return
  const { rating, content, files, retainedImages, editId, version } = draft.value
  const trimmed = content.trim()
  if (!Number.isInteger(rating) || rating < 1 || rating > 5) {
    formError.value = '请选择 1～5 星评分。'
    return
  }
  if (![...trimmed].length || [...trimmed].length > 500) {
    formError.value = '点评正文须为 1～500 字。'
    return
  }
  const body = new FormData()
  body.append('rating', String(rating))
  body.append('content', trimmed)
  for (const file of files) body.append('files', file)
  if (editId != null) {
    body.append('version', String(version))
    for (const image of retainedImages) body.append('retained_image_ids', String(image.id))
  }
  const id = shopId.value
  const editing = editId != null
  const mutation = Symbol()
  currentMutation = mutation
  saving.value = true
  formError.value = ''
  notice.value = ''
  try {
    await api(editing ? reviewPath(editId) : shopPath(id) + '/reviews', { method: editing ? 'PATCH' : 'POST', body })
    if (currentMutation !== mutation) return
    clearDraft()
    notice.value = editing ? '点评已更新。' : '点评已发布。'
    await refreshDetail(editing ? page.value : 1)
  } catch (error) {
    if (currentMutation !== mutation) return
    if (error.status === 401) preserveDraft()
    formError.value = error.status === 401 ? '登录已失效。重新登录后可继续提交刚才的点评。' : error.message
    if (error.status === 409) {
      conflict.value = editing
      await refreshDetail()
    }
  } finally {
    if (currentMutation === mutation) saving.value = false
  }
}

function confirmDelete(review) {
  pendingDelete.value = review
  deleteDialog.value?.showModal()
}

async function deleteReview() {
  if (!pendingDelete.value || saving.value) return
  const { id, version } = pendingDelete.value
  deleteDialog.value?.close()
  formError.value = ''
  notice.value = ''
  const mutation = Symbol()
  currentMutation = mutation
  saving.value = true
  try {
    await api(reviewPath(id), { method: 'DELETE', query: { version } })
    if (currentMutation !== mutation) return
    clearDraft()
    notice.value = '点评已删除。你仍可发表新的点评。'
    await refreshDetail()
  } catch (error) {
    if (currentMutation !== mutation) return
    formError.value = error.message
    if (error.status === 409) await refreshDetail()
  } finally {
    if (currentMutation === mutation) saving.value = false
  }
}

async function viewPhoto(image, index) {
  photoError.value = false
  enlarged.value = { url: imageUrl(image), label: '点评图片 ' + (index + 1) }
  await nextTick()
  photoDialog.value?.showModal()
}
</script>

<template>
  <div class="shell detail-page">
    <RouterLink class="back-link" :to="backLink">← 返回找店</RouterLink>
    <div v-if="loadingShop && !shop" class="panel detail-status" role="status">正在加载店铺信息…</div>
    <div v-else-if="!shop" class="panel detail-status">
      <h1>{{ missingShop ? '暂时找不到这家店' : '店铺信息加载失败' }}</h1>
      <p>{{ shopError }}</p>
      <RouterLink v-if="missingShop" class="button button-primary" :to="backLink">查看其他店铺</RouterLink>
      <button v-else type="button" class="button" @click="refreshDetail()">重新加载</button>
    </div>
    <template v-else>
      <p v-if="shopError" class="notice notice-error" role="alert">
        {{ shopError }} <button class="inline-action" type="button" @click="refreshShop">重试</button>
      </p>
      <div class="shop-overview">
        <header class="panel shop-summary">
          <p class="eyebrow">{{ shop.category?.name || '校园周边餐饮' }}</p>
          <h1>{{ shop.name }}</h1>
          <div class="shop-score">
            <template v-if="score !== null">
              <strong>{{ score }}</strong>
              <span class="score-stars" aria-hidden="true">{{ stars(score) }}</span>
              <span class="score-count">{{ shop.review_count }} 条点评</span>
            </template>
            <strong v-else class="unrated">暂无评分</strong>
          </div>
          <dl class="shop-facts">
            <div><dt>店铺地址</dt><dd>{{ shop.address }}</dd></div>
            <div><dt>营业时间</dt><dd>{{ shop.business_hours || '暂未登记' }}</dd></div>
          </dl>
          <button v-if="normalUser && !ownReview && canReview !== false" class="button button-primary jump-to-composer" type="button"
            @click="composer?.focus()">写点评</button>
        </header>
        <section class="panel shop-map" aria-label="店铺位置">
          <h2>店铺位置</h2>
          <CampusMap v-if="hasLocation" :shops="[shop]" compact />
          <p v-else class="map-empty">这家店暂未登记地图坐标，可按上方地址查找。</p>
        </section>
      </div>

      <div class="detail-content">
        <section class="panel review-library" aria-labelledby="shop-reviews-title">
          <div class="section-heading">
            <h2 id="shop-reviews-title">店铺点评</h2>
            <span class="score-count">{{ shop.review_count }} 条公开点评</span>
          </div>
          <p v-if="notice" class="notice detail-notice" role="status">{{ notice }}</p>
          <div v-if="reviewsError" class="notice notice-error" role="alert">
            {{ reviewsError }} <button class="inline-action" type="button" @click="refreshReviews()">重试</button>
          </div>
          <p v-if="loadingReviews && !reviews.length" role="status" class="review-empty">正在加载点评…</p>
          <p v-else-if="!reviewsError && !reviews.length" class="review-empty">这家店还没有公开点评。</p>
          <ul v-if="reviews.length" class="review-list" :aria-busy="loadingReviews">
            <li v-for="review in reviews" :key="review.id" class="review-item">
              <article>
                <header class="review-author">
                  <div class="author-initial" aria-hidden="true">{{ [...(review.author?.username || '食')][0] }}</div>
                  <div class="author-meta">
                    <strong>{{ review.author?.username || '校园访客' }}</strong>
                    <time :datetime="review.published_at">{{ formatDate(review.published_at) }}</time>
                  </div>
                  <span v-if="review.is_demo" class="demo-label">演示点评</span>
                </header>
                <p class="review-stars" :aria-label="review.rating + ' 星'" role="img">{{ stars(review.rating) }}</p>
                <p class="review-text">{{ review.content }}</p>
                <ul v-if="review.images?.length" class="review-pictures" aria-label="点评图片">
                  <li v-for="(picture, index) in review.images" :key="picture.id">
                    <button type="button" :aria-label="'查看大图 ' + (index + 1)" @click="viewPhoto(picture, index)">
                      <img :src="imageUrl(picture)" alt="" loading="lazy" />
                    </button>
                  </li>
                </ul>
                <div v-if="own(review)" class="review-actions">
                  <button class="button" type="button" :disabled="saving" @click="startEdit(review)">编辑</button>
                  <button class="button delete-link" type="button" :disabled="saving" @click="confirmDelete(review)">删除</button>
                </div>
              </article>
            </li>
          </ul>
          <nav v-if="pages > 1" class="review-pagination" aria-label="点评分页">
            <button type="button" class="button" :disabled="page <= 1 || loadingReviews" @click="refreshReviews(page - 1)">上一页</button>
            <span aria-live="polite">{{ page }} / {{ pages }}</span>
            <button type="button" class="button" :disabled="page >= pages || loadingReviews" @click="refreshReviews(page + 1)">下一页</button>
          </nav>
        </section>

        <section ref="composer" class="panel composer-panel" tabindex="-1" aria-labelledby="review-composer-title">
          <h2 id="review-composer-title">{{ draft.editId == null ? '写点评' : '编辑点评' }}</h2>
          <div v-if="formError" class="notice notice-error" role="alert">{{ formError }}</div>
          <div v-if="conflict && ownReview && sameId(ownReview.id, draft.editId)" class="conflict-note">
            <p>此点评已更新。可保留当前输入，按最新版本继续编辑。</p>
            <button class="button" type="button" @click="adoptLatestVersion">使用最新版本</button>
          </div>
          <p v-if="!session.ready" class="composer-hint" role="status">正在检查登录状态…</p>
          <template v-else-if="!session.user">
            <p class="composer-hint">{{ hasDraft ? '重新登录后即可继续使用已填内容。' : '登录后可分享用餐体验。' }}</p>
            <RouterLink class="button button-primary" :to="loginLink" @click="preserveDraft">登录</RouterLink>
            <RouterLink v-if="!hasDraft" class="button registration-link" :to="{ name: 'register', query: { redirect: route.fullPath } }">注册</RouterLink>
          </template>
          <p v-else-if="!normalUser" class="composer-hint">管理员可在后台处理点评。</p>
          <template v-else-if="ownReview && draft.editId == null">
            <p class="composer-hint">你已经为这家店发布过点评。</p>
            <div class="review-actions">
              <button class="button" type="button" :disabled="saving" @click="startEdit(ownReview)">编辑我的点评</button>
              <button class="button delete-link" type="button" :disabled="saving" @click="confirmDelete(ownReview)">删除我的点评</button>
            </div>
          </template>
          <p v-else-if="canReview === false && draft.editId == null" class="composer-hint">当前账号无法为这家店发布点评。</p>
          <ReviewComposer v-if="showComposer" :key="draft.editId ?? 'new'" :draft="draft" :saving="saving"
            :disabled="!hasRights || conflict || loadingReviews" :image-url="imageUrl" @update="updateDraft"
            @submit="saveReview" @cancel="clearDraft" />
        </section>
      </div>
    </template>

    <dialog ref="deleteDialog" class="detail-dialog" aria-labelledby="delete-review-title" @close="pendingDelete = null">
      <h2 id="delete-review-title">删除这条点评？</h2>
      <p>点评和图片将移出公开页面，评分也会更新。</p>
      <div class="dialog-actions">
        <button autofocus class="button" type="button" @click="deleteDialog.close()">取消</button>
        <button class="button button-danger" type="button" @click="deleteReview">确认删除</button>
      </div>
    </dialog>
    <dialog ref="photoDialog" class="detail-dialog photo-dialog" aria-label="点评图片预览" @close="enlarged = null"
      @click.self="photoDialog.close()">
      <div v-if="enlarged" class="photo-frame">
        <button class="button" type="button" autofocus @click="photoDialog.close()">关闭大图</button>
        <img v-if="!photoError" :src="enlarged.url" :alt="enlarged.label" @error="photoError = true" />
        <p v-else role="status">这张图片暂时无法查看。</p>
      </div>
    </dialog>
  </div>
</template>

<style scoped>
.detail-page { padding-block: clamp(1.25rem, 4vw, 2.2rem) 3rem; }
.back-link { display: inline-flex; margin-bottom: 1.1rem; color: var(--accent); font-weight: 700; text-decoration: none; }
.back-link:hover { text-decoration: underline; }
.detail-status { padding: clamp(1rem, 4vw, 2rem); }
.detail-status h1, .shop-map h2, .section-heading h2, .composer-panel h2 { margin: 0; }
.shop-overview, .detail-content { display: grid; gap: 1.15rem; align-items: start; }
.shop-overview { grid-template-columns: minmax(0, 1.2fr) minmax(0, 0.8fr); margin-bottom: 1.15rem; align-items: stretch; }
.detail-content { grid-template-columns: minmax(0, 1.2fr) minmax(0, 0.8fr); }
.shop-summary { padding: clamp(1.2rem, 4vw, 2.35rem); background: linear-gradient(140deg, #e5eee6 0%, var(--surface) 82%); }
.shop-summary .eyebrow { margin: 0 0 0.65rem; }
.shop-summary h1 { font-size: clamp(1.75rem, 4.5vw, 3.35rem); line-height: 1.16; letter-spacing: -0.035em; margin: 0 0 1rem; overflow-wrap: anywhere; }
.shop-score { display: flex; flex-wrap: wrap; align-items: center; gap: 0.55rem; margin-bottom: 1.25rem; }
.shop-score strong { color: var(--accent); font-size: 2rem; line-height: 1; }
.shop-score .unrated { font-size: 1rem; }
.score-count { color: var(--muted); font-size: 0.86rem; }
.score-stars, .review-stars { color: #9b5e14; letter-spacing: 0.08em; }
.shop-facts { display: grid; gap: 0.8rem; margin: 0; padding-top: 1rem; border-top: 1px solid var(--border); }
.shop-facts div { display: grid; grid-template-columns: 4.9rem minmax(0, 1fr); gap: 0.55rem; }
.shop-facts dt { color: var(--muted); font-size: 0.9rem; }
.shop-facts dd { margin: 0; overflow-wrap: anywhere; font-weight: 550; }
.jump-to-composer { margin-top: 0.95rem; }
.shop-map, .review-library, .composer-panel { min-width: 0; padding: clamp(1rem, 3vw, 1.5rem); }
.shop-map h2 { margin-bottom: 0.75rem; font-size: 1.1rem; }
.map-empty { display: grid; place-items: center; min-height: 10rem; margin: 0; padding: 0.85rem; border-radius: 0.7rem; background: var(--background); color: var(--muted); font-size: 0.9rem; text-align: center; }
.section-heading { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 0.3rem 0.7rem; }
.section-heading h2, .composer-panel h2 { font-size: 1.3rem; }
.composer-panel h2 { margin-bottom: 0.95rem; }
.composer-panel:focus { outline: 2px solid var(--accent); outline-offset: 3px; }
.composer-hint, .review-empty, .conflict-note p { color: var(--muted); margin: 0.8rem 0; }
.registration-link { margin-inline-start: 0.45rem; }
.detail-notice { color: var(--accent); }
.conflict-note { margin-bottom: 1rem; }
.review-list, .review-pictures { margin: 0; padding: 0; list-style: none; }
.review-item { margin-top: 1.05rem; padding-top: 1.1rem; border-top: 1px solid var(--border); }
.review-author { display: flex; flex-wrap: wrap; align-items: center; gap: 0.55rem; }
.author-initial { display: grid; place-items: center; width: 2.25rem; height: 2.25rem; border-radius: 50%; background: #dceae0; color: var(--accent); font-weight: 700; }
.author-meta { min-width: 0; flex: 1; display: grid; gap: 0.1rem; overflow-wrap: anywhere; }
.author-meta time { color: var(--muted); font-size: 0.82rem; }
.demo-label { align-self: start; padding: 0.22rem 0.5rem; border-radius: 0.4rem; background: #f6ecd7; color: #704810; font-size: 0.75rem; font-weight: 700; }
.review-stars { margin: 0.55rem 0 0.25rem; }
.review-text { margin: 0 0 0.7rem; line-height: 1.65; overflow-wrap: anywhere; white-space: pre-wrap; }
.review-pictures, .review-actions, .review-pagination, .dialog-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 0.55rem; }
.review-pictures li { width: min(5.7rem, 30%); aspect-ratio: 1; }
.review-pictures button { display: block; width: 100%; height: 100%; padding: 0; border: 0; border-radius: 0.6rem; overflow: hidden; background: var(--background); cursor: zoom-in; }
.review-pictures img { display: block; width: 100%; height: 100%; object-fit: cover; }
.review-actions { margin-top: 0.7rem; }
.delete-link { color: #9c392b; }
.review-pagination { justify-content: center; margin-top: 1.25rem; color: var(--muted); }
.inline-action { border: 0; padding: 0.15rem 0.35rem; color: inherit; background: transparent; text-decoration: underline; font: inherit; cursor: pointer; }
.detail-dialog { max-width: min(92vw, 31rem); box-sizing: border-box; padding: 1.25rem; border: 1px solid var(--border); border-radius: 0.95rem; background: var(--surface); color: var(--ink); }
.detail-dialog::backdrop { background: rgb(20 36 30 / 65%); }
.detail-dialog h2 { margin: 0; font-size: 1.2rem; }
.dialog-actions { justify-content: flex-end; }
.photo-dialog { max-width: min(94vw, 68rem); max-height: 94vh; }
.photo-frame { display: grid; justify-items: end; gap: 0.65rem; }
.photo-frame img { display: block; max-width: 100%; max-height: 76vh; object-fit: contain; }
@media (max-width: 850px) {
  .detail-content { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 620px) {
  .shop-overview { grid-template-columns: minmax(0, 1fr); }
  .shop-facts div { grid-template-columns: 4.4rem minmax(0, 1fr); }
}
</style>
