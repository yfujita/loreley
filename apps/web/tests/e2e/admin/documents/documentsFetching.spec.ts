// X1 文書の確認の「取得の仕方」の E2E(API はモック。E 5.6・documents 5・9 章。0018・0019 の申し送り)。
// - テスト S-2(FARC-U-2): 表の `@update:options` の初期発火で二重に取得しない。初期表示・条件つきの初期表示・
//   ソート・ページ変更・サイズ変更・タブ切替・データソース変更・履歴の戻るで、操作 1 回につき取得は 1 回
// - テスト S-3: 自動更新はしない(`page.clock` で時計を進めても、フォーカス・可視化・再接続でも再取得しない)
// - N-3: 768px で 4 つのタブが 1 行に収まる(実測に基づく)
// - 0019 Suggestion-1: 404 の後に別タブのキャッシュが残る(修正済み: 404 でそのデータソースの表示していないキャッシュを破棄する)
import type { Page } from '@playwright/test'

import { apiErrorResponse, jsonResponse } from '../../../support/admin/apiErrors'
import { documentsByTab } from '../../../support/admin/documentsByTab'
import { E2E_BASE_URL } from '../../../support/shared/e2eServer'
import { expect, test } from '../../../support/shared/e2eTest'
import { manyDocuments } from '../../../support/admin/fixtures/documents'
import { meta } from '../../../support/admin/fixtures/meta'
import { sourceDetails, sourceList } from '../../../support/admin/fixtures/sources'
import {
  mockApi,
  type ApiRouteKey,
  type MockApi,
  type MockApiTable,
  type MockedRequest,
} from '../../../support/admin/mockApi'

const DOCS: ApiRouteKey = 'GET /sources/demo-handbook/documents'

/** タブごとの既定の応答(EP-11)。件数が多いスキップは、ページングできる 240 件。 */
const byTab = (request: MockedRequest) => documentsByTab(request, manyDocuments('skipped', 25, 240))

/** ページごとの、取得中(要求を出して、応答がまだ終わっていない)の文書の取得の数。`openDocuments` が購読を始める。 */
const inFlightDocumentRequests = new WeakMap<Page, () => number>()

const isDocumentsUrl = (url: string) => new URL(url).pathname.endsWith('/documents')

/** X1 を開き、最初の表が描画されるまで待つ(描画前に操作へ進まない)。 */
async function openDocuments(
  page: Page,
  options: { path?: string; overrides?: MockApiTable } = {},
): Promise<MockApi> {
  let inFlight = 0
  page.on('request', (request) => {
    if (isDocumentsUrl(request.url())) inFlight += 1
  })
  const done = (request: { url(): string }) => {
    if (isDocumentsUrl(request.url())) inFlight -= 1
  }
  page.on('requestfinished', done)
  page.on('requestfailed', done)
  inFlightDocumentRequests.set(page, () => inFlight)

  const api = await mockApi(page, {
    'GET /meta': jsonResponse(meta.noDashboards()),
    'GET /sources': jsonResponse(sourceList.normal()),
    [DOCS]: byTab,
    ...options.overrides,
  })
  await page.goto(options.path ?? 'documents?source=demo-handbook')
  await expect(page.getByTestId(/^x1-table-/).first()).toBeVisible()
  return api
}

const tab = (page: Page, name: RegExp | string) => page.getByRole('tab', { name })
const documentRequests = (api: MockApi) => api.requests.filter((r) => r.path.endsWith('/documents'))
const lastQuery = (api: MockApi) =>
  Object.fromEntries(documentRequests(api).at(-1)?.searchParams ?? [])

/**
 * 文書の取得が `expected` 回で落ち着き、その後も増えない。固定の待ち時間は使わない。
 * 1. 取得が `expected` 回に達し、取得中の要求がなくなるまで待つ(超えたら、この待ちは時間切れで失敗する)
 * 2. 描画のフレームを `SETTLE_FRAMES` 回進める(約 0.5 秒。応答を処理した後に、遅れて積まれる重複の取得を拾う)
 * 3. 取得の数が増えていないことを確かめる
 * `networkidle` は、読み込み(ナビゲーション)の完了を見る状態で、SPA の画面内の取得には効かないので使わない。
 */
