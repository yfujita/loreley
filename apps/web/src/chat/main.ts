// Chat View の入口。`vuetify/styles` はリセット CSS・タイポグラフィのために読み込み、続けてアプリ共通の CSS。
import 'vuetify/styles'
import '@/shared/theme/global.css'

import { createApp } from 'vue'

import App from '@/chat/app/App.vue'
import { setupVuetify } from '@/chat/app/setupVuetify'

createApp(App).use(setupVuetify()).mount('#app')
