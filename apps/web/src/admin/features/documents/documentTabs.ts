// X1 のタブの定義表(documents 5 章・F 3.5・I-85)。タブの追加(AF-29「すべての文書」など)は、ここに 1 行足し、
// 列(`columns.ts`)を定義するだけで済む。
//
// - URL の `id`(kebab-case)↔ API の `tab`(snake_case)の対応を、この表だけが持つ。
// - EP-11 の `items` は、判別子のない 4 型の `anyOf`(生成型は 4 型の union)。各定義が**そのタブの行型への変換(アダプタ)**を持つ。
//   アダプタは、応答の `tab` が自分のタブで、全行が**他の 3 型にないキー**を持つときだけ行を返し、合わなければ null(想定外の応答)。
//   skipped は `existence`、extract_failed は `last_seen_at`、oversize は `detected_by`、summary_pending は `indexed_at`(実 OpenAPI で必須)。
import type {
  DocumentListResponse,
  DocumentTab,
  ExtractFailedDocument,
  OversizeDocument,
  SkippedDocument,
  SummaryPendingDocument,
} from '@/admin/api'

import {
  toExtractFailedRow,
  toOversizeRow,
  toSkippedRow,
  toSummaryPendingRow,
  type DocumentRowBase,
  type ExtractFailedRow,
  type OversizeRow,
  type SkippedRow,
  type SummaryPendingRow,
} from '@/admin/features/documents/models/documentRows'

export type DocumentTabId = 'skipped' | 'extract-failed' | 'oversize' | 'summary-pending'

type DocumentItem = DocumentListResponse['items'][number]

export type DocumentTabDefinition<TRow extends DocumentRowBase> = {
  /** URL の `tab`(kebab-case) */
  id: DocumentTabId
  /** API の `tab`(snake_case) */
  apiTab: DocumentTab
  /** タブ名 */
  label: string
  /** 「…を取得できません」「…を読み込み中」「…(データソース)。…」の主語 */
  subject: string
  /** 並べ替えできる列の key(API の `sort` の項目名。1 項目だけ) */
  sortKey: string
  /** 表の `<caption>` に入れる並び順(既定=降順、指定=昇順) */
  orderTexts: { descending: string; ascending: string }
  /** タブの意味と次の行動(1 文 1 段落。注記ブロックに出す) */
  notes: readonly string[]
  emptyTitle: string
  emptyMessage: string
  /** 表の `data-testid`(DS 9) */
  tableTestid: string
  /** 応答を、このタブの行型の配列にする。合わなければ null(想定外の応答) */
  adapt: (response: DocumentListResponse) => TRow[] | null
}

function hasOwnKey(item: unknown, key: string): boolean {
  return typeof item === 'object' && item !== null && Object.hasOwn(item, key)
}

/** 応答の `tab` が `apiTab` で、全行が `isRow` を満たすときだけ、行を変換する。 */
function makeAdapter<TDoc extends DocumentItem, TRow extends DocumentRowBase>(
  apiTab: DocumentTab,
  isRow: (item: DocumentItem) => item is TDoc,
  toRow: (doc: TDoc, rowKey: string) => TRow,
): (response: DocumentListResponse) => TRow[] | null {
  return (response) => {
    if (response.tab !== apiTab || !Array.isArray(response.items)) return null
    const rows: TRow[] = []
    for (const [index, item] of response.items.entries()) {
      if (!isRow(item)) return null
      // 判別のキーだけを確かめているので、他の項目の欠落・型違いで変換が例外を投げうる。
      // 画面の `computed` を壊さないよう、想定外の応答(null)として扱う(OpenAPI 全体のランタイム検証はしない)。
      try {
        // `document_id` は null になりうる(スキップ・原本サイズ超過)ので、ページ内の位置で識別する。
        rows.push(toRow(item, `${response.page}-${index}`))
      } catch {
        return null
      }
    }
    return rows
  }
}

const skippedTab: DocumentTabDefinition<SkippedRow> = {
  id: 'skipped',
  apiTab: 'skipped',
  label: 'スキップ',
  subject: 'スキップされた文書',
  sortKey: 'last_skipped_at',
  orderTexts: { descending: '直近のスキップが新しい順', ascending: '直近のスキップが古い順' },
  notes: [
    '取得または登録に失敗して、スキップした文書です。「既存」の文書は古い内容のまま検索に残っていて、「新規」の文書は検索にまだ登録されていません。',
    'この一覧は直近のクロールの結果です。原因を解消して再クロールすると、成功した文書は一覧から消えます。',
  ],
  emptyTitle: 'スキップされた文書はありません',
  emptyMessage:
    '直近のクロールで、取得や登録に失敗してスキップした文書はありません。この一覧は直近のクロールの結果です。',
  tableTestid: 'x1-table-skipped',
  adapt: makeAdapter(
    'skipped',
    (item): item is SkippedDocument => hasOwnKey(item, 'existence'),
    toSkippedRow,
  ),
}

