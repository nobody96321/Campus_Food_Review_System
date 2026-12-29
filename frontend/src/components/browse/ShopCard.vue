<script setup>
import { ArrowUpRight, MapPin, Soup, Star } from 'lucide-vue-next'

defineProps({
  shop: { type: Object, required: true },
  to: { type: [Object, String], required: true },
})

function showRating(shop) {
  return shop.avg_rating == null || !Number(shop.review_count) ? '暂无评分' : Number(shop.avg_rating).toFixed(1)
}
</script>

<template>
  <RouterLink :to="to" class="shop-card panel">
    <div class="card-top">
      <span class="shop-icon"><Soup :size="22" :stroke-width="1.6" aria-hidden="true" /></span>
      <span class="category-label">{{ shop.category?.name || '餐饮店铺' }}</span>
      <ArrowUpRight class="card-arrow" :size="19" aria-hidden="true" />
    </div>
    <h3>{{ shop.name }}</h3>
    <p class="address"><MapPin :size="15" aria-hidden="true" /> <span>{{ shop.address }}</span></p>
    <div class="card-bottom">
      <strong :class="{ rated: Number(shop.review_count) > 0 }"><Star :size="16" aria-hidden="true" /> {{ showRating(shop) }}</strong>
      <span>{{ shop.review_count ?? 0 }} 条点评</span>
    </div>
  </RouterLink>
</template>

<style scoped>
.shop-card { display: flex; height: 100%; flex-direction: column; border-radius: var(--card-radius, var(--radius)); padding: 17px; transition: border-color .15s, box-shadow .15s; }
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
@media (max-width: 620px) { .shop-card { padding: 14px; } }
</style>
