// 横断 E2E(API はモック。E 9.1・10.2・F 7.2): 画面ごとの spec が個別に確かめている性質を、全画面・全状態に広げて確かめる。
//
// - 同一オリジン以外への要求が 0 件(DS 3.1)
// - 幅 375・768・840・1024・1280px でページ全体の横スクロールがない。サイドバーは 840px を境に出し分ける(admin-view 8.4)
// - a11y の振る舞い: 並べ替えできる表の aria-sort とキーボード操作・遷移後の h1 へのフォーカス・ダイアログの閉じ込めと復帰(DS 8)
//
// 各画面の中身(文言・操作・状態の細部)は、画面ごとの spec が確かめる。ここは「全画面で成り立つ性質」だけを見る。
import type { Locator, Page } from '@playwright/test'

import { jsonResponse } from '../../../support/admin/apiErrors'
import { documentsByTab } from '../../../support/admin/documentsByTab'
import { E2E_BASE_URL, E2E_ORIGIN } from '../../../support/shared/e2eServer'
import { expect, test } from '../../../support/shared/e2eTest'
import { dashboard } from '../../../support/admin/fixtures/dashboard'
import { jobDetail, jobDetails, jobList } from '../../../support/admin/fixtures/jobs'
import { meta } from '../../../support/admin/fixtures/meta'
import { opensearch } from '../../../support/admin/fixtures/opensearch'
import { sourceDetails, sourceList } from '../../../support/admin/fixtures/sources'
import { userList } from '../../../support/admin/fixtures/users'
import { expectNoHorizontalOverflow } from '../../../support/shared/layout'
import { mockApi, type MockApiTable, type MockedRequest } from '../../../support/admin/mockApi'
import { apiFor, caseName, SCREEN_CASES, type ScreenCase } from '../../../support/admin/screenCases'

const WIDTHS = [375, 768, 840, 1024, 1280] as const
/** サイドバーが常時表示になる幅(DS 5.1・7。`mobileBreakpoint: 'md'`) */
const SIDEBAR_MIN_WIDTH = 840
const VIEWPORT_HEIGHT = 800

const sideNav = (page: Page) => page.getByRole('navigation', { name: 'メインメニュー' })
const menuButton = (page: Page) => page.getByRole('button', { name: 'メニューを開く' })
const h1 = (page: Page) => page.getByRole('heading', { level: 1 })

/** 一時表示(840px 未満)のサイドバーは、閉じている間は `inert` で画面の外へ退く。常時表示はメニューのボタンを持たない。 */
async function expectSidebarFor(page: Page, width: number, message: string) {
  if (width >= SIDEBAR_MIN_WIDTH) {
    await expect(sideNav(page), message).toBeVisible()
    await expect(menuButton(page), message).toHaveCount(0)
    return
  }
  await expect(menuButton(page), message).toBeVisible()
  await expect(sideNav(page), message).toHaveAttribute('inert', '')
  await expect(sideNav(page), message).not.toBeInViewport()
}

/** 画面のうち、状態の違う case を除いた先頭の case(各画面 1 つ)。 */
const FIRST_CASE_OF_EACH_SCREEN: readonly ScreenCase[] = SCREEN_CASES.filter(
  (screenCase, index) =>
    SCREEN_CASES.findIndex((other) => other.screen === screenCase.screen) === index,
)

test.describe('同一オリジン以外への要求は 0 件(DS 3.1・E 9.1)。全画面・全状態', () => {
  for (const screenCase of SCREEN_CASES) {
    test(caseName(screenCase), async ({ page }) => {
      const external: string[] = []
      let sameOriginCount = 0
      page.on('request', (request) => {
        const url = new URL(request.url())
        if (!url.protocol.startsWith('http')) return
        if (url.origin === E2E_ORIGIN) sameOriginCount += 1
        else external.push(request.url())
      })
      await mockApi(page, apiFor(screenCase))

      await page.goto(screenCase.path)
      await expect(screenCase.ready(page)).toBeVisible()

      // 数え損ないで通らないよう、リスナーが同一オリジンの要求を見ていることを確かめる
      expect(sameOriginCount).toBeGreaterThan(0)
      expect(external).toEqual([])
    })
  }
})

