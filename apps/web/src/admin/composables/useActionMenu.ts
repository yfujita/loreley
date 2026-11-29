// 操作の「⋮」メニュー(`RowActions`・`PageActions` が共有)。開閉・`⋮` ボタンの参照・項目を選んだときの処理を持つ。
//
// メニューの項目から開くダイアログが、閉じたときに `⋮` のボタンへフォーカスを戻せるよう、項目を選んだらメニューを閉じて
// `⋮` にフォーカスを置いてから通知する(閉じるメニューの項目へは戻れない。FMOD-U-5)。
import { nextTick, ref, type Ref } from 'vue'

import type { ActionSpec } from '@/admin/lib/actions'

export function useActionMenu(
  menuActions: Readonly<Ref<readonly ActionSpec[]>>,
  notify: (actionId: string) => void,
) {
  const menuOpen = ref(false)
  /** `⋮` のボタン(`<v-btn ref="menuButton">`) */
  const menuButton = ref<{ $el: HTMLElement } | null>(null)

  async function onMenuAction(actionId: string): Promise<void> {
    // 無効の項目は実行しない(スタイルの pointer-events に頼らない)。
    if (menuActions.value.find((action) => action.id === actionId)?.disabledReason != null) return
    menuOpen.value = false
    // メニューを閉じてから(開いている間は、メニューの外へのフォーカスがメニューに引き戻される)。
    await nextTick()
    menuButton.value?.$el.focus({ preventScroll: true })
    notify(actionId)
  }

  return { menuOpen, menuButton, onMenuAction }
}
