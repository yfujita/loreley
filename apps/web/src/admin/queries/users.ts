// EP-16 `GET /users`・EP-18 `GET /users/{username}`(U1・U3)。
import { useQuery } from '@tanstack/vue-query'
import { computed, toValue, type MaybeRefOrGetter } from 'vue'

import { getUserOptions, isValidPathId, listUsersOptions } from '@/admin/api'
import { keys } from '@/admin/queries/keys'
import { withKey } from '@/admin/queries/withKey'

export function useUsersListQuery() {
  return useQuery(withKey(listUsersOptions(), keys.users.list()))
}

/**
 * ユーザーの編集用の取得(U3)。データソースの編集(`useSourceEditQuery`)と同じく、画面を開くたびに取得し、
 * 取得後は差し替えない(取得結果でフォームを 1 度だけ初期化する)。
 */
export function useUserEditQuery(username: MaybeRefOrGetter<string>) {
  return useQuery(
    computed(() => {
      const name = toValue(username)
      return {
        ...withKey(getUserOptions({ path: { username: name } }), keys.users.edit(name)),
        enabled: isValidPathId(name),
        gcTime: 0,
        staleTime: Infinity,
        refetchOnMount: 'always' as const,
      }
    }),
  )
}
