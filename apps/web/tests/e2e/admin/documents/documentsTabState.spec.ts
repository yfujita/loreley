// X1 文書の確認の E2E(API はモック。documents 1〜11 章・E 5.5・5.6)。タブごとに独立した状態を確かめる。
import { apiErrorResponse, jsonResponse } from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import {
  documentListOf,
  documents,
  extractFailedDocument,
  skippedDocument,
} from '../../../support/admin/fixtures/documents'
import { DOCS, byTab, documentRequests, openDocuments, sourceSelect, tab } from './documentsHelpers'

test.describe('X1: タブごとに独立した状態(documents 8 章)', () => {
  test('1 つのタブだけ取得に失敗: そのパネルだけエラー(role=alert)。そのタブの数字は「—」。ほかのタブ・データソースの選択は操作できる。再試行で復旧', async ({
    page,
  }) => {
    let failing = true
    const api = await openDocuments(page, {
      [DOCS]: (request) =>
        failing && request.searchParams.get('tab') === 'extract_failed'
          ? apiErrorResponse(503, 'unavailable', { retryable: true })
          : byTab()(request),
    })
    // 先にスキップを表示して、件数を保持させる
    await expect(tab(page, /^抽出失敗/)).toContainText('1')

    await tab(page, /^抽出失敗/).click()
    const error = page.getByTestId('x1-state-error')
    await expect(error).toBeVisible()
    await expect(error).toHaveAttribute('role', 'alert')
    await expect(error.getByRole('heading')).toHaveText('抽出に失敗した文書を取得できません')
    await expect(error.getByRole('link', { name: 'ダッシュボードを開く' })).toHaveAttribute(
      'href',
      '/admin/',
    )
    await expect(tab(page, /^抽出失敗/)).toContainText('—')
    await expect(tab(page, /^抽出失敗/)).toContainText('件数を取得できません')
    // ほかのタブの数字は前回の値のまま
    await expect(tab(page, /^スキップ/)).toContainText('2')
    await expect(tab(page, /^原本サイズ超過/)).toContainText('1')
    await expect(page.getByTestId('x1-card')).toContainText('1,284 件')
    await expect(sourceSelect(page)).toBeEnabled()

    failing = false
    await error.getByRole('button', { name: '再試行' }).click()
    await expect(page.getByTestId('x1-table-extract-failed')).toBeVisible()
    await expect(tab(page, /^抽出失敗/)).toContainText('1')
    expect(documentRequests(api).length).toBeGreaterThanOrEqual(3)
  })

  test('最初の取得が失敗: パネルはエラー、全タブの数字・登録文書数は「—」。ほかのタブへ移れる', async ({
    page,
  }) => {
    await openDocuments(
      page,
      {
        [DOCS]: (request) =>
          request.searchParams.get('tab') === 'skipped'
            ? apiErrorResponse(503, 'unavailable', { retryable: true })
            : byTab()(request),
      },
      { waitForPanel: false },
    )

    await expect(page.getByTestId('x1-state-error')).toBeVisible()
    for (const name of [/^スキップ/, /^抽出失敗/, /^原本サイズ超過/, /^要約未生成/]) {
      await expect(tab(page, name)).toContainText('件数を取得できません')
    }
    await tab(page, /^抽出失敗/).click()
    await expect(page.getByTestId('x1-table-extract-failed')).toBeVisible()
    await expect(page.getByTestId('x1-state-error')).toHaveCount(0)
  })

  test('再取得の失敗(前回データあり): パネル上部に stale の警告(role=alert)+前回の表+最終更新(成功)。再読み込みで復旧', async ({
    page,
  }) => {
    let failing = false
    await openDocuments(page, {
      [DOCS]: (request) => (failing ? apiErrorResponse(500, 'internal_error') : byTab()(request)),
    })

    failing = true
    await page.getByRole('button', { name: '更新' }).click()
    const stale = page.getByTestId('x1-state-stale')
    await expect(stale).toBeVisible()
    await expect(stale).toHaveAttribute('role', 'alert')
    await expect(stale).toContainText('最新の状態を取得できませんでした')
    await expect(stale).toContainText('最新のクロールの結果と異なる可能性があります。')
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()
    await expect(page.getByText(/最終更新\(成功\) \d{4}-/)).toBeVisible()

    failing = false
    await stale.getByRole('button', { name: '再読み込み' }).click()
    await expect(stale).toHaveCount(0)
  })

  test('0 件(empty)でも「更新」と最終更新を出す。押すと再取得し、2 回目の応答で件数・行が増えて表示される', async ({
    page,
  }) => {
    let calls = 0
    const api = await openDocuments(
      page,
      {
        [DOCS]: () => {
          calls += 1
          return jsonResponse(calls === 1 ? documents.empty() : documents.skipped())
        },
      },
      { waitForPanel: true },
    )

    const empty = page.getByTestId('x1-state-empty')
    await expect(empty).toContainText('スキップされた文書はありません')
    await expect(empty).toContainText(/最終更新 \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}/)
    await expect(tab(page, /^スキップ/)).toContainText('0')

    await page.getByTestId('x1-refresh-empty').click()

    await expect(page.getByTestId('x1-table-skipped').locator('tbody tr')).toHaveCount(2)
    await expect(tab(page, /^スキップ/)).toContainText('2')
    await expect(page.getByTestId('x1-state-empty')).toHaveCount(0)
    expect(documentRequests(api)).toHaveLength(2)
  })

  test('行のキーが欠けた想定外の応答(抽出失敗の title 欠落): 画面を壊さず、診断つきのエラーブロック+再試行。再試行で正常な応答に復旧する', async ({
    page,
  }) => {
    let broken = true
    await openDocuments(
      page,
      {
        [DOCS]: (request) =>
          broken && request.searchParams.get('tab') === 'extract_failed'
            ? jsonResponse(
                documentListOf('extract_failed', [
                  { last_seen_at: null, unavailable: {} } as unknown as ReturnType<
                    typeof skippedDocument
                  >,
                ]),
              )
            : byTab()(request),
      },
      { path: 'documents?source=demo-handbook&tab=extract-failed', waitForPanel: false },
    )

    const error = page.getByTestId('x1-state-error')
    await expect(error).toContainText('抽出に失敗した文書を取得できません')
    await expect(error).toContainText('code: unexpected_documents_response / HTTP 200')
    await expect(page.getByRole('tab')).toHaveCount(4)

    broken = false
    await error.getByRole('button', { name: '再試行' }).click()
    await expect(page.getByTestId('x1-table-extract-failed').locator('tbody tr')).toHaveCount(2)
    await expect(page.getByTestId('x1-state-error')).toHaveCount(0)
  })

  test('読み込み中: データソースの選択とタブは先に出し、タブの数字・登録文書数・表の中をスケルトンにする(進行を role=status で読み上げる)', async ({
    page,
  }) => {
    await openDocuments(page, { [DOCS]: { kind: 'hang' } }, { waitForPanel: false })

    await expect(sourceSelect(page)).toBeVisible()
    await expect(page.getByRole('tab')).toHaveCount(4)
    await expect(page.getByTestId('x1-state-loading')).toBeVisible()
    await expect(page.getByTestId('x1-state-loading')).toHaveAttribute('aria-busy', 'true')
    await expect(
      page.getByRole('status').filter({ hasText: 'スキップされた文書を読み込み中' }),
    ).toBeAttached()
    await expect(
      page.getByRole('tab', { name: /^スキップ/ }).locator('.skeleton-line'),
    ).toBeVisible()
    await expect(
      page.getByRole('status').filter({ hasText: '登録文書数を読み込み中' }),
    ).toBeAttached()
  })

  test('タブを切り替えて取得している間は、同じデータソースの前回の件数を残す(スケルトンに戻さない)', async ({
    page,
  }) => {
    let hang = false
    await openDocuments(page, {
      [DOCS]: (request) =>
        hang && request.searchParams.get('tab') === 'oversize'
          ? { kind: 'hang' }
          : byTab()(request),
    })
    await expect(tab(page, /^スキップ/)).toContainText('2')

    hang = true
    await tab(page, /^原本サイズ超過/).click()
    await expect(page.getByTestId('x1-state-loading')).toBeVisible()
    await expect(tab(page, /^スキップ/)).toContainText('2')
    await expect(tab(page, /^原本サイズ超過/)).toContainText('1')
    await expect(page.getByTestId('x1-card')).toContainText('1,284 件')
    // タブの数字・登録文書数はスケルトンに戻さない(表の中だけがスケルトン)
    await expect(page.locator('.count-tabs .skeleton-line')).toHaveCount(0)
    await expect(page.locator('.source-document-count .skeleton-line')).toHaveCount(0)
  })

  test('応答の行が選んだタブの行型に合わない: 診断つきのエラーブロック(想定外の応答)', async ({
    page,
  }) => {
    const wrong = documentListOf('skipped', [
      { ...extractFailedDocument() } as unknown as ReturnType<typeof skippedDocument>,
    ])
    await openDocuments(page, { [DOCS]: jsonResponse(wrong) }, { waitForPanel: false })

    const error = page.getByTestId('x1-state-error')
    await expect(error).toContainText('スキップされた文書を取得できません')
    await expect(error).toContainText('code: unexpected_documents_response / HTTP 200')
    // 見出し側(タブ・件数)は操作できる
    await expect(page.getByRole('tab')).toHaveCount(4)
  })
})