test.describe('幅ごとのページ全体の横スクロールとサイドバーの出し分け(admin-view 8.4)。全画面・全状態', () => {
  // 幅ごとに別のテストにして読み込み直す(その幅の初期表示から正しいことを見る。dev サーバーの読み込みは遅く、並列に走らせる)
  for (const screenCase of SCREEN_CASES) {
    for (const width of WIDTHS) {
      test(`${caseName(screenCase)}: ${width}px`, async ({ page }) => {
        await mockApi(page, apiFor(screenCase))
        await page.setViewportSize({ width, height: VIEWPORT_HEIGHT })

        await page.goto(screenCase.path)
        await expect(screenCase.ready(page)).toBeVisible()

        await expectSidebarFor(page, width, `${width}px`)
        await expectNoHorizontalOverflow(page, `${width}px`)
      })
    }
  }

  for (const screenCase of FIRST_CASE_OF_EACH_SCREEN) {
    test(`${screenCase.screen}: 840px の境(839 ↔ 840)でサイドバーが切り替わる。どちらも横スクロールなし`, async ({
      page,
    }) => {
      await mockApi(page, apiFor(screenCase))
      await page.setViewportSize({ width: 840, height: VIEWPORT_HEIGHT })
      await page.goto(screenCase.path)
      await expect(screenCase.ready(page)).toBeVisible()
      await expectSidebarFor(page, 840, '840px')
      await expectNoHorizontalOverflow(page, '840px')

      await page.setViewportSize({ width: 839, height: VIEWPORT_HEIGHT })
      await expectSidebarFor(page, 839, '839px')
      await expectNoHorizontalOverflow(page, '839px')

      await page.setViewportSize({ width: 840, height: VIEWPORT_HEIGHT })
      await expectSidebarFor(page, 840, '840px(戻し)')
      await expectNoHorizontalOverflow(page, '840px(戻し)')
    })
  }
})

