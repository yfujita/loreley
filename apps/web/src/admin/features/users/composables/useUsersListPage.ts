// U1 のページの状態: 一覧(EP-16)・画面の状態・行モデル。一覧は手動更新のみ(S1 と同じ)。
import { computed } from 'vue'

import { useViewState } from '@/admin/composables/useViewState'
import { useCurrentUsername } from '@/admin/queries/currentUser'
import { useUsersListQuery } from '@/admin/queries/users'

import { toUserRow } from '@/admin/features/users/models/userRow'

export function useUsersListPage() {
  const query = useUsersListQuery()
  const currentUsername = useCurrentUsername()
  const viewState = useViewState(query, { isEmpty: (data) => data.items.length === 0 })
  const rows = computed(() =>
    (query.data.value?.items ?? []).map((user) => toUserRow(user, currentUsername.value)),
  )

  async function refresh(): Promise<void> {
    await query.refetch({ cancelRefetch: false })
  }

  return { viewState, rows, refresh }
}
