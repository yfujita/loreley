// データソースの絞り込みの部品(shared/ui/SourceFilter・SourceMenu)が使う型と定数。Search View と Chat View で共用する。
// 一覧の項目と失敗は、部品が使う項目だけを持つ(`shared/` は各アプリの API の型を import できない)。

/** 一度に指定できるデータソースの上限(Search API・Chat API の `source_ids` と同じ)。 */
export const MAX_SOURCE_IDS = 50

export type SourceOption = {
  source_id: string
  status: string
  description: string | null
  document_count: number
}

export type SourceListFailure = {
  isRetryable: boolean
  /** 補助文字「HTTP {状態}({code})」。出さないときは null */
  note: string | null
}

export type SourceListState =
  | { status: 'loading' }
  | { status: 'ready'; sources: readonly SourceOption[] }
  | { status: 'error'; error: SourceListFailure; isRetrying: boolean }

/** 取得できている一覧。取得できていなければ空。 */
export function listedSources(state: SourceListState): readonly SourceOption[] {
  return state.status === 'ready' ? state.sources : []
}

/** データソースが 1 件も登録されていない(取得に成功して 0 件)。 */
export function hasNoSources(state: SourceListState): boolean {
  return state.status === 'ready' && state.sources.length === 0
}

/** 閲覧できるデータソースがないときの次の一手。未ログインの人には、管理者への依頼ではなくログインを勧める。 */
export function noSourcesAdvice(isGuest: boolean): string {
  return isGuest
    ? 'ログインすると、閲覧できる場合があります。'
    : '必要なら管理者に依頼してください。'
}

/** 絞り込みの行を出すか。データソースが未登録で選択もなければ、出さない。 */
export function hasSourceRow(state: SourceListState, selectedIds: readonly string[]): boolean {
  return selectedIds.length > 0 || !hasNoSources(state)
}
