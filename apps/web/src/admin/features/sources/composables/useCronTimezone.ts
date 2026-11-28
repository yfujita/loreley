// cron の適用タイムゾーンの表示(UC-19。FARC-U-19): EP-14 の `cron_timezone`。S1 の説明文と S2 の「実行周期」が使う。
// 取得できないとき(`null`・EP-14 の失敗)は、「適用されるタイムゾーンを取得できません」(入力・操作は止めない)。
import { computed } from 'vue'

import { useMetaQuery } from '@/admin/queries/meta'

export function useCronTimezoneState() {
  const meta = useMetaQuery()
  return {
    /** EP-14 の応答待ち。このあいだは「取得できません」とも出さない(シェルが先に取得しているので、通常は一瞬) */
    isLoading: computed(() => meta.isPending.value),
    timezone: computed(() => meta.data.value?.cron_timezone ?? null),
  }
}
