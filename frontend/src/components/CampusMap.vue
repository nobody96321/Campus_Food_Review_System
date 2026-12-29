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
const mapStyleId = import.meta.env.VITE_AMAP_3D_STYLE_ID?.trim() || '089b0841073668c13116d7ffc4f10292'
const state = ref('loading')
const is3D = props.viewMode === '3D'
const showViewInfo = import.meta.env.DEV && is3D
const viewInfo = ref('')
const campusCenter = [106.604236, 29.533126]
const zoomRange = [3, 20]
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
let viewInfoTimer

function readAngle(value, fallback) {
  const angle = Number(value)
  return value?.trim() && Number.isFinite(angle) ? angle : fallback
}

function updateViewInfo() {
  const zoom = map.getZoom()
  const pitch = map.getPitch()
  const rotation = map.getRotation()
  if ([zoom, pitch, rotation].every(Number.isFinite)) {
    viewInfo.value = `缩放 ${zoom.toFixed(1)}　倾角 ${pitch.toFixed(1)}°　朝向 ${rotation.toFixed(1)}°`
  }
}

function zoomWithWheel(event) {
  if (!is3D || state.value !== 'ready' || !event.deltaY || event.ctrlKey) return
  event.preventDefault()
  const step = event.deltaY < 0 ? 0.2 : -0.2
  const zoom = Math.round((map.getZoom() + step) * 10) / 10
  map.setZoom(Math.max(zoomRange[0], Math.min(zoomRange[1], zoom)), true)
}

function shopCenter() {
  if (!locations.value.length) return campusCenter
  let [west, south] = locations.value[0].point
  let [east, north] = locations.value[0].point
  for (const { point: [lng, lat] } of locations.value) {
    west = Math.min(west, lng)
    east = Math.max(east, lng)
    south = Math.min(south, lat)
    north = Math.max(north, lat)
  }
  return [(west + east) / 2, (south + north) / 2]
}

function markerName(name) {
  return name.replace(/(?:\s*(?:\([^()]*\)|（[^（）]*）))+\s*$/, '').trim() || name
}

function createMarkerContent(name) {
  const content = document.createElement('div')
  const pin = document.createElement('span')
  const label = document.createElement('span')
  content.className = 'campus-shop-marker'
  pin.className = 'campus-shop-marker-pin'
  pin.setAttribute('aria-hidden', 'true')
  label.className = 'campus-shop-marker-label'
  label.textContent = name
  content.append(pin, label)
  return content
}

function drawMarkers() {
  if (!map) return
  if (markers.length) map.remove(markers)
  markers = locations.value.map(({ shop, point }) => {
    const name = markerName(shop.name)
    const marker = new amap.Marker({
      position: point,
      title: name,
      anchor: 'bottom-center',
      content: createMarkerContent(name),
    })
    marker.on('click', () => emit('select', shop))
    return marker
  })
  if (markers.length) map.add(markers)
  if (is3D) return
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
    const pitch = readAngle(import.meta.env.VITE_AMAP_3D_PITCH, 50)
    const rotation = readAngle(import.meta.env.VITE_AMAP_3D_ROTATION, 63)
    map = new amap.Map(canvas.value, {
      center: is3D ? shopCenter() : campusCenter,
      zoom: is3D ? 18 : 14,
      viewMode: props.viewMode,
      pitch: is3D ? Math.min(83, Math.max(0, pitch)) : 0,
      rotation: is3D ? ((rotation % 360) + 360) % 360 : 0,
      ...(is3D ? { mapStyle: `amap://styles/${mapStyleId}`, zooms: zoomRange } : {}),
      scrollWheel: false,
    })
    map.on('complete', () => {
      window.clearTimeout(timer)
      state.value = 'ready'
      if (showViewInfo) {
        updateViewInfo()
        viewInfoTimer ??= window.setInterval(updateViewInfo, 200)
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
  window.clearInterval(viewInfoTimer)
  map?.destroy()
})
</script>

<template>
  <div class="campus-map" :class="{ compact }">
    <div ref="canvas" class="map-canvas" :aria-hidden="state !== 'ready'" aria-label="高德地图" @wheel.capture="zoomWithWheel"></div>
    <div v-if="state !== 'ready'" class="map-placeholder" role="status">
      <MapPinned :size="32" stroke-width="1.5" aria-hidden="true" />
      <strong>{{ state === 'loading' ? '正在加载地图…' : '地图暂时不可用' }}</strong>
      <span v-if="state !== 'loading'">{{ compact ? '可查看页面上的店铺地址。' : '可切换到列表继续查找店铺。' }}</span>
    </div>
    <p v-if="showViewInfo && viewInfo" class="view-info">{{ viewInfo }}</p>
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
.view-info { position: absolute; right: 12px; bottom: 12px; z-index: 200; margin: 0; padding: 5px 9px; border: 1px solid var(--border); border-radius: 6px; background: #fff; font-size: 13px; font-variant-numeric: tabular-nums; }
.map-canvas :deep(.campus-shop-marker) {
  position: relative;
  width: 26px;
  height: 30px;
}
.map-canvas :deep(.campus-shop-marker-pin) {
  position: absolute;
  top: 3px;
  left: 2px;
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border: 2px solid #fff;
  border-radius: 50% 50% 50% 4px;
  transform: rotate(-45deg);
  background: var(--accent);
  box-shadow: 0 2px 5px #18382d60;
}
.map-canvas :deep(.campus-shop-marker-pin::after) {
  content: '';
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #fff;
}
.map-canvas :deep(.campus-shop-marker-label) {
  position: absolute;
  bottom: calc(100% + 2px);
  left: 50%;
  transform: translateX(-50%);
  width: max-content;
  max-width: min(210px, 46vw);
  overflow: hidden;
  padding: 3px 7px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--surface);
  color: var(--accent);
  box-shadow: 0 1px 4px #18382d30;
  font-size: 12px;
  font-weight: 650;
  line-height: 1.35;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.campus-map:not(.compact) :deep(.campus-shop-marker) { cursor: pointer; }
.marker-links { display: flex; list-style: none; flex-wrap: wrap; gap: 7px; padding: 0; margin: 12px 0 0; }
.marker-links .button { font-size: 13px; min-height: 40px; }
@media (max-width: 620px) { .campus-map { min-height: var(--map-height-mobile, 443px); } .campus-map.compact { min-height: 215px; } }
</style>
