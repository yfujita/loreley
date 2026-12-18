// EP-02 の応答(`SourceDetailResponse`。保存値が読めないときに備えて各項目が null 許容)→ S4 のフォームの値(E 7.3・7.6・7.7・F 3.9)。
//
// S4 は全置換なので、読めなかった項目を `null` のまま、または別の値で送ると設定を壊す。そこで:
// - 読めない項目(`unavailable.<項目名>=malformed`、または値が null)は**空欄にして必須にする**(既定値を補わない)。上部の警告で知らせる
// - `connector_config`(と種別)が読めないときは、取得設定の再入力で意図しない設定になりうるので、フォームを出さない(`unreadable-config`)
// - TTL のモードは応答の `ttl_days` の有無で決める(`null` なら秒。日で割り切れない既存値を、丸めずそのまま編集できるようにする)
// - 説明(任意)が読めないときも空欄にして警告に出す。ただし空のまま保存できる(保存されている値が消えて未設定になる)ので、必須にはしない(sources v0.2 2.5)
// - しきい値が小数第 3 位以下を持つとき(Crawler の API を直接使って登録した値)は、小数第 2 位に丸めた値を入れ、`roundedNotice` を返す
import type { SourceDetailResponse } from '@/admin/api'
import { topUnavailableReason } from '@/admin/lib/unavailable'
import { hasMoreThanTwoDecimals, roundToTwoDecimals } from '@/admin/lib/units'

import {
  CONNECTORS,
  emptyConnectorConfigs,
  isConnectorType,
} from '@/admin/features/sources/form/connectors/registry'
import type { SourceFormValues } from '@/admin/features/sources/form/sourceFormModel'

/** 保存値が読めなかった項目(上部の警告に出す)。 */
export type UnreadableField =
  'ttl' | 'ratioThresholdPercent' | 'minDeleteCount' | 'scheduleCron' | 'description'

/** 「入力し直して保存してください(対象: …)」に並べる項目。説明は入力しなくても保存できるので含めない(別の段落で警告する)。 */
export type RequiredUnreadableField = Exclude<UnreadableField, 'description'>

export const UNREADABLE_FIELD_LABELS: Readonly<Record<RequiredUnreadableField, string>> = {
  ttl: 'TTL',
  ratioThresholdPercent: '削除の割合しきい値',
  minDeleteCount: '最小件数',
  scheduleCron: 'cron 式',
}

/** しきい値を小数第 2 位に丸めたことの注意(E 7.7)。 */
export type RoundedNotice = { original: number; rounded: number }

/**
 * しきい値の欄の下に出す、丸めの注意の文。**現在の入力が丸めた初期値のままのときだけ**出す(直したら消え、戻したら再び出る)。
 * 丸めた値が 100 以上(`99.999` → `100`)のときは、そのままでは保存できない(0 以上 100 未満)ので、直す旨にする(E 7.7)。
 */
export function roundedNoticeText(
  notice: RoundedNotice | null,
  currentInput: string,
): string | null {
  if (notice === null || currentInput.trim() !== String(notice.rounded)) return null
  if (notice.rounded >= 100) {
    return `保存されている値は ${notice.original} % で、小数第 3 位以下があります。小数第 2 位に丸めると ${notice.rounded} % になり、保存できません。100 % 未満の値に直してください。`
  }
  return `保存されている値は ${notice.original} % で、小数第 3 位以下があるため、${notice.rounded} % に丸めて保存されます。値を変えずに他の項目だけ編集して保存しても、しきい値は丸めた値に更新されます。`
}

export type FromSettingsResult =
  // 取得設定(または種別)が読めない: フォームを出さない
  | { kind: 'unreadable-config' }
  | {
      kind: 'ok'
      values: SourceFormValues
      /** `active`・`deleting`。読めない(null・未知の値)とき null */
      status: string | null
      roundedNotice: RoundedNotice | null
      unreadableFields: readonly UnreadableField[]
    }

function isMalformed(detail: SourceDetailResponse, field: string): boolean {
  return topUnavailableReason(detail, field) !== undefined
}

export function fromSettings(detail: SourceDetailResponse): FromSettingsResult {
  const connectorType = detail.connector_type
  if (!isConnectorType(connectorType)) return { kind: 'unreadable-config' }
  if (isMalformed(detail, 'connector_config')) return { kind: 'unreadable-config' }
  const savedConfig = CONNECTORS[connectorType].readConfig(detail.connector_config)
  if (savedConfig === null) return { kind: 'unreadable-config' }

  const unreadableFields: UnreadableField[] = []

  // TTL: `ttl_days`(日で割り切れるときだけ非 null)があれば日、なければ `ttl_seconds` を秒で。
  const ttlMalformed = isMalformed(detail, 'ttl_seconds') || isMalformed(detail, 'ttl_days')
  let ttlMode: SourceFormValues['ttlMode'] = 'days'
  let ttlValue = ''
  if (!ttlMalformed && detail.ttl_days !== null) {
    ttlValue = String(detail.ttl_days)
  } else if (!ttlMalformed && detail.ttl_seconds !== null) {
    ttlMode = 'seconds'
    ttlValue = String(detail.ttl_seconds)
  } else {
    unreadableFields.push('ttl')
  }

  let ratioThresholdPercent = ''
  let roundedNotice: RoundedNotice | null = null
  const ratio = detail.ratio_threshold_percent
  if (ratio === null || isMalformed(detail, 'ratio_threshold_percent')) {
    unreadableFields.push('ratioThresholdPercent')
  } else if (hasMoreThanTwoDecimals(ratio)) {
    const rounded = roundToTwoDecimals(ratio)
    ratioThresholdPercent = String(rounded)
    roundedNotice = { original: ratio, rounded }
  } else {
    ratioThresholdPercent = String(ratio)
  }

  let minDeleteCount = ''
  if (detail.min_delete_count === null || isMalformed(detail, 'min_delete_count')) {
    unreadableFields.push('minDeleteCount')
  } else {
    minDeleteCount = String(detail.min_delete_count)
  }

  // cron は任意(`null` は手動のみで、読めないのではない)。読めないときだけ空にして警告する。
  // 空のまま保存すると読めなかった値を「手動のみ」で上書きするので、フォーム側が、cron 式の入力か「手動実行のみにする」の選択を求める(E 7.6)。
  let scheduleCron = ''
  if (isMalformed(detail, 'schedule_cron')) {
    unreadableFields.push('scheduleCron')
  } else {
    scheduleCron = detail.schedule_cron ?? ''
  }

  // 説明は任意(`null` は未設定で、読めないのではない)。読めないときだけ空にして警告する。
  let description = ''
  if (isMalformed(detail, 'description')) {
    unreadableFields.push('description')
  } else {
    description = detail.description ?? ''
  }

  return {
    kind: 'ok',
    status: detail.status,
    roundedNotice,
    unreadableFields,
    values: {
      sourceId: detail.source_id,
      connectorType,
      connectorConfigs: { ...emptyConnectorConfigs(), ...savedConfig },
      description,
      scheduleCron,
      ttlMode,
      ttlValue,
      ratioThresholdPercent,
      minDeleteCount,
    },
  }
}
