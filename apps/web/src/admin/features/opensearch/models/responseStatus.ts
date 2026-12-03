// 応答の HTTP ステータスの区分(opensearch 2.5.1。F 3.5・DS 4.1)。色・アイコン・文言の対応を 1 か所に持つ(値の追加は行を足すだけ)。
// 状態は「色・形(アイコン)・文言」の 3 つで示す(色だけにしない)。OpenSearch の 4xx・5xx は Loreley の失敗ではなく通常の結果で、
// 色は OpenSearch が返したステータスの区分を示す。
import {
  mdiAlertOutline,
  mdiCheckCircleOutline,
  mdiCloseOctagonOutline,
  mdiInformationOutline,
} from '@/shared/theme/icons'

import type { StatusTone } from '@/shared/ui/statusMaps'

export type ResponseStatusClass = {
  tone: StatusTone
  icon: string
  /** ステータスの数字に続く区分名。空は数字だけ */
  label: string
}

type StatusRange = ResponseStatusClass & { min: number; max: number }

const RANGES: readonly StatusRange[] = [
  { min: 200, max: 299, tone: 'success', icon: mdiCheckCircleOutline, label: '成功' },
  // 3xx はリダイレクトを追従しない(Admin API は 3xx をそのまま返す)ので、その旨を添える
  {
    min: 300,
    max: 399,
    tone: 'secondary',
    icon: mdiInformationOutline,
    label: 'リダイレクト(追従しない)',
  },
  { min: 400, max: 499, tone: 'warning', icon: mdiAlertOutline, label: 'クライアントエラー' },
  { min: 500, max: 599, tone: 'error', icon: mdiCloseOctagonOutline, label: 'サーバーエラー' },
]

const OTHER: ResponseStatusClass = { tone: 'secondary', icon: mdiInformationOutline, label: '' }

export function classifyStatus(status: number): ResponseStatusClass {
  return RANGES.find((range) => status >= range.min && status <= range.max) ?? OTHER
}

/** タグの文言: 「{ステータス} {区分}」。区分がなければ数字だけ。 */
export function statusLabel(status: number): string {
  const { label } = classifyStatus(status)
  return label === '' ? String(status) : `${status} ${label}`
}

/** OpenSearch が返した 4xx・5xx(補足の文を添える)。 */
export function isErrorStatus(status: number): boolean {
  return status >= 400
}
