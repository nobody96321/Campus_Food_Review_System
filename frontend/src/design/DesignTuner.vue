<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { Check, Copy, RotateCcw, SlidersHorizontal, X } from 'lucide-vue-next'
import AppImage from '../components/ui/AppImage.vue'
import { DESIGN_TOKENS } from './designTokens.js'
import { buildDesignCss, designState, resetDesignOverrides, setDesignOverride } from './designState.js'

const IMAGE_PREVIEW_STORAGE_KEY = 'campus-food-review-image-module-preview-v1'
const imageDefaults = { focusX: 50, focusY: 50, radius: 16, fit: 'cover', ratio: '16 / 9' }
const imageRatios = [
  { label: '16:9 横向', value: '16 / 9' },
  { label: '4:3 横向', value: '4 / 3' },
  { label: '1:1 方形', value: '1 / 1' },
  { label: '3:4 竖向', value: '3 / 4' },
]
const imageFits = [
  { label: '裁切铺满', value: 'cover' },
  { label: '完整适应', value: 'contain' },
]

function clampNumber(value, min, max, fallback) {
  const number = Number(value)
  return Number.isFinite(number) ? Math.min(max, Math.max(min, number)) : fallback
}

function readImagePreview() {
  try {
    const stored = JSON.parse(window.localStorage.getItem(IMAGE_PREVIEW_STORAGE_KEY) || '{}')
    return {
      focusX: clampNumber(stored.focusX, 0, 100, imageDefaults.focusX),
      focusY: clampNumber(stored.focusY, 0, 100, imageDefaults.focusY),
      radius: clampNumber(stored.radius, 0, 32, imageDefaults.radius),
      fit: imageFits.some((item) => item.value === stored.fit) ? stored.fit : imageDefaults.fit,
      ratio: imageRatios.some((item) => item.value === stored.ratio) ? stored.ratio : imageDefaults.ratio,
    }
  } catch {
    return { ...imageDefaults }
  }
}

const collapsed = ref(false)
const copied = ref(false)
const imageOptions = reactive(readImagePreview())
let copiedTimer

const groups = [...new Set(DESIGN_TOKENS.map((token) => token.group))]
const hasOverrides = computed(() => Object.keys(designState.overrides).length > 0)
const imagePosition = computed(() => `${imageOptions.focusX}% ${imageOptions.focusY}%`)

function tokensInGroup(group) {
  return DESIGN_TOKENS.filter((token) => token.group === group)
}

function currentValue(token) {
  return designState.overrides[token.key] ?? token.defaultValue
}

function updateRange(token, event) {
  setDesignOverride(token.key, Number(event.target.value))
}

function updateColor(token, event) {
  setDesignOverride(token.key, event.target.value)
}

function resetTheme() {
  resetDesignOverrides()
  copied.value = false
}

function resetImagePreview() {
  Object.assign(imageOptions, imageDefaults)
}

function fallbackCopy(text) {
  const area = document.createElement('textarea')
  area.value = text
  area.setAttribute('readonly', '')
  area.style.position = 'fixed'
  area.style.opacity = '0'
  document.body.appendChild(area)
  area.select()
  const copiedOk = document.execCommand('copy')
  area.remove()
  return copiedOk
}

async function copyCss() {
  const css = buildDesignCss()
  if (!css) return
  try {
    await navigator.clipboard.writeText(css)
  } catch {
    if (!fallbackCopy(css)) return
  }
  copied.value = true
  window.clearTimeout(copiedTimer)
  copiedTimer = window.setTimeout(() => { copied.value = false }, 1800)
}

function onKeydown(event) {
  if (event.key === 'Escape') collapsed.value = true
}

watch(collapsed, (value) => {
  document.documentElement.classList.toggle('design-tuner-active', !value)
}, { immediate: true })

