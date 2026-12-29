// Vuetify の組み立て。account/ で `createVuetify` を呼ぶのはこのファイルだけ(R13)。
// 内容は Admin・Search・Chat の setupVuetify.ts と同じ。アプリどうしは import できないので、ここで別に組み立てる。
// 設定の値は `shared/theme` が持つ。`import 'vuetify/styles'` は account/main.ts の責務。
import { createVuetify, type VuetifyOptions } from 'vuetify'
import { ja } from 'vuetify/locale'

import { vuetifyDefaults } from '@/shared/theme/defaults'
import { displayOptions } from '@/shared/theme/display'
import { iconOptions } from '@/shared/theme/icons'
import { DEFAULT_THEME_NAME, lightTheme } from '@/shared/theme/tokens'

export const vuetifyOptions: VuetifyOptions = {
  // 既定は `system` で、OS がダークだと別配色になる。ライトだけを定義し、明示する(DS 3.1)。
  theme: { defaultTheme: DEFAULT_THEME_NAME, themes: { [DEFAULT_THEME_NAME]: lightTheme } },
  defaults: vuetifyDefaults,
  display: displayOptions,
  icons: iconOptions,
  locale: { locale: 'ja', fallback: 'ja', messages: { ja } },
}

export function setupVuetify() {
  return createVuetify(vuetifyOptions)
}
