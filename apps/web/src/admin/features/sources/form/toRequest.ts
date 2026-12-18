// フォームの値 → EP-03 の `RegisterSourceBody`・EP-04 の `UpdateSourceBody`(E 7.5・F 3.9)。
//
// - 入力欄の文字列は、検証してから数値にする(JSON の型は厳密。`"30"` を送らない)
// - `ttl_days` か `ttl_seconds` の**一方だけ**をキーに持たせる。使わない方は `null` でもなく、キーごと省く(実行時は `null` を 400 `type` で拒否する)
// - `connector_config` は選択中の種別の項目を常に全部送る(`file_system` は 5 項目、`web` は 7 項目。空配列・`false` も省略しない)
// - S4 は `source_id`・`connector_type` を含めない(含めると 400 `unknown_field`)。全置換なので必須項目を省略しない
// - `description` は前後の空白を除き、空なら `null`。S4 で省略すると `null` になる(全置換)ので、常に明示して送る
// - `schedule_cron` の空は `null`(手動のみ。S4 で省略すると `null` になるが、明示して送る)
// 検証に通らない値のときは null を返す(呼び出し側は、先に `validateSourceForm` で検証してから呼ぶ)。
import type { RegisterSourceBody, UpdateSourceBody } from '@/admin/api'
import {
  parseMinDeleteCount,
  parseRatioThreshold,
  parseSourceId,
  parseTtl,
  normalizeDescription,
} from '@/admin/lib/validation/rules'

import { CONNECTORS } from '@/admin/features/sources/form/connectors/registry'
import type { SourceFormValues } from '@/admin/features/sources/form/sourceFormModel'

/** S4(EP-04)の本文。`source_id`・`connector_type` を除いた部分で、S3 の本文の土台にもなる。 */
export function toUpdateRequest(values: SourceFormValues): UpdateSourceBody | null {
  const ttl = parseTtl(values.ttlValue)
  const ratio = parseRatioThreshold(values.ratioThresholdPercent)
  const minDeleteCount = parseMinDeleteCount(values.minDeleteCount)
  const connectorConfig = CONNECTORS[values.connectorType].toRequestConfig(values.connectorConfigs)
  if (!ttl.ok || !ratio.ok || !minDeleteCount.ok || connectorConfig === null) return null

  const scheduleCron = values.scheduleCron.trim()
  return {
    description: normalizeDescription(values.description),
    connector_config: connectorConfig,
    ...(values.ttlMode === 'days' ? { ttl_days: ttl.value } : { ttl_seconds: ttl.value }),
    ratio_threshold_percent: ratio.value,
    min_delete_count: minDeleteCount.value,
    schedule_cron: scheduleCron === '' ? null : scheduleCron,
  }
}

/** S3(EP-03)の本文。 */
export function toRegisterRequest(values: SourceFormValues): RegisterSourceBody | null {
  const sourceId = parseSourceId(values.sourceId)
  const update = toUpdateRequest(values)
  if (!sourceId.ok || update === null) return null
  return {
    source_id: sourceId.value,
    connector_type: values.connectorType,
    ...update,
  }
}
