// 検索結果と Chat の出典のタイトルを原文へのリンクにするかの判定(SF v0.2 3.4.2・SFE v0.2 3.7)。
// `url` は Crawler のコネクタが書く非信頼の値なので、`href` に入れてよいものだけを通す。

const LINKABLE_PROTOCOLS: ReadonlySet<string> = new Set(['http:', 'https:'])

/**
 * リンクにできるときは `href` の値、できないときは null。
 * `href` には元の文字列ではなく解析の結果を返す(`http:foo` のような値をブラウザが基底 URL で解決して、
 * 検査した URL と違う行き先にしないため)。
 */
export function toLinkHref(url: string | null): string | null {
  if (url === null) return null
  // `URL.canParse`・`URL.parse` は、対象ブラウザ(Chromium 119・Safari 16.4)にない。
  try {
    const parsed = new URL(url)
    if (!LINKABLE_PROTOCOLS.has(parsed.protocol)) return null
    // `https://intranet.example@external.example/` のように、行き先を誤認させる URL を踏ませない。
    if (parsed.username !== '' || parsed.password !== '') return null
    return parsed.href
  } catch {
    return null
  }
}
