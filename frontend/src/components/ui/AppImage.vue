<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  src: { type: String, required: true },
  alt: { type: String, default: '' },
  aspectRatio: { type: [String, Number], default: '16 / 9' },
  fit: {
    type: String,
    default: 'cover',
    validator: (value) => ['cover', 'contain', 'fill', 'none', 'scale-down'].includes(value),
  },
  position: { type: String, default: '50% 50%' },
  radius: { type: [String, Number], default: 0 },
  loading: { type: String, default: 'lazy' },
  decoding: { type: String, default: 'async' },
  draggable: { type: Boolean, default: false },
})

const failed = ref(false)
watch(() => props.src, () => { failed.value = false })

const frameStyle = computed(() => ({
  aspectRatio: String(props.aspectRatio),
  borderRadius: typeof props.radius === 'number' ? `${props.radius}px` : props.radius,
}))

const imageStyle = computed(() => ({
  objectFit: props.fit,
  objectPosition: props.position,
}))
</script>

<template>
  <figure class="app-image" :style="frameStyle">
    <img
      v-if="!failed"
      :src="src"
      :alt="alt"
      :style="imageStyle"
      :loading="loading"
      :decoding="decoding"
      :draggable="draggable"
      @error="failed = true"
    />
    <div v-else class="app-image__fallback" role="img" :aria-label="alt || '图片暂不可用'">
      <span aria-hidden="true">图片暂不可用</span>
    </div>
    <slot />
  </figure>
</template>

<style scoped>
.app-image {
  position: relative;
  display: block;
  width: 100%;
  margin: 0;
  overflow: hidden;
  background: var(--accent-soft, #e5eee7);
}
.app-image img { display: block; width: 100%; height: 100%; }
.app-image__fallback { display: grid; width: 100%; height: 100%; min-height: 96px; place-items: center; padding: 16px; color: var(--muted, #5d6b62); font-size: 13px; text-align: center; }
</style>
