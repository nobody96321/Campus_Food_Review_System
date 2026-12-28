import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import { getAmapServiceHost } from './src/amapConfig.js'

export default defineConfig(async ({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiTarget = env.API_PROXY_TARGET || 'http://localhost:8080'
  const proxy = { '/api': { target: apiTarget } }
  if (env.AMAP_PROXY_TARGET) {
    const serviceHost = getAmapServiceHost(env.VITE_AMAP_SERVICE_HOST)
    if (serviceHost.startsWith('/')) {
      proxy[serviceHost] = { target: env.AMAP_PROXY_TARGET, changeOrigin: true }
    }
  }

  const plugins = [vue()]
  if (mode === 'demo') {
    const { default: mockCampusApi } = await import('./mock/index.js')
    plugins.push(mockCampusApi())
  }
  return { plugins, server: { proxy }, preview: { proxy } }
})
