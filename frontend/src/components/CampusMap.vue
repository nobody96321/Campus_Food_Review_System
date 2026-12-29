<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { MapPin, MapPinned } from 'lucide-vue-next'
import { getAmapServiceHost } from '../amapConfig.js'

const props = defineProps({
  shops: { type: Array, default: () => [] },
  compact: Boolean,
  viewMode: { type: String, default: '2D' },
})
const emit = defineEmits(['select'])
const canvas = ref(null)
const mapKey = import.meta.env.VITE_AMAP_KEY?.trim()
const serviceHost = getAmapServiceHost(import.meta.env.VITE_AMAP_SERVICE_HOST)
const mapStyleId = import.meta.env.VITE_AMAP_3D_STYLE_ID?.trim() ?? '089b0841073668c13116d7ffc4f10292'
const state = ref('loading')
const showViewAngles = import.meta.env.DEV && props.viewMode === '3D'
const viewAngles = ref('')
const campusCenter = [106.609, 29.536]
const locations = computed(() => props.shops.flatMap((shop) => {
  if (shop.lng == null || shop.lat == null || shop.lng === '' || shop.lat === '') return []
  const lng = Number(shop.lng)
  const lat = Number(shop.lat)
  return Number.isFinite(lng) && Number.isFinite(lat) && Math.abs(lng) <= 180 && Math.abs(lat) <= 90 ? [{ shop, point: [lng, lat] }] : []
}))
let amap
let map
let markers = []
let disposed = false
let timer
let angleTimer

function readAngle(value, fallback) {
  const angle = Number(value)
  return value?.trim() && Number.isFinite(angle) ? angle : fallback
}

function updateViewAngles() {
  const pitch = map.getPitch()
  const rotation = map.getRotation()
  if (Number.isFinite(pitch) && Number.isFinite(rotation)) {
    viewAngles.value = `倾角 ${pitch.toFixed(1)}°　朝向 ${rotation.toFixed(1)}°`
  }
}

function drawMarkers() {
  if (!map) return
  if (markers.length) map.remove(markers)
  markers = locations.value.map(({ shop, point }) => {
    const marker = new amap.Marker({ position: point, title: shop.name, anchor: 'bottom-center' })
    marker.on('click', () => emit('select', shop))
    return marker
  })
  if (markers.length) map.add(markers)
  if (markers.length > 1) map.setFitView(markers, true, [40, 40, 42, 40], 17)
  else if (markers.length === 1) map.setZoomAndCenter(16, locations.value[0].point)
  else map.setZoomAndCenter(14, campusCenter)
}

onMounted(async () => {
  if (!mapKey) {
    state.value = 'unavailable'
    return
  }
  timer = window.setTimeout(() => { state.value = 'unavailable' }, 10000)
  try {
    const { default: loader } = await import('@amap/amap-jsapi-loader')
    window._AMapSecurityConfig = { serviceHost: new URL(serviceHost, window.location.origin).href.replace(/\/$/, '') }
    amap = await loader.load({ key: mapKey, version: '2.0', plugins: ['AMap.ToolBar'] })
    if (disposed || state.value === 'unavailable') return
    const is3D = props.viewMode === '3D'
    const pitch = readAngle(import.meta.env.VITE_AMAP_3D_PITCH, 50)
    const rotation = readAngle(import.meta.env.VITE_AMAP_3D_ROTATION, 63)
    map = new amap.Map(canvas.value, {
      center: campusCenter,
      zoom: 14,
      viewMode: props.viewMode,
      pitch: is3D ? Math.min(83, Math.max(0, pitch)) : 0,
      rotation: is3D ? ((rotation % 360) + 360) % 360 : 0,
      ...(is3D && mapStyleId ? { mapStyle: `amap://styles/${mapStyleId}` } : {}),
      scrollWheel: false,
    })
    map.on('complete', () => {
      window.clearTimeout(timer)
      state.value = 'ready'
      if (showViewAngles) {
        updateViewAngles()
        angleTimer ??= window.setInterval(updateViewAngles, 200)
      }
    })
    map.addControl(new amap.ToolBar({ position: 'RT' }))
    drawMarkers()
  } catch {
    window.clearTimeout(timer)
    state.value = 'unavailable'
  }
})

watch(locations, drawMarkers)
onBeforeUnmount(() => {
  disposed = true
  window.clearTimeout(timer)
  window.clearInterval(angleTimer)
  map?.destroy()
})
</script>

<template>
  <div class="campus-map" :class="{ compact }">
    <div ref="canvas" class="map-canvas" :aria-hidden="state !== 'ready'" aria-label="高德地图"></div>
    <div v-if="state !== 'ready'" class="map-placeholder" role="status">
      <MapPinned :size="32" stroke-width="1.5" aria-hidden="true" />
      <strong>{{ state === 'loading' ? '正在加载地图…' : '地图暂时不可用' }}</strong>
      <span v-if="state !== 'loading'">{{ compact ? '可查看页面上的店铺地址。' : '可切换到列表继续查找店铺。' }}</span>
    </div>
    <p v-if="showViewAngles && viewAngles" class="view-angles">{{ viewAngles }}</p>
  </div>
  <ul v-if="!compact && state === 'ready' && locations.length" class="marker-links" aria-label="有坐标的店铺">
    <li v-for="{ shop } in locations" :key="shop.id"><button class="button" type="button" @click="emit('select', shop)"><MapPin :size="14" aria-hidden="true" />{{ shop.name }}</button></li>
  </ul>
</template>

<style scoped>
.campus-map { position: relative; min-height: var(--map-height, 640px); overflow: hidden; isolation: isolate; background: #e9eee5; border: 1px solid var(--border); border-radius: var(--radius); }
.campus-map.compact { min-height: 245px; }
.map-canvas, .map-placeholder { position: absolute; inset: 0; }
.map-placeholder { display: flex; flex-direction: column; justify-content: center; align-items: center; gap: 9px; color: var(--accent); background: #e9eee5; text-align: center; padding: 18px; }
.map-placeholder span { color: var(--muted); font-size: 14px; }
.view-angles { position: absolute; right: 12px; bottom: 12px; z-index: 200; margin: 0; padding: 5px 9px; border: 1px solid var(--border); border-radius: 6px; background: #fff; font-size: 13px; font-variant-numeric: tabular-nums; }
.marker-links { display: flex; list-style: none; flex-wrap: wrap; gap: 7px; padding: 0; margin: 12px 0 0; }
.marker-links .button { font-size: 13px; min-height: 40px; }
@media (max-width: 620px) { .campus-map { min-height: var(--map-height-mobile, 443px); } .campus-map.compact { min-height: 215px; } }
</style>
