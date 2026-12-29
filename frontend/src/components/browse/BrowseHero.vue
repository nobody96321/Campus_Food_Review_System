<script setup>
import { ArrowRight, Search } from 'lucide-vue-next'

defineProps({
  title: { type: String, default: '是啊，吃什么呢' },
  modelValue: { type: String, default: '' },
  titleId: { type: String, default: 'hero-title' },
  inputId: { type: String, default: 'shop-search' },
})

const emit = defineEmits(['update:modelValue', 'search'])
</script>

<template>
  <section class="hero" :aria-labelledby="titleId">
    <h1 :id="titleId">{{ title }}</h1>
    <form class="hero-search" role="search" @submit.prevent="emit('search')">
      <label :for="inputId" class="sr-only">店铺名称</label>
      <div class="search-input">
        <Search :size="20" aria-hidden="true" />
        <input
          :id="inputId"
          :value="modelValue"
          type="search"
          placeholder="搜索店铺名称"
          maxlength="100"
          @input="emit('update:modelValue', $event.target.value)"
        />
      </div>
      <button type="submit" class="button button-primary">搜索 <ArrowRight :size="17" aria-hidden="true" /></button>
    </form>
  </section>
</template>

<style scoped>
.hero { display: flex; --hero-title-base-size: clamp(36px, 5.25vw, 68px); align-items: flex-end; justify-content: space-between; gap: clamp(24px, 4vw, 56px); padding-block: 10px; }
.hero h1 {
  flex: 0 0 auto;
  font-family: 'Songti SC', 'SimSun', 'Noto Serif SC', serif;
  color: #173e30;
  font-weight: 800;
  font-size: calc(var(--hero-title-base-size) * var(--hero-title-scale, 1));
  line-height: 1.17;
  letter-spacing: -.075em;
  white-space: nowrap;
}
/* 向上收 0.155em，让控件底边贴齐标题首两个字形的下沿。 */
.hero-search { display: flex; align-items: stretch; gap: 8px; min-width: 0; height: var(--hero-search-height, 37.5px); width: min(100%, var(--hero-search-width, 300px)); flex: 0 1 var(--hero-search-width, 300px); margin-bottom: calc(var(--hero-title-base-size) * var(--hero-title-scale, 1) * 0.155); }
.search-input { display: flex; align-items: center; gap: 9px; flex: 1 1 210px; min-width: 0; padding: 0 12px; border: 1px solid #d7d6ca; color: var(--muted); background: #fffdf9; border-radius: 10px; }
.search-input:focus-within { outline: 3px solid #ad671f; outline-offset: 2px; }
.search-input svg { flex: 0 0 auto; }
.search-input input { width: 100%; min-width: 0; height: 100%; padding: 0; border: 0; background: transparent; color: var(--ink); outline: none; font-size: 16px; }
.hero-search .button { height: 100%; min-height: 0; flex: 0 0 auto; padding-block: 0; }
@media (max-width: 620px) {
  .hero-search .button { padding-inline: 10px; }
  .hero-search .button svg { display: none; }
}
@media (max-width: 560px) {
  .hero { flex-direction: column; align-items: stretch; gap: 16px; padding-block: 6px 8px; }
  .hero h1 { white-space: normal; }
  .hero-search { width: 100%; flex-basis: auto; margin-bottom: 0; }
}
</style>
