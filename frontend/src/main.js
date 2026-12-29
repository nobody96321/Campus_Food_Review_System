import { createApp } from 'vue'
import App from './App.vue'
import router from './router.js'
import { restoreSession } from './auth.js'
import { initDesignState } from './design/designState.js'
import './styles.css'

restoreSession()
if (import.meta.env.DEV) initDesignState()
createApp(App).use(router).mount('#app')
