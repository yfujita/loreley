// タブ名に添える各タブの件数と、登録文書数(AF-15)。応答(EP-11)の `tab_counts`・`document_count` から作る。
// 取得できなかった件数(`null` で、最上位の `unavailable` にキーがある)・読めない件数は、「—」(取得できません)。
// 最上位の `unavailable` は、行に属さないこの 2 項目だけに使う(`topCell`。B 2.2・FMOD-P-33)。
import type { DocumentListResponse, DocumentTab } from '@/admin/api'
import type { CountTabCount } from '@/admin/components/count-tabs/countTabs'
import { topCell, UNAVAILABLE_PATH } from '@/admin/lib/unavailable'

export type DocumentsCounts = {
  tabs: Record<DocumentTab, CountTabCount>
  /** 登録文書数(AF-15) */
  documentCount: CountTabCount
}

/** `DocumentTab` が増えたら、ここが型エラーになる(足し忘れを防ぐ)。 */
function perTab(count: (apiTab: DocumentTab) => CountTabCount): Record<DocumentTab, CountTabCount> {
  return {
    skipped: count('skipped'),
    extract_failed: count('extract_failed'),
    oversize: count('oversize'),
    summary_pending: count('summary_pending'),
  }
}

function toCount(cell: ReturnType<typeof topCell<number>>): CountTabCount {
  return cell.kind === 'value' ? { kind: 'value', value: cell.value } : { kind: 'unavailable' }
}

export function toDocumentsCounts(response: DocumentListResponse): DocumentsCounts {
  return {
    tabs: perTab((apiTab) =>
      toCount(
        topCell(
          response,
          UNAVAILABLE_PATH.documentList.tabCount(apiTab),
          response.tab_counts[apiTab],
          { expected: true },
        ),
      ),
    ),
    documentCount: toCount(
      topCell(response, UNAVAILABLE_PATH.documentList.documentCount, response.document_count, {
        expected: true,
      }),
    ),
  }
}

/** 初回の読み込み中(スケルトン)。 */
export const LOADING_COUNTS: DocumentsCounts = {
  tabs: perTab(() => ({ kind: 'loading' })),
  documentCount: { kind: 'loading' },
}

/** 取得できない(データなしの失敗)。「—」。 */
export const UNAVAILABLE_COUNTS: DocumentsCounts = {
  tabs: perTab(() => ({ kind: 'unavailable' })),
  documentCount: { kind: 'unavailable' },
}
