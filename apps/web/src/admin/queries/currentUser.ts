// ログイン中の利用者(AU-03)。ユーザー管理が、自分の行と自分の編集を見分けるために使う。
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'

import { keys } from '@/admin/queries/keys'
import { fetchCurrentUser } from '@/shared/api/currentUser'

/** 読み込み中・失敗のときは null(自分ではないとみなす。自分への変更は API が拒否する)。 */
export function useCurrentUsername() {
  const query = useQuery({ queryKey: keys.currentUser(), queryFn: () => fetchCurrentUser() })
  return computed(() => query.data.value?.username ?? null)
}
