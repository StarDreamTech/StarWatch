import './styles/theme.css'
import { createPinia } from 'pinia'
import { createApp, watch } from 'vue'
import { createWorkspaceUi } from './lib/vuetify'
import App from './App.vue'
import router from './router'
import { useUiStore } from './stores/ui'

const app = createApp(App)
const pinia = createPinia()
app.use(pinia)
const ui = useUiStore(pinia)
ui.hydrateTheme()
const vuetify = createWorkspaceUi(ui.theme)
app.use(vuetify)
watch(
  () => ui.theme,
  (theme) => vuetify.theme.change(theme),
)
app.use(router)
app.mount('#app')