const SETTLE_FRAMES = 30
async function expectFetchCountSettled(page: Page, api: MockApi, expected: number) {
  const inFlight = inFlightDocumentRequests.get(page)
  if (inFlight === undefined) throw new Error('openDocuments を先に呼んでください')

  await expect
    .poll(() => ({ count: documentRequests(api).length, inFlight: inFlight() }), {
      message: `文書の取得は ${expected} 回で落ち着く`,
    })
    .toEqual({ count: expected, inFlight: 0 })
  await page.evaluate(async (frames) => {
    for (let i = 0; i < frames; i++) {
      await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()))
    }
  }, SETTLE_FRAMES)
  expect(documentRequests(api).length, `落ち着いた後の取得の数`).toBe(expected)
  expect(inFlight()).toBe(0)
}

test.describe('X1: 二重取得しない(テスト S-2。FARC-U-2・E 5.6)', () => {
  test('初期表示: 取得は 1 回', async ({ page }) => {
    const api = await openDocuments(page)
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()

    await expectFetchCountSettled(page, api, 1)
    expect(lastQuery(api)).toEqual({ tab: 'skipped', page: '1', items_per_page: '25' })
  })

  test('URL に条件がある初期表示(タブ・ページ・件数・ソート): 取得は 1 回で、条件どおりに要求する', async ({
    page,
  }) => {
    const api = await openDocuments(page, {
      path: 'documents?source=demo-handbook&tab=oversize&page=2&size=50&sort=last_detected_at',
      overrides: { [DOCS]: () => jsonResponse(manyDocuments('oversize', 50, 120)) },
    })
    await expect(page.getByTestId('x1-table-oversize')).toBeVisible()

    await expectFetchCountSettled(page, api, 1)
    expect(lastQuery(api)).toEqual({
      tab: 'oversize',
      page: '2',
      items_per_page: '50',
      sort: 'last_detected_at',
    })
  })

  test('ソート: 見出しを押すたびに 1 回ずつ(昇順 → 降順)', async ({ page }) => {
    const api = await openDocuments(page)
    await expectFetchCountSettled(page, api, 1)
    const header = page.getByRole('columnheader', { name: /初回 \/ 直近/ })

    await header.click()
    await expect(header).toHaveAttribute('aria-sort', 'ascending')
    await expectFetchCountSettled(page, api, 2)
    expect(lastQuery(api)).toMatchObject({ sort: 'last_skipped_at' })

    await header.click()
    await expect(header).toHaveAttribute('aria-sort', 'descending')
    await expectFetchCountSettled(page, api, 3)
    expect(lastQuery(api)).not.toHaveProperty('sort')
  })

  test('ページ変更: 押すたびに 1 回ずつ(次へ → 前へ)', async ({ page }) => {
    const api = await openDocuments(page)
    await expectFetchCountSettled(page, api, 1)

    await page.getByRole('button', { name: '次のページ' }).click()
    await expect(page.getByText('26–50 / 240 件')).toBeVisible()
    await expectFetchCountSettled(page, api, 2)
    expect(lastQuery(api)).toMatchObject({ page: '2' })

    await page.getByRole('button', { name: '前のページ' }).click()
    await expect(page.getByText('1–25 / 240 件')).toBeVisible()
    await expectFetchCountSettled(page, api, 3)
    expect(lastQuery(api)).toMatchObject({ page: '1' })
  })

  test('件数の変更: 2 ページ目で件数を変えると 1 ページ目に戻り、取得は 1 回だけ(ページとサイズの二重の更新をしない)', async ({
    page,
  }) => {
    const api = await openDocuments(page)
    await page.getByRole('button', { name: '次のページ' }).click()
    await expectFetchCountSettled(page, api, 2)

    await page.locator('.v-data-table-footer__items-per-page .v-field').click()
    await page.getByRole('option', { name: '50', exact: true }).click()

    await expect(page.getByText('1–50 / 240 件')).toBeVisible()
    await expectFetchCountSettled(page, api, 3)
    expect(lastQuery(api)).toMatchObject({ page: '1', items_per_page: '50' })
  })

  test('タブ切替: 切り替えるたびに 1 回ずつ。ソートと 2 ページ目の条件は、切り替えで解除して 1 回で取る', async ({
    page,
  }) => {
    const api = await openDocuments(page, {
      path: 'documents?source=demo-handbook&page=2&sort=last_skipped_at',
    })
    await expectFetchCountSettled(page, api, 1)

    await tab(page, /^抽出失敗/).click()
    await expect(page.getByTestId('x1-table-extract-failed')).toBeVisible()
    await expectFetchCountSettled(page, api, 2)
    expect(lastQuery(api)).toEqual({ tab: 'extract_failed', page: '1', items_per_page: '25' })

    await tab(page, /^原本サイズ超過/).click()
    await expect(page.getByTestId('x1-table-oversize')).toBeVisible()
    await expectFetchCountSettled(page, api, 3)

    await tab(page, /^要約未生成/).click()
    await expect(page.getByTestId('x1-table-summary-pending')).toBeVisible()
    await expectFetchCountSettled(page, api, 4)
  })

  test('履歴の戻る: 戻るたびに 1 回ずつ', async ({ page }) => {
    const api = await openDocuments(page)
    await tab(page, /^抽出失敗/).click()
    await expect(page.getByTestId('x1-table-extract-failed')).toBeVisible()
    await expectFetchCountSettled(page, api, 2)

    await page.goBack()
    await expect(page.getByTestId('x1-table-skipped')).toBeVisible()
    await expectFetchCountSettled(page, api, 3)
  })

  test('データソースの変更: 1 回だけ取る(新しいデータソースへ)', async ({ page }) => {
    const api = await openDocuments(page)
    await expectFetchCountSettled(page, api, 1)
    api.respond('GET /sources/demo-wiki/documents', byTab)

    await page.locator('.filter-bar .v-field').click()
    await page.getByRole('option', { name: 'demo-wiki', exact: true }).click()

    await expect(page).toHaveURL(/source=demo-wiki/)
    // 最初のデータソースに 1 回、新しいデータソースに 1 回(合計 2 回)
    await expectFetchCountSettled(page, api, 2)
    expect(documentRequests(api).map((r) => r.path)).toEqual([
      '/sources/demo-handbook/documents',
      '/sources/demo-wiki/documents',
    ])
  })
})

