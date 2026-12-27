import { createApp } from 'vue'
import App from './App.vue'
import router from './router.js'
import { restoreSession } from './auth.js'
import './styles.css'

restoreSession()
createApp(App).use(router).mount('#app')
