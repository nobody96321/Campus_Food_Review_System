<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'

const props = defineProps({
  draft: { type: Object, required: true },
  disabled: Boolean,
  saving: Boolean,
  imageUrl: { type: Function, required: true },
})
const emit = defineEmits(['update', 'submit', 'cancel'])

const limit = 3
const maxFileSize = 5 * 1024 * 1024
const fileError = ref('')
const localImages = ref([])
const characterCount = computed(() => [...props.draft.content.trim()].length)
const imageCount = computed(() => props.draft.retainedImages.length + props.draft.files.length)
const remaining = computed(() => limit - imageCount.value)

function update(field, value) {
  emit('update', field, value)
}

watch(() => props.draft.files, (files) => {
  const urls = new Map(localImages.value.map((image) => [image.file, image.url]))
  for (const image of localImages.value) {
    if (!files.includes(image.file)) URL.revokeObjectURL(image.url)
  }
  localImages.value = files.map((file) => ({ file, url: urls.get(file) ?? URL.createObjectURL(file) }))
}, { immediate: true })

onBeforeUnmount(() => localImages.value.forEach((image) => URL.revokeObjectURL(image.url)))

function selectFiles(event) {
  const files = [...props.draft.files]
  const problems = new Set()
  for (const file of event.target.files) {
    if (files.length + props.draft.retainedImages.length >= limit) {
      problems.add('每条点评最多上传 3 张图片。')
      break
    }
    const supported = ['image/jpeg', 'image/png'].includes(file.type)
      || (!file.type && /\.(?:jpe?g|png)$/i.test(file.name))
    if (!supported) {
      problems.add('请选择 JPG 或 PNG 图片。')
      continue
    }
    if (file.size > maxFileSize || file.size === 0) {
      problems.add('每张图片必须大于 0 字节且不超过 5 MB。')
      continue
    }
    const alreadySelected = files.some((selected) => selected.name === file.name
      && selected.size === file.size && selected.lastModified === file.lastModified)
    if (!alreadySelected) files.push(file)
  }
  fileError.value = [...problems].join(' ')
  update('files', files)
  event.target.value = ''
}

function removeExisting(id) {
  fileError.value = ''
  update('retainedImages', props.draft.retainedImages.filter((image) => image.id !== id))
}

function removeNew(file) {
  fileError.value = ''
  update('files', props.draft.files.filter((selected) => selected !== file))
}
</script>

<template>
  <form class="review-form" @submit.prevent="emit('submit')">
    <fieldset class="review-fields" :disabled="disabled || saving">
      <fieldset class="rating-field">
        <legend>用餐评分</legend>
        <div class="rating-controls">
          <label v-for="score in 5" :key="score" class="rating-choice">
            <input :checked="draft.rating === score" class="rating-radio" type="radio" name="review-rating"
              :value="score" :aria-label="score + ' 星'" @change="update('rating', score)" />
            <span class="rating-star" :class="{ 'is-filled': score <= draft.rating }" aria-hidden="true">★</span>
          </label>
          <span class="rating-value">{{ draft.rating ? draft.rating + ' / 5' : '请选择星级' }}</span>
        </div>
      </fieldset>

      <label class="field review-label" for="review-content">
        <span>点评正文</span>
        <textarea id="review-content" rows="4" :value="draft.content"
          placeholder="可以聊聊菜品、口味或用餐体验。" aria-describedby="review-character-count"
          @input="update('content', $event.target.value)"></textarea>
      </label>
      <p id="review-character-count" class="field-hint" :class="{ 'over-limit': characterCount > 500 }">
        {{ characterCount }} / 500 字
      </p>

      <div class="upload-heading">
        <h3>添加图片 <span>选填</span></h3>
        <span>{{ imageCount }} / {{ limit }} 张</span>
      </div>
      <p id="review-file-hint" class="file-hint">支持 JPG、PNG，单张不超过 5 MB。</p>
      <ul v-if="imageCount" class="review-previews" aria-label="已选图片">
        <li v-for="(picture, index) in draft.retainedImages" :key="'saved-' + picture.id">
          <img :src="imageUrl(picture)" :alt="'原点评图片 ' + (index + 1)" />
          <button class="preview-remove" type="button" :aria-label="'移除原点评图片 ' + (index + 1)"
            @click="removeExisting(picture.id)">×</button>
        </li>
        <li v-for="image in localImages" :key="image.url">
          <img :src="image.url" :alt="image.file.name" />
          <button class="preview-remove" type="button" :aria-label="'移除 ' + image.file.name"
            @click="removeNew(image.file)">×</button>
        </li>
      </ul>
      <div v-if="remaining > 0" class="file-control">
        <input id="review-files" type="file" accept=".jpg,.jpeg,.png,image/jpeg,image/png" multiple
          aria-describedby="review-file-hint" @change="selectFiles" />
        <label for="review-files" class="button upload-button">＋ 选择图片</label>
      </div>
      <p v-if="fileError" class="notice notice-error" role="alert">{{ fileError }}</p>
    </fieldset>
    <div class="form-actions">
      <button class="button button-primary" type="submit" :disabled="disabled || saving">
        {{ saving ? '正在保存…' : draft.editId == null ? '发布点评' : '保存修改' }}
      </button>
      <button v-if="draft.editId != null" class="button" type="button" :disabled="saving" @click="emit('cancel')">取消编辑</button>
    </div>
  </form>
