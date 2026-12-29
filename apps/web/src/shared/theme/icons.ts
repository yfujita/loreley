// アイコン(DS 3.1・R12): `@mdi/js` を import してよいのはこのファイルだけ。使うアイコンをここで名前付き import して
// 再 export し、他のファイルはここから import する(tree-shaking とポリシー確認(FARC-U-3)を 1 か所にする)。
// CDN の `<link>`・`@mdi/font` は使わない。
import { aliases, mdi } from 'vuetify/iconsets/mdi-svg'

export {
  mdiAccountCircleOutline,
  mdiAccountMultipleOutline,
  mdiAlertCircleOutline,
  mdiAlertOutline,
  mdiCancel,
  mdiCheckCircleOutline,
  mdiChevronDown,
  mdiChevronLeft,
  mdiChevronRight,
  mdiChevronUp,
  mdiClockOutline,
  mdiClose,
  mdiCloseOctagonOutline,
  mdiDatabaseOutline,
  mdiDeleteOutline,
  mdiDotsVertical,
  mdiFileSearchOutline,
  mdiHelpCircleOutline,
  mdiInformationOutline,
  mdiLockOpenOutline,
  mdiLockOutline,
  mdiMagnify,
  mdiMenu,
  mdiMessageTextOutline,
  mdiOpenInNew,
  mdiPlayCircleOutline,
  mdiPlus,
  mdiPlaylistCheck,
  mdiRefresh,
  mdiSendOutline,
  mdiServer,
  mdiStop,
  mdiSwapHorizontal,
  mdiTimerSand,
  mdiViewDashboardOutline,
} from '@mdi/js'

/** `createVuetify({ icons })` に渡す設定(`mdi-svg`。部品の内部アイコンも SVG パスで描く)。 */
export const iconOptions = { defaultSet: 'mdi', aliases, sets: { mdi } } as const
