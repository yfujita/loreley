// invalidate の表(E 5.8・F 3.4): 操作 → invalidate する prefix。mutation が成功したときに呼ぶ。
import {
  useMutation,
  useQueryClient,
  type Query,
  type QueryClient,
  type QueryKey,
  type UseMutationOptions,
} from '@tanstack/vue-query'

import { describeError, type ErrorDescription, type WriteOperation } from '@/admin/api'
import { isEditKey, keys } from '@/admin/queries/keys'

export const INVALIDATION_TABLE: Readonly<Record<WriteOperation, readonly QueryKey[]>> = {
  // DLG-1・DLG-4(クロール起動・再実行)
  startCrawl: [keys.sources.all, keys.jobs.all],
  // DLG-2・削除の再実行。S2 のロック状態カードは invalidate 後の EP-02 で即時に `held_delete` になる。
  // S1 の行は「削除中」にならないことがある(受付の時点では設定の status は active のまま。E 5.8)
  startSourceDelete: [keys.sources.all, keys.jobs.all],
  // DLG-3(取消)。409 `job_already_finished`(成功扱い)も同じ(useInvalidatingMutation が onError で呼ぶ)
  cancelJob: [keys.jobs.all, keys.sources.all],
  // DLG-5(ロック解放)。`released=false` でも実態に追従させるために同じ
  releaseLock: [keys.sources.all, keys.jobs.all],
  // S3(登録)
  registerSource: [keys.sources.all],
  // S4(保存)。編集用の key(`gcTime: 0`)は、画面を離れれば残らず、画面にいる間は取り直さない(`keepEditQueries`)
  updateSource: [keys.sources.all],
  // U2・U3。U3 の編集用の key は、保存・仮パスワードの設定のあとも取り直さない(入力を残す。`keepEditQueries`)
  createUser: [keys.users.all],
  updateUser: [keys.users.all],
  setUserPassword: [keys.users.all],
}

export type InvalidateOptions = {
  /**
   * 編集用クエリ(`['sources','edit',id]`・`['users','edit',username]`)を再取得の対象から外す。
   * 編集用クエリは `staleTime: Infinity` でも、invalidate すると表示中なら再取得される。S4 の保存の失敗(409 `source_deleting`・
   * 404 `source_config_not_found`・結果不明)で再取得すると、編集中に値が差し替わる・404 で「見つかりません」に切り替わって
   * 入力が失われうる。成功のあとも、S2 へ移動する間に不要な EP-02 を呼ばないよう外す(`useInvalidatingMutation` は成功・失敗とも指定する)。
   */
  keepEditQueries?: boolean
}

export function invalidateAfter(
  queryClient: QueryClient,
  operation: WriteOperation,
  options: InvalidateOptions = {},
): void {
  for (const queryKey of INVALIDATION_TABLE[operation]) {
    // 再取得の完了は待たない(ダイアログを閉じる・遷移を、再取得のネットワーク待ちで遅らせない)。
    void queryClient.invalidateQueries({
      queryKey,
      ...(options.keepEditQueries === true && {
        predicate: (query) => !isEditKey(query.queryKey),
      }),
    })
  }
}

/**
 * データソースが見つからなくなった(404 `source_config_not_found`)とき、そのデータソース ID の、**いま表示していない**
 * キャッシュを破棄する(0019 6 章 Suggestion-1)。対象は X1 の文書の一覧(別タブ・別ページ。`['documents', id, …]`)と、
 * S2 の詳細(`['sources','detail', id]`)。S4 の編集用(`['sources','edit', id]`)は `gcTime: 0` で画面を離れれば
 * 残らないので通常は該当しないが、念のため(防御として)含める。
 *
 * 破棄しないと、履歴を戻る・別のタブへ移るなどで、消えたデータソースの古い表・件数・詳細が、再取得が終わるまで見える
 * (stale-while-revalidate)。
 *
 * 表示中(active。`notfound` を出している側を含む)は破棄しない: 破棄すると、表示中のクエリが再取得を繰り返す・
 * 「見つかりません」の表示が崩れるおそれがある。他のデータソース・ジョブ・一覧(`sources.list`)には触れない。
 */
