// 数値の表記(DS 4.9): 3 桁区切り。値がないときの「—」は呼び出し側が表示と合わせて決める。

const INTEGER_FORMAT = new Intl.NumberFormat('ja-JP')

/** 件数を 3 桁区切りにする(例 1284 → "1,284")。 */
export function formatCount(value: number): string {
  return INTEGER_FORMAT.format(value)
}

/** 値がない(null)ときの表記。件数の「—」は「未取得」、「0」は 0 件(DS 4.9)。 */
export const EMPTY_VALUE_MARK = '—'

/** 件数を 3 桁区切りにする。null は「—」。 */
export function formatCountOrDash(value: number | null | undefined): string {
  return value === null || value === undefined ? EMPTY_VALUE_MARK : formatCount(value)
}

const BYTE_UNITS = ['B', 'KB', 'MB', 'GB', 'TB'] as const
const ONE_DECIMAL_FORMAT = new Intl.NumberFormat('ja-JP', { maximumFractionDigits: 1 })

/**
 * バイト数を、1024 区切りの単位つきの表記にする(例 432653312 → "412.6 MB"、655360 → "640 KB")。小数は第 1 位まで(末尾の 0 は出さない)。
 * 1,023.96 KB のように、丸めると次の単位になる値は次の単位で表す(「1,024 KB」にしない)。
 */
export function formatBytes(value: number): string {
  let unitIndex = 0
  let scaled = value
  while (unitIndex < BYTE_UNITS.length - 1 && Math.round(scaled * 10) / 10 >= 1024) {
    scaled /= 1024
    unitIndex += 1
  }
  const unit = BYTE_UNITS[unitIndex]
  return unitIndex === 0
    ? `${formatCount(value)} ${unit}`
    : `${ONE_DECIMAL_FORMAT.format(scaled)} ${unit}`
}

/** バイト数を、3 桁区切りの正確な値にする(例 432653312 → "432,653,312 B")。 */
export function formatByteCount(value: number): string {
  return `${formatCount(value)} B`
}
