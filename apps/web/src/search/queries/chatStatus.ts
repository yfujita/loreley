// CEP-02(Search View の Chat への導線を出すか。CFE 7 章)。失敗しても Search の動作は変えず、通知もしない。
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'

import { fetchChatStatus } from '@/shared/api/chatStatus'

/** Chat が有効と分かったときだけ true。画面を開いて 1 回だけ読む(再試行・読み直しなし)。 */
export function useIsChatEnabled() {
  const query = useQuery({
    queryKey: ['chat-status'],
    queryFn: fetchChatStatus,
    retry: false,
    staleTime: Infinity,
    gcTime: Infinity,
  })
  return computed(() => query.data.value?.enabled === true)
}
