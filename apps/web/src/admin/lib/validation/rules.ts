// フォームの項目の画面の検証(sources 2.3・E 7.1・7.2。F 3.5)。項目 → 規則の表と純関数。検証ライブラリは足さない。
//
// 数値は**文字列のまま形式を検証してから**数値にする(浮動小数の誤差を持ち込まない。E 7.2)。
// 戻り値の `ok: true` の `value` は、そのまま JSON の数値としてリクエストに載せられる値。
import {
  DESCRIPTION_MAX_CHARS,
  MAX_INTEGER_DIGITS,
  MAX_SOURCE_ID_LENGTH,
} from '@/admin/lib/validation/limits'
import { formatCount } from '@/shared/lib/number'

export type FieldParseResult<T> = { ok: true; value: T } | { ok: false; message: string }

export const RULE_MESSAGES = {
  sourceIdRequired: '識別子を入力してください',
  sourceIdFormat: '半角英数字で始まり、半角英数字と . _ - だけで入力してください',
  ttlRequired: 'TTL を入力してください',
  ttl: '1 以上の整数で入力してください',
  // 桁数の上限(9 桁)を超える値(Crawler の API を直接使って登録した既存値など。FARC-U-13)。丸めも切り詰めもしない
  integerTooManyDigits: '999,999,999 以下の整数で入力してください',
  ratioRequired: '削除の割合しきい値を入力してください',
  ratio: '0 以上 100 未満で入力してください',
  ratioDecimals: '小数は第 2 位までで入力してください',
  minDeleteCountRequired: '最小件数を入力してください',
  minDeleteCount: '0 以上の整数で入力してください',
  // サーバーの 400(`reason=range`)。「現在 n 文字」は付けない(画面の検証をすり抜けた場合の文言)
  descriptionRange: `${formatCount(DESCRIPTION_MAX_CHARS)} 文字以内で入力してください`,
  descriptionType: '説明の形式が正しくありません',
  descriptionFormat: '使えない文字が含まれています',
} as const

const SOURCE_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]*$/
const INTEGER_PATTERN = new RegExp(`^[0-9]{1,${MAX_INTEGER_DIGITS}}$`)
// しきい値: 整数部 1〜3 桁、小数第 2 位まで(E 7.2)。
const RATIO_PATTERN = /^[0-9]{1,3}(\.[0-9]{1,2})?$/
// 小数第 3 位以下を持つ(範囲は満たしても形式違反。原因が分かる専用の文言にする)。
const RATIO_TOO_MANY_DECIMALS = /^[0-9]{1,3}\.[0-9]{3,}$/

/** 整数として読めるが、桁数の上限(9 桁)を超える(先頭の 0 を除いて 10 桁以上)。 */
export function hasTooManyDigits(text: string): boolean {
  const digits = text.trim()
  return /^[0-9]+$/.test(digits) && digits.replace(/^0+/, '').length > MAX_INTEGER_DIGITS
}

const fail = (message: string): FieldParseResult<never> => ({ ok: false, message })

/** 識別子(S3)。前後の空白は除かない(形式違反として扱う)。 */
export function parseSourceId(text: string): FieldParseResult<string> {
  if (text === '') return fail(RULE_MESSAGES.sourceIdRequired)
  if (text.length > MAX_SOURCE_ID_LENGTH || !SOURCE_ID_PATTERN.test(text)) {
    return fail(RULE_MESSAGES.sourceIdFormat)
  }
  return { ok: true, value: text }
}

/** TTL(日・秒のどちらのモードでも): 1 以上の整数、9 桁まで。前後の空白は無視する。 */
export function parseTtl(text: string): FieldParseResult<number> {
  const trimmed = text.trim()
  if (trimmed === '') return fail(RULE_MESSAGES.ttlRequired)
  if (hasTooManyDigits(trimmed)) return fail(RULE_MESSAGES.integerTooManyDigits)
  if (!INTEGER_PATTERN.test(trimmed)) return fail(RULE_MESSAGES.ttl)
  const value = Number(trimmed)
  return value >= 1 ? { ok: true, value } : fail(RULE_MESSAGES.ttl)
}

/** 削除の割合しきい値(%): 0 以上 100 未満、小数第 2 位まで。前後の空白は無視する。 */
export function parseRatioThreshold(text: string): FieldParseResult<number> {
  const trimmed = text.trim()
  if (trimmed === '') return fail(RULE_MESSAGES.ratioRequired)
  if (RATIO_TOO_MANY_DECIMALS.test(trimmed)) return fail(RULE_MESSAGES.ratioDecimals)
  if (!RATIO_PATTERN.test(trimmed)) return fail(RULE_MESSAGES.ratio)
  const value = Number(trimmed)
  return value >= 0 && value < 100 ? { ok: true, value } : fail(RULE_MESSAGES.ratio)
}

/** 最小件数: 0 以上の整数、9 桁まで。前後の空白は無視する。 */
export function parseMinDeleteCount(text: string): FieldParseResult<number> {
  const trimmed = text.trim()
  if (trimmed === '') return fail(RULE_MESSAGES.minDeleteCountRequired)
  if (hasTooManyDigits(trimmed)) return fail(RULE_MESSAGES.integerTooManyDigits)
  if (!INTEGER_PATTERN.test(trimmed)) return fail(RULE_MESSAGES.minDeleteCount)
  return { ok: true, value: Number(trimmed) }
}

/** 説明の保存される形: 前後の空白を除き、空なら null(未設定。Admin API の規則と同じ。常に明示して送る)。 */
export function normalizeDescription(text: string): string | null {
  const trimmed = text.trim()
  return trimmed === '' ? null : trimmed
}

/** 説明の文字数: 前後の空白を除いたコードポイント数(`.length` は UTF-16 の長さで、絵文字を 2 と数えるので使わない)。 */
export function countDescriptionChars(text: string): number {
  return [...text.trim()].length
}

/** 説明(任意): 上限だけを検証する。空・空白だけはエラーにしない(未設定として保存される)。 */
export function validateDescription(text: string): string | null {
  const count = countDescriptionChars(text)
  if (count <= DESCRIPTION_MAX_CHARS) return null
  return `${RULE_MESSAGES.descriptionRange}(現在 ${formatCount(count)} 文字)`
}

/**
 * 要入力確認(DLG-2)で、入力が対象の識別子と一致するか。前後の空白を無視した完全一致(大文字小文字を区別。DS 4.8)。
 */
export function matchesTypedConfirmation(input: string, expected: string): boolean {
  return input.trim() === expected
}
