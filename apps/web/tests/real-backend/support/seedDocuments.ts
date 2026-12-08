// 準備用の文書データ。注入はせず、実際の Crawler・Indexer に処理させて、文書一覧の各タブに行を作る。
//
// 前提: 原本の上限は 64 KiB(65,536 バイト。tests/integration/admin-real-backend/compose.test.yaml)。
import type { SeedDocument } from './documentsDir'

const READABLE = 0o644
// Crawler(uid 10001)が読めない。取得段階のスキップ(fetch_permission_denied)になる。
const UNREADABLE = 0o000

/** 上限(65,536 バイト)を超える大きさ。Crawler が取得の前に検出する(detected_by=crawler)。 */
const OVERSIZE_BYTES = 70_000

/** 抽出失敗になる文書(拡張子だけ .pdf)の中身。サイズの期待値はこの文字列から求める。 */
const EXTRACT_FAILED_CONTENT = 'This is not a PDF file'

function markdown(title: string): string {
  return `# ${title}\n\n実バックエンドのスモークテスト用の文書です。\n`
}

/** 共有のデータソース(fixture の crawledSource)が置く文書と、それぞれが入る文書一覧のタブ。 */
export const CRAWLED_SOURCE_FILES = {
  registered: ['note-1.md', 'note-2.md'],
  /** 拡張子は .pdf だが中身は PDF でない。登録はされるが、抽出に失敗する */
  extractFailed: 'broken.pdf',
  oversize: 'big.txt',
  skipped: 'locked.md',
} as const

export const CRAWLED_SOURCE_DOCUMENTS: readonly SeedDocument[] = [
  ...CRAWLED_SOURCE_FILES.registered.map((name) => ({
    name,
    content: markdown(name),
    mode: READABLE,
  })),
  { name: CRAWLED_SOURCE_FILES.extractFailed, content: EXTRACT_FAILED_CONTENT, mode: READABLE },
  { name: CRAWLED_SOURCE_FILES.oversize, content: 'x'.repeat(OVERSIZE_BYTES), mode: READABLE },
  { name: CRAWLED_SOURCE_FILES.skipped, content: markdown('locked'), mode: UNREADABLE },
]

/**
 * 共有のデータソースのクロールで期待する結果(フェーズ 2 の実測と同じ)。
 * 登録は note-1・note-2・broken.pdf の 3 件(broken.pdf は抽出失敗でも、タイトルとメタデータで登録される)。
 */
export const CRAWLED_SOURCE_EXPECTED = {
  jobStatus: 'partially_succeeded',
  registration: {
    enumerated_count: 5,
    created_count: 3,
    updated_count: 0,
    skipped_count: 1,
    oversize_count: 1,
    error_count: 1,
  },
  tabCounts: { skipped: 1, extract_failed: 1, oversize: 1, summary_pending: 0 },
  documentCount: 3,
  /** 抽出失敗の行のサイズ(バイト)。画面と応答の値を、準備した中身から独立に突き合わせるため */
  extractFailedSizeBytes: Buffer.byteLength(EXTRACT_FAILED_CONTENT),
  /** スキップの行の試行回数。共有のデータソースはクロールを 1 回だけ実行する */
  skippedAttempts: 1,
} as const

/** クロールの起動から完了までを確かめるテストの文書。すべて登録され、ジョブは成功で終わる。 */
export const CRAWL_TEST_DOCUMENTS: readonly SeedDocument[] = ['ok-1.md', 'ok-2.md'].map((name) => ({
  name,
  content: markdown(name),
  mode: READABLE,
}))
