// 種別 `web` のデータソースの S2・S3・S4 の E2E(API はモック。sources v0.4)。
// 種別の切り替え・7 項目の送信と復元・画面の検証・Crawler の固定文の対応・robots.txt と起点の変更の注意を、実ブラウザで確かめる。
import type { Page } from '@playwright/test'

import {
  apiErrorResponse,
  fieldErrorsResponse,
  jsonResponse,
  type MockResponse,
} from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../../support/shared/layout'
import { meta } from '../../../support/admin/fixtures/meta'
import {
  savedSettings,
  sourceDetails,
  sourceList,
  WEB_CONFIG,
} from '../../../support/admin/fixtures/sources'
import { mockApi, type ApiRouteKey, type MockApiTable } from '../../../support/admin/mockApi'
import { DETAIL, openDetail } from './sourcesHelpers'

const REGISTER: ApiRouteKey = 'POST /sources'
const UPDATE: ApiRouteKey = 'PUT /sources/demo-handbook'

/** S3 の初期値のまま送る値(起点の URL 以外)。 */
const DEFAULT_WEB_REQUEST = {
  include_prefixes: [],
  exclude_prefixes: [],
  login_url_prefixes: [],
  request_interval_seconds: 1,
  max_pages: 10000,
  obey_robots: true,
}

const START_URL = 'https://wiki.example/docs/'

const input = (page: Page, id: string) => page.locator(`#source-form-${id}`)
const detailsToggle = (page: Page) =>
  page.getByTestId('source-form-config-details').getByRole('button', { name: /詳細な取得設定/ })
const robotsSwitch = (page: Page) => page.getByRole('switch', { name: 'robots.txt に従う' })
const changeWarning = (page: Page) => page.getByTestId('source-form-web-change-warning')
const submit = (page: Page, name: '登録' | '保存') =>
  page.getByRole('button', { name, exact: true }).click()

async function selectConnectorType(page: Page, label: string) {
  await page.getByTestId('source-form-connector-type').click()
  await page.getByRole('option', { name: label }).click()
}

/** S3 を開いて、種別「Web サイト」を選ぶ。 */
async function openWebCreate(page: Page, overrides: MockApiTable | Record<string, never> = {}) {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    'GET /sources': jsonResponse(sourceList.normal()),
    [DETAIL]: jsonResponse(sourceDetails.web()),
    [REGISTER]: jsonResponse(savedSettings.registered(), 201),
    ...overrides,
  })
  await page.goto('sources/new')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('データソースを登録')
  await selectConnectorType(page, 'Web サイト')
  return api
}

/** 取得設定以外の必須項目を埋める。 */
async function fillCommonRequired(page: Page) {
  await page.getByLabel('識別子(source_id)').fill('demo-handbook')
  await page.getByLabel('TTL').fill('30')
  await page.getByLabel('削除の割合しきい値').fill('20')
  await page.getByLabel('最小件数').fill('10')
}

async function openWebEdit(
  page: Page,
  config: Record<string, unknown> = WEB_CONFIG,
  overrides: MockApiTable | Record<string, never> = {},
) {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    [DETAIL]: jsonResponse(sourceDetails.web(config)),
    [UPDATE]: jsonResponse(savedSettings.updated()),
    ...overrides,
  })
  await page.goto('sources/demo-handbook/edit')
  await expect(page.getByTestId('s4-form')).toBeVisible()
  return api
}

