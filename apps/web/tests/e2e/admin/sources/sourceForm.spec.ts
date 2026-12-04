// S3 データソース登録・S4 データソース編集の E2E(API はモック。sources 2 章・E 5.8・6.3・6.5・7 章)。
// 管理操作としての要点(検証・二重送信の防止・失敗時に入力を失わない・結果不明で「もう一度保存」)を、実ブラウザで確かめる。
import type { Page } from '@playwright/test'

import {
  apiErrorResponse,
  fieldErrorsResponse,
  jsonResponse,
  networkErrorResponse,
  nginxHtmlResponse,
} from '../../../support/admin/apiErrors'
import { expect, test } from '../../../support/shared/e2eTest'
import { expectNoHorizontalOverflow } from '../../../support/shared/layout'
import { meta } from '../../../support/admin/fixtures/meta'
import {
  FILE_SYSTEM_CONFIG,
  savedSettings,
  sourceDetail,
  sourceDetails,
  sourceList,
} from '../../../support/admin/fixtures/sources'
import { mockApi, type ApiRouteKey, type MockApiTable } from '../../../support/admin/mockApi'

const REGISTER: ApiRouteKey = 'POST /sources'
const DETAIL: ApiRouteKey = 'GET /sources/demo-handbook'
const UPDATE: ApiRouteKey = 'PUT /sources/demo-handbook'

const snackbar = (page: Page) => page.locator('.v-snackbar__wrapper')
const rootInput = (page: Page) => page.getByLabel('取得元のパス')
/** `⋮` のメニューの項目(Vuetify 標準の DOM role は listitem。フェーズ 10 で menuitem にするときはここだけ直す) */
const menuItem = (page: Page, name: string) =>
  page.getByRole('listitem').filter({ hasText: name }).first()

async function openCreate(page: Page, overrides: MockApiTable | Record<string, never> = {}) {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    'GET /sources': jsonResponse(sourceList.normal()),
    [DETAIL]: jsonResponse(sourceDetails.normal()),
    [REGISTER]: jsonResponse(savedSettings.registered(), 201),
    ...overrides,
  })
  await page.goto('sources/new')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('データソースを登録')
  return api
}

async function openEdit(page: Page, overrides: MockApiTable | Record<string, never> = {}) {
  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    [DETAIL]: jsonResponse(sourceDetails.normal()),
    [UPDATE]: jsonResponse(savedSettings.updated()),
    ...overrides,
  })
  await page.goto('sources/demo-handbook/edit')
  return api
}

/** 必須項目を埋める(取得設定の詳細は閉じたまま)。 */
async function fillRequired(page: Page) {
  await page.getByLabel('識別子(source_id)').fill('demo-handbook')
  await rootInput(page).fill('/data/handbook')
  await page.getByLabel('TTL').fill('30')
  await page.getByLabel('削除の割合しきい値').fill('20')
  await page.getByLabel('最小件数').fill('10')
}