test.describe('並べ替えできる表の aria-sort とキーボード操作(DS 8。FARC-U-2)', () => {
  // 並べ替えできる列は、画面の定義(columns)から表ごとに明示する。DOM の属性(tabindex)から導かない
  // (属性を失っても通ってしまうため)。
  const SORTABLE_TABLES: ReadonlyArray<{
    name: string
    path: string
    api: MockApiTable
    table: string
    sortableColumns: readonly string[]
  }> = [
    {
      name: 'S1',
      path: 'sources',
      api: { 'GET /sources': jsonResponse(sourceList.normal()) },
      table: 's1-sources-table',
      sortableColumns: ['識別子', '登録文書数'],
    },
    {
      name: 'J1',
      path: 'jobs',
      api: {
        'GET /sources': jsonResponse(sourceList.normal()),
        'GET /jobs': jsonResponse(jobList.normal()),
      },
      table: 'j1-jobs-table',
      sortableColumns: ['開始'],
    },
    {
      name: 'U1',
      path: 'users',
      api: { 'GET /users': jsonResponse(userList.normal()) },
      table: 'u1-users-table',
      sortableColumns: ['ユーザー名', '更新日時'],
    },
    ...(
      [
        ['skipped', 'x1-table-skipped', '初回 / 直近'],
        ['extract-failed', 'x1-table-extract-failed', '存在確認日時'],
        ['oversize', 'x1-table-oversize', '直近の検出'],
        ['summary-pending', 'x1-table-summary-pending', '登録日時'],
      ] as const
    ).map(([tab, table, sortableColumn]) => ({
      name: `X1(${tab})`,
      path: `documents?source=demo-handbook&tab=${tab}`,
      api: {
        'GET /sources': jsonResponse(sourceList.normal()),
        'GET /sources/demo-handbook/documents': (request: MockedRequest) => documentsByTab(request),
      } satisfies MockApiTable,
      table,
      sortableColumns: [sortableColumn],
    })),
  ]

  for (const { name, path, api, table, sortableColumns } of SORTABLE_TABLES) {
    test(`${name}: 並べ替えできる列(${sortableColumns.join('・')})だけが aria-sort を持つ。単一ソート。Enter で切り替わる`, async ({
      page,
    }) => {
      await mockApi(page, { 'GET /meta': jsonResponse(meta.noDashboards()), ...api })
      await page.goto(path)
      const headers = page.getByTestId(table).locator('thead th')
      await expect(headers.first()).toBeVisible()

      // aria-sort を持つのは、明示した並べ替えできる列だけ(ちょうどその数・その名前)。キーボードで届く(tabindex=0)
      const sortable = page.getByTestId(table).locator('thead th[aria-sort]')
      await expect(sortable).toHaveText([...sortableColumns])
      await expect(page.getByTestId(table).locator('thead th[tabindex="0"]')).toHaveText([
        ...sortableColumns,
      ])

      const ariaSorts = () =>
        sortable.evaluateAll((els) => els.map((el) => el.getAttribute('aria-sort')))
      const initial = await ariaSorts()
      for (const value of initial) expect(['ascending', 'descending', 'none']).toContain(value)
      const activeCount = (list: readonly (string | null)[]) =>
        list.filter((value) => value === 'ascending' || value === 'descending').length
      expect(activeCount(initial)).toBeLessThanOrEqual(1)

      // 並べ替え中でない列(なければ最初の列)を Enter で並べ替える。単一ソートなので、並べ替え中の列は none に戻る
      const targetIndex = Math.max(initial.indexOf('none'), 0)
      const target = sortable.nth(targetIndex)
      await target.focus()
      await page.keyboard.press('Enter')

      await expect(target).toHaveAttribute('aria-sort', 'ascending')
      expect(activeCount(await ariaSorts())).toBe(1)

      await page.keyboard.press('Enter')
      await expect(target).not.toHaveAttribute('aria-sort', 'ascending')
      await expect(target).toBeFocused()
    })
  }
})

test.describe('遷移後の h1 へのフォーカスとタイトル(E 4.5・9.1。全 9 画面と SPA 内の 404)', () => {
  test('アプリ内のリンク・戻る操作で全画面へ移ると、そのたびに h1 にフォーカスし、タイトルが追従する。外部要求は 0 件', async ({
    page,
  }) => {
    const external: string[] = []
    page.on('request', (request) => {
      const url = new URL(request.url())
      if (url.protocol.startsWith('http') && url.origin !== E2E_ORIGIN) external.push(request.url())
    })
    await mockApi(page, {
      'GET /meta': jsonResponse(meta.normal()),
      'GET /dashboard': jsonResponse(dashboard.allNormal()),
      'GET /sources': jsonResponse(sourceList.normal()),
      'GET /sources/demo-handbook': jsonResponse(sourceDetails.normal()),
      'GET /jobs': jsonResponse(jobList.normal()),
      'GET /jobs/job-1': jsonResponse(jobDetail({ job_id: 'job-1' })),
      'GET /opensearch/cluster': jsonResponse(opensearch.green()),
    })

    /** 見出し(h1)が、遷移の結果として、フォーカスを受けている。 */
    async function expectArrived(heading: string | RegExp, title: string) {
      await expect(h1(page)).toHaveText(heading)
      await expect(h1(page)).toBeFocused()
      await expect(page).toHaveTitle(`${title} - Loreley 管理`)
    }
    const navLink = (name: string) => sideNav(page).getByRole('link', { name, exact: true })

    // D1(最初の表示ではフォーカスを動かさない。以降の遷移で確かめる)
    await page.goto('./')
    await expect(h1(page)).toHaveText('ダッシュボード')

    await navLink('データソース').click()
    await expectArrived('データソース', 'データソース') // S1

    await page
      .getByTestId('s1-row-demo-handbook')
      .getByRole('link', { name: 'demo-handbook' })
      .click()
    await expectArrived(/^demo-handbook/, 'demo-handbook') // S2

    await page.getByRole('button', { name: '編集', exact: true }).click()
    await expectArrived('データソースを編集demo-handbook', '編集') // S4

    await page.goBack()
    await expectArrived(/^demo-handbook/, 'demo-handbook') // S2(履歴を戻る操作でも移る)

    await navLink('データソース').click()
    await expectArrived('データソース', 'データソース')
    await page.getByRole('button', { name: 'データソースを登録' }).click()
    await expectArrived('データソースを登録', 'データソースを登録') // S3

    await navLink('ジョブ').click()
    await expectArrived('ジョブ', 'ジョブ') // J1
    await page.getByTestId('j1-row-job-1').getByRole('link', { name: 'job-1' }).click()
    await expectArrived(/^job-1/, 'job-1') // J2

    await navLink('文書の確認').click()
    await expectArrived('文書の確認', '文書の確認') // X1

    await navLink('OpenSearch').click()
    await expectArrived('OpenSearch', 'OpenSearch') // O1

    // 未定義の URL(SPA 内の 404)へ、アプリを再読み込みせずに移る
    const notFoundPath = new URL('no/such/page', E2E_BASE_URL).pathname
    await page.evaluate((path) => {
      history.pushState({}, '', path)
      window.dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
    }, notFoundPath)
    await expectArrived('ページが見つかりません', 'ページが見つかりません') // 404

    await page.getByRole('link', { name: 'ダッシュボードへ戻る' }).click()
    await expectArrived('ダッシュボード', 'ダッシュボード') // D1

    expect(external).toEqual([])
  })
})

