// 質問の対象にするデータソースの選択と、その一覧(CF 3.5、CFE 5.1)。選択はメモリだけに持つ。
import { computed, shallowRef } from 'vue'

import { fetchSources } from '@/chat/api'
import { findUnlistedIds, toSourceListFailure } from '@/chat/lib/sourceScope'
import type { SourceListState } from '@/shared/lib/sourceFilter'

export function useSourceScope() {
  /** 反映済みの選択(昇順・重複なし) */
  const selectedIds = shallowRef<readonly string[]>([])
  const listState = shallowRef<SourceListState>({ status: 'loading' })
  // 後から始めた読み込みの結果を、前の読み込みの遅れた応答で上書きしないための番号。0 は「まだ読んでいない」。
  let latestRequest = 0

  // 一覧を読めていない間は「一覧にない」とは判断しない。
  const unlistedIds = computed(() =>
    listState.value.status === 'ready'
      ? findUnlistedIds(selectedIds.value, listState.value.sources)
      : [],
  )

  async function load(): Promise<void> {
    const request = ++latestRequest
    try {
      const sources = await fetchSources()
      if (request === latestRequest) listState.value = { status: 'ready', sources }
    } catch (error) {
      // 読み直しの失敗では、前の一覧を使い続ける。
      if (request !== latestRequest || listState.value.status === 'ready') return
      listState.value = { status: 'error', error: toSourceListFailure(error), isRetrying: false }
    }
  }

  /** 失敗の表示は、読み込んでいる間も残す。 */
  function retry(): Promise<void> {
    if (listState.value.status === 'error') {
      listState.value = { ...listState.value, isRetrying: true }
    }
    return load()
  }

  function loadOnce(): void {
    if (latestRequest === 0) void load()
  }

  /** 一度でも読み始めていれば、読み直す。 */
  function reload(): void {
    if (latestRequest > 0) void retry()
  }

  // 選択は、一覧の読み直しの結果では変えない(外れて「すべて」に広がらないように)。
  function select(sourceIds: readonly string[]): void {
    selectedIds.value = sourceIds
  }

  return { selectedIds, listState, unlistedIds, select, retry, loadOnce, reload }
}