test.describe('S3 データソース登録', () => {
  test('必須項目の空欄のまま登録すると、送信せず件数つきのエラー要約を出してフォーカスを移す。要約から項目へ移動できる', async ({
    page,
  }) => {
    const api = await openCreate(page)

    await page.getByRole('button', { name: '登録', exact: true }).click()

    const summary = page.getByTestId('s3-error-summary')
    await expect(summary).toBeFocused()
    await expect(summary).toContainText('入力内容を確認してください(5 件)')
    expect(api.callCount(REGISTER)).toBe(0)
    await expect(page.getByLabel('識別子(source_id)')).toHaveAttribute('aria-invalid', 'true')

    await summary.getByRole('link', { name: '取得元のパスを入力してください' }).click()
    await expect(rootInput(page)).toBeFocused()
  })

  test('エラー要約は、直した項目から消えて件数が減る(再フォーカスしない)。しきい値の小数第 3 位は専用の文言', async ({
    page,
  }) => {
    await openCreate(page)
    await page.getByRole('button', { name: '登録', exact: true }).click()
    const summary = page.getByTestId('s3-error-summary')
    await expect(summary).toContainText('(5 件)')

    await page.getByLabel('識別子(source_id)').fill('demo-handbook')
    await page.getByLabel('TTL').fill('30')
    await expect(summary).toContainText('(3 件)')
    await expect(summary.getByRole('link')).toHaveText([
      '取得元のパスを入力してください',
      '削除の割合しきい値を入力してください',
      '最小件数を入力してください',
    ])
    await expect(summary).not.toBeFocused()

    await rootInput(page).fill('/data')
    await page.getByLabel('最小件数').fill('10')
    await page.getByLabel('削除の割合しきい値').fill('20.555')
    await expect(summary).toContainText('(1 件)')
    await expect(summary.getByRole('link')).toHaveText('小数は第 2 位までで入力してください')

    await page.getByLabel('削除の割合しきい値').fill('20.55')
    await expect(summary).toHaveCount(0)
  })

  test('成功すると S2 へ移動し、スナックバーで知らせる。本文は型どおり(数値・5 項目・ttl_days だけ・空の cron は null)', async ({
    page,
  }) => {
    const api = await openCreate(page)
    await fillRequired(page)

    await page.getByRole('button', { name: '登録', exact: true }).click()

    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(/demo-handbook/)
    await expect(snackbar(page)).toContainText('データソースを登録しました')
    expect(api.requests.filter((request) => request.method === 'POST')).toHaveLength(1)
    expect(api.requests.find((request) => request.method === 'POST')?.bodyJson).toEqual({
      source_id: 'demo-handbook',
      connector_type: 'file_system',
      description: null,
      connector_config: {
        root: '/data/handbook',
        include_patterns: [],
        exclude_patterns: [],
        follow_symlinks: false,
        include_hidden: false,
      },
      ttl_days: 30,
      ratio_threshold_percent: 20,
      min_delete_count: 10,
      schedule_cron: null,
    })
  })

  test('config_invalid の項目別エラーは該当の行の下に出し(閉じている折りたたみを開く)、入力は残る。connector_config 自身は上部アラート', async ({
    page,
  }) => {
    await openCreate(page, {
      [REGISTER]: [
        fieldErrorsResponse(
          [
            {
              field: 'connector_config.include_patterns[1]',
              reason: 'config_invalid',
              detail: '`.` または `..` のセグメントがある',
            },
          ],
          'config_invalid',
        ),
        apiErrorResponse(400, 'config_invalid', {
          details: {
            errors: [
              { field: 'connector_config', reason: 'config_invalid', detail: '未知の項目がある' },
            ],
            crawler_message: 'connector_config: 未知の項目がある',
          },
        }),
      ],
    })
    await fillRequired(page)
    // 閉じている「詳細な取得設定」を開き、追加パターンを 2 行入れる
    await page.getByRole('button', { name: /詳細な取得設定/ }).click()
    const include = page.getByTestId('source-form-include-patterns')
    await include.getByRole('button', { name: 'パターンを追加' }).click()
    await page.locator('#source-form-include-patterns-0').fill('docs/**')
    await page.locator('#source-form-include-patterns-0').press('Enter')
    await page.locator('#source-form-include-patterns-1').fill('tmp/**')
    // 折りたたみを閉じてから登録する(エラーで自動的に開くことを確かめる)
    await page.getByRole('button', { name: /詳細な取得設定/ }).click()
    await expect(page.getByRole('button', { name: /詳細な取得設定/ })).toHaveAttribute(
      'aria-expanded',
      'false',
    )

    await page.getByRole('button', { name: '登録', exact: true }).click()

    await expect(page.getByRole('button', { name: /詳細な取得設定/ })).toHaveAttribute(
      'aria-expanded',
      'true',
    )
    const row = page.locator('#source-form-include-patterns-1')
    await expect(row).toHaveAttribute('aria-invalid', 'true')
    await expect(page.locator('#source-form-include-patterns-1-error')).toHaveText(
      '「.」「..」のセグメントは使えません',
    )
    await expect(page.getByTestId('s3-error-summary')).toContainText('(1 件)')
    await expect(page).toHaveURL(/\/admin\/sources\/new$/)
    await expect(page.locator('#source-form-include-patterns-0')).toHaveValue('docs/**')
    await expect(page.getByLabel('識別子(source_id)')).toHaveValue('demo-handbook')

    // もう一度登録: connector_config 自身の違反は、上部アラートに Crawler の固定文を出す
    await page.getByRole('button', { name: '登録', exact: true }).click()
    const alert = page.getByTestId('source-form-alert-config-message')
    await expect(alert).toBeVisible()
    await expect(alert).toContainText('connector_config: 未知の項目がある')
    await expect(page.getByTestId('s3-error-summary')).toHaveCount(0)
  })

  test('既に登録済みの識別子(409)は、識別子の項目の下に出す。その項目を直すとエラーが消える', async ({
    page,
  }) => {
    await openCreate(page, {
      [REGISTER]: apiErrorResponse(409, 'source_already_exists', { details: { status: 'active' } }),
    })
    await fillRequired(page)

    await page.getByRole('button', { name: '登録', exact: true }).click()

    await expect(page.locator('#source-form-source-id-error')).toContainText(
      'この識別子は既に登録されています',
    )
    await page.getByLabel('識別子(source_id)').fill('demo-handbook-2')
    await expect(page.locator('#source-form-source-id-error')).toHaveCount(0)
  })

  test('Crawler に接続できない(503)は、上部の消えないアラート。スナックバーは使わず、入力は残る', async ({
    page,
  }) => {
    await openCreate(page, {
      [REGISTER]: apiErrorResponse(503, 'crawler_unreachable', { retryable: true }),
    })
    await fillRequired(page)

    await page.getByRole('button', { name: '登録', exact: true }).click()

    const alert = page.getByTestId('source-form-alert-unreachable')
    await expect(alert).toContainText('Crawler に接続できません')
    await expect(alert).toContainText('入力内容はそのままです')
    await expect(snackbar(page)).toHaveCount(0)
    await expect(rootInput(page)).toHaveValue('/data/handbook')
  })

  test('結果不明(Nginx の HTML の 504)は、確認と「もう一度登録」を出す。同じ内容をもう一度送り、成功したら S2 へ', async ({
    page,
  }) => {
    const api = await openCreate(page, {
      [REGISTER]: [nginxHtmlResponse(504), jsonResponse(savedSettings.registered(), 200)],
    })
    await fillRequired(page)

    await page.getByRole('button', { name: '登録', exact: true }).click()

    const alert = page.getByTestId('source-form-alert-outcome-unknown')
    await expect(alert).toContainText('操作が実行されたか確認できません')
    await expect(alert.getByRole('link', { name: 'データソースの詳細で確認' })).toBeVisible()
    await alert.getByRole('button', { name: 'もう一度登録' }).click()

    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    const bodies = api.requests
      .filter((request) => request.method === 'POST')
      .map((r) => r.bodyJson)
    expect(bodies).toHaveLength(2)
    expect(bodies[1]).toEqual(bodies[0])
  })

  test('cron のタイムゾーンは EP-14 の値。取得できないときは警告(登録は止めない)', async ({
    page,
  }) => {
    await openCreate(page)
    await expect(
      page.getByText('この cron は Asia/Tokyo(Crawler の設定)で解釈されます。'),
    ).toBeVisible()

    const other = await page.context().newPage()
    await mockApi(other, { 'GET /meta': jsonResponse(meta.noTimezone()) })
    await other.goto('sources/new')
    await expect(other.getByText('適用されるタイムゾーンを取得できません')).toBeVisible()
    await expect(other.getByRole('button', { name: '登録', exact: true })).toBeEnabled()
    await other.close()
  })

  test('説明: Enter は改行(送信しない)。文字数を数え、1,001 文字でカウンタが「(超過)」・エラーは欄の下と要約に出て、送らない。直せば前後の空白を除いて送る', async ({
    page,
  }) => {
    const api = await openCreate(page)
    await fillRequired(page)
    const description = page.getByLabel('説明', { exact: true })
    const counter = page.getByTestId('source-form-description-counter')
    await expect(counter).toHaveText('0 / 1,000 文字')

    await description.click()
    await page.keyboard.type('  全社員向けの規程集')
    await page.keyboard.press('Enter')
    await page.keyboard.press('Enter')
    await page.keyboard.type('人事・総務 ')
    // Enter で改行され、フォームは送信されない
    expect(api.callCount(REGISTER)).toBe(0)
    await expect(description).toHaveValue('  全社員向けの規程集\n\n人事・総務 ')
    // 前後の空白を除いて数える(改行は 1 文字): 「全社員向けの規程集」9 + 改行 2 + 「人事・総務」5
    await expect(counter).toHaveText('16 / 1,000 文字')

    // 貼り付けを想定して、一度に入れる。切り捨てない
    await description.fill('😀'.repeat(1001))
    await expect(counter).toHaveText('1,001 / 1,000 文字(超過)')
    await expect(description).toHaveValue('😀'.repeat(1001))

    await page.getByRole('button', { name: '登録', exact: true }).click()
    const summary = page.getByTestId('s3-error-summary')
    await expect(summary).toContainText('1,000 文字以内で入力してください(現在 1,001 文字)')
    await expect(page.locator('#source-form-description-error')).toContainText(
      '1,000 文字以内で入力してください(現在 1,001 文字)',
    )
    await expect(description).toHaveAttribute('aria-invalid', 'true')
    expect(api.callCount(REGISTER)).toBe(0)
    await summary.getByRole('link').click()
    await expect(description).toBeFocused()

    await description.fill('  全社員向けの規程集\n\n人事・総務 \n')
    await expect(summary).toHaveCount(0)
    await page.getByRole('button', { name: '登録', exact: true }).click()
    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    expect(api.requests.find((request) => request.method === 'POST')?.bodyJson).toHaveProperty(
      'description',
      '全社員向けの規程集\n\n人事・総務',
    )
  })

  test('説明のサーバーエラー(400 range)は、欄の下と要約に出す。入力は残り、編集すると消える', async ({
    page,
  }) => {
    await openCreate(page, {
      [REGISTER]: fieldErrorsResponse([{ field: 'description', reason: 'range' }]),
    })
    await fillRequired(page)
    const description = page.getByLabel('説明', { exact: true })
    await description.fill('社内規程集')

    await page.getByRole('button', { name: '登録', exact: true }).click()

    await expect(page.locator('#source-form-description-error')).toHaveText(
      '1,000 文字以内で入力してください',
    )
    await expect(page.getByTestId('s3-error-summary')).toContainText('(1 件)')
    await expect(description).toHaveValue('社内規程集')
    await expect(page).toHaveURL(/\/admin\/sources\/new$/)
    await description.fill('社内規程集です')
    await expect(page.locator('#source-form-description-error')).toHaveCount(0)
  })

  test('375px: 入力欄の高さは 44px、横スクロールなし。パターンの追加・削除・上限が使える', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 375, height: 800 })
    await openCreate(page)

    const box = await rootInput(page).boundingBox()
    expect(box?.height).toBeGreaterThanOrEqual(44)
    await page.getByRole('button', { name: /詳細な取得設定/ }).click()
    await page
      .getByTestId('source-form-exclude-patterns')
      .getByRole('button', { name: 'パターンを追加' })
      .click()
    await expect(page.locator('#source-form-exclude-patterns-0')).toBeFocused()
    const remove = await page.getByTestId('source-form-exclude-patterns-remove-0').boundingBox()
    expect(remove?.height).toBeGreaterThanOrEqual(44)
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    )
    expect(overflow).toBeLessThanOrEqual(0)
  })

  test('375px: 説明の欄・カウンタ・エラーが横にはみ出さない(カウンタはヘルプの下に回る。区切りのない 1,001 文字でも)', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 375, height: 800 })
    await openCreate(page)
    const description = page.getByLabel('説明', { exact: true })
    // 空の欄でも 3 行分の高さを確保する(幅 600px 未満は 96px 以上。sources v0.2 2.7)
    const emptyField = await page.locator('.source-form__description .v-field').boundingBox()
    expect(emptyField?.height).toBeGreaterThanOrEqual(96)

    await description.fill('a'.repeat(1001))
    await description.blur()

    await expect(page.locator('#source-form-description-error')).toBeVisible()
    const field = await description.boundingBox()
    const counter = await page.getByTestId('source-form-description-counter').boundingBox()
    const viewportWidth = page.viewportSize()?.width ?? 0
    expect(field?.height).toBeGreaterThanOrEqual(44)
    expect((field?.x ?? 0) + (field?.width ?? 0)).toBeLessThanOrEqual(viewportWidth)
    expect((counter?.x ?? 0) + (counter?.width ?? 0)).toBeLessThanOrEqual(viewportWidth)
    await expectNoHorizontalOverflow(page, 'S3(説明が長い)')
  })
})

