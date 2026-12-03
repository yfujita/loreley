// EP-15 `POST /opensearch/request`(O1 のリクエスト送信)。POST だが OpenSearch への読み取り(GET・HEAD)の中継で、
// サーバーの状態を変えない。そのため、invalidate の表を引く `useInvalidatingMutation` は使わず(`INVALIDATION_TABLE`・
// `WriteOperation` にも加えない)、結果は `queries` に残さず呼び出し側(ページの composable)が持つ。
// MutationCache にも残さない: 要求(パス・本文)と応答(最大 1 MiB)を、ページの生存期間より長く保持しない(E 8)。
// `gcTime: 0` で、利用者がいなくなった(`reset()`・画面の離脱)mutation をすぐ破棄する。
// 自動で送り直さない(`retry: 0`): 再度送るのは、利用者が「実行」を押したときだけ(E 5.4)。
// 失敗の `error` は `unknown` として扱う(生成型は `ErrorResponse` と見せるが、実行時の値は型と食い違う。E 5.3)。
import { useMutation } from '@tanstack/vue-query'

import { sendOpensearchRequestMutation } from '@/admin/api'

export function useSendOpensearchRequestMutation() {
  return useMutation({ ...sendOpensearchRequestMutation(), retry: 0, gcTime: 0 })
}
