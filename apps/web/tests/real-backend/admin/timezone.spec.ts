// ブラウザのタイムゾーンが cron のタイムゾーン(Crawler の設定)と違うときの日時の表示(FARC-U-19。api-base-design HO-33)。
// 日時はブラウザのローカル時刻で、タイムゾーンの略称などの追加の表示はしない。cron のタイムゾーンは、S1 の説明と
// S2「実行周期」の補足にだけ出す。期待する日時の文字列は、製品の datetime.ts を使わず、ここで Intl.DateTimeFormat から組み立てる。
import { definitionOf } from '../support/definitionList'
import { expect, test } from '../support/realBackendTest'

// cron のタイムゾーン(Asia/Tokyo)とも、CI のランナーの既定(UTC)とも違うタイムゾーン。
const BROWSER_TIME_ZONE = 'America/New_York'

test.use({ timezoneId: BROWSER_TIME_ZONE })

/** ISO 8601 の日時を、`timeZone` の `YYYY-MM-DD HH:mm`(24 時間制)にする。 */
function formatInTimeZone(iso: string, timeZone: string): string {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(new Date(iso))
  const part = (type: Intl.DateTimeFormatPartTypes) =>
    parts.find((candidate) => candidate.type === type)?.value
  return `${part('year')}-${part('month')}-${part('day')} ${part('hour')}:${part('minute')}`
}

test('ブラウザのタイムゾーンが cron と違っても、日時はブラウザのローカル時刻で追加表示なし。cron のタイムゾーンは S1・S2 に出る', async ({
  page,
  adminApi,
  crawledSource,
  realBackend,
}) => {
  const { sourceId, jobId } = crawledSource
  const job = await adminApi.fetchJob(jobId)
  const isoTimes = [job.queued_at, job.started_at, job.finished_at].map((value) => {
    expect(value, 'ジョブの受付・開始・終了の日時').not.toBeNull()
    return value ?? ''
  })
  const [, startedAt, finishedAt] = isoTimes as [string, string, string]
  const browserTimes = isoTimes.map((iso) => formatInTimeZone(iso, BROWSER_TIME_ZONE))
  // 2 つのタイムゾーンで表記が違うこと(同じなら、この確認は意味をなさない)。
  expect(formatInTimeZone(startedAt, realBackend.cronTimezone)).not.toBe(
    formatInTimeZone(startedAt, BROWSER_TIME_ZONE),
  )

  await test.step('J2: 受付 / 開始 / 終了は、ブラウザのローカル時刻の文字列だけ', async () => {
    await page.goto(`jobs/${jobId}`)
    expect(await page.evaluate(() => Intl.DateTimeFormat().resolvedOptions().timeZone)).toBe(
      BROWSER_TIME_ZONE,
    )

    const period = definitionOf(page.getByTestId('j2-summary'), '受付 / 開始 / 終了')
    // 項目の値がこの文字列そのもの(略称・オフセット・cron のタイムゾーンなどの追加がない)
    await expect(period).toHaveText(browserTimes.join(' / '))
    const times = period.locator('time')
    for (const [index, iso] of isoTimes.entries()) {
      await expect(times.nth(index)).toHaveAttribute('datetime', new Date(iso).toISOString())
    }
    const main = page.getByRole('main')
    await expect(main).not.toContainText(realBackend.cronTimezone)
    await expect(main).not.toContainText('JST')
  })

  await test.step('S1: 説明に cron のタイムゾーン、最終クロールはブラウザのローカル時刻', async () => {
    await page.goto('sources')
    await expect(
      page.getByText(
        `実行周期の時刻は ${realBackend.cronTimezone}(Crawler の設定)で解釈されます。`,
      ),
    ).toBeVisible()
    await expect(page.getByTestId(`s1-row-${sourceId}`)).toContainText(
      formatInTimeZone(finishedAt, BROWSER_TIME_ZONE),
    )
  })

  await test.step('S2: 「実行周期」の補足に cron のタイムゾーン、最終クロールはブラウザのローカル時刻', async () => {
    await page.goto(`sources/${sourceId}`)
    const schedule = definitionOf(page.getByTestId('s2-settings-card'), '実行周期')
    await expect(schedule).toContainText(`${realBackend.cronTimezone}(Crawler の設定)で解釈`)
    await expect(
      page.getByText(`最終クロール ${formatInTimeZone(finishedAt, BROWSER_TIME_ZONE)}`, {
        exact: true,
      }),
    ).toBeVisible()
  })
})
