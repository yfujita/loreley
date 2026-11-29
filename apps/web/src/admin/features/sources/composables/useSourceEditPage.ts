// S4 のページの状態(F 3.9): 編集用の取得(EP-02。`['sources','edit',id]`)・画面の状態・フォームの初期値(`fromSettings`)。
// 現在の設定を取得できなければ、フォームを出さない(取得できないまま全置換すると、設定を壊すため。sources 2.6)。
// 取得結果でフォームを 1 度だけ初期化する(E 5.8): 呼び出し側(`SourceEditView`)は `sourceId` で `:key` され、ID が変わると作り直される。
import { computed, type Ref } from 'vue'

import { isValidPathId } from '@/admin/api'
import { useViewState } from '@/admin/composables/useViewState'
import type { ViewState } from '@/admin/lib/viewState'
import { useSourceEditQuery } from '@/admin/queries/sources'

import { fromSettings, type FromSettingsResult } from '@/admin/features/sources/form/fromSettings'

export function useSourceEditPage(sourceId: Ref<string>) {
  const query = useSourceEditQuery(sourceId)
  const queryViewState = useViewState(query, {
    invalidPathId: () => !isValidPathId(sourceId.value),
  })

  const settings = computed<FromSettingsResult | null>(() =>
    query.data.value === undefined ? null : fromSettings(query.data.value),
  )

  // 取得設定(または種別)が読めないときは、フォームを出さず、取得失敗と同じエラーブロックにする(E 7.6)。
  // 再取得しても変わらないので、「再試行」は出さない。
  const isConfigUnreadable = computed(
    () => queryViewState.value.kind === 'ready' && settings.value?.kind === 'unreadable-config',
  )
  const viewState = computed<ViewState>(() =>
    isConfigUnreadable.value
      ? { ...queryViewState.value, kind: 'error', canRetry: false }
      : queryViewState.value,
  )

  /** フォームを出してよいときだけ、初期化に使う設定。 */
  const editableSettings = computed(() => {
    const current = settings.value
    return viewState.value.kind === 'ready' && current?.kind === 'ok' ? current : null
  })

  async function reload(): Promise<void> {
    await query.refetch({ cancelRefetch: false })
  }

  return { viewState, isConfigUnreadable, editableSettings, reload }
}