watch(imageOptions, (value) => {
  try {
    window.localStorage.setItem(IMAGE_PREVIEW_STORAGE_KEY, JSON.stringify(value))
  } catch {
    // 图片模块的预览参数同样允许只在本次会话生效。
  }
}, { deep: true })

onMounted(() => {
  document.documentElement.classList.add('design-tuner-active')
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  window.clearTimeout(copiedTimer)
  window.removeEventListener('keydown', onKeydown)
  document.documentElement.classList.remove('design-tuner-active')
})
</script>

<template>
  <button v-if="collapsed" type="button" class="design-tuner-fab" data-action="expand" @click="collapsed = false">
    <SlidersHorizontal :size="17" aria-hidden="true" /> 设计调节
  </button>
  <aside v-else class="design-tuner" aria-label="首页设计调节面板">
    <header class="tuner-header">
      <div>
        <p class="tuner-kicker">仅开发环境 · 实时预览</p>
        <h2>首页设计调节</h2>
      </div>
      <button type="button" class="tuner-icon-button" aria-label="收起设计调节面板" title="收起（Esc）" data-action="collapse" @click="collapsed = true">
        <X :size="18" aria-hidden="true" />
      </button>
    </header>

    <div class="tuner-scroll">
      <p class="tuner-intro">拖动滑块或选择颜色，页面会立即变化。主题设置自动保存在当前浏览器；点击“复制 CSS 变量”即可把最终参数写入代码。</p>

      <section v-for="group in groups" :key="group" class="tuner-section">
        <h3>{{ group }}</h3>
        <template v-for="token in tokensInGroup(group)" :key="token.key">
          <label v-if="token.type === 'range'" class="tuner-field">
            <span class="tuner-row">
              <span>{{ token.label }}</span>
              <output>{{ currentValue(token) }}{{ token.unit }}</output>
            </span>
            <input
              type="range"
              :min="token.min"
              :max="token.max"
              :step="token.step"
              :value="currentValue(token)"
              :aria-label="token.label"
              :data-token="token.key"
              @input="updateRange(token, $event)"
            />
          </label>
          <label v-else class="tuner-field tuner-field--color">
            <span class="tuner-row">
              <span>{{ token.label }}</span>
              <output class="tuner-hex">{{ currentValue(token) }}</output>
            </span>
            <span class="tuner-color-control">
              <input
                type="color"
                :value="currentValue(token)"
                :aria-label="token.label"
                :data-token="token.key"
                @input="updateColor(token, $event)"
              />
              <span>{{ token.description }}</span>
            </span>
          </label>
        </template>
      </section>

      <section class="tuner-section tuner-image-section">
        <div class="tuner-section-head">
          <h3>图片模块预览</h3>
          <button type="button" class="tuner-link" data-action="reset-image" @click="resetImagePreview">重置图片参数</button>
        </div>
        <p class="tuner-note">首页默认不显示配图。这里用 AppImage 预览图片模块的比例、裁剪焦点与圆角，不会改动正式页面。</p>
        <AppImage
          class="tuner-image-preview"
          src="/images/chongqing-hotpot.webp"
          alt="火锅图片模块预览"
          loading="eager"
          :aspect-ratio="imageOptions.ratio"
          :fit="imageOptions.fit"
          :position="imagePosition"
          :radius="imageOptions.radius"
        />
        <div class="tuner-select-grid">
          <label class="tuner-select">
            <span>图片比例</span>
            <select v-model="imageOptions.ratio" data-image-control="ratio">
              <option v-for="item in imageRatios" :key="item.value" :value="item.value">{{ item.label }}</option>
            </select>
          </label>
          <label class="tuner-select">
            <span>填充方式</span>
            <select v-model="imageOptions.fit" data-image-control="fit">
              <option v-for="item in imageFits" :key="item.value" :value="item.value">{{ item.label }}</option>
            </select>
          </label>
        </div>
        <label class="tuner-field">
          <span class="tuner-row"><span>裁剪焦点 X</span><output>{{ imageOptions.focusX }}%</output></span>
          <input v-model.number="imageOptions.focusX" type="range" min="0" max="100" step="1" aria-label="裁剪焦点 X" data-image-control="focusX" />
        </label>
        <label class="tuner-field">
          <span class="tuner-row"><span>裁剪焦点 Y</span><output>{{ imageOptions.focusY }}%</output></span>
          <input v-model.number="imageOptions.focusY" type="range" min="0" max="100" step="1" aria-label="裁剪焦点 Y" data-image-control="focusY" />
        </label>
        <label class="tuner-field">
          <span class="tuner-row"><span>图片圆角</span><output>{{ imageOptions.radius }}px</output></span>
          <input v-model.number="imageOptions.radius" type="range" min="0" max="32" step="1" aria-label="图片圆角" data-image-control="radius" />
        </label>
      </section>
    </div>

    <footer class="tuner-footer">
      <button type="button" class="tuner-button" :disabled="!hasOverrides" data-action="reset-theme" @click="resetTheme">
        <RotateCcw :size="15" aria-hidden="true" /> 恢复默认
      </button>
      <button type="button" class="tuner-button tuner-button--primary" :disabled="!hasOverrides" data-action="copy-css" @click="copyCss">
        <Check v-if="copied" :size="15" aria-hidden="true" />
        <Copy v-else :size="15" aria-hidden="true" />
        {{ copied ? '已复制' : '复制 CSS 变量' }}
      </button>
    </footer>
  </aside>
