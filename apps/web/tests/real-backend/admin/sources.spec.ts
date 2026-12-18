// S3 データソース登録・S4 編集(AF-1・AF-2)を実バックエンドで確かめる。画面から送った値が、実際の api・Crawler に
// 保存され(EP-02 で読める)、S2・S1 に表示されること。cron のタイムゾーンは Crawler の設定(EP-14)の値。
import type { Locator, Page } from '@playwright/test'

import {
  POLL_INTERVALS_MS,
  RARELY_FIRING_CRON,
  READ_LAG_TIMEOUT_MS,
  type AdminApi,
} from '../support/adminApi'
import { definitionOf } from '../support/definitionList'
import { uniqueSourceId } from '../support/ids'
import { expect, test } from '../support/realBackendTest'

const snackbar = (page: Page) => page.locator('.v-snackbar__wrapper')

/** S2「設定値」カードの、項目名 `label` の値。 */
function settingValue(page: Page, label: string): Locator {
  return definitionOf(page.getByTestId('s2-settings-card'), label)
}

type SavedSettings = {
  description: string | null
  root: unknown
  ttlDays: number | null
  ratioThresholdPercent: number | null
  minDeleteCount: number | null
  scheduleCron: string | null
}

/** EP-02 の値(画面とは独立に読む)。保存の直後は反映待ちがあるので、期待値になるまで待つ。 */
async function waitForSavedSettings(
  adminApi: AdminApi,
  sourceId: string,
  expected: SavedSettings,
): Promise<void> {
  await expect
    .poll(
      async () => {
        if ((await adminApi.fetchSourceStatus(sourceId)) !== 200) return null
        const detail = await adminApi.fetchSource(sourceId)
        return {
          description: detail.description,
          root: detail.connector_config?.root,
          ttlDays: detail.ttl_days,
          ratioThresholdPercent: detail.ratio_threshold_percent,
          minDeleteCount: detail.min_delete_count,
          scheduleCron: detail.schedule_cron,
        } satisfies SavedSettings
      },
      { timeout: READ_LAG_TIMEOUT_MS, intervals: POLL_INTERVALS_MS },
    )
    .toEqual(expected)
}

