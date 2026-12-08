// X1 文書の確認(AF-11〜15)を実バックエンドで確かめる。共有のデータソース(crawledSource)の実際のクロールで、
// スキップ・抽出失敗・原本サイズ超過の各タブに 1 行ずつ、要約未生成は 0 件(要約は未実装)になる。
// EP-11 の行型ごとの実データを、フロントエンドが「想定外の応答」として拒否しないこと(documents 8.4)も確かめる。
import type { Page, Response } from '@playwright/test'

import type {
  DocumentListResponse,
  DocumentTab,
  ExtractFailedDocument,
  OversizeDocument,
  SkippedDocument,
} from '@/admin/api'

import { expect, test } from '../support/realBackendTest'
import { CRAWLED_SOURCE_EXPECTED, CRAWLED_SOURCE_FILES } from '../support/seedDocuments'

/** 画面が出す EP-11 の応答(そのタブの最初の取得)を待つ。 */
function waitForDocumentsResponse(
  page: Page,
  sourceId: string,
  tab: DocumentTab,
): Promise<Response> {
  return page.waitForResponse((response) => {
    const url = new URL(response.url())
    return (
      url.pathname === `/api/admin/v1/sources/${sourceId}/documents` &&
      url.searchParams.get('tab') === tab
    )
  })
}

/** 画面が受け取った EP-11 の応答を読む(期待値は、この応答と画面を突き合わせて確かめる)。 */
async function readDocumentsResponse(response: Response): Promise<DocumentListResponse> {
  expect(response.status()).toBe(200)
  return (await response.json()) as DocumentListResponse
}

