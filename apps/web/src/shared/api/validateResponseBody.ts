/**
 * 2xx の本文の検査(生成クライアントの `responseValidator`。E 5.3・SFE 5.3): 空・JSON のオブジェクトでないものは、成功として返さず
 * `invalid_response`(status 2xx)にする。生成クライアントは、2xx で本文が空だと `{}` を成功として返す(`parseAs: 'json'` でも)。
 * Admin API の正常応答は、すべて必須の項目を持つオブジェクトで、`{}`(項目なし)を返す EP はない
 * (OpenAPI で確認。16 件の 2xx)。Search API も同じ前提で使う(SFE 5.3)。そのため空の本文・`null`・配列・文字列は、
 * プロキシの誤配信・本文の欠落などの異常として扱う。
 *
 * 項目の検査(EP ごとの最小限の形)は、各 API クライアントの response interceptor(`findShapeProblem`)。
 * 生成クライアントは、`Content-Length: 0` の 2xx も検証せずに `{}` を返す。サーバーやプロキシが付けた `content-length: 0`
 * で検査を迂回されないよう、fetchWithTimeout が Response を作り直すときに `content-length` を外している。
 */
export async function validateResponseBody(data: unknown): Promise<void> {
  const isNonEmptyObject =
    typeof data === 'object' &&
    data !== null &&
    !Array.isArray(data) &&
    Object.keys(data).length > 0
  if (!isNonEmptyObject) throw new SyntaxError('the response body is empty or not a JSON object')
}
