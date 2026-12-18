// 画面の検証の定数(E 7.1・F 3.5)。1 か所に定義する。
// API は上限値を返さない(AAPI-P-20)ので、パターンの上限は仮値。最終の判定は Crawler(サーバー)。

/** パターンの最大件数(`max_patterns`。仮値)。 */
export const MAX_PATTERNS = 100
/** 1 パターンの最大バイト数(UTF-8。`max_pattern_bytes`。仮値)。 */
export const MAX_PATTERN_BYTES = 1024
/** この値を超えた行の下に「n / 1,024 バイト」を出す。 */
export const PATTERN_BYTES_NOTICE_THRESHOLD = 800

// `connector_config`(`web`)の上限と既定(Web Connector 設計書 3.1 の写し。最終の判定は Crawler)。
/** 1 つの URL の最大バイト数(UTF-8)。 */
export const MAX_URL_BYTES = 2048
/** この値を超えた行の下に「n / 2,048 バイト」を出す。 */
export const URL_BYTES_NOTICE_THRESHOLD = 1600
export const MAX_START_URLS = 20
export const MAX_INCLUDE_PREFIXES = 50
export const MAX_EXCLUDE_PREFIXES = 100
export const MAX_LOGIN_URL_PREFIXES = 20
export const DEFAULT_REQUEST_INTERVAL_SECONDS = 1
export const MIN_REQUEST_INTERVAL_SECONDS = 0.5
export const MAX_REQUEST_INTERVAL_SECONDS = 60
export const DEFAULT_MAX_PAGES = 10_000
export const LARGEST_MAX_PAGES = 100_000

/** `source_id` の最大文字数。 */
export const MAX_SOURCE_ID_LENGTH = 256
/** `ttl`・`min_delete_count` の最大桁数(9 桁。JavaScript の安全整数に収まる。承認済み(ゲート C。#3))。 */
export const MAX_INTEGER_DIGITS = 9
/** 説明(`description`)の最大文字数。前後の空白を除いた Unicode のコードポイント数(サーバーの規則と同じ。絵文字などは 1 文字)。 */
export const DESCRIPTION_MAX_CHARS = 1000
