import './styles/tokens.css'
import './styles/base.css'
import './styles/print.css'

import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { applyTheme, appState, initSystemListeners, startLocalClocks, syncAllForViewingSection } from './stores/app'
import { registerServiceWorker, bindForegroundListener, bindServiceWorkerMessages, bindAudioUnlock } from './utils/push'

applyTheme(appState.theme)
initSystemListeners()
startLocalClocks()
bindAudioUnlock()
bindServiceWorkerMessages()

const app = createApp(App)
app.use(router)
app.mount('#app')

// Register single SW (precache + Firebase background messaging)
registerServiceWorker()

// Selective meta check on startup — downloads only changed resources
syncAllForViewingSection(false).then(() => {
  if (appState.pushEnabled && appState.meta?.firebase_enabled) {
    bindForegroundListener()
  }
})
