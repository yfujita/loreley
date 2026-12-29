// `/account/`(ログイン・パスワード変更・API トークン)の入口。`vuetify/styles` はリセット CSS・タイポグラフィの
// ために読み込み、続けてアプリ共通の CSS。
import 'vuetify/styles'
import '@/shared/theme/global.css'

import { createApp } from 'vue'

import App from '@/account/app/App.vue'
import { setupVuetify } from '@/account/app/setupVuetify'

createApp(App).use(setupVuetify()).mount('#app')
