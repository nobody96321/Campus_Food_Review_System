export function getAmapServiceHost(value) {
  const host = value?.trim().replace(/\/+$/, '')
  return host?.replace(/\/amap\/_AMapService$/, '/_AMapService') || '/_AMapService'
}