test.describe('S4 データソース編集', () => {
  test('S2 の「編集」から開く。現在の設定でフォームを初期化し、識別子・種別は読み取り専用、反映の注意を出す', async ({
    page,
  }) => {
    await mockApi(page, {
      'GET /meta': jsonResponse(meta.noDashboards()),
      [DETAIL]: jsonResponse(sourceDetails.normal()),
    })
    await page.goto('sources/demo-handbook')
    await page.getByRole('button', { name: '編集' }).click()

    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook\/edit$/)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(
      'データソースを編集demo-handbook',
    )
    await expect(page.getByLabel('識別子(source_id)')).toHaveAttribute('readonly', '')
    await expect(page.getByLabel('識別子(source_id)')).toHaveValue('demo-handbook')
    await expect(rootInput(page)).toHaveValue('/data/handbook')
    await expect(page.getByLabel('cron 式')).toHaveValue('0 3 * * *')
    await expect(page.getByLabel('TTL')).toHaveValue('30')
    await expect(page.getByTestId('s4-state-reflection-note')).toContainText(
      '保存した設定は、次に開始するジョブから使われます',
    )
  })

  test('S1 の行の操作(⋮)の「編集」から開く', async ({ page }) => {
    await mockApi(page, {
      'GET /meta': jsonResponse(meta.noDashboards()),
      'GET /sources': jsonResponse(sourceList.normal()),
      [DETAIL]: jsonResponse(sourceDetails.normal()),
    })
    await page.goto('sources')
    await page.getByRole('button', { name: 'その他の操作(demo-handbook)' }).click()
    await menuItem(page, '編集').click()

    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook\/edit$/)
    await expect(page.getByTestId('s4-form')).toBeVisible()
  })

  test('現在の設定を取得できないときは、フォームを出さない(再試行で取得できればフォームを出す)', async ({
    page,
  }) => {
    const api = await openEdit(page, {
      // 読み取りは 1 回だけ再試行する(E 5.4)ので、2 回続けて失敗させてエラーブロックにする
      [DETAIL]: [
        apiErrorResponse(503, 'unavailable', { retryable: true }),
        apiErrorResponse(503, 'unavailable', { retryable: true }),
        jsonResponse(sourceDetails.normal()),
      ],
    })

    const block = page.getByTestId('s4-state-error')
    await expect(block).toContainText('現在の設定を取得できません')
    await expect(page.getByTestId('s4-form')).toHaveCount(0)
    await expect(page.locator('input')).toHaveCount(0)

    await block.getByRole('button', { name: '再試行' }).click()

    await expect(page.getByTestId('s4-form')).toBeVisible()
    await expect(rootInput(page)).toHaveValue('/data/handbook')
    expect(api.callCount(DETAIL)).toBe(3)
  })

  test('404 のときは「見つかりません」で、フォームを出さない', async ({ page }) => {
    await openEdit(page, { [DETAIL]: apiErrorResponse(404, 'source_config_not_found') })

    await expect(page.getByTestId('s4-state-notfound')).toContainText(
      'データソースが見つかりません',
    )
    await expect(page.getByTestId('s4-form')).toHaveCount(0)
  })

  test('保存は全置換の本文(source_id・connector_type を含めない)。成功で S2 へ移動し、スナックバーで知らせる', async ({
    page,
  }) => {
    const api = await openEdit(page)
    await page.getByLabel('削除の割合しきい値').fill('25')

    await page.getByRole('button', { name: '保存', exact: true }).click()

    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    await expect(snackbar(page)).toContainText('設定を保存しました')
    expect(api.requests.find((request) => request.method === 'PUT')?.bodyJson).toEqual({
      description: null,
      connector_config: {
        root: '/data/handbook',
        include_patterns: [],
        exclude_patterns: [],
        follow_symlinks: false,
        include_hidden: false,
      },
      ttl_days: 30,
      ratio_threshold_percent: 25,
      min_delete_count: 10,
      schedule_cron: '0 3 * * *',
    })
  })

  test('保存の結果不明(通信断・Nginx の HTML の 502)は、入力を残し、確認と「もう一度保存」を出す。EP-02 は取り直さない', async ({
    page,
  }) => {
    const api = await openEdit(page, {
      [UPDATE]: [
        networkErrorResponse(),
        nginxHtmlResponse(502),
        jsonResponse(savedSettings.updated()),
      ],
    })
    await rootInput(page).fill('/data/edited')
    await page.getByRole('button', { name: '保存', exact: true }).click()

    const alert = page.getByTestId('source-form-alert-outcome-unknown')
    await expect(alert).toContainText('操作が実行されたか確認できません')
    await expect(alert.getByRole('link', { name: 'データソースの詳細で確認' })).toBeVisible()
    await expect(rootInput(page)).toHaveValue('/data/edited')

    await alert.getByRole('button', { name: 'もう一度保存' }).click()
    // 2 回目も結果不明(Nginx の HTML)。入力は残ったまま
    await expect(page.getByTestId('source-form-alert-outcome-unknown')).toBeVisible()
    await expect(rootInput(page)).toHaveValue('/data/edited')
    expect(api.callCount(DETAIL)).toBe(1)

    await page.getByRole('button', { name: 'もう一度保存' }).click()
    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    const bodies = api.requests.filter((request) => request.method === 'PUT').map((r) => r.bodyJson)
    expect(bodies).toHaveLength(3)
    expect(bodies[2]).toEqual(bodies[0])
    expect((bodies[0] as { connector_config: { root: string } }).connector_config.root).toBe(
      '/data/edited',
    )
  })

  test('保存されている cron 式が読めないときは、cron 式の入力か「手動実行のみにする」を選ぶまで保存できない', async ({
    page,
  }) => {
    const api = await openEdit(page, {
      [DETAIL]: jsonResponse(
        sourceDetail({ schedule_cron: null, unavailable: { schedule_cron: 'malformed' } }),
      ),
    })
    await expect(page.getByTestId('source-form-unreadable')).toContainText('cron 式')

    await page.getByRole('button', { name: '保存', exact: true }).click()
    await expect(page.locator('#source-form-schedule-cron-error')).toContainText(
      '「手動実行のみにする」を選んでください',
    )
    await expect(page.getByTestId('s4-error-summary')).toContainText('(1 件)')
    expect(api.callCount(UPDATE)).toBe(0)

    await page.getByRole('button', { name: '手動実行のみにする' }).click()
    await expect(page.getByLabel('cron 式')).toBeFocused()
    await expect(page.locator('#source-form-schedule-cron-error')).toHaveCount(0)
    await page.getByRole('button', { name: '保存', exact: true }).click()

    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    const body = api.requests.find((request) => request.method === 'PUT')?.bodyJson as {
      schedule_cron: unknown
    }
    expect(body.schedule_cron).toBeNull()
  })

  test('保存されている値を読めない項目(TTL・最小件数): 空欄・必須にして警告を出し、既定値を補わず、直すまで保存できない', async ({
    page,
  }) => {
    const api = await openEdit(page, { [DETAIL]: jsonResponse(sourceDetails.malformedSettings()) })

    await expect(page.getByTestId('source-form-unreadable')).toContainText(
      '保存されている値を読めない項目があります',
    )
    await expect(page.getByTestId('source-form-unreadable')).toContainText('TTL・最小件数')
    await expect(page.getByLabel('TTL')).toHaveValue('')
    await expect(page.getByLabel('最小件数')).toHaveValue('')
    await expect(page.getByLabel('削除の割合しきい値')).toHaveValue('20')

    await page.getByRole('button', { name: '保存', exact: true }).click()

    await expect(page.getByTestId('s4-error-summary')).toContainText('(2 件)')
    expect(api.callCount(UPDATE)).toBe(0)
  })

  test('説明: 保存されている説明で始め、変えて保存すると全置換の本文に新しい説明を載せる。空にして保存すると null(未設定)', async ({
    page,
  }) => {
    const api = await openEdit(page, {
      [DETAIL]: jsonResponse(sourceDetails.withDescription()),
    })
    const description = page.getByLabel('説明', { exact: true })
    await expect(description).toHaveValue(
      '全社員向けの社内規程集。\n\n人事・総務・経理の規程を収録',
    )
    await expect(page.getByTestId('source-form-description-counter')).toHaveText('28 / 1,000 文字')
    await expect(page.getByTestId('source-form-unreadable')).toHaveCount(0)

    await description.fill('\n 更新した説明 \n')
    await page.getByRole('button', { name: '保存', exact: true }).click()
    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    expect(api.requests.find((request) => request.method === 'PUT')?.bodyJson).toHaveProperty(
      'description',
      '更新した説明',
    )

    await page.goBack()
    await description.fill('')
    await page.getByRole('button', { name: '保存', exact: true }).click()
    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    const bodies = api.requests.filter((request) => request.method === 'PUT')
    expect(bodies).toHaveLength(2)
    expect(bodies[1]?.bodyJson).toHaveProperty('description', null)
  })

  test('保存されている説明が読めない: 空の欄で始め、警告(説明の段落だけ)と欄の下の注意を出す。空のまま保存でき、null を送る', async ({
    page,
  }) => {
    const api = await openEdit(page, {
      [DETAIL]: jsonResponse(sourceDetails.malformedDescription()),
    })

    await expect(page.getByLabel('説明', { exact: true })).toHaveValue('')
    const warning = page.getByTestId('source-form-unreadable')
    await expect(warning).toContainText('保存されている値を読めない項目があります')
    await expect(warning).toContainText(
      '説明は、保存されている内容を読めないため、入力欄を空にしています。入力せずに保存すると、保存されている値が消え、説明は未設定になります。',
    )
    await expect(warning).not.toContainText('値を入力するまで')
    await expect(page.getByTestId('source-form-description-unreadable')).toHaveText(
      '保存されている説明を読めないため、空にしています。入力せずに保存すると未設定になります。',
    )

    await page.getByRole('button', { name: '保存', exact: true }).click()

    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    expect(api.requests.find((request) => request.method === 'PUT')?.bodyJson).toHaveProperty(
      'description',
      null,
    )
  })

  test('小数第 3 位以下のしきい値: 丸めた値を入れ、元の値と「丸めて保存されます」を注意に出す', async ({
    page,
  }) => {
    await openEdit(page, { [DETAIL]: jsonResponse(sourceDetails.thresholdWithManyDecimals()) })

    await expect(page.getByLabel('削除の割合しきい値')).toHaveValue('12.35')
    await expect(page.getByTestId('source-form-rounded-notice')).toContainText('12.345 %')
    await expect(page.getByTestId('source-form-rounded-notice')).toContainText(
      '12.35 % に丸めて保存されます',
    )
  })

  test('TTL が日で割り切れない: 秒のまま編集できる(日に丸めない)。その旨を注意に出す', async ({
    page,
  }) => {
    await openEdit(page, { [DETAIL]: jsonResponse(sourceDetails.ttlNotInWholeDays()) })

    await expect(page.getByTestId('source-form-ttl-seconds-note')).toContainText(
      '日で割り切れないため、秒で表示しています',
    )
    await expect(page.getByLabel('TTL')).toHaveValue('90061')
  })

  test('結果不明のあとに入力を変えると「もう一度保存」は無効になる(画面と違う内容を再送しない)。通常の保存で新しい内容を送る', async ({
    page,
  }) => {
    const api = await openEdit(page, {
      [UPDATE]: [networkErrorResponse(), jsonResponse(savedSettings.updated())],
    })
    await page.getByRole('button', { name: '保存', exact: true }).click()
    const resend = page.getByRole('button', { name: 'もう一度保存' })
    await expect(resend).toBeEnabled()

    await page.getByLabel('TTL').fill('60')

    await expect(resend).toBeDisabled()
    await expect(page.getByTestId('source-form-resend-reason')).toContainText(
      '通常の「保存」ボタンで送ってください',
    )
    await page.getByRole('button', { name: '保存', exact: true }).click()

    await expect(page).toHaveURL(/\/admin\/sources\/demo-handbook$/)
    const bodies = api.requests.filter((request) => request.method === 'PUT').map((r) => r.bodyJson)
    expect((bodies[1] as { ttl_days: number }).ttl_days).toBe(60)
  })

  test('保存が 409 source_deleting: 編集不可(削除中)に切り替える。入力は残し、EP-02 は取り直さない', async ({
    page,
  }) => {
    const api = await openEdit(page, { [UPDATE]: apiErrorResponse(409, 'source_deleting') })
    await rootInput(page).fill('/data/edited')

    await page.getByRole('button', { name: '保存', exact: true }).click()

    await expect(page.getByTestId('s4-state-deleting')).toContainText(
      'このデータソースは削除中のため、編集できません',
    )
    await expect(rootInput(page)).toHaveValue('/data/edited')
    await expect(rootInput(page)).toBeDisabled()
    // 編集不可に切り替わったことを、削除中のアラートへのフォーカスで知らせる
    await expect(page.getByTestId('s4-state-deleting').locator('..')).toBeFocused()
    await expect(page.getByRole('button', { name: '保存', exact: true })).toBeDisabled()
    await expect(page.getByRole('link', { name: '詳細へ戻る' })).toBeVisible()
    expect(api.callCount(DETAIL)).toBe(1)
  })

  test('保存が 404: 「見つかりません」に切り替えず、上部アラート。入力は残し、EP-02 は取り直さない', async ({
    page,
  }) => {
    const api = await openEdit(page, { [UPDATE]: apiErrorResponse(404, 'source_config_not_found') })
    await rootInput(page).fill('/data/edited')

    await page.getByRole('button', { name: '保存', exact: true }).click()

    await expect(page.getByTestId('source-form-alert-not-found')).toContainText(
      'データソースが見つかりません',
    )
    await expect(page.getByTestId('s4-state-notfound')).toHaveCount(0)
    await expect(rootInput(page)).toHaveValue('/data/edited')
    expect(api.callCount(DETAIL)).toBe(1)
  })

  test('取得設定の初期の開閉: 既定と違う値があれば開く。エラー要約のリンクは、閉じている折りたたみを開いて行にフォーカスする', async ({
    page,
  }) => {
    await openEdit(page, {
      [DETAIL]: jsonResponse(
        sourceDetail({
          connector_config: { ...FILE_SYSTEM_CONFIG, exclude_patterns: ['**/*.draft.md', '/bad'] },
        }),
      ),
    })
    const toggle = page.getByRole('button', { name: /詳細な取得設定/ })
    await expect(toggle).toHaveAttribute('aria-expanded', 'true')
    await expect(toggle).toContainText('除外パターン 2 件')

    // 閉じてから保存する: エラー要約(1 件)のリンクが、開いてから行にフォーカスする
    await toggle.click()
    await expect(toggle).toHaveAttribute('aria-expanded', 'false')
    await page.getByRole('button', { name: '保存', exact: true }).click()
    await expect(toggle).toHaveAttribute('aria-expanded', 'true')
    await toggle.click()
    await expect(toggle).toHaveAttribute('aria-expanded', 'false')

    await page.getByTestId('s4-error-summary').getByRole('link').click()

    await expect(toggle).toHaveAttribute('aria-expanded', 'true')
    await expect(page.locator('#source-form-exclude-patterns-1')).toBeFocused()
  })
})
