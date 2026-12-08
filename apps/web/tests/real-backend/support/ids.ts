// 実バックエンドのスモークテストで登録するデータソースの識別子。
//
// スタックは実行のたびに作り直すが、同じ実行の中でもリトライや worker の作り直しで同じテスト・fixture が
// もう一度動く。前の試行のデータソース(と Crawler の文書ディレクトリ)と衝突しないよう、毎回一意にする。
import { randomBytes } from 'node:crypto'

/**
 * `rb-<用途>-<時刻(36 進)>-<乱数>` の `source_id` を作る。
 * 形式は Admin API の `source_id` の規則(半角英数字で始まり、英数字・`.`・`_`・`-` だけ。256 文字以内)に収まる。
 */
export function uniqueSourceId(purpose: string): string {
  const timestamp = Date.now().toString(36)
  const random = randomBytes(3).toString('hex')
  return `rb-${purpose}-${timestamp}-${random}`
}
