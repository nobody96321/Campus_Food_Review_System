import { Buffer } from 'node:buffer'

const imageLimit = 5 * 1024 * 1024
const formLimit = 3 * imageLimit + 64 * 1024
const pngHeader = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10])

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message)
    this.status = status
    this.code = code
  }
}

export function invalid(message) {
  return new ApiError(422, 'VALIDATION_ERROR', message)
}

export function send(response, status, payload) {
  response.setHeader('Cache-Control', 'no-store')
  response.statusCode = status
  if (status === 204) {
    response.end()
    return
  }
  response.setHeader('Content-Type', 'application/json; charset=utf-8')
  response.end(JSON.stringify(payload))
}

async function readBody(request, limit) {
  if (Number(request.headers['content-length']) > limit) {
    request.resume()
    throw new ApiError(413, 'PAYLOAD_TOO_LARGE', '提交内容过大，请减少图片或缩小文件。')
  }
  const chunks = []
  let size = 0
  for await (const chunk of request.iterator({ destroyOnReturn: false })) {
    size += chunk.length
    if (size > limit) {
      request.resume()
      throw new ApiError(413, 'PAYLOAD_TOO_LARGE', '提交内容过大，请减少图片或缩小文件。')
    }
    chunks.push(chunk)
  }
  return Buffer.concat(chunks, size)
}

export async function readJson(request) {
  const body = await readBody(request, 64 * 1024)
  let value
  try {
    value = JSON.parse(body.toString('utf8'))
  } catch {
    throw invalid('请求格式有误。')
  }
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw invalid('请求格式有误。')
  return value
}

function imageMatchesType(bytes, mime) {
  if (mime === 'image/png') {
    return bytes.length > 44 && bytes.subarray(0, 8).equals(pngHeader)
      && bytes.toString('ascii', 12, 16) === 'IHDR'
      && bytes.toString('ascii', bytes.length - 8, bytes.length - 4) === 'IEND'
  }
  if (mime === 'image/jpeg') {
    return bytes.length > 16 && bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff
      && bytes[bytes.length - 2] === 0xff && bytes[bytes.length - 1] === 0xd9
  }
  return false
}

export async function readReviewForm(request) {
  const bytes = await readBody(request, formLimit)
  let form
  try {
    form = await new Response(bytes, {
      headers: { 'Content-Type': request.headers['content-type'] || '' },
    }).formData()
  } catch {
    throw invalid('点评表单格式有误。')
  }

  const rating = Number(form.get('rating'))
  const rawContent = form.get('content')
  const content = typeof rawContent === 'string' ? rawContent.trim() : ''
  if (!Number.isInteger(rating) || rating < 1 || rating > 5) throw invalid('请选择 1 至 5 星评分。')
  if (!content || [...content].length > 500) throw invalid('点评正文须在 1 至 500 字之间。')

  const files = form.getAll('files')
  const retainedImageIds = form.getAll('retained_image_ids').map(Number)
  if (files.length + retainedImageIds.length > 3) throw invalid('每条点评最多保留三张图片。')
  if (retainedImageIds.some((id) => !Number.isSafeInteger(id) || id < 1)
      || new Set(retainedImageIds).size !== retainedImageIds.length) {
    throw invalid('请检查需要保留的图片。')
  }

  const images = await Promise.all(files.map(async (file) => {
    if (!(file instanceof File) || file.size === 0 || file.size > imageLimit) {
      throw invalid('单张图片的大小须大于 0 且不超过 5 MB。')
    }
    const fileBytes = Buffer.from(await file.arrayBuffer())
    if (!imageMatchesType(fileBytes, file.type)) throw invalid('请选择有效的 JPG 或 PNG 图片。')
    return { mime: file.type, bytes: fileBytes }
  }))

  return { rating, content, version: Number(form.get('version')), retainedImageIds, images }
}