test.describe('S3 Web サイトの登録', () => {
  test('種別を選ぶと取得設定が切り替わる: 起点の空の 1 行・短い注意・閉じた詳細。切り替えても入力は残る', async ({
    page,
  }) => {
    await mockApi(page, { 'GET /meta': jsonResponse(meta.noDashboards()) })
    await page.goto('sources/new')
    await page.getByLabel('取得元のパス').fill('/data/handbook')

    await selectConnectorType(page, 'Web サイト')

    await expect(page.getByTestId('source-form-type-announcement')).toHaveText(
      '取得設定を Web サイト用の項目に切り替えました',
    )
    await expect(page.getByTestId('source-form-card-basic')).toContainText(
      '公開されている Web サイトのページを、起点の URL から辿って取り込みます。',
    )
    await expect(page.getByLabel('取得元のパス')).toHaveCount(0)
    await expect(input(page, 'start-urls-0')).toHaveValue('')
    await expect(page.getByTestId('source-form-web-notice')).toContainText(
      '公開されていて、ログインが不要な Web サイトだけが対象です',
    )
    await expect(detailsToggle(page)).toHaveAttribute('aria-expanded', 'false')
    await expect(detailsToggle(page)).toContainText(
      '範囲: 自動 / 除外 0 件 / ログイン画面 0 件 / 間隔 1 秒 / 上限 10,000 ページ / robots.txt: 従う',
    )

    await input(page, 'start-urls-0').fill(START_URL)
    await selectConnectorType(page, 'ローカルディレクトリ / ファイル共有')
    await expect(page.getByLabel('取得元のパス')).toHaveValue('/data/handbook')
    await selectConnectorType(page, 'Web サイト')
    await expect(input(page, 'start-urls-0')).toHaveValue(START_URL)
  })

  test('ページ数の上限の説明文: 打ち切って完了することと影響を出し、入力欄の説明に結ぶ', async ({
    page,
  }) => {
    await openWebCreate(page)
    await detailsToggle(page).click()

    const help = page.locator('#source-form-max-pages-help')
    await expect(help).toBeVisible()
    await expect(help).toContainText(
      '上限を超える分があると、上限で打ち切って完了し(失敗にはなりません)、ジョブの詳細に警告が出ます。',
    )
    await expect(help.locator('strong')).toHaveText(
      '上限の外になったページは取り込まれません。そのうち以前に取り込んだ文書は、期限(TTL)を過ぎると削除されることがあります。',
    )
    await expect(input(page, 'max-pages')).toHaveAttribute(
      'aria-describedby',
      /source-form-max-pages-help/,
    )
  })

  test('起点の URL だけを入力して登録すると、残りの 6 項目は既定の値で送る', async ({ page }) => {
    const api = await openWebCreate(page)
    await fillCommonRequired(page)
    await input(page, 'start-urls-0').fill(START_URL)

    await submit(page, '登録')

    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    expect(api.requests.find((request) => request.method === 'POST')?.bodyJson).toHaveProperty(
      'connector_config',
      { start_urls: [START_URL], ...DEFAULT_WEB_REQUEST },
    )
  })

  test('7 項目を入力して登録すると、`web` の 7 項目だけを送る(URL の前後の空白は除く。数値は数で送る)', async ({
    page,
  }) => {
    const api = await openWebCreate(page)
    await fillCommonRequired(page)
    await input(page, 'start-urls-0').fill('  https://wiki.example/docs/  ')
    await input(page, 'start-urls-0').blur()
    await expect(input(page, 'start-urls-0')).toHaveValue(START_URL)
    await page.getByTestId('source-form-start-urls-add').click()
    await input(page, 'start-urls-1').fill('https://wiki.example/guide/')

    await detailsToggle(page).click()
    for (const [list, url] of [
      ['include-prefixes', 'https://wiki.example/'],
      ['exclude-prefixes', 'https://wiki.example/docs/archive/'],
      ['login-url-prefixes', 'https://sso.example/login'],
    ] as const) {
      await page.getByTestId(`source-form-${list}-add`).click()
      await input(page, `${list}-0`).fill(url)
    }
    await input(page, 'request-interval-seconds').fill('2.5')
    await input(page, 'max-pages').fill('500')
    await robotsSwitch(page).click()

    await submit(page, '登録')

    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    const posts = api.requests.filter((request) => request.method === 'POST')
    expect(posts).toHaveLength(1)
    expect(posts[0]?.bodyJson).toEqual({
      source_id: 'demo-handbook',
      connector_type: 'web',
      description: null,
      connector_config: {
        start_urls: [START_URL, 'https://wiki.example/guide/'],
        include_prefixes: ['https://wiki.example/'],
        exclude_prefixes: ['https://wiki.example/docs/archive/'],
        login_url_prefixes: ['https://sso.example/login'],
        request_interval_seconds: 2.5,
        max_pages: 500,
        obey_robots: false,
      },
      ttl_days: 30,
      ratio_threshold_percent: 20,
      min_delete_count: 10,
      schedule_cron: null,
    })
  })

  // 貼り付けた行は、まだ離れていないのでエラーが出ていない(削除ボタンを押した時点でエラーが出ると、ボタンが下がる)
  async function pasteTwoInvalidStartUrls(page: Page) {
    await input(page, 'start-urls-0').click()
    await input(page, 'start-urls-0').evaluate((element) => {
      const clipboardData = new DataTransfer()
      clipboardData.setData('text', 'ftp://wiki.example/a/\nftp://wiki.example/b/')
      element.dispatchEvent(
        new ClipboardEvent('paste', { clipboardData, bubbles: true, cancelable: true }),
      )
    })
    await expect(input(page, 'start-urls-1')).toHaveValue('ftp://wiki.example/b/')
    await input(page, 'start-urls-0').click()
    await expect(page.locator('#source-form-start-urls-0-error')).toHaveCount(0)
  }

  test('入力にエラーがある行から、下の行の削除ボタンを 1 回のクリックで押せる', async ({
    page,
  }) => {
    await openWebCreate(page)
    await pasteTwoInvalidStartUrls(page)

    await page.getByTestId('source-form-start-urls-remove-1').click()

    await expect(input(page, 'start-urls-1')).toHaveCount(0)
    await expect(input(page, 'start-urls-0')).toBeFocused()
  })

  test('入力中の行を削除しても、繰り上がった行を「触れた」ことにしない', async ({ page }) => {
    await openWebCreate(page)
    await pasteTwoInvalidStartUrls(page)

    await page.getByTestId('source-form-start-urls-remove-0').click()

    await expect(input(page, 'start-urls-0')).toHaveValue('ftp://wiki.example/b/')
    await expect(input(page, 'start-urls-0')).toBeFocused()
    await expect(page.locator('#source-form-start-urls-0-error')).toHaveCount(0)
  })

  // フォーカスが外れて出るエラーがボタンを下げると、押した位置からボタンが動いて 1 回目のクリックが効かない(実ブラウザでしか分からない)
  test('入力にエラーがある状態でも、「URL を追加」は 1 回のクリックで行を足す。キーボードでも足せる', async ({
    page,
  }) => {
    await openWebCreate(page)
    const addButton = page.getByTestId('source-form-start-urls-add')
    await input(page, 'start-urls-0').fill('ftp://wiki.example/docs/')
    await expect(page.locator('#source-form-start-urls-0-error')).toHaveCount(0)

    await addButton.click()

    await expect(input(page, 'start-urls-1')).toBeFocused()
    await expect(page.locator('#source-form-start-urls-0-error')).toBeVisible()
    await expect(page.locator('#source-form-start-urls-1-error')).toHaveCount(0)

    await input(page, 'start-urls-1').fill('ftp://wiki.example/guide/')
    await page.keyboard.press('Tab')
    await expect(page.locator('#source-form-start-urls-1-error')).toBeVisible()
    await page.keyboard.press('Tab')
    await expect(addButton).toBeFocused()
    await page.keyboard.press('Enter')

    await expect(input(page, 'start-urls-2')).toBeFocused()
  })

  test('画面の検証: 起点の空欄・スキーム・数値の範囲は送らずに出し、要約のリンクは閉じた詳細を開いて移る', async ({
    page,
  }) => {
    const api = await openWebCreate(page)
    await fillCommonRequired(page)

    await submit(page, '登録')
    const summary = page.getByTestId('s3-error-summary')
    await expect(summary).toBeFocused()
    await expect(summary.getByRole('link')).toHaveText([
      '起点の URL(1 行目): 起点の URL を入力してください',
    ])

    await input(page, 'start-urls-0').fill('ftp://wiki.example/docs/')
    await expect(page.locator('#source-form-start-urls-0-error')).toHaveText(
      'http:// または https:// で始まる URL で入力してください',
    )
    await detailsToggle(page).click()
    await input(page, 'request-interval-seconds').fill('0.1')
    await detailsToggle(page).click()
    await expect(detailsToggle(page)).toHaveAttribute('aria-expanded', 'false')

    await summary.getByRole('link', { name: /リクエストの間隔/ }).click()

    await expect(detailsToggle(page)).toHaveAttribute('aria-expanded', 'true')
    await expect(input(page, 'request-interval-seconds')).toBeFocused()
    await expect(summary).toContainText('リクエストの間隔: 0.5 以上 60 以下で入力してください')
    expect(api.callCount(REGISTER)).toBe(0)
  })

  test('Crawler の固定文は該当の行の下に画面の文言で出し(閉じた詳細を開く)、照合できない固定文は上部アラートに出す', async ({
    page,
  }) => {
    const rejected = (field: string, detail: string): MockResponse =>
      fieldErrorsResponse(
        [{ field: `connector_config.${field}`, reason: 'config_invalid', detail }],
        'config_invalid',
      )
    await openWebCreate(page, {
      [REGISTER]: [
        rejected('exclude_prefixes[0]', 'クエリを含む'),
        rejected('start_urls[0]', '範囲の外にある'),
        apiErrorResponse(400, 'config_invalid', {
          details: {
            errors: [
              {
                field: 'connector_config.start_urls[0]',
                reason: 'config_invalid',
                detail: 'まだ画面が知らない違反',
              },
            ],
            crawler_message: 'connector_config.start_urls[0]: まだ画面が知らない違反',
          },
        }),
      ],
    })
    await fillCommonRequired(page)
    await input(page, 'start-urls-0').fill(START_URL)
    await detailsToggle(page).click()
    await page.getByTestId('source-form-exclude-prefixes-add').click()
    await input(page, 'exclude-prefixes-0').fill('https://wiki.example/docs/?x=1')
    await detailsToggle(page).click()

    await submit(page, '登録')

    await expect(detailsToggle(page)).toHaveAttribute('aria-expanded', 'true')
    await expect(input(page, 'exclude-prefixes-0')).toHaveAttribute('aria-invalid', 'true')
    await expect(page.locator('#source-form-exclude-prefixes-0-error')).toHaveText(
      '「?」以降(クエリ)は指定できません。URL の先頭部分(パスまで)を入力してください',
    )
    await expect(input(page, 'exclude-prefixes-0')).toHaveValue('https://wiki.example/docs/?x=1')

    await input(page, 'exclude-prefixes-0').fill('https://wiki.example/docs/archive/')
    await expect(page.locator('#source-form-exclude-prefixes-0-error')).toHaveCount(0)
    await submit(page, '登録')
    await expect(page.locator('#source-form-start-urls-0-error')).toContainText(
      'この起点は、巡回する範囲の外にあります。',
    )

    await submit(page, '登録')
    const alert = page.getByTestId('source-form-alert-config-message')
    await expect(alert).toContainText('connector_config.start_urls[0]: まだ画面が知らない違反')
    await expect(alert).toContainText('入力内容はそのままです。')
    await expect(page).toHaveURL(/\/admin\/sources\/new$/)
  })

  test('robots.txt をオフにすると、状態の文字と警告を出し、閉じた詳細の要約でも分かる', async ({
    page,
  }) => {
    await openWebCreate(page)
    await detailsToggle(page).click()
    const warning = 'オフにすると、サイトの robots.txt が禁止している URL や'
    await expect(robotsSwitch(page)).toBeChecked()
    await expect(page.getByTestId('source-form-config-details')).not.toContainText(warning)

    await robotsSwitch(page).click()

    await expect(robotsSwitch(page)).not.toBeChecked()
    await expect(page.getByTestId('source-form-config-details')).toContainText(warning)
    await expect(robotsSwitch(page)).toHaveAccessibleDescription(new RegExp(`^オフ .*${warning}`))
    await detailsToggle(page).click()
    await expect(detailsToggle(page)).toContainText('robots.txt: 従わない')
  })

  test('375px: 詳細・範囲の例・運用上の注意を開き、長い URL を入れても、横スクロールしない', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 375, height: 800 })
    await openWebCreate(page)
    await input(page, 'start-urls-0').fill(`${START_URL}${'a'.repeat(1700)}`)
    await input(page, 'start-urls-0').blur()
    await page.getByTestId('source-form-web-scope-help').getByText('範囲の決まり方と例').click()
    await page.getByTestId('source-form-web-notes').getByText('運用上の注意(登録前に確認)').click()
    await detailsToggle(page).click()
    await page.getByTestId('source-form-exclude-prefixes-add').click()
    await robotsSwitch(page).click()

    await expect(page.getByTestId('source-form-start-urls')).toContainText('/ 2,048 バイト')
    await expectNoHorizontalOverflow(page, 'S3(Web サイト)')
  })
})

