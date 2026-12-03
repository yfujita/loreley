// O1 リクエスト送信の応答の本文の見せ方(純粋。opensearch 2.5.2・E 7.8)。
// - JSON として読める本文は 2 スペースで整形する。整形は **元のテキストをトークン単位で再インデント**する。
//   `JSON.stringify(JSON.parse(…))` は使わない: 2^53 を超える整数の精度が落ち、`1.0`・`1e3` の表記や整数に見えるキーの並びも変わるため。
//   `JSON.parse` は妥当性の判定にだけ使う
// - JSON でない本文(`_cat` のテキストなど)・切り詰めた本文(JSON として閉じていないことがある)は、そのまま出す
// - 結果はプレーンテキストとして `<pre>` に補間する(`v-html` は使わない。応答は OpenSearch の任意の文字列で、HTML を含みうる)
import type { OpenSearchRequestResponse } from '@/admin/api'

const INDENT = '  '

/**
 * 整形後の長さの上限。単位は UTF-16 の文字数(JavaScript の `string.length` のコード単位。バイト数ではない)。
 * 深くネストした本文(`[[[[…`)は、インデントが行ごとに深さに比例して増え、1 MiB の入力でも整形後が非現実的な大きさになる。
 * 上限を超えたら整形をやめ、そのまま出す。
 */
const MAX_FORMATTED_LENGTH = 8 * 1024 * 1024

const JSON_WHITESPACE = new Set([' ', '\t', '\n', '\r'])
const CLOSERS: Readonly<Record<string, string>> = { '{': '}', '[': ']' }

function isJson(text: string): boolean {
  try {
    JSON.parse(text)
    return true
  } catch {
    return false
  }
}

/** 文字列トークン(`"` から、エスケープを除いた次の `"` まで)の終わりの次の位置。 */
function endOfString(text: string, start: number): number {
  let index = start + 1
  while (index < text.length && text[index] !== '"') {
    index += text[index] === '\\' ? 2 : 1
  }
  return index + 1
}

/** 空白を読み飛ばした次の位置。 */
function skipWhitespace(text: string, start: number): number {
  let index = start
  while (index < text.length && JSON_WHITESPACE.has(text[index]!)) index += 1
  return index
}

/** 数値・`true`・`false`・`null` のトークンの終わりの次の位置(区切りの文字の手前まで)。 */
function endOfLiteral(text: string, start: number): number {
  let index = start
  while (
    index < text.length &&
    !',:]}{["'.includes(text[index]!) &&
    !JSON_WHITESPACE.has(text[index]!)
  ) {
    index += 1
  }
  return index
}

/**
 * 妥当な JSON のテキストを、元のトークンを変えずに 2 スペースで再インデントする。
 * 入力は `JSON.parse` を通ったもの(構造は正しい)。上限を超えたら null。
 */
function reindent(text: string): string | null {
  const pieces: string[] = []
  let length = 0
  let depth = 0
  const push = (piece: string): void => {
    pieces.push(piece)
    length += piece.length
  }
  const newline = (): void => push(`\n${INDENT.repeat(depth)}`)

  let index = skipWhitespace(text, 0)
  while (index < text.length) {
    if (length > MAX_FORMATTED_LENGTH) return null
    const char = text[index]!
    if (JSON_WHITESPACE.has(char)) {
      index += 1
    } else if (char === '"') {
      const end = endOfString(text, index)
      push(text.slice(index, end))
      index = end
    } else if (char === '{' || char === '[') {
      const next = skipWhitespace(text, index + 1)
      if (text[next] === CLOSERS[char]) {
        // 空のオブジェクト・配列は 1 行(`{}`・`[]`)
        push(`${char}${CLOSERS[char]}`)
        index = next + 1
      } else {
        push(char)
        depth += 1
        newline()
        index += 1
      }
    } else if (char === '}' || char === ']') {
      depth -= 1
      newline()
      push(char)
      index += 1
    } else if (char === ',') {
      push(',')
      newline()
      index += 1
    } else if (char === ':') {
      push(': ')
      index += 1
    } else {
      const end = endOfLiteral(text, index)
      push(text.slice(index, end))
      index = end
    }
  }
  // 最後のトークンで上限を超えることもあるので、ループの後でも確認する
  return length > MAX_FORMATTED_LENGTH ? null : pieces.join('')
}

/** JSON として読める本文を整形したもの。JSON でない・整形が大きくなりすぎるときは null。 */
export function formatJson(text: string): string | null {
  if (!isJson(text)) return null
  return reindent(text)
}

/** 結果の本文の領域に出す内容。`none` は本文の代わりに理由の文を出す。 */
export type ResponseContent =
  { kind: 'text'; text: string } | { kind: 'none'; reason: 'head' | 'empty' }

export const NO_CONTENT_MESSAGES = {
  head: 'HEAD の応答には本文がありません。',
  empty: '応答の本文は空です。',
} as const

/**
 * 応答の本文の見せ方。HEAD は本文がない。切り詰めた本文は JSON として閉じていないことがあるので整形しない。
 * @param method 送ったメソッド(画面の入力欄ではなく、送信時の値)
 */
export function toResponseContent(
  method: 'GET' | 'HEAD',
  response: Pick<OpenSearchRequestResponse, 'body' | 'truncated'>,
): ResponseContent {
  if (method === 'HEAD') return { kind: 'none', reason: 'head' }
  if (response.body === '') return { kind: 'none', reason: 'empty' }
  if (response.truncated) return { kind: 'text', text: response.body }
  return { kind: 'text', text: formatJson(response.body) ?? response.body }
}
