// U3 の保存(EP-19 `updateUser`)。ロール・有効・閲覧範囲の全置換。
import { updateUserMutation } from '@/admin/api'
import { useInvalidatingMutation } from '@/admin/queries/invalidation'

export function useUpdateUserMutation() {
  return useInvalidatingMutation(updateUserMutation(), 'updateUser')
}