test('データソースを S3 で登録し、S4 で説明と cron を編集すると、保存された値が S2・S1 に表示される', async ({
  page,
  adminApi,
  realBackend,
}) => {
  const sourceId = uniqueSourceId('form')
  // 登録だけでクロールはしないので、ディレクトリは作らない(Crawler は登録時に root の存在を確かめない)。
  const root = `/data/documents/${sourceId}`
  const registeredDescription = 'スモークテストで登録したデータソース'
  const editedDescription = 'スモークテストで編集した説明'
  const registered: SavedSettings = {
    description: registeredDescription,
    root,
    ttlDays: 30,
    ratioThresholdPercent: 20,
    minDeleteCount: 10,
    scheduleCron: null,
  }

  await test.step('S3 で登録すると S2 へ移り、入力した値が保存・表示される', async () => {
    await page.goto('sources/new')
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('データソースを登録')
    await page.getByLabel('識別子(source_id)').fill(sourceId)
    await page.getByLabel('説明', { exact: true }).fill(registeredDescription)
    await page.getByLabel('取得元のパス').fill(root)
    await page.getByLabel('TTL').fill('30')
    await page.getByLabel('削除の割合しきい値').fill('20')
    await page.getByLabel('最小件数').fill('10')

    await page.getByRole('button', { name: '登録', exact: true }).click()

    await expect(page).toHaveURL(new RegExp(`/admin/sources/${sourceId}$`))
    await expect(snackbar(page)).toContainText('データソースを登録しました')

    await waitForSavedSettings(adminApi, sourceId, registered)
    // S2 は移った時点の値を読んでいる。API への反映を確かめた後の値を見るため、読み直す。
    await page.reload()
    await expect(settingValue(page, '識別子')).toHaveText(sourceId)
    await expect(settingValue(page, '種別')).toHaveText('ローカルディレクトリ / ファイル共有')
    await expect(settingValue(page, '説明')).toHaveText(registeredDescription)
    await expect(settingValue(page, '取得元のパス')).toHaveText(root)
    await expect(settingValue(page, '実行周期')).toHaveText('手動のみ')
    await expect(settingValue(page, 'TTL')).toHaveText('30 日')
    await expect(settingValue(page, '削除の割合しきい値')).toHaveText('20 %')
    await expect(settingValue(page, '最小件数')).toHaveText('10 件')
  })

  const edited: SavedSettings = {
    ...registered,
    description: editedDescription,
    scheduleCron: RARELY_FIRING_CRON,
  }

  await test.step('S4 で説明と cron を変えて保存すると、S2 に新しい値と cron のタイムゾーンが出る', async () => {
    await page.getByRole('button', { name: '編集' }).click()
    await expect(page).toHaveURL(new RegExp(`/admin/sources/${sourceId}/edit$`))
    await expect(page.getByLabel('説明', { exact: true })).toHaveValue(registeredDescription)
    await page.getByLabel('説明', { exact: true }).fill(editedDescription)
    await page.getByLabel('cron 式').fill(RARELY_FIRING_CRON)

    await page.getByRole('button', { name: '保存', exact: true }).click()

    await expect(page).toHaveURL(new RegExp(`/admin/sources/${sourceId}$`))
    await expect(snackbar(page)).toContainText('設定を保存しました')

    await waitForSavedSettings(adminApi, sourceId, edited)
    await page.reload()
    await expect(settingValue(page, '説明')).toHaveText(editedDescription)
    const schedule = settingValue(page, '実行周期')
    await expect(schedule).toContainText(RARELY_FIRING_CRON)
    await expect(schedule).toContainText(`${realBackend.cronTimezone}(Crawler の設定)で解釈`)
  })

  await test.step('S1 の一覧に、保存した cron の行が出る', async () => {
    await expect
      .poll(
        async () =>
          (await adminApi.listSources()).items.find((item) => item.source_id === sourceId)
            ?.schedule_cron,
        { timeout: READ_LAG_TIMEOUT_MS, intervals: POLL_INTERVALS_MS },
      )
      .toBe(RARELY_FIRING_CRON)

    await page.goto('sources')
    const row = page.getByTestId(`s1-row-${sourceId}`)
    await expect(row).toContainText(RARELY_FIRING_CRON)
    await expect(row).toContainText('未実行')
  })
})

/** EP-02 の `connector_config`(画面とは独立に読む)。反映待ちがあるので、期待値になるまで待つ。 */
async function waitForSavedConfig(
  adminApi: AdminApi,
  sourceId: string,
  expected: Record<string, unknown>,
): Promise<void> {
  await expect
    .poll(
      async () => {
        if ((await adminApi.fetchSourceStatus(sourceId)) !== 200) return null
        const detail = await adminApi.fetchSource(sourceId)
        return { connectorType: detail.connector_type, config: detail.connector_config }
      },
      { timeout: READ_LAG_TIMEOUT_MS, intervals: POLL_INTERVALS_MS },
    )
    .toEqual({ connectorType: 'web', config: expected })
}

