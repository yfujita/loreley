// キーワードの正規化と長さの判定(SFE 5.9)。API(`search/criteria/keyword.py`)と同じ順序・同じ数え方にする:
// 前後の空白を除く → NFC → 空ならキーワードなし → コードポイントの数が上限を超えたら長すぎる。

export const MAX_KEYWORD_LENGTH = 256

// Python の `str.isspace()` が真の文字(API の `str.strip()` が除く文字)。JavaScript の `trim()` は
// U+001C〜U+001F・U+0085 を残し、U+FEFF を除くので使わない(使うと「未入力」の判定が API と食い違う)。
const API_WHITESPACE =
  // eslint-disable-next-line no-control-regex -- API が空白とする U+001C〜U+001F を含めるため
  /[\t-\r\u001C-\u001F \u0085\u00A0\u1680\u2000-\u200A\u2028\u2029\u202F\u205F\u3000]/

export type NormalizedKeyword = {
  /** 正規化したキーワード。キーワードなしは空文字 */
  text: string
  numCodePoints: number
  isTooLong: boolean
}

// 入力欄には長さの制限がないので、末尾の `+$` の正規表現(空白が長く続くと 2 乗の時間になる)を使わず、
// 両端から 1 文字ずつ進める。空白はすべて BMP の文字なので、UTF-16 のコードユニット単位で判定できる。
function trimApiWhitespace(value: string): string {
  let start = 0
  let end = value.length
  while (start < end && API_WHITESPACE.test(value.charAt(start))) start += 1
  while (start < end && API_WHITESPACE.test(value.charAt(end - 1))) end -= 1
  return value.slice(start, end)
}

export function normalizeKeyword(raw: string): NormalizedKeyword {
  const text = trimApiWhitespace(raw).normalize('NFC')
  // `text.length` は UTF-16 のコードユニットの数なので、API と同じコードポイントで数える。
  const numCodePoints = [...text].length
  return { text, numCodePoints, isTooLong: numCodePoints > MAX_KEYWORD_LENGTH }
}