</template>

<style scoped>
.design-tuner {
  position: fixed;
  z-index: 1000;
  inset-block: 0;
  right: 0;
  display: flex;
  width: 348px;
  max-width: 100vw;
  flex-direction: column;
  overflow: hidden;
  background: #143c30;
  color: #f7f3e8;
  box-shadow: -16px 0 44px #10271f3d;
  font-family: 'PingFang SC', 'Microsoft YaHei', 'Noto Sans SC', system-ui, sans-serif;
}
.tuner-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; padding: 24px 22px 16px; border-bottom: 1px solid #ffffff1a; }
.tuner-kicker { margin: 0 0 5px; color: #efbe82; font-size: 11px; font-weight: 750; letter-spacing: .13em; }
.tuner-header h2 { margin: 0; color: #fffdf7; font-family: 'Songti SC', 'SimSun', 'Noto Serif SC', serif; font-size: 23px; font-weight: 800; letter-spacing: .02em; line-height: 1.3; }
.tuner-icon-button { display: grid; width: 36px; height: 36px; flex: 0 0 auto; padding: 0; place-items: center; border: 1px solid #ffffff26; border-radius: 10px; background: #ffffff0d; color: #f4eddf; cursor: pointer; }
.tuner-icon-button:hover { background: #ffffff1c; }
.tuner-scroll { flex: 1 1 auto; min-height: 0; overflow-y: auto; padding: 16px 22px 20px; overscroll-behavior: contain; scrollbar-width: thin; scrollbar-color: #6b8e7e transparent; }
.tuner-scroll::-webkit-scrollbar { width: 6px; }
.tuner-scroll::-webkit-scrollbar-thumb { border-radius: 99px; background: #6b8e7e; }
.tuner-intro { margin: 0; color: #c6d7cc; font-size: 12px; line-height: 1.7; }
.tuner-section { margin-top: 17px; padding-top: 16px; border-top: 1px solid #ffffff1a; }
.tuner-section h3 { margin: 0 0 13px; color: #efbe82; font-size: 12px; font-weight: 750; letter-spacing: .1em; }
.tuner-field { display: grid; gap: 7px; margin-top: 14px; }
.tuner-section > .tuner-field:first-of-type { margin-top: 0; }
.tuner-row { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; color: #f5f1e6; font-size: 13px; line-height: 1.5; }
.tuner-row output { color: #f1c58e; font-size: 12px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.tuner-row .tuner-hex { letter-spacing: .03em; text-transform: uppercase; }
.tuner-field input[type='range'] { display: block; width: 100%; height: 20px; margin: 0; padding: 0; accent-color: #e6ad6b; cursor: ew-resize; }
.tuner-color-control { display: flex; align-items: center; gap: 11px; color: #b9cfc2; font-size: 12px; line-height: 1.5; }
.tuner-color-control input[type='color'] { width: 48px; height: 34px; flex: 0 0 auto; padding: 2px; border: 1px solid #ffffff33; border-radius: 8px; background: #ffffff0d; cursor: pointer; }
.tuner-section-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 8px; }
.tuner-section-head h3 { margin-bottom: 0; }
.tuner-link { padding: 2px 0; border: 0; background: transparent; color: #efc182; font-size: 12px; text-decoration: underline; text-underline-offset: .2em; cursor: pointer; }
.tuner-link:hover { color: #ffe0b3; }
.tuner-note { margin: 0 0 12px; color: #b9cfc2; font-size: 12px; line-height: 1.65; }
.tuner-image-preview { border: 1px solid #ffffff26; background: #0d2e24; }
.tuner-select-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 12px; }
.tuner-select { display: grid; gap: 6px; color: #c6d7cc; font-size: 12px; }
.tuner-select select { width: 100%; min-height: 36px; padding: 5px 8px; border: 1px solid #ffffff2e; border-radius: 8px; background: #214d3f; color: #fffdf7; font-size: 12px; cursor: pointer; }
.tuner-footer { display: flex; flex: 0 0 auto; gap: 10px; padding: 16px 22px 20px; border-top: 1px solid #ffffff1a; background: #103328; }
.tuner-button { display: inline-flex; min-height: 42px; flex: 1 1 0; align-items: center; justify-content: center; gap: 6px; padding: 8px 10px; border: 1px solid #ffffff2e; border-radius: 10px; background: transparent; color: #f7f3e8; font-size: 13px; font-weight: 650; line-height: 1.4; cursor: pointer; }
.tuner-button:hover:not(:disabled) { background: #ffffff12; }
.tuner-button--primary { border-color: #e6ad6b; background: #e6ad6b; color: #143c30; }
.tuner-button--primary:hover:not(:disabled) { background: #f1c58e; }
.tuner-button:disabled { opacity: .38; cursor: not-allowed; }
.design-tuner button:focus-visible, .design-tuner input:focus-visible, .design-tuner select:focus-visible { outline: 2px solid #ffdba8; outline-offset: 2px; }
.design-tuner-fab { position: fixed; z-index: 1000; right: 24px; bottom: 24px; display: inline-flex; min-height: 44px; align-items: center; gap: 8px; padding: 9px 17px; border: 1px solid #ffffff33; border-radius: 999px; background: #143c30; color: #fffdf7; box-shadow: 0 10px 26px #10271f45; font-size: 14px; font-weight: 700; cursor: pointer; }
.design-tuner-fab:hover { background: #1e5544; }
.design-tuner-fab:focus-visible { outline: 3px solid #ad671f; outline-offset: 3px; }
@media (max-width: 1239px) {
  .design-tuner { inset: auto 0 0 0; width: 100%; height: min(62vh, 560px); border-radius: 18px 18px 0 0; box-shadow: 0 -16px 44px #10271f3d; }
}
@media (max-width: 420px) {
  .tuner-header { padding-inline: 18px; }
  .tuner-scroll { padding-inline: 18px; }
  .tuner-footer { padding-inline: 18px; }
}
</style>

<style>
@media (min-width: 1240px) {
  #app { transition: margin-right .2s ease; }
  html.design-tuner-active #app { margin-right: 348px; }
}
@media (prefers-reduced-motion: reduce) {
  #app { transition: none !important; }
}
</style>