test('Web サイトのデータソースを S3 で登録すると、7 項目が保存され、S4 に同じ値が復元される', async ({
  page,
  adminApi,
}) => {
  const sourceId = uniqueSourceId('web')
  // 登録と保存だけでクロールはしないので、サイトは要らない(Crawler は登録時に接続しない)。cron も空にする。
  const registered = {
    start_urls: ['https://wiki.example/docs/index.html', 'https://wiki.example/guide/'],
    include_prefixes: ['https://wiki.example/docs/', 'https://wiki.example/guide/'],
    exclude_prefixes: ['https://wiki.example/docs/archive/'],
    login_url_prefixes: ['https://sso.example/login'],
    request_interval_seconds: 2.5,
    max_pages: 500,
    obey_robots: false,
  }
  const lists = [
    ['start-urls', registered.start_urls],
    ['include-prefixes', registered.include_prefixes],
    ['exclude-prefixes', registered.exclude_prefixes],
    ['login-url-prefixes', registered.login_url_prefixes],
  ] as const
  const input = (id: string) => page.locator(`#source-form-${id}`)
  const openDetails = () =>
    page
      .getByTestId('source-form-config-details')
      .getByRole('button', { name: /詳細な取得設定/ })
      .click()
  const robotsSwitch = page.getByRole('switch', { name: 'robots.txt に従う' })

  await test.step('S3 で種別「Web サイト」を選び、7 項目を入力して登録する', async () => {
    await page.goto('sources/new')
    await page.getByLabel('識別子(source_id)').fill(sourceId)
    await page.getByTestId('source-form-connector-type').click()
    await page.getByRole('option', { name: 'Web サイト' }).click()
    await openDetails()
    for (const [list, urls] of lists) {
      for (const [index, url] of urls.entries()) {
        // `start_urls` だけは、空の 1 行が最初からある
        if (list !== 'start-urls' || index > 0) {
          await page.getByTestId(`source-form-${list}-add`).click()
        }
        await input(`${list}-${index}`).fill(url)
      }
    }
    await input('request-interval-seconds').fill(String(registered.request_interval_seconds))
    await input('max-pages').fill(String(registered.max_pages))
    await robotsSwitch.click()
    await page.getByLabel('TTL').fill('30')
    await page.getByLabel('削除の割合しきい値').fill('20')
    await page.getByLabel('最小件数').fill('10')

    await page.getByRole('button', { name: '登録', exact: true }).click()

    await expect(page).toHaveURL(new RegExp(`/admin/sources/${sourceId}$`))
    await expect(snackbar(page)).toContainText('データソースを登録しました')

    await waitForSavedConfig(adminApi, sourceId, registered)
    await page.reload()
    await expect(settingValue(page, '種別')).toHaveText('Web サイト')
    await expect(settingValue(page, '起点の URL')).toContainText(registered.start_urls[0] ?? '')
    await expect(settingValue(page, 'ページ数の上限')).toHaveText('500 ページ')
    await expect(settingValue(page, 'robots.txt に従う')).toContainText('いいえ')
  })

  await test.step('S4 に 7 項目が復元され、上限を変えて保存すると、ほかの項目は変わらない', async () => {
    await page.getByRole('button', { name: '編集' }).click()
    await expect(page).toHaveURL(new RegExp(`/admin/sources/${sourceId}/edit$`))
    await expect(input('connector-type')).toHaveValue('Web サイト')
    for (const [list, urls] of lists) {
      for (const [index, url] of urls.entries()) {
        await expect(input(`${list}-${index}`)).toHaveValue(url)
      }
      await expect(input(`${list}-${urls.length}`)).toHaveCount(0)
    }
    await expect(input('request-interval-seconds')).toHaveValue('2.5')
    await expect(input('max-pages')).toHaveValue('500')
    await expect(robotsSwitch).not.toBeChecked()

    await input('max-pages').fill('600')
    await page.getByRole('button', { name: '保存', exact: true }).click()

    await expect(page).toHaveURL(new RegExp(`/admin/sources/${sourceId}$`))
    await expect(snackbar(page)).toContainText('設定を保存しました')
    await waitForSavedConfig(adminApi, sourceId, { ...registered, max_pages: 600 })
  })
})

test('Crawler が拒否した URL は、その行の下に画面の文言で出る', async ({ page }) => {
  const input = (id: string) => page.locator(`#source-form-${id}`)

  await page.goto('sources/new')
  await page.getByLabel('識別子(source_id)').fill(uniqueSourceId('web-invalid'))
  await page.getByTestId('source-form-connector-type').click()
  await page.getByRole('option', { name: 'Web サイト' }).click()
  await input('start-urls-0').fill('https://wiki.example/docs/')
  await page
    .getByTestId('source-form-config-details')
    .getByRole('button', { name: /詳細な取得設定/ })
    .click()
  await page.getByTestId('source-form-exclude-prefixes-add').click()
  // クエリを含むことは画面では検証しないので、Crawler まで送られる
  await input('exclude-prefixes-0').fill('https://wiki.example/docs/?x=1')
  await page.getByLabel('TTL').fill('30')
  await page.getByLabel('削除の割合しきい値').fill('20')
  await page.getByLabel('最小件数').fill('10')

  await page.getByRole('button', { name: '登録', exact: true }).click()

  await expect(input('exclude-prefixes-0-error')).toHaveText(
    '「?」以降(クエリ)は指定できません。URL の先頭部分(パスまで)を入力してください',
  )
  await expect(page).toHaveURL(/\/admin\/sources\/new$/)
})
