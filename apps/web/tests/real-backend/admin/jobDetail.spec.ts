// J2 ジョブ詳細(AF-8・AF-9)を実バックエンドで確かめる。共有のデータソース(crawledSource)の実際のクロールの記録
// (EP-10)が、概要・登録結果に表示され、登録結果から文書の確認(X1)へつながること。
import { definitionOf } from '../support/definitionList'
import { expect, test } from '../support/realBackendTest'
import { CRAWLED_SOURCE_EXPECTED } from '../support/seedDocuments'

test('準備のクロールの J2 に、種別・起動・状態「成功」・日時と、EP-10 と一致する登録結果が表示される', async ({
  page,
  adminApi,
  crawledSource,
}) => {
  const { sourceId, jobId } = crawledSource
  const job = await adminApi.fetchJob(jobId)
  // 画面と突き合わせる前に、API の記録が準備のとおりであること(期待値の根拠)を確かめる。
  expect(job.status).toBe(CRAWLED_SOURCE_EXPECTED.jobStatus)
  const registration = job.registration
  expect(registration).toMatchObject({
    ...CRAWLED_SOURCE_EXPECTED.registration,
    phase: 'final',
  })

  await page.goto(`jobs/${jobId}`)

  const heading = page.getByRole('heading', { level: 1 })
  await expect(heading).toContainText(jobId)
  // 完全一致で確かめる(部分一致では「一部成功」も「成功」として通ってしまう)。
  await expect(heading.locator('.status-tag')).toHaveText('成功')
  await expect(page.getByRole('link', { name: sourceId })).toHaveAttribute(
    'href',
    `/admin/sources/${sourceId}`,
  )
  // 終端のジョブは自動更新しない
  await expect(page.getByTestId('j2-auto-refresh')).toHaveCount(0)

  const summary = page.getByTestId('j2-summary')
  await expect(summary).toContainText('クロール')
  await expect(summary).toContainText('手動')
  await expect(summary).toContainText(/強制削除モード:\s*なし\s*\/\s*再書き込みモード:\s*なし/)
  // 受付 / 開始 / 終了の 3 つの日時が、EP-10 の値の <time> として出る(表示の書式はタイムゾーンのテストで確かめる)。
  const times = summary.locator('time')
  await expect(times).toHaveCount(3)
  const expectedIsoTimes = [job.queued_at, job.started_at, job.finished_at].map((value) =>
    new Date(value ?? '').toISOString(),
  )
  for (const [index, iso] of expectedIsoTimes.entries()) {
    await expect(times.nth(index)).toHaveAttribute('datetime', iso)
    await expect(times.nth(index)).toHaveText(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/)
  }

  const card = page.getByTestId('j2-registration')
  await expect(card).toContainText('確定')
  const created = registration?.created_count ?? 0
  const updated = registration?.updated_count ?? 0
  await expect(definitionOf(card, '列挙')).toHaveText(String(registration?.enumerated_count))
  await expect(definitionOf(card, '登録')).toHaveText(String(created + updated))
  await expect(card).toContainText(`新規 ${created} · 更新 ${updated}`)
  await expect(definitionOf(card, 'スキップ')).toHaveText(String(registration?.skipped_count))
  await expect(definitionOf(card, '原本サイズ超過')).toHaveText(
    String(registration?.oversize_count),
  )
  await expect(definitionOf(card, 'エラー(抽出失敗)')).toHaveText(String(registration?.error_count))

  // スキップ・原本サイズ超過・エラーの件数は、そのタブの文書の確認(X1)へのリンク。
  const documentsPath = `/admin/documents?source=${sourceId}`
  await expect(definitionOf(card, 'スキップ').getByRole('link')).toHaveAttribute(
    'href',
    `${documentsPath}&tab=skipped`,
  )
  await expect(definitionOf(card, '原本サイズ超過').getByRole('link')).toHaveAttribute(
    'href',
    `${documentsPath}&tab=oversize`,
  )
  await expect(definitionOf(card, 'エラー(抽出失敗)').getByRole('link')).toHaveAttribute(
    'href',
    `${documentsPath}&tab=extract-failed`,
  )
  await card.getByRole('link', { name: /文書を確認する/ }).click()
  await expect(page).toHaveURL(new RegExp(`/admin/documents\\?source=${sourceId}$`))
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('文書の確認')
})
