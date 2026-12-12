// Vuetify の組み立て(SFE 4.1。DS 3 章)。Search で `createVuetify` を呼ぶのはこのファイルだけ(R13)。
// 内容は Admin の admin/app/setupVuetify.ts と同じ。Search は admin/ を import できない(SR-1)ので、ここで別に組み立てる。
// 設定の値は `shared/theme` が持ち、ここは読んで組み立てるだけ(共有の値を Search で差し替えない。SFE-P-8)。
// `import 'vuetify/styles'` は search/main.ts の責務。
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
  // 部品の内部の文言(ページ送りの aria-label など)を日本語にする(日本語のみ)。
  locale: { locale: 'ja', fallback: 'ja', messages: { ja } },
}

export function setupVuetify() {
  return createVuetify(vuetifyOptions)
}
