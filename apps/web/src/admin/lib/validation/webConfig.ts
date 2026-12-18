// `connector_config`(`web`)の URL と数値の画面の検証(sources v0.4 2.3.1・2.3.2・2.3.4)。
// URL の解釈(正規化・ホスト・秘密情報・範囲)は複製しない: 画面はサーバーより緩くし、残りは Crawler の固定文で出す
// (WU-P-3。画面で再実装すると、サーバーと食い違ったときに正しい URL を拒否しうる)。
import { formatCount } from '@/shared/lib/number'

import {
  LARGEST_MAX_PAGES,
  MAX_REQUEST_INTERVAL_SECONDS,
  MAX_URL_BYTES,
  MIN_REQUEST_INTERVAL_SECONDS,
} from '@/admin/lib/validation/limits'
import { utf8ByteLength } from '@/admin/lib/validation/patterns'
import type { FieldParseResult } from '@/admin/lib/validation/rules'

export const URL_MESSAGES = {
  empty: 'URL を入力するか、この行を削除してください',
  firstStartUrlEmpty: '起点の URL を入力してください',
  startUrlsRequired: '起点の URL を 1 件以上入力してください',
  tooLong: `URL が長すぎます(${formatCount(MAX_URL_BYTES)} バイト以内。日本語などは符号化されると長くなります)`,
  notHttp: 'http:// または https:// で始まる URL で入力してください',
  whitespace: 'URL に空白は使えません。必要なら「%20」に置き換えてください',
} as const

export const WEB_NUMBER_MESSAGES = {
  intervalRequired: 'リクエストの間隔を入力してください',
  intervalNotNumber: '数値で入力してください',
  intervalOutOfRange: `${MIN_REQUEST_INTERVAL_SECONDS} 以上 ${MAX_REQUEST_INTERVAL_SECONDS} 以下で入力してください`,
  maxPagesRequired: 'ページ数の上限を入力してください',
  maxPagesNotInteger: '整数で入力してください',
  maxPagesOutOfRange: `1 以上 ${formatCount(LARGEST_MAX_PAGES)} 以下で入力してください`,
} as const

// Crawler の「空白・制御文字」(Python の `str.isspace()` と一般カテゴリ Cc)と同じ範囲。
const WHITESPACE_OR_CONTROL = /[\p{White_Space}\p{Cc}]/u
// Crawler はホストより前の `\` を `/` と読むので、画面も受け付ける(送る値は変えない)
const HTTP_SCHEME = /^https?:[/\\]{2}/i

/** 1 行の URL の検証。前後の空白は送るときに除くので、除いた値を調べる。エラー文を返す(問題がなければ null)。 */
export function validateUrl(value: string): string | null {
  const url = value.trim()
  if (url === '') return URL_MESSAGES.empty
  const byteCount = utf8ByteLength(url)
  if (byteCount > MAX_URL_BYTES) {
    return `${URL_MESSAGES.tooLong}(現在 ${formatCount(byteCount)} バイト)`
  }
  if (WHITESPACE_OR_CONTROL.test(url)) return URL_MESSAGES.whitespace
  return HTTP_SCHEME.test(url) ? null : URL_MESSAGES.notHttp
}

const DECIMAL_PATTERN = /^-?[0-9]+(\.[0-9]+)?$/
const INTEGER_PATTERN = /^-?[0-9]+$/

/** リクエストの間隔(秒。小数可)。前後の空白は無視する。 */
export function parseRequestInterval(text: string): FieldParseResult<number> {
  const trimmed = text.trim()
  if (trimmed === '') return { ok: false, message: WEB_NUMBER_MESSAGES.intervalRequired }
  if (!DECIMAL_PATTERN.test(trimmed)) {
    return { ok: false, message: WEB_NUMBER_MESSAGES.intervalNotNumber }
  }
  const value = Number(trimmed)
  return isRequestIntervalInRange(value)
    ? { ok: true, value }
    : { ok: false, message: WEB_NUMBER_MESSAGES.intervalOutOfRange }
}

export function isRequestIntervalInRange(value: number): boolean {
  return value >= MIN_REQUEST_INTERVAL_SECONDS && value <= MAX_REQUEST_INTERVAL_SECONDS
}

/** ページ数の上限。前後の空白は無視する。 */
export function parseMaxPages(text: string): FieldParseResult<number> {
  const trimmed = text.trim()
  if (trimmed === '') return { ok: false, message: WEB_NUMBER_MESSAGES.maxPagesRequired }
  if (!INTEGER_PATTERN.test(trimmed)) {
    return { ok: false, message: WEB_NUMBER_MESSAGES.maxPagesNotInteger }
  }
  const value = Number(trimmed)
  return isMaxPagesInRange(value)
    ? { ok: true, value }
    : { ok: false, message: WEB_NUMBER_MESSAGES.maxPagesOutOfRange }
}

export function isMaxPagesInRange(value: number): boolean {
  return Number.isInteger(value) && value >= 1 && value <= LARGEST_MAX_PAGES
}