test.describe('X1: 自動更新はしない(テスト S-3。documents 9 章・FARC-U-8)', () => {
  test('時計を進めても(30 秒・10 分)、フォーカス・可視化・再接続のイベントでも、再取得しない。「更新」だけが再取得する', async ({
    page,
  }) => {
    await page.clock.install({ time: new Date('2026-11-27T01:00:00Z') })
    const api = await openDocuments(page)
    await expectFetchCountSettled(page, api, 1)
    expect(api.callCount('GET /sources')).toBe(1)
    expect(api.callCount('GET /meta')).toBe(1)

    // D1(30 秒)・J2(10 秒)のポーリング間隔と、キャッシュの保持期間(5 分)を超えて進める。
    // 再接続は、ブラウザのオフライン → オンライン(`online` イベントが実際に飛ぶ)で再現する(`refetchOnReconnect: false`)
    for (const ms of [31_000, 120_000, 600_000]) {
      await page.clock.fastForward(ms)
      await page.evaluate(() => {
        window.dispatchEvent(new Event('focus'))
        document.dispatchEvent(new Event('visibilitychange'))
      })
      await page.context().setOffline(true)
      await page.context().setOffline(false)
      await expectFetchCountSettled(page, api, 1)
    }
    expect(api.callCount('GET /sources')).toBe(1)
    expect(api.callCount('GET /meta')).toBe(1)

    await page.getByRole('button', { name: '更新', exact: true }).click()
    await expectFetchCountSettled(page, api, 2)
  })
})

