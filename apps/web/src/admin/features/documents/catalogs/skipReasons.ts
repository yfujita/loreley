// スキップの理由・段階の日本語表記(documents 6.1。元の固定文は CA-P-69)。
// 記録の `reason` は「分類名: 固定文」の形(CA 3.3.3)。分類名が未知でも、形が違っても壊れないようにする。

// `Map` にして、`constructor` などのプロトタイプのキーを分類名として拾わない。
const SKIP_REASON_TEXTS = new Map<string, string>(
  Object.entries({
    fetch_not_found: '取得時に文書が見つからなかった',
    fetch_permission_denied: '取得の権限がなかった',
    fetch_transient: '取得の一時的な失敗が続いた',
    connector_internal_error: 'Connector の想定外の例外',
    document_rejected: 'Indexer が文書を拒否した',
  }),
)

const SKIP_STAGE_LABELS = new Map<string, string>(
  Object.entries({
    fetch: '取得段階',
    index: '登録段階',
  }),
)

export type SkipReasonParts = {
  /** 1 行目。分類名が既知なら日本語、未知なら記録の固定文、形が違うなら `reason` そのまま */
  summary: string
  /** 2 行目に添える分類名(等幅)。形が違うときは null */
  code: string | null
}

const REASON_PATTERN = /^([a-z][a-z0-9_]*): (.+)$/s

export function parseSkipReason(reason: string): SkipReasonParts {
  const matched = REASON_PATTERN.exec(reason)
  if (matched === null) return { summary: reason, code: null }
  const [, code = '', fixedText = ''] = matched
  return { summary: SKIP_REASON_TEXTS.get(code) ?? fixedText, code }
}

/** 段階の表記。未知の段階は null(出さない)。 */
export function skipStageLabel(stage: string): string | null {
  return SKIP_STAGE_LABELS.get(stage) ?? null
}
