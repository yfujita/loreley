// EP-12 `GET /opensearch/cluster`(O1 のクラスタ状態タブ)。クエリを付けない(E 5.3)。応答に `unavailable` はない。
// 絞り込み(`q`・`state`)は画面側で行い、API に渡さない(E 5.6)。
import { useQuery } from '@tanstack/vue-query'
import { computed, toValue, type MaybeRefOrGetter } from 'vue'

import { getClusterOptions } from '@/admin/api'
import { keys } from '@/admin/queries/keys'
import { withKey } from '@/admin/queries/withKey'

/**
 * `enabled` が false の間は取得しない(O1 は `?tab=request` で開いたとき、クラスタ状態を取得しない。E 5.5)。
 * 既定は常に取得する。
 */
export function useOpenSearchClusterQuery(enabled: MaybeRefOrGetter<boolean> = true) {
  return useQuery(
    computed(() => ({
      ...withKey(getClusterOptions(), keys.opensearch.cluster()),
      enabled: toValue(enabled),
    })),
  )
}