test.describe('X1: タブは 768px で 1 行に収まる(N-3。実測に基づく)', () => {
  // 件数の文字列が描画されてから測る(件数が入る前の幅で測らない)
  const COUNTS_CASES: ReadonlyArray<[string, MockApiTable, string]> = [
    ['通常の件数', {}, '2'],
    [
      '件数が大きい(各 25,000 件)',
      {
        [DOCS]: () =>
          jsonResponse({
            ...manyDocuments('skipped', 25, 25_000),
            tab_counts: {
              skipped: 25_000,
              extract_failed: 25_000,
              oversize: 25_000,
              summary_pending: 25_000,
            },
          }),
      },
      '25,000',
    ],
  ]

  for (const [name, overrides, countText] of COUNTS_CASES) {
    test(`768px・${name}: 4 つのタブは同じ行(上端が同じ)で、タブの列は横にあふれない`, async ({
      page,
    }) => {
      await page.setViewportSize({ width: 768, height: 900 })
      await openDocuments(page, { overrides })

      const tabs = page.getByRole('tab')
      await expect(tabs).toHaveCount(4)
      await expect(tab(page, /^スキップ/)).toContainText(countText)
      if (countText === '25,000') {
        for (const name of [/^抽出失敗/, /^原本サイズ超過/, /^要約未生成/]) {
          await expect(tab(page, name)).toContainText(countText)
        }
      }
      const tops = await tabs.evaluateAll((elements) =>
        elements.map((element) => Math.round(element.getBoundingClientRect().top)),
      )
      expect(new Set(tops).size, `タブの上端 ${tops.join(', ')}`).toBe(1)

      const tablist = page.getByRole('tablist')
      const overflow = await tablist.evaluate((element) => ({
        scrollWidth: element.scrollWidth,
        clientWidth: element.clientWidth,
        right: element.getBoundingClientRect().right,
      }))
      expect(overflow.scrollWidth).toBeLessThanOrEqual(overflow.clientWidth)
      const lastRight = await tabs
        .last()
        .evaluate((element) => element.getBoundingClientRect().right)
      expect(lastRight).toBeLessThanOrEqual(overflow.right)
    })
  }
})

