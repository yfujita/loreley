// 仮パスワードの設定(EP-20 `setUserPassword`)。
import { setUserPasswordMutation } from '@/admin/api'
import { useInvalidatingMutation } from '@/admin/queries/invalidation'

export function useSetUserPasswordMutation() {
  return useInvalidatingMutation(setUserPasswordMutation(), 'setUserPassword')
}
