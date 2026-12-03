// EP-15 `POST /opensearch/request`(O1 のリクエスト送信)。POST だが OpenSearch への読み取り(GET・HEAD)の中継で、
// サーバーの状態を変えない。そのため、invalidate の表を引く `useInvalidatingMutation` は使わず(`INVALIDATION_TABLE`・
// `WriteOperation` にも加えない)、結果は `queries` に残さず呼び出し側(ページの composable)が持つ。
// 自動で送り直さない(`retry: 0`): 再度送るのは、利用者が「実行」を押したときだけ(E 5.4)。
// 失敗の `error` は `unknown` として扱う(生成型は `ErrorResponse` と見せるが、実行時の値は型と食い違う。E 5.3)。
import { useMutation } from '@tanstack/vue-query'

import { sendOpensearchRequestMutation } from '@/admin/api'

export function useSendOpensearchRequestMutation() {
  return useMutation({ ...sendOpensearchRequestMutation(), retry: 0 })
}