test.describe('S2・S4 Web サイトの設定の表示と編集', () => {
  test('S2 の設定値カードに `web` の 7 項目を出し、「編集」で開いた S4 に同じ値が復元される。そのまま保存すると同じ値を送る', async ({
    page,
  }) => {
    const api = await openDetail(page, {
      [DETAIL]: jsonResponse(sourceDetails.web()),
      [UPDATE]: jsonResponse(savedSettings.updated()),
    })
    const card = page.getByTestId('s2-settings-card')
    await expect(card.locator('dt')).toHaveText([
      '識別子',
      '種別',
      '説明',
      '起点の URL',
      '巡回する範囲',
      '除外する URL',
      'ログイン画面の URL',
      'リクエストの間隔',
      'ページ数の上限',
      'robots.txt に従う',
      '実行周期',
      'TTL',
      '削除の割合しきい値',
      '最小件数',
    ])
    await expect(card).toContainText('Web サイト')
    for (const url of [
      ...WEB_CONFIG.start_urls,
      ...WEB_CONFIG.include_prefixes,
      ...WEB_CONFIG.exclude_prefixes,
      ...WEB_CONFIG.login_url_prefixes,
    ]) {
      await expect(card).toContainText(url)
    }
    await expect(card).toContainText('2.5 秒')
    await expect(card).toContainText('50,000 ページ')

    await page.getByRole('button', { name: '編集', exact: true }).click()

    await expect(input(page, 'connector-type')).toHaveValue('Web サイト')
    await expect(input(page, 'connector-type')).toHaveAttribute('readonly', '')
    await expect(detailsToggle(page)).toHaveAttribute('aria-expanded', 'true')
    const restored = {
      'start-urls-0': WEB_CONFIG.start_urls[0],
      'start-urls-1': WEB_CONFIG.start_urls[1],
      'include-prefixes-0': WEB_CONFIG.include_prefixes[0],
      'include-prefixes-1': WEB_CONFIG.include_prefixes[1],
      'exclude-prefixes-0': WEB_CONFIG.exclude_prefixes[0],
      'login-url-prefixes-0': WEB_CONFIG.login_url_prefixes[0],
      'request-interval-seconds': '2.5',
      'max-pages': '50000',
    }
    for (const [id, value] of Object.entries(restored)) {
      await expect(input(page, id)).toHaveValue(value ?? '')
    }
    await expect(robotsSwitch(page)).toBeChecked()

    await submit(page, '保存')

    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    expect(api.requests.find((request) => request.method === 'PUT')?.bodyJson).toHaveProperty(
      'connector_config',
      WEB_CONFIG,
    )
  })

  test('既定だけの設定: S2 は「自動」「(既定)」、S4 は詳細を閉じて始める', async ({ page }) => {
    await openDetail(page, {
      [DETAIL]: jsonResponse(sourceDetails.web({ start_urls: [START_URL] })),
    })
    const card = page.getByTestId('s2-settings-card')
    await expect(card).toContainText('自動')
    await expect(card).toContainText('各起点の URL の場所から決まります。')
    await expect(card).toContainText(/1 秒\s*\(既定\)/)
    await expect(card).toContainText(/10,000 ページ\s*\(既定\)/)

    await page.getByRole('button', { name: '編集', exact: true }).click()

    await expect(input(page, 'start-urls-0')).toHaveValue(START_URL)
    await expect(detailsToggle(page)).toHaveAttribute('aria-expanded', 'false')
    await detailsToggle(page).click()
    await expect(input(page, 'request-interval-seconds')).toHaveValue('1')
    await expect(input(page, 'max-pages')).toHaveValue('10000')
    await expect(robotsSwitch(page)).toBeChecked()
  })

  test('robots.txt がオフの設定: S2 は「いいえ」と補足、S4 はスイッチがオフで警告つき', async ({
    page,
  }) => {
    await openDetail(page, {
      [DETAIL]: jsonResponse(sourceDetails.web({ ...WEB_CONFIG, obey_robots: false })),
    })
    const card = page.getByTestId('s2-settings-card')
    await expect(card).toContainText('いいえ')
    await expect(card).toContainText('サイトが robots.txt で禁止している URL も取得します。')

    await page.getByRole('button', { name: '編集', exact: true }).click()

    await expect(robotsSwitch(page)).not.toBeChecked()
    await expect(page.getByTestId('source-form-config-details')).toContainText(
      'オフにすると、サイトの robots.txt が禁止している URL や',
    )
  })

  test('起点の URL を変えている間だけ、登録済みの文書に影響する注意を出す。間隔の変更では出さない', async ({
    page,
  }) => {
    await openWebEdit(page)
    await expect(changeWarning(page)).toHaveCount(0)

    await input(page, 'request-interval-seconds').fill('5')
    await expect(changeWarning(page)).toHaveCount(0)

    await input(page, 'start-urls-0').fill('https://wiki.example/manual/')
    await expect(changeWarning(page)).toContainText(
      '起点・範囲・上限の変更は、登録済みの文書に影響します',
    )

    await input(page, 'start-urls-0').fill(WEB_CONFIG.start_urls[0] ?? '')
    await expect(changeWarning(page)).toHaveCount(0)
  })

  test('ページ数の上限を下げると、登録済みの文書に影響する注意を出す。375px でもはみ出さない', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 375, height: 812 })
    await openWebEdit(page)
    await expect(input(page, 'max-pages')).toHaveValue('50000')

    await input(page, 'max-pages').fill('500')

    await expect(changeWarning(page)).toContainText(
      'ページ数の上限を下げると、上限の外になった文書は同様に期限後に削除されることがあります。',
    )
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    )
    expect(overflow).toBe(0)
  })
})