export function discardSourceQueries(queryClient: QueryClient, sourceId: string): void {
  const inactive = (query: Query) => !query.isActive()
  for (const queryKey of [
    keys.documents.ofSource(sourceId),
    keys.sources.detail(sourceId),
    keys.sources.edit(sourceId),
  ]) {
    queryClient.removeQueries({ queryKey, predicate: inactive })
  }
}

/** `discardSourceQueries` を、画面(composable)から呼べる形にする(vue-query を使えるのは `queries/` だけ。R4)。 */
export function useDiscardSourceQueries(): (sourceId: string) => void {
  const queryClient = useQueryClient()
  return (sourceId) => discardSourceQueries(queryClient, sourceId)
}

/** 拒否のうち、画面の表示と実態の食い違いを示すもの(ロック・削除中・データソースの消失・取消できないジョブ・ジョブの消失)。 */
const STATE_MISMATCH_CODES: ReadonlySet<string> = new Set([
  'lock_held',
  'lock_in_use',
  'source_deleting',
  'source_config_not_found',
  'job_not_cancellable',
  'job_not_found',
  'user_not_found',
  'version_conflict',
])

/**
 * 失敗のあとに、表示中のクエリを取り直すか(設計 E 5.8 の拡張)。
 * - 成功扱い(取消の 409 `job_already_finished`): 終端済みのジョブを J1・J2 で `running` のまま残さない
 * - 結果不明(E 6.5): 操作が実行されたか分からないので、「S2 を再取得して確認する」導線を成立させる
 * - ロック・削除中・データソースの消失・取消できないジョブ(409 `job_not_cancellable`)・ジョブの消失(404 `job_not_found`)の拒否:
 *   画面の状態が実態と食い違っていたことが分かった
 * 400・404 など、状態が変わったとは言えない失敗では取り直さない。
 */
function shouldRefreshAfterFailure(description: ErrorDescription): boolean {
  return (
    description.target === 'success' ||
    description.outcomeUnknown ||
    (description.diagnostic.code !== null && STATE_MISMATCH_CODES.has(description.diagnostic.code))
  )
}

/**
 * 生成の `{fn}Mutation()` を `useMutation` に渡し、成功したら invalidate の表で無効化する。
 * 成功後の遷移・スナックバー・ダイアログの開閉は呼び出し側が決める。
 *
 * 失敗でも、状態が変わった・食い違っていたと言えるもの(`shouldRefreshAfterFailure`。成功扱い・結果不明・
 * ロック等の拒否)は、成功と同じく invalidate する(E 5.8・6.3・6.5)。ただし S4 の編集用クエリは、成功・失敗とも取り直さない
 * (`keepEditQueries`。失敗では編集中の入力を失わないため、成功では S2 へ移動する間の不要な再取得を避けるため)。
 *
 * `error` は `unknown` として扱う(生成型は `ErrorResponse` と見せるが、実行時の値は型と食い違う。E 5.3)。
 * 呼び出し側は `describeError` を通して読む。
 */
export function useInvalidatingMutation<TData, TGeneratedError, TVariables>(
  options: UseMutationOptions<TData, TGeneratedError, TVariables>,
  operation: WriteOperation,
) {
  const queryClient = useQueryClient()
  return useMutation<TData, unknown, TVariables>({
    ...(options as UseMutationOptions<TData, unknown, TVariables>),
    onSuccess: () => invalidateAfter(queryClient, operation, { keepEditQueries: true }),
    onError: (error) => {
      if (shouldRefreshAfterFailure(describeError(error, { operation }))) {
        invalidateAfter(queryClient, operation, { keepEditQueries: true })
      }
    },
  })
}
