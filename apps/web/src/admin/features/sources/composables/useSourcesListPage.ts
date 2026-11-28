// S1 のページの状態(F 3.9): 一覧(EP-01)・画面の状態・行モデル・説明文のタイムゾーン(EP-14)。
// 一覧は手動更新のみ(自動更新・フォーカス・再接続での再取得はしない。admin-view 7.10)。
import { computed } from 'vue'

import { useViewState } from '@/admin/composables/useViewState'
import { useSourcesListQuery } from '@/admin/queries/sources'

import { toSourceRow } from '@/admin/features/sources/models/sourceRow'
import { useCronTimezoneState } from './useCronTimezone'

const DESCRIPTION = 'クロール対象のデータソースを管理します。'

export function useSourcesListPage() {
  const query = useSourcesListQuery()
  const viewState = useViewState(query, { isEmpty: (data) => data.items.length === 0 })
  const rows = computed(() => (query.data.value?.items ?? []).map(toSourceRow))

  const { isLoading, timezone } = useCronTimezoneState()
  const description = computed(() => {
    if (isLoading.value) return DESCRIPTION
    return timezone.value === null
      ? `${DESCRIPTION}適用されるタイムゾーンを取得できません。`
      : `${DESCRIPTION}実行周期の時刻は ${timezone.value}(Crawler の設定)で解釈されます。`
  })

  /** 「更新」「再試行」「再読み込み」。取得中なら、進行中の取得をやり直さない(二重送信しない。DS 4.5)。 */
  async function refresh(): Promise<void> {
    await query.refetch({ cancelRefetch: false })
  }

  return { viewState, rows, description, refresh }
}