const extractFailedTab: DocumentTabDefinition<ExtractFailedRow> = {
  id: 'extract-failed',
  apiTab: 'extract_failed',
  label: '抽出失敗',
  subject: '抽出に失敗した文書',
  sortKey: 'last_seen_at',
  orderTexts: { descending: '存在確認日時の新しい順', ascending: '存在確認日時の古い順' },
  notes: [
    '抽出に失敗し、タイトルとメタデータだけを登録した文書です。本文では検索できません。次のクロールで毎回、抽出をやり直します。',
    'アクセス権や形式を見直したあと、データソースのクロールを起動して再処理してください。',
  ],
  emptyTitle: '抽出に失敗した文書はありません',
  emptyMessage: '抽出に失敗して、タイトルとメタデータだけを登録した文書はありません。',
  tableTestid: 'x1-table-extract-failed',
  adapt: makeAdapter(
    'extract_failed',
    (item): item is ExtractFailedDocument => hasOwnKey(item, 'last_seen_at'),
    toExtractFailedRow,
  ),
}

const oversizeTab: DocumentTabDefinition<OversizeRow> = {
  id: 'oversize',
  apiTab: 'oversize',
  label: '原本サイズ超過',
  subject: '原本サイズ超過の文書',
  sortKey: 'last_detected_at',
  orderTexts: { descending: '直近の検出が新しい順', ascending: '直近の検出が古い順' },
  notes: [
    '原本が上限のサイズを超えているため、取り込まれていない文書です。すでに検索にある同じ文書は、そのまま残っています(書き換えも削除もされません)。',
    '上限を超えた原本は、データソースの設定の除外条件で対象から外すか、原本を小さくしてください。本文が上限で切り詰められた文書は、ここには表示されません。',
  ],
  emptyTitle: '原本サイズ超過の文書はありません',
  emptyMessage: '原本が上限のサイズを超えて、取り込まれていない文書はありません。',
  tableTestid: 'x1-table-oversize',
  adapt: makeAdapter(
    'oversize',
    (item): item is OversizeDocument => hasOwnKey(item, 'detected_by'),
    toOversizeRow,
  ),
}

const summaryPendingTab: DocumentTabDefinition<SummaryPendingRow> = {
  id: 'summary-pending',
  apiTab: 'summary_pending',
  label: '要約未生成',
  subject: '要約未生成の文書',
  sortKey: 'indexed_at',
  orderTexts: { descending: '登録日時の新しい順', ascending: '登録日時の古い順' },
  notes: [
    '要約がまだ生成されていない文書です。要約は、登録のあとで順に生成されます。生成が進むと、この一覧から減ります。',
    '「再書き込みモード」でクロールした直後は、要約が有効なら、抽出に失敗した文書を除く全件がここに並びます。',
  ],
  emptyTitle: '要約が未生成の文書はありません',
  emptyMessage:
    '要約を有効にしていて、まだ生成されていない文書が、ここに表示されます。要約は既定で無効のため、無効のときも 0 件になります。',
  tableTestid: 'x1-table-summary-pending',
  adapt: makeAdapter(
    'summary_pending',
    (item): item is SummaryPendingDocument => hasOwnKey(item, 'indexed_at'),
    toSummaryPendingRow,
  ),
}

/** タブの並び順どおり。 */
export const DOCUMENT_TABS = [skippedTab, extractFailedTab, oversizeTab, summaryPendingTab] as const

export type AnyDocumentTab = (typeof DOCUMENT_TABS)[number]

/** `tab` が URL にないときのタブ。URL から省略する。 */
export const DEFAULT_DOCUMENT_TAB: AnyDocumentTab = skippedTab

/** URL の `tab`(kebab-case)から定義を引く。未知の値(プロトタイプのキーを含む)は undefined。 */
export function documentTabByUrlId(id: string): AnyDocumentTab | undefined {
  return DOCUMENT_TABS.find((tab) => tab.id === id)
}

/** API の `tab`(snake_case)から定義を引く。 */
export function documentTabByApiTab(apiTab: DocumentTab): AnyDocumentTab {
  return DOCUMENT_TABS.find((tab) => tab.apiTab === apiTab) ?? DEFAULT_DOCUMENT_TAB
}
