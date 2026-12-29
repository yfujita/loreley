// U2 の登録(EP-17 `createUser`)。成功後の遷移・スナックバーは呼び出し側。
import { createUserMutation } from '@/admin/api'
import { useInvalidatingMutation } from '@/admin/queries/invalidation'

export function useCreateUserMutation() {
  return useInvalidatingMutation(createUserMutation(), 'createUser')
}
