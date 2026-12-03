// O1 のタブ定義(opensearch 1.2・1.5。F 3.5)。追加は行を足すだけ。
// URL の `tab` に出る値は `request` だけ(既定の `cluster` は URL に出さない。E 5.6)。
import type { CountTabItem } from '@/admin/components/count-tabs/countTabs'

export const OPENSEARCH_TABS = [
  { id: 'cluster', label: 'クラスタ状態' },
  { id: 'request', label: 'リクエスト送信' },
] as const satisfies readonly CountTabItem[]

export type OpenSearchTabId = (typeof OPENSEARCH_TABS)[number]['id']

export const DEFAULT_OPENSEARCH_TAB: OpenSearchTabId = 'cluster'

/** URL の `tab` の値からタブを決める。`request` 以外(未知の値・`cluster` を含む)は既定のクラスタ状態。 */
export function parseOpenSearchTab(value: string): OpenSearchTabId {
  const matched = OPENSEARCH_TABS.find(
    (tab) => tab.id === value && tab.id !== DEFAULT_OPENSEARCH_TAB,
  )
  return matched?.id ?? DEFAULT_OPENSEARCH_TAB
}