test.describe('X1: 404 の後のキャッシュ(0019 6 章 Suggestion-1)', () => {
  // 0019 6 章 Suggestion-1(2026-11-30 に再現。修正済み): データソースが 404(`source_config_not_found`)になった後も、
  // 同じ source のほかのタブ・ページの Query キャッシュ(key は ['documents', sourceId, 条件])が残り、履歴を戻って
  // 別タブ(A)を開くと、A の再取得が終わるまで、古い表・タブの件数が出ていた。
  // 修正: `notfound` になったら、そのデータソースの、表示していないキャッシュを破棄する(`discardSourceQueries`。
  // queries/invalidation.ts)。表示中(`notfound` を出している側)は破棄しない。
  test('B(タブ)で 404 になった後、履歴を戻って A(別のタブ)を開いても、A の再取得が終わるまで古い表・件数を出さない', async ({
    page,
  }) => {
    let gone = false
    let releaseTabA: () => void = () => {}
    const tabAHeld = new Promise<void>((resolve) => {
      releaseTabA = resolve
    })
    const api = await openDocuments(page, {
      overrides: {
        [DOCS]: async (request) => {
          if (!gone) return byTab(request)
          // 404 になった後は、どのタブも 404。A は応答を保留して、再取得の最中を観察する
          if (request.searchParams.get('tab') === 'skipped') await tabAHeld
          return apiErrorResponse(404, 'source_config_not_found')
        },
      },
    })
    await tab(page, /^抽出失敗/).click() // A(スキップ)→ B(抽出失敗)
    await expect(page.getByTestId('x1-table-extract-failed')).toBeVisible()

    gone = true
    await page.getByRole('button', { name: '更新', exact: true }).click() // B の再取得が 404
    await expect(page.getByTestId('x1-state-notfound')).toBeVisible()

    await page.goBack() // A へ戻る
    const requestsToA = () =>
      documentRequests(api).filter((r) => r.searchParams.get('tab') === 'skipped')
    await expect.poll(() => requestsToA().length).toBe(2)

    // A の再取得が返るまでの間、データソースが無くなったことが分かっているのに、古い表・件数が見える
    // (タブ自体は、スケルトンつきで出ていてよい。古い件数の数字だけを出さない)
    await expect(page.getByTestId('x1-table-skipped')).toHaveCount(0)
    await expect(page.getByRole('tab').filter({ hasText: /\d/ })).toHaveCount(0)
    releaseTabA()
    await expect(page.getByTestId('x1-state-notfound')).toBeVisible()
  })

  test('X1 で 404 になった後、S2 へ移動しても、キャッシュされた古い詳細を再取得の完了まで出さない(同じ ID の S2 のキャッシュも破棄)', async ({
    page,
  }) => {
    let gone = false
    let releaseDetail: () => void = () => {}
    const detailHeld = new Promise<void>((resolve) => {
      releaseDetail = resolve
    })
    const api = await mockApi(page, {
      'GET /meta': jsonResponse(meta.noDashboards()),
      'GET /sources': jsonResponse(sourceList.normal()),
      'GET /sources/demo-handbook': async () => {
        if (!gone) return jsonResponse(sourceDetails.normal())
        // 404 になった後の S2 の再取得は保留して、その間の表示を見る
        await detailHeld
        return apiErrorResponse(404, 'source_config_not_found')
      },
      [DOCS]: (request) =>
        gone ? apiErrorResponse(404, 'source_config_not_found') : byTab(request),
    })
    const nav = (name: string) =>
      page
        .getByRole('navigation', { name: 'メインメニュー' })
        .getByRole('link', { name, exact: true })

    // S2(詳細を取得してキャッシュに入れる)→ X1(アプリ内の遷移)で 404
    await page.goto('sources/demo-handbook')
    await expect(page.getByTestId('s2-settings-card')).toBeVisible()
    gone = true
    await nav('文書の確認').click()
    await page.locator('.filter-bar .v-field').click()
    await page.getByRole('option', { name: 'demo-handbook', exact: true }).click()
    await expect(page.getByTestId('x1-state-notfound')).toBeVisible()

    // データソース一覧 → S2。S2 の再取得が返るまで、古い詳細(設定値のカード)を出さない
    await nav('データソース').click()
    await page
      .getByTestId('s1-row-demo-handbook')
      .getByRole('link', { name: 'demo-handbook' })
      .click()
    await expect.poll(() => api.callCount('GET /sources/demo-handbook')).toBe(2)
    await expect(page.getByTestId('s2-settings-card')).toHaveCount(0)

    releaseDetail()
    await expect(page.getByTestId('s2-state-notfound')).toBeVisible()
  })

  // 同じタブ内(同じ scope)のページ・並べ替えの移動では、`placeholderData` が前回のクエリのデータを引き継ぐ。
  // 前回のクエリが 404 になっていた(P2 は表示中なので破棄されず、`state.data` は古い成功データのまま)とき、
  // 戻った先(新規のクエリ)に、その古いデータが仮表示されてはならない(PR #32 I-1)。
  for (const [name, move] of [
    [
      '同じタブのページ 2 で 404 → 戻るでページ 1',
      async (page: Page) => {
        await page.getByRole('button', { name: '次のページ' }).click()
        await expect(page.getByText('26–50 / 240 件')).toBeVisible()
      },
    ],
    [
      '同じタブで並べ替えを変えた先で 404 → 戻るで元の並び',
      async (page: Page) => {
        const header = page.getByRole('columnheader', { name: /初回 \/ 直近/ })
        await header.click()
        await expect(header).toHaveAttribute('aria-sort', 'ascending')
      },
    ],
  ] as const) {
    test(`${name}: 取得が返るまで、古い表・件数・登録文書数を出さない`, async ({ page }) => {
      let gone = false
      let releaseBack: () => void = () => {}
      const backHeld = new Promise<void>((resolve) => {
        releaseBack = resolve
      })
      const initialQuery = (request: MockedRequest) =>
        request.searchParams.get('page') === '1' && !request.searchParams.has('sort')
      const api = await openDocuments(page, {
        overrides: {
          [DOCS]: async (request) => {
            if (!gone) return byTab(request)
            // 404 になった後は、どれも 404。戻り先(初期の条件)は保留して、再取得の最中を観察する
            if (initialQuery(request)) await backHeld
            return apiErrorResponse(404, 'source_config_not_found')
          },
        },
      })
      await expect(page.getByText('1–25 / 240 件')).toBeVisible()

      await move(page) // 別のページ・並びへ(同じ scope)
      gone = true
      await page.getByRole('button', { name: '更新', exact: true }).click()
      await expect(page.getByTestId('x1-state-notfound')).toBeVisible()

      await page.goBack() // 初期の条件へ戻る(そのキャッシュは、404 のとき破棄済み)
      await expect.poll(() => documentRequests(api).filter((r) => initialQuery(r)).length).toBe(2)

      await expect(page.getByTestId('x1-table-skipped')).toHaveCount(0)
      await expect(page.getByRole('tab').filter({ hasText: /\d/ })).toHaveCount(0)
      await expect(page.getByTestId('x1-card')).not.toContainText('1,284')
      releaseBack()
      await expect(page.getByTestId('x1-state-notfound')).toBeVisible()
    })
  }

  // 404 になったページ(P2。表示中なので破棄されず、古い成功データを持った error のまま残る)のキャッシュが残ったまま、
  // 別の画面を経由して X1 のそのページへ戻ると(再マウント)、最初から「見つかりません」になる。その状態で
  // ページ 1(未取得)へ移ると、取得が終わるまでの間に、古い件数(タブ・登録文書数)を出してはならない(PR #32 I-2)。
  test('404 のページへ別画面を経由して戻る(再マウント)→ ページ 1 へ移る: 取得が返るまで、古い件数・登録文書数を出さない', async ({
    page,
  }) => {
    let gone = false
    let releasePage1: () => void = () => {}
    const page1Held = new Promise<void>((resolve) => {
      releasePage1 = resolve
    })
    const api = await openDocuments(page, {
      overrides: {
        [DOCS]: async (request) => {
          if (!gone) return byTab(request)
          // 404 になった後は、どれも 404。ページ 1(最後に移る先)は保留して、取得の最中を観察する
          if (request.searchParams.get('page') === '1') await page1Held
          return apiErrorResponse(404, 'source_config_not_found')
        },
      },
    })
    await page.getByRole('button', { name: '次のページ' }).click()
    await expect(page.getByText('26–50 / 240 件')).toBeVisible()

    gone = true
    await page.getByRole('button', { name: '更新', exact: true }).click() // ページ 2 が 404
    await expect(page.getByTestId('x1-state-notfound')).toBeVisible()

    // 別の画面(S1)を経由して、X1 のページ 2 へ戻る(再マウント。キャッシュの error が残る)
    await page
      .getByRole('navigation', { name: 'メインメニュー' })
      .getByRole('link', { name: 'データソース', exact: true })
      .click()
    await expect(page.getByTestId('s1-sources-table')).toBeVisible()
    await page.goBack()
    await expect(page.getByTestId('x1-state-notfound')).toBeVisible()

    // ページ 1 へ(アプリを再読み込みせずに URL だけ移す)。ページ 1 の応答は保留
    const page1Path = new URL('documents?source=demo-handbook', E2E_BASE_URL).pathname
    const before = documentRequests(api).filter((r) => r.searchParams.get('page') === '1').length
    await page.evaluate((path) => {
      history.pushState({}, '', `${path}?source=demo-handbook`)
      window.dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
    }, page1Path)
    await expect
      .poll(() => documentRequests(api).filter((r) => r.searchParams.get('page') === '1').length)
      .toBeGreaterThan(before)

    await expect(page.getByTestId('x1-table-skipped')).toHaveCount(0)
    await expect(page.getByRole('tab').filter({ hasText: /\d/ })).toHaveCount(0)
    await expect(page.getByTestId('x1-card')).not.toContainText('1,284')
    releasePage1()
    await expect(page.getByTestId('x1-state-notfound')).toBeVisible()
  })
})