test('文書の確認で、スキップ・抽出失敗・原本サイズ超過の実データの行と、要約未生成の 0 件が表示される', async ({
  page,
  crawledSource,
}) => {
  const { sourceId, jobId } = crawledSource
  const errorState = page.getByTestId('x1-state-error')

  const skippedResponse = waitForDocumentsResponse(page, sourceId, 'skipped')
  await page.goto(`documents?source=${sourceId}`)
  const skipped = await readDocumentsResponse(await skippedResponse)

  await test.step('件数: タブの件数と登録文書数が EP-11 の値', async () => {
    expect(skipped.tab_counts).toEqual(CRAWLED_SOURCE_EXPECTED.tabCounts)
    expect(skipped.document_count).toBe(CRAWLED_SOURCE_EXPECTED.documentCount)
    const counts = skipped.tab_counts
    await expect(page.getByRole('tablist', { name: '確認の種類' }).getByRole('tab')).toHaveText([
      new RegExp(`^スキップ\\s*${counts.skipped}$`),
      new RegExp(`^抽出失敗\\s*${counts.extract_failed}$`),
      new RegExp(`^原本サイズ超過\\s*${counts.oversize}$`),
      new RegExp(`^要約未生成\\s*${counts.summary_pending}$`),
    ])
    await expect(page.locator('.source-document-count')).toHaveText(
      `登録文書数${skipped.document_count} 件`,
    )
  })

  await test.step('スキップ: 権限のない文書が、取得段階・新規・直近のジョブつきで出る', async () => {
    const [document] = skipped.items as SkippedDocument[]
    expect(skipped.items).toHaveLength(1)
    expect(document).toMatchObject({
      external_id: CRAWLED_SOURCE_FILES.skipped,
      stage: 'fetch',
      existence: 'new',
      attempts: CRAWLED_SOURCE_EXPECTED.skippedAttempts,
      last_job_id: jobId,
    })
    // `reason` は「分類名: 固定文」(admin-api 6.1)。画面は分類名から日本語の文を引く。
    expect(document?.reason).toMatch(/^fetch_permission_denied: /)

    const rows = page.getByTestId('x1-table-skipped').locator('tbody tr')
    await expect(rows).toHaveCount(1)
    // 行が描かれた後に確かめる(描画前だと、拒否されていても「ない」と判定されてしまう)。
    await expect(errorState).toHaveCount(0)
    const row = rows.first()
    await expect(row).toContainText(CRAWLED_SOURCE_FILES.skipped)
    await expect(row).toContainText('取得の権限がなかった')
    await expect(row).toContainText('取得段階')
    await expect(row).toContainText('fetch_permission_denied')
    await expect(row).toContainText('新規')
    await expect(row).toContainText('検索に未登録')
    await expect(row).toContainText(`試行 ${CRAWLED_SOURCE_EXPECTED.skippedAttempts} 回`)
    await expect(row.getByRole('link', { name: jobId })).toHaveAttribute(
      'href',
      `/admin/jobs/${jobId}`,
    )
    await expect(row.locator('time')).toHaveCount(2)
    await expect(row.locator('time').nth(0)).toHaveAttribute(
      'datetime',
      new Date(document?.first_skipped_at ?? '').toISOString(),
    )
    await expect(row.locator('time').nth(1)).toHaveAttribute(
      'datetime',
      new Date(document?.last_skipped_at ?? '').toISOString(),
    )
  })

  await test.step('抽出失敗: PDF でない .pdf が、形式とサイズつきで出る', async () => {
    const responsePromise = waitForDocumentsResponse(page, sourceId, 'extract_failed')
    await page.getByRole('tab', { name: /^抽出失敗/ }).click()
    const extractFailed = await readDocumentsResponse(await responsePromise)
    const [document] = extractFailed.items as ExtractFailedDocument[]
    expect(extractFailed.items).toHaveLength(1)
    expect(document).toMatchObject({
      external_id: CRAWLED_SOURCE_FILES.extractFailed,
      mime_type: 'application/pdf',
      size: CRAWLED_SOURCE_EXPECTED.extractFailedSizeBytes,
    })

    const rows = page.getByTestId('x1-table-extract-failed').locator('tbody tr')
    await expect(rows).toHaveCount(1)
    await expect(errorState).toHaveCount(0)
    const row = rows.first()
    await expect(row).toContainText(CRAWLED_SOURCE_FILES.extractFailed)
    await expect(row).toContainText('application/pdf')
    // 1 KiB 未満は、バイトの単位で表示される(documents 6.2)。
    await expect(row).toContainText(`${CRAWLED_SOURCE_EXPECTED.extractFailedSizeBytes} B`)
    // 更新日(原本の更新日時)と存在確認日時の 2 つ
    const times = row.locator('time')
    await expect(times).toHaveCount(2)
    await expect(times.nth(0)).toHaveAttribute(
      'datetime',
      new Date(document?.source_updated_at ?? '').toISOString(),
    )
    await expect(times.nth(1)).toHaveAttribute(
      'datetime',
      new Date(document?.last_seen_at ?? '').toISOString(),
    )
  })

  await test.step('原本サイズ超過: Crawler が検出した文書が、サイズ「不明」で出る', async () => {
    const responsePromise = waitForDocumentsResponse(page, sourceId, 'oversize')
    await page.getByRole('tab', { name: /^原本サイズ超過/ }).click()
    const oversize = await readDocumentsResponse(await responsePromise)
    const [document] = oversize.items as OversizeDocument[]
    expect(oversize.items).toHaveLength(1)
    // Crawler は取得の前にサイズで拒否し、サイズを記録しない(size=null。フェーズ 2 の実測)。
    expect(document).toMatchObject({
      external_id: CRAWLED_SOURCE_FILES.oversize,
      detected_by: 'crawler',
      size: null,
      last_job_id: jobId,
    })

    const rows = page.getByTestId('x1-table-oversize').locator('tbody tr')
    await expect(rows).toHaveCount(1)
    await expect(errorState).toHaveCount(0)
    const row = rows.first()
    await expect(row).toContainText(CRAWLED_SOURCE_FILES.oversize)
    await expect(row).toContainText('Crawler')
    // サイズが分からないときの表示(documents v0.1 6.3)
    await expect(row).toContainText('不明')
    await expect(row).toContainText('サイズが分かる場合だけ表示')
    await expect(row.getByRole('link', { name: jobId })).toHaveAttribute(
      'href',
      `/admin/jobs/${jobId}`,
    )
    // 初回の検出(文書の補足行)と直近の検出の 2 つ
    const times = row.locator('time')
    await expect(times).toHaveCount(2)
    await expect(times.nth(0)).toHaveAttribute(
      'datetime',
      new Date(document?.first_detected_at ?? '').toISOString(),
    )
    await expect(times.nth(1)).toHaveAttribute(
      'datetime',
      new Date(document?.last_detected_at ?? '').toISOString(),
    )
  })

  await test.step('要約未生成: 0 件の空状態', async () => {
    const responsePromise = waitForDocumentsResponse(page, sourceId, 'summary_pending')
    await page.getByRole('tab', { name: /^要約未生成/ }).click()
    const summaryPending = await readDocumentsResponse(await responsePromise)
    expect(summaryPending.items).toEqual([])

    await expect(page.getByTestId('x1-state-empty')).toContainText('要約が未生成の文書はありません')
    await expect(errorState).toHaveCount(0)
  })
})