</template>

<style scoped>
.review-fields, .rating-field { min-inline-size: 0; padding: 0; margin: 0; border: 0; }
.rating-field { margin-bottom: 0.9rem; }
.rating-field legend, .review-label, .upload-heading h3 { font-weight: 700; font-size: 0.94rem; }
.rating-controls { display: flex; align-items: center; flex-wrap: wrap; gap: 0.18rem; margin: 0.15rem 0; }
.rating-choice { display: inline-grid; position: relative; place-items: center; width: 2.75rem; min-height: 2.75rem; cursor: pointer; }
.rating-radio { position: absolute; width: 1px; height: 1px; opacity: 0; }
.rating-star { color: #a39b89; font-size: 2rem; line-height: 1; border-radius: 5px; }
.rating-star.is-filled { color: #b56b12; }
.rating-choice:hover .rating-star { color: #b56b12; }
.rating-radio:focus-visible + .rating-star { outline: 2px solid var(--accent); outline-offset: 3px; }
.rating-value { margin-inline-start: 0.45rem; color: var(--muted); font-size: 0.88rem; }
.review-label { margin-bottom: 0.45rem; }
textarea { display: block; box-sizing: border-box; width: 100%; min-height: 7rem; resize: vertical; }
.field-hint, .file-hint { margin: 0.3rem 0 0.9rem; color: var(--muted); font-size: 0.82rem; }
.field-hint { text-align: right; }
.over-limit { color: #9c392b; font-weight: 700; }
.upload-heading { display: flex; justify-content: space-between; align-items: baseline; gap: 0.6rem; }
.upload-heading h3 { margin: 0; }
.upload-heading span { color: var(--muted); font-size: 0.8rem; font-weight: 500; }
.upload-heading h3 span { margin-inline-start: 0.3rem; }
.review-previews { display: flex; flex-wrap: wrap; gap: 0.55rem; margin: 0 0 0.8rem; padding: 0; list-style: none; }
.review-previews li { position: relative; width: min(5.3rem, 29%); aspect-ratio: 1; }
.review-previews img { display: block; width: 100%; height: 100%; object-fit: cover; border-radius: 0.65rem; background: var(--background); }
.preview-remove { position: absolute; top: 0; right: 0; width: 2rem; height: 2rem; border-radius: 0 0.65rem 0 0.65rem; border: 0; color: white; background: rgb(18 32 28 / 85%); font: inherit; font-size: 1.3rem; cursor: pointer; }
.file-control { position: relative; display: inline-flex; }
.file-control input { position: absolute; width: 1px; height: 1px; opacity: 0; }
.file-control input:focus-visible + label { outline: 2px solid var(--accent); outline-offset: 3px; }
.file-control input:disabled + label { cursor: default; opacity: 0.66; }
.upload-button { cursor: pointer; }
.form-actions { display: flex; flex-wrap: wrap; gap: 0.6rem; margin-top: 1.1rem; }
</style>
