// 本文プレビューの開閉と、閉じたときのフォーカスの戻り(UI 6.6、SFE 7 章)。開閉は URL・履歴に入れない。
import { computed, ref, shallowRef, watch, type Ref } from 'vue'

import type { DocumentSearchItem } from '@/search/api'
import type { SearchConditions } from '@/search/lib/searchParams'

export function usePreviewDialog(
  conditions: Readonly<Ref<SearchConditions>>,
  /** 閉じた後に、開いたボタンがもうないときの戻り先へ移す */
  focusWithoutTrigger: () => void,
) {
  const item = shallowRef<DocumentSearchItem | null>(null)
  const isOpen = ref(false)
  let trigger: HTMLElement | null = null

  function open(openedItem: DocumentSearchItem, openedBy: HTMLElement): void {
    trigger = openedBy
    item.value = openedItem
    isOpen.value = true
  }

  function close(): void {
    isOpen.value = false
  }

  // 本文は閉じる動きが終わってから捨てる(動きの途中で読み込み中の表示に変わらないように)。
  function finishClosing(): void {
    item.value = null
    // ページの移動や「戻る」で結果が入れ替わると、開いたボタンがもうないことがある。
    if (trigger?.isConnected) trigger.focus({ preventScroll: true })
    else focusWithoutTrigger()
  }

  // ダイアログは背後を操作できないので、開いている間に条件が変わるのは「戻る」「進む」だけ。閉じる。
  watch(conditions, close)

  return {
    /** 開いた行。閉じる動きが終わるまで残る */
    item,
    isOpen,
    /** 本文を取得する文書。捨てたら null */
    documentId: computed(() => item.value?.document_id ?? null),
    open,
    close,
    finishClosing,
  }
}