/** ダイアログの開き方と、閉じたときにフォーカスが戻る先(DS 4.8)。 */
type DialogCase = {
  name: string
  path: string
  api: MockApiTable
  testid: string
  /** 開く操作の対象(閉じたとき、フォーカスはここへ戻る) */
  opener: (page: Page) => Locator
  /** ダイアログを開く。 */
  open: (page: Page, opener: Locator) => Promise<void>
}

/** ボタンにフォーカスして Enter(キーボードだけで開く)。 */
async function openByKeyboard(page: Page, opener: Locator) {
  await opener.focus()
  await page.keyboard.press('Enter')
}

const DIALOG_CASES: readonly DialogCase[] = [
  {
    name: 'DLG-1 クロール起動(S1)',
    path: 'sources',
    api: { 'GET /sources': jsonResponse(sourceList.normal()) },
    testid: 'dlg-crawl-start',
    opener: (page) => page.getByRole('button', { name: 'クロール起動(demo-handbook)' }),
    open: openByKeyboard,
  },
  {
    name: 'DLG-2 データソースの削除(S1 の「⋮」から)',
    path: 'sources',
    api: { 'GET /sources': jsonResponse(sourceList.normal()) },
    testid: 'dlg-source-delete',
    opener: (page) => page.getByRole('button', { name: 'その他の操作(demo-handbook)' }),
    open: async (page, opener) => {
      await opener.click()
      await page.getByText('削除…').click()
    },
  },
  {
    name: 'DLG-3 取消(J1)',
    path: 'jobs',
    api: {
      'GET /sources': jsonResponse(sourceList.normal()),
      'GET /jobs': jsonResponse(jobList.normal()),
    },
    testid: 'dlg-job-cancel',
    opener: (page) => page.getByRole('button', { name: '取消(job-3)' }),
    open: openByKeyboard,
  },
  {
    name: 'DLG-4 再実行(J2。強制削除を引き継ぐ警告つき)',
    path: 'jobs/job-fail',
    api: {
      'GET /jobs/job-fail': jsonResponse({ ...jobDetails.failedRerunnable(), job_id: 'job-fail' }),
    },
    testid: 'dlg-job-rerun',
    opener: (page) =>
      page.locator('.page-actions').getByRole('button', { name: '再実行', exact: true }),
    open: openByKeyboard,
  },
  {
    name: 'DLG-5 ロック解放(S2。孤児ロック)',
    path: 'sources/demo-handbook',
    api: { 'GET /sources/demo-handbook': jsonResponse(sourceDetails.withLock('orphan')) },
    testid: 'dlg-lock-release',
    opener: (page) =>
      page.getByTestId('s2-lock-card').getByRole('button', { name: 'ロックを解放…' }),
    open: openByKeyboard,
  },
]

