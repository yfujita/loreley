// O1 の条件(URL のクエリ)の定義(E 5.6・opensearch 1.5)。`useListParams` に渡す。
// `tab`(`request` のときだけ付ける。既定のクラスタ状態は付けない)・`q`(インデックス名)・`state`(green・yellow・red のカンマ区切り。
// 例 `?tab=request&q=logs&state=yellow,green`)。`q`・`state` はどちらのタブでも URL に残す(タブを往復しても条件が消えない)。
// タブの切替は `push`(戻る・進むでタブが戻る。X1 と同じ)。`q`・`state` の変更は `replace`(履歴を増やさない。J1・X1 の `push` との違い)で、
// 画面が `update(…, { replace: true })` で呼ぶ(`useOpenSearchPage`)。正規化(未知の `tab` を除くなど)は常に `replace`。
// マトリクスのページ位置(`page`)は URL に入れない(1 ページの列数が幅で決まり、同じ URL でも幅によって意味が変わるため)。
// リクエスト送信の入力・結果も URL に入れない(サイズと、パスに含まれうる内容のため)。
// この定義は API には送らない(絞り込みは画面側。EP-12 にクエリはない)。
import type { LocationQuery } from 'vue-router'

import type { ListParamsDefinition } from '@/admin/composables/useListParams'
import { toClusterStatus } from '@/admin/lib/clusterValues'

import { canonicalStates, type RawIndexFilter } from './models/indexFilter'
import { DEFAULT_OPENSEARCH_TAB, parseOpenSearchTab, type OpenSearchTabId } from './opensearchTabs'

function firstString(value: LocationQuery[string]): string {
  const first = Array.isArray(value) ? value[0] : value
  return typeof first === 'string' ? first : ''
}

export type OpenSearchParams = RawIndexFilter & { tab: OpenSearchTabId }

export const opensearchParams: ListParamsDefinition<OpenSearchParams> = {
  parse: (query) => ({
    tab: parseOpenSearchTab(firstString(query.tab)),
    q: firstString(query.q).trim(),
    // 未知の値は無視する。
    states: canonicalStates(
      firstString(query.state)
        .split(',')
        .map((value) => toClusterStatus(value.trim()))
        .filter((status) => status !== null),
    ),
  }),
  serialize: (params) => ({
    ...(params.tab !== DEFAULT_OPENSEARCH_TAB && { tab: params.tab }),
    ...(params.q !== '' && { q: params.q }),
    ...(params.states.length > 0 && { state: canonicalStates(params.states).join(',') }),
  }),
  navigation: 'push',
}
