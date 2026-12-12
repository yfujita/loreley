// Search View の入口(SFE 4.1)。Admin の src/main.ts と同じ順で組み立てる。
// 0. `configureSearchApiClient()`: API クライアントの設定。1〜4 より前に 1 回だけ呼ぶ(冪等。interceptor は二重に登録されない)
// 1. Vuetify(`setupVuetify`)。`vuetify/styles` は必須: vite-plugin-vuetify はコンポーネント単位の CSS しか入れないため、
//    リセット CSS・タイポグラフィ・ユーティリティはここで読み込む。続けて、アプリ共通の CSS(Vuetify の後)
// 2. Router(`createSearchRouter`)
// 3. Vue Query(`setupQuery`。Search 専用の QueryClient。SFE 5.4)
// 4. マウント
import 'vuetify/styles'
import '@/shared/theme/global.css'

import { createApp } from 'vue'

import { configureSearchApiClient } from '@/search/api'
import App from '@/search/app/App.vue'
import { createSearchRouter } from '@/search/app/router'
import { setupQuery } from '@/search/app/setupQuery'
import { setupVuetify } from '@/search/app/setupVuetify'

configureSearchApiClient()

const app = createApp(App)
app.use(setupVuetify())
app.use(createSearchRouter())
setupQuery(app)
app.mount('#app')