/** `Tab`・`Shift+Tab` を `times` 回押しても、フォーカスが `dialog` の外へ出ない。 */
async function expectFocusStaysIn(page: Page, dialog: Locator, times: number) {
  for (const key of ['Tab', 'Shift+Tab']) {
    for (let i = 0; i < times; i++) {
      await page.keyboard.press(key)
      const inside = await dialog.evaluate((element) => element.contains(document.activeElement))
      expect(inside, `${key} を ${i + 1} 回押した後`).toBe(true)
    }
  }
}

test.describe('ダイアログのフォーカスの閉じ込めと復帰(DS 4.8・8。FARC-U-14。DLG-1〜5)', () => {
  for (const dialogCase of DIALOG_CASES) {
    test(dialogCase.name, async ({ page }) => {
      await mockApi(page, { 'GET /meta': jsonResponse(meta.noDashboards()), ...dialogCase.api })
      await page.goto(dialogCase.path)
      const opener = dialogCase.opener(page)
      await expect(opener).toBeVisible()

      await dialogCase.open(page, opener)

      // role=dialog・aria-modal・見出しによる名前。背面にもう 1 つのダイアログは開かない
      const dialog = page.getByTestId(dialogCase.testid)
      await expect(dialog).toBeVisible()
      await expect(dialog).toHaveAttribute('role', 'dialog')
      await expect(dialog).toHaveAttribute('aria-modal', 'true')
      await expect(page.getByRole('dialog')).toHaveCount(1)
      await expect(page.getByRole('dialog')).toHaveAccessibleName(/\S/)

      // 開いた直後からフォーカスはダイアログの中。Tab・Shift+Tab で背面(本文・ナビ)へ出ない
      await expect
        .poll(() => dialog.evaluate((element) => element.contains(document.activeElement)))
        .toBe(true)
      await expectFocusStaysIn(page, dialog, 15)

      // 閉じると、開いた操作の対象へフォーカスが戻る
      await dialog.getByRole('button', { name: 'キャンセル' }).click()
      await expect(dialog).toBeHidden()
      await expect(opener).toBeFocused()
    })
  }
})

test.describe('ダイアログの幅ごとの見え方(DLG-1〜5。ページ全体の横スクロールなし・ダイアログが画面内に収まる)', () => {
  for (const dialogCase of DIALOG_CASES) {
    for (const width of WIDTHS) {
      test(`${dialogCase.name}: ${width}px`, async ({ page }) => {
        await mockApi(page, { 'GET /meta': jsonResponse(meta.noDashboards()), ...dialogCase.api })
        await page.setViewportSize({ width, height: VIEWPORT_HEIGHT })
        await page.goto(dialogCase.path)
        const opener = dialogCase.opener(page)
        await expect(opener).toBeVisible()

        await dialogCase.open(page, opener)

        const dialog = page.getByTestId(dialogCase.testid)
        await expect(dialog).toBeVisible()
        await expectNoHorizontalOverflow(page, `${width}px`)
        // ダイアログの枠が画面の左右に収まり、閉じる操作が見える
        const box = await dialog.locator('.confirm-dialog').boundingBox()
        expect(box, 'ダイアログの枠').not.toBeNull()
        expect(box?.x ?? -1, '左端').toBeGreaterThanOrEqual(0)
        expect((box?.x ?? 0) + (box?.width ?? 0), '右端').toBeLessThanOrEqual(width)
        await expect(dialog.getByRole('button', { name: 'キャンセル' })).toBeInViewport()
      })
    }
  }
})
