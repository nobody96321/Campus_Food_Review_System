import { randomUUID } from 'node:crypto'
import { categories, createDemoData } from './fixtures.js'
import { ApiError, invalid, readJson, readReviewForm, send } from './http.js'

const prefix = '/api/v1'
const sessionCookie = 'campus_demo_session'
const sessionDuration = 60 * 60
const shopStatuses = ['draft', 'published', 'hidden']

function identity({ id, username, role }) {
  return { id, username, role }
}

function requireRole(user, role) {
  if (!user) throw new ApiError(401, 'AUTH_REQUIRED', '请登录后继续。')
  if (user.role !== role) throw new ApiError(403, 'FORBIDDEN', '当前账号无权执行该操作。')
}

function verifyVersion(review, version) {
  if (review.version !== Number(version)) {
    throw new ApiError(409, 'VERSION_CONFLICT', '点评已发生变化，请重新读取后再操作。')
  }
}

function takePage(items, params) {
  const requestedPage = Number(params.get('page'))
  const requestedSize = Number(params.get('page_size'))
  const page = Number.isSafeInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1
  const page_size = Number.isInteger(requestedSize) && requestedSize > 0 ? Math.min(requestedSize, 100) : 10
  const offset = (page - 1) * page_size
  return { items: items.slice(offset, offset + page_size), total: items.length, page, page_size }
}

function textValue(value) {
  return typeof value === 'string' ? value.trim() : ''
}

function coordinate(value) {
  if (value === null || value === undefined || (typeof value === 'string' && !value.trim())) return null
  return typeof value === 'number' || typeof value === 'string' ? Number(value) : NaN
}

function shopFields(fields) {
  const name = textValue(fields.name)
  const address = textValue(fields.address)
  const business_hours = textValue(fields.business_hours) || null
  const category_id = Number(fields.category_id)
  const lng = coordinate(fields.lng)
  const lat = coordinate(fields.lat)
  const status = fields.status ?? 'draft'

  if (!name || [...name].length > 100) throw invalid('店铺名称须在 1 至 100 字之间。')
  if (!address || [...address].length > 255) throw invalid('店铺地址须在 1 至 255 字之间。')
  if (business_hours && [...business_hours].length > 120) throw invalid('营业信息最多填写 120 字。')
  if (!categories.some((category) => category.id === category_id)) throw invalid('请选择预置餐饮分类。')
  if (!shopStatuses.includes(status)) throw invalid('请选择有效的店铺状态。')
  if ((lng === null) !== (lat === null)) throw invalid('请同时填写经度和纬度。')
  if (lng !== null && (!Number.isFinite(lng) || Math.abs(lng) > 180 || !Number.isFinite(lat) || Math.abs(lat) > 90)) {
    throw invalid('请输入有效的经纬度。')
  }

  return { name, address, business_hours, category_id, lng, lat, status }
}

function filterShops(shops, params) {
  const keyword = (params.get('q') || '').trim().toLowerCase()
  const categoryId = params.get('category_id')
  return shops.filter((shop) => shop.name.toLowerCase().includes(keyword)
    && (!categoryId || String(shop.category_id) === categoryId))
}

function sortReviews(reviews) {
  return reviews.sort((a, b) => b.published_at.localeCompare(a.published_at) || b.id - a.id)
}

function cookieHeader(value, duration) {
  return sessionCookie + '=' + value + '; Path=/api/v1; HttpOnly; SameSite=Lax; Max-Age=' + duration
}

