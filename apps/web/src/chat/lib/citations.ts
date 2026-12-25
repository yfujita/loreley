// 出典の印の解析(CA 3.3)。サーバーと同じ正規表現で、本文とコードの中身の両方に使う(CF 5.1)。
export const CITATION_MARKER_PATTERN = '\\[出典([1-9][0-9]*)\\]'
const CITATION_MARKER = new RegExp(CITATION_MARKER_PATTERN, 'g')

export type TextSegment = { type: 'text'; text: string } | { type: 'marker'; number: number }

/** `citations` にある番号の印だけを残し、ない番号の印は取り除く。 */
export function splitByCitationMarkers(
  text: string,
  citedNumbers: ReadonlySet<number>,
): TextSegment[] {
  // `split` は、キャプチャした番号を奇数番目に残す。
  const parts = text.split(CITATION_MARKER)
  const segments: TextSegment[] = []
  let pendingText = ''
  for (const [index, part] of parts.entries()) {
    if (index % 2 === 0) {
      pendingText += part
      continue
    }
    const number = Number(part)
    if (!citedNumbers.has(number)) continue
    if (pendingText !== '') segments.push({ type: 'text', text: pendingText })
    segments.push({ type: 'marker', number })
    pendingText = ''
  }
  if (pendingText !== '') segments.push({ type: 'text', text: pendingText })
  return segments
}
