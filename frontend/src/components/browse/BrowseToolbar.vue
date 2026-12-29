<script setup>
import { List, MapPinned } from 'lucide-vue-next'

defineProps({
  categories: { type: Array, default: () => [] },
  category: { type: String, default: '' },
  view: { type: String, default: 'list' },
})

const emit = defineEmits(['update:category', 'update:view'])
</script>

<template>
  <div class="results-toolbar">
    <div class="category-bar" role="group" aria-label="餐饮分类">
      <button type="button" :aria-pressed="!category" @click="emit('update:category', '')">全部分类</button>
      <button
        v-for="entry in categories"
        :key="entry.id"
        type="button"
        :aria-pressed="String(entry.id) === category"
        @click="emit('update:category', String(entry.id))"
      >{{ entry.name }}</button>
    </div>
    <div class="view-toggle" role="group" aria-label="显示方式">
      <button type="button" :aria-pressed="view === 'list'" @click="emit('update:view', 'list')"><List :size="17" aria-hidden="true" /> 列表</button>
      <button type="button" :aria-pressed="view === 'map'" @click="emit('update:view', 'map')"><MapPinned :size="17" aria-hidden="true" /> 地图</button>
    </div>
  </div>
</template>

<style scoped>
.results-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 16px; min-width: 0; }
.view-toggle { display: flex; flex: 0 0 auto; align-items: center; padding: 3px; border: 1px solid var(--border); border-radius: 11px; background: #ecefe7; }
.view-toggle button, .category-bar button { display: flex; align-items: center; justify-content: center; gap: 6px; min-height: 40px; border: 1px solid transparent; border-radius: 8px; background: transparent; padding: 5px 12px; color: var(--accent); white-space: nowrap; font-size: 14px; font-weight: 650; }
.view-toggle button[aria-pressed='true'] { background: var(--surface); box-shadow: 0 1px 3px #1d362d1a; }
.category-bar { display: flex; flex: 1 1 auto; flex-wrap: nowrap; gap: 7px; min-width: 0; overflow-x: auto; padding-block: 4px; overscroll-behavior-inline: contain; scrollbar-width: none; }
.category-bar::-webkit-scrollbar { display: none; }
.category-bar button { flex: 0 0 auto; border-radius: var(--category-radius, 40px); background: var(--surface); border-color: var(--border); }
.category-bar button:hover, .view-toggle button:hover { border-color: #aebeb2; }
.category-bar button[aria-pressed='true'] { background: var(--accent); color: #fff; border-color: var(--accent); }
@media (max-width: 620px) {
  .results-toolbar { gap: 8px; }
  .view-toggle button { padding-inline: 8px; min-height: 38px; }
  .category-bar button { padding-inline: 10px; }
}
</style>