export default function mockCampusApi() {
  const { users, shops, reviews, images } = createDemoData()
  const sessions = new Map()
  let nextImageId = images.size + 1

  function findSession(request) {
    const cookie = (request.headers.cookie || '').split(';').map((item) => item.trim())
      .find((item) => item.startsWith(sessionCookie + '='))
    const token = cookie?.slice(sessionCookie.length + 1)
    const session = sessions.get(token)
    if (session && session.expiresAt <= Date.now()) sessions.delete(token)
    return { token, user: sessions.get(token)?.user }
  }

  function getShop(id, publicOnly = true) {
    const shop = shops.find((item) => item.id === Number(id))
    if (!shop || (publicOnly && shop.status !== 'published')) {
      throw new ApiError(404, 'SHOP_NOT_FOUND', '店铺不存在或已下架。')
    }
    return shop
  }

  function getReview(id) {
    const review = reviews.find((item) => item.id === Number(id))
    if (!review) throw new ApiError(404, 'REVIEW_NOT_FOUND', '点评不存在。')
    return review
  }

  function getOwnReview(shopId, user) {
    return user && reviews.find((review) => review.shop_id === shopId && review.user_id === user.id)
  }

  function shopStats(shopId) {
    const current = reviews.filter((review) => review.shop_id === shopId && review.status === 'published')
    const review_count = current.length
    const sum = current.reduce((total, review) => total + review.rating, 0)
    return { avg_rating: review_count ? Math.round(10 * sum / review_count) / 10 : null, review_count }
  }

  function serializeShop(shop) {
    return { ...shop, category: categories.find((category) => category.id === shop.category_id), ...shopStats(shop.id) }
  }

  function serializeReview(review) {
    const { id, username } = users.find((user) => user.id === review.user_id)
    return {
      id: review.id,
      shop_id: review.shop_id,
      author: { id, username },
      rating: review.rating,
      content: review.content,
      status: review.status,
      version: review.version,
      published_at: review.published_at,
      updated_at: review.updated_at || review.published_at,
      is_demo: review.is_demo,
      moderation_reason: review.moderation_reason || null,
      moderated_at: review.moderated_at || null,
      images: review.imageIds.map((imageId) => ({ id: imageId })),
    }
  }

  function storeImages(newImages) {
    return newImages.map((image) => {
      const id = nextImageId++
      images.set(id, image)
      return id
    })
  }

  function publicImage(id, response) {
    const imageId = Number(id)
    const image = images.get(imageId)
    const review = reviews.find((item) => item.status === 'published' && item.imageIds.includes(imageId))
    if (!image || !review || !shops.some((shop) => shop.id === review.shop_id && shop.status === 'published')) {
      throw new ApiError(404, 'IMAGE_NOT_FOUND', '图片不存在或已下架。')
    }
    response.setHeader('Cache-Control', 'no-store')
    response.setHeader('Content-Type', image.mime)
    response.setHeader('Content-Length', image.bytes.length)
    response.setHeader('X-Content-Type-Options', 'nosniff')
    response.end(image.bytes)
  }

  async function authEndpoint(action, request, response, user, token) {
    if (action === 'me' && request.method === 'GET') {
      if (!user) throw new ApiError(401, 'AUTH_REQUIRED', '请登录后继续。')
      return send(response, 200, identity(user))
    }
    if (action === 'logout' && request.method === 'POST') {
      sessions.delete(token)
      response.setHeader('Set-Cookie', cookieHeader('', 0))
      return send(response, 204)
    }
    if (request.method !== 'POST' || !['login', 'register'].includes(action)) return false

    const { username: rawUsername, password, password_confirmation } = await readJson(request)
    const username = textValue(rawUsername)
    const existing = users.find((account) => account.username.toLowerCase() === username.toLowerCase())

    if (action === 'register') {
      if (!username || [...username].length > 32) throw invalid('用户名须在 1 至 32 字之间。')
      if (typeof password !== 'string' || !password.trim() || [...password].length > 128) {
        throw invalid('密码须在 1 至 128 字之间。')
      }
      if (password !== password_confirmation) throw invalid('两次输入的密码不一致。')
      if (existing) throw new ApiError(409, 'USERNAME_TAKEN', '该用户名已被使用。')
      const registered = { id: users.length + 1, username, password, role: 'user' }
      users.push(registered)
      return send(response, 201, { id: registered.id, username })
    }

    if (!existing?.password || existing.password !== password) {
      throw new ApiError(401, 'INVALID_CREDENTIALS', '用户名或密码有误。')
    }
    sessions.delete(token)
    const newToken = randomUUID()
    sessions.set(newToken, { user: existing, expiresAt: Date.now() + sessionDuration * 1000 })
    response.setHeader('Set-Cookie', cookieHeader(newToken, sessionDuration))
    return send(response, 200, identity(existing))
  }

  async function publicShops(id, section, request, response, params, user) {
    if (!id && request.method === 'GET') {
      const matches = filterShops(shops.filter((shop) => shop.status === 'published'), params)
      if (params.get('view') === 'map') {
        const items = matches.filter(({ lng, lat }) => Number.isFinite(lng) && Number.isFinite(lat)).map(serializeShop)
        return send(response, 200, { items, total: items.length, page: 1, page_size: items.length })
      }
      const page = takePage(matches, params)
      return send(response, 200, { ...page, items: page.items.map(serializeShop) })
    }
    if (!id) return false
    if (!section && request.method === 'GET') return send(response, 200, serializeShop(getShop(id)))
    if (section !== 'reviews') return false

    if (request.method === 'GET') {
      const shop = getShop(id)
      const matches = sortReviews(reviews.filter((review) => review.shop_id === shop.id && review.status === 'published'))
      const page = takePage(matches, params)
      const own = getOwnReview(shop.id, user)
      return send(response, 200, {
        ...page,
        items: page.items.map(serializeReview),
        my_review: own?.status === 'published' ? serializeReview(own) : null,
        can_review: user?.role === 'user' && (!own || own.status === 'deleted'),
      })
    }
    if (request.method !== 'POST') return false

    requireRole(user, 'user')
    const fields = await readReviewForm(request)
    const shop = getShop(id)
    const own = getOwnReview(shop.id, user)
    if (own?.status === 'removed') {
      throw new ApiError(409, 'REVIEW_BLOCKED', '您的点评已因违规下架，无法在此店铺重新发布。')
    }
    if (own?.status === 'published') {
      throw new ApiError(409, 'REVIEW_EXISTS', '您已点评此店铺，可以编辑现有点评。')
    }
    if (fields.retainedImageIds.length) throw invalid('新点评只能上传新的图片。')

    const review = own || { id: reviews.length + 1, shop_id: shop.id, user_id: user.id, version: 0 }
    const now = new Date().toISOString()
    Object.assign(review, {
      rating: fields.rating,
      content: fields.content,
      published_at: now,
      updated_at: now,
      status: 'published',
      version: review.version + 1,
      is_demo: false,
      imageIds: storeImages(fields.images),
    })
    if (!own) reviews.push(review)
    return send(response, 201, { review: serializeReview(review), ...shopStats(shop.id) })
  }

  async function reviewEndpoint(id, request, response, params, user) {
    if (!id || !['PATCH', 'DELETE'].includes(request.method)) return false
    requireRole(user, 'user')
    const fields = request.method === 'PATCH' ? await readReviewForm(request) : null
    const review = getReview(id)
    if (review.user_id !== user.id) throw new ApiError(403, 'FORBIDDEN', '只能操作自己的点评。')
    verifyVersion(review, fields ? fields.version : params.get('version'))
    if (review.status !== 'published') throw new ApiError(409, 'REVIEW_NOT_PUBLISHED', '这条点评已无法修改。')

    if (!fields) {
      review.status = 'deleted'
      review.version++
      review.updated_at = new Date().toISOString()
      review.imageIds.forEach((imageId) => images.delete(imageId))
      review.imageIds = []
      return send(response, 204)
    }

    getShop(review.shop_id)
    if (!fields.retainedImageIds.every((imageId) => review.imageIds.includes(imageId))) {
      throw invalid('保留的图片须来自当前点评。')
    }
    review.imageIds.filter((imageId) => !fields.retainedImageIds.includes(imageId)).forEach((imageId) => images.delete(imageId))
    Object.assign(review, {
      rating: fields.rating,
      content: fields.content,
      updated_at: new Date().toISOString(),
      version: review.version + 1,
      imageIds: [...fields.retainedImageIds, ...storeImages(fields.images)],
    })
    return send(response, 200, { review: serializeReview(review), ...shopStats(review.shop_id) })
  }

  async function adminShops(id, section, request, response, params) {
    if (!id && request.method === 'GET') {
      const status = params.get('status')
      const matches = filterShops(shops, params).filter((shop) => !status || status === 'all' || shop.status === status)
      matches.sort((a, b) => b.id - a.id)
      const page = takePage(matches, params)
      return send(response, 200, { ...page, items: page.items.map(serializeShop) })
    }
    if (!id && request.method === 'POST') {
      const fields = shopFields(await readJson(request))
      const shop = { id: shops.length + 1, ...fields }
      shops.push(shop)
      return send(response, 201, serializeShop(shop))
    }
    if (id && !section && request.method === 'PATCH') {
      const input = await readJson(request)
      const shop = getShop(id, false)
      Object.assign(shop, shopFields({ ...shop, ...input }))
      return send(response, 200, serializeShop(shop))
    }
    if (id && section === 'reviews' && request.method === 'GET') {
      const shop = getShop(id, false)
      const status = params.get('status')
      const matches = sortReviews(reviews.filter((review) => review.shop_id === shop.id
        && (!status || status === 'all' || review.status === status)))
      const page = takePage(matches, params)
      return send(response, 200, { ...page, items: page.items.map(serializeReview) })
    }
    return false
  }

  async function moderate(id, request, response, admin) {
    const { version, reason: rawReason } = await readJson(request)
    const reason = textValue(rawReason)
    if (!reason || [...reason].length > 255) throw invalid('下架原因须在 1 至 255 字之间。')
    const review = getReview(id)
    verifyVersion(review, version)
    if (review.status !== 'published') throw new ApiError(409, 'REVIEW_NOT_PUBLISHED', '只能下架公开的点评。')
    const now = new Date().toISOString()
    Object.assign(review, {
      status: 'removed',
      moderation_reason: reason,
      moderated_by: admin.id,
      moderated_at: now,
      updated_at: now,
      version: review.version + 1,
    })
    return send(response, 200, { review: serializeReview(review), ...shopStats(review.shop_id) })
  }

  async function handle(request, response, url) {
    const [resource, id, section, action, ...extra] = url.pathname.slice(prefix.length + 1).split('/')
    const { user, token } = findSession(request)
    const params = url.searchParams
    let result = false
    if (resource === 'auth' && !section) result = await authEndpoint(id, request, response, user, token)
    if (resource === 'categories' && !id && request.method === 'GET') return send(response, 200, categories)
    if (resource === 'shops' && !action) result = await publicShops(id, section, request, response, params, user)
    if (resource === 'reviews' && !section) result = await reviewEndpoint(id, request, response, params, user)
    if (resource === 'review-images' && id && !section && request.method === 'GET') return publicImage(id, response)
    if (resource === 'admin' && !extra.length) {
      requireRole(user, 'admin')
      if (id === 'shops') result = await adminShops(section, action, request, response, params)
      if (id === 'reviews' && section && action === 'moderation' && request.method === 'PATCH') {
        return moderate(section, request, response, user)
      }
    }
    if (result === false) throw new ApiError(404, 'NOT_FOUND', '请求的接口不存在。')
  }

  function attach(server) {
    server.middlewares.use((request, response, next) => {
      const url = new URL(request.url, 'http://localhost')
      if (url.pathname !== prefix && !url.pathname.startsWith(prefix + '/')) return next()

      handle(request, response, url).catch((error) => {
        if (!(error instanceof ApiError)) server.config.logger.error(String(error))
        send(response, error.status || 500, {
          code: error.code || 'MOCK_ERROR',
          message: error instanceof ApiError ? error.message : '演示服务暂时无法处理请求。',
        })
      })
    })
  }

  return { name: 'campus-food-demo-api', configureServer: attach, configurePreviewServer: attach }
}
