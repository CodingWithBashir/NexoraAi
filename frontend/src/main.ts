import { createApp } from 'vue'
import { createPinia } from 'pinia'
import '@fontsource-variable/inter'
import '@fontsource-variable/jetbrains-mono'
import './styles/tokens.css'
import './styles/base.css'
import './styles/components.css'
import App from './App.vue'
import router from './router'

const app = createApp(App).use(createPinia()).use(router)
// Wait for the first navigation (and its auth guard) so the shell never flashes on /login or /share.
router.isReady().then(() => app.mount('#app'))
