// 画面の文字の扱い。

/** 結果の行とプレビューの見出しに出すタイトル(SF-P-9)。 */
export function toDisplayTitle(title: string): string {
  return title === '' ? '(タイトルなし)' : title
}

const GRAPHEME_SEGMENTER = new Intl.Segmenter('ja', { granularity: 'grapheme' })

/**
 * 末尾の 1 文字(書記素)を分ける。後ろに付ける印と末尾の文字を、同じ行に保つために使う。
 * サロゲートペアや結合文字の途中では分けない。
 */
export function splitLastGrapheme(text: string): { head: string; last: string } {
  const graphemes = [...GRAPHEME_SEGMENTER.segment(text)]
  const last = graphemes.at(-1)
  if (last === undefined) return { head: '', last: '' }
  return { head: text.slice(0, last.index), last: last.segment }
}
