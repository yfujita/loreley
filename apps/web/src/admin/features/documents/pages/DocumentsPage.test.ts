// X1 のページ: 実際の Query・生成クライアント・Router を通し、`fetch` だけを差し替える(E 10.1)。
// タブ・パネルの関連づけ、タブごとの独立したエラー、404 でタブ・件数を残さない(0013 4 章)、未選択の状態、タブ移動時のスクロール。
// 列の省略(幅)・並べ替え・ページングの実ブラウザでの挙動は tests/e2e/admin/documents/。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import type { RouteRecordRaw } from 'vue-router'

import { ROUTE_NAMES } from '@/admin/lib/routeNames'

import { apiErrorResponse, jsonResponse } from '../../../../../tests/support/admin/apiErrors'
import { useFetchStub } from '../../../../../tests/support/admin/fetchStub'
import { documents } from '../../../../../tests/support/admin/fixtures/documents'
import { sourceList } from '../../../../../tests/support/admin/fixtures/sources'
import { mountInLayout } from '../../../../../tests/support/admin/mount'
import DocumentsPage from './DocumentsPage.vue'

const stub = useFetchStub()
const DOCS = 'GET /sources/demo-handbook/documents'

const STUB_PAGE = { render: () => null }
const ROUTES: RouteRecordRaw[] = [
  { path: '/', name: ROUTE_NAMES.dashboard, component: STUB_PAGE },
  {
    path: '/documents',
    name: ROUTE_NAMES.documents,
    component: DocumentsPage,
    meta: { title: '文書の確認', template: 'list' },
  },
  { path: '/sources/new', name: ROUTE_NAMES.sourceNew, component: STUB_PAGE },
  { path: '/sources/:sourceId', name: ROUTE_NAMES.sourceDetail, component: STUB_PAGE },
  { path: '/jobs/:jobId', name: ROUTE_NAMES.jobDetail, component: STUB_PAGE },
]

type Table = Parameters<typeof stub.routes>[0]

async function mountDocuments(path: string, table: Table = {}) {
  stub.routes({ 'GET /sources': jsonResponse(sourceList.normal()), ...table })
  const mounted = await mountInLayout(DocumentsPage, {
    routes: ROUTES,
    initialPath: path,
    previousPath: '/',
  })
  await flushPromises()
  return mounted
}

const tabNames = (wrapper: Awaited<ReturnType<typeof mountDocuments>>['wrapper']) =>
  wrapper.findAll('[role="tab"]').map((tab) => tab.text())

describe('DocumentsPage: 通常', () => {
  it('h1・説明・カード(x1-card)・登録文書数・データソースの詳細へのリンク・4 つのタブ(件数つき)', async () => {
    const { wrapper } = await mountDocuments('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.skipped()),
    })

    expect(wrapper.find('h1').text()).toBe('文書の確認')
    expect(wrapper.text()).toContain('文書ごとの再試行はありません')
    const card = wrapper.find('[data-testid="x1-card"]')
    expect(card.attributes('aria-label')).toBe('文書の確認')
    expect(card.text()).toContain('登録文書数1,284 件')
    expect(card.find('a[href="/sources/demo-handbook"]').text()).toBe(
      'データソースの詳細(クロールの起動)',
    )
    expect(tabNames(wrapper)).toEqual([
      'スキップ 2',
      '抽出失敗 1',
      '原本サイズ超過 1',
      '要約未生成 0',
    ])
  })

  it('選択中のタブは、tabpanel と aria-controls / aria-labelledby で結ぶ。注記と表(x1-table-*)を出す', async () => {
    const { wrapper } = await mountDocuments('/documents?source=demo-handbook&tab=oversize', {
      [DOCS]: jsonResponse(documents.oversize()),
    })

    const selected = wrapper.find('[role="tab"][aria-selected="true"]')
    expect(selected.text()).toContain('原本サイズ超過')
    const panel = wrapper.find('[role="tabpanel"]')
    expect(selected.attributes('aria-controls')).toBe(panel.attributes('id'))
    expect(panel.attributes('aria-labelledby')).toBe(selected.attributes('id'))
    expect(panel.text()).toContain('原本が上限のサイズを超えているため')
    expect(panel.find('[data-testid="x1-table-oversize"]').exists()).toBe(true)
    expect(panel.find('caption').text()).toBe(
      '原本サイズ超過の文書(demo-handbook)。直近の検出が新しい順',
    )
  })

  it('並べ替えが昇順(sort=列名)のとき、表の caption も昇順の文言になる', async () => {
    const { wrapper } = await mountDocuments(
      '/documents?source=demo-handbook&tab=oversize&sort=last_detected_at',
      { [DOCS]: jsonResponse(documents.oversize()) },
    )

    expect(wrapper.find('[data-testid="x1-table-oversize"] caption').text()).toBe(
      '原本サイズ超過の文書(demo-handbook)。直近の検出が古い順',
    )
  })

  it('0 件は、そのタブの肯定的な空状態(x1-state-empty)。注記・表は出さない', async () => {
    const { wrapper } = await mountDocuments('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.empty()),
    })

    const empty = wrapper.find('[data-testid="x1-state-empty"]')
    expect(empty.text()).toContain('スキップされた文書はありません')
    expect(wrapper.find('[data-testid="x1-table-skipped"]').exists()).toBe(false)
    expect(tabNames(wrapper)).toEqual([
      'スキップ 0',
      '抽出失敗 0',
      '原本サイズ超過 0',
      '要約未生成 0',
    ])
  })

  it('0 件(empty)でも、更新ボタンと最終更新を出す。押すと再取得し、件数のある応答なら表を出す', async () => {
    let calls = 0
    const { wrapper } = await mountDocuments('/documents?source=demo-handbook', {
      [DOCS]: () => {
        calls += 1
        return jsonResponse(calls === 1 ? documents.empty() : documents.skipped())
      },
    })

    const empty = wrapper.find('[data-testid="x1-state-empty"]')
    expect(empty.exists()).toBe(true)
    expect(empty.text()).toMatch(/最終更新 \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}/)
    // ツールバーの更新ボタンは、表があるときだけ(重複しない)
    expect(wrapper.find('[data-testid="x1-refresh"]').exists()).toBe(false)
    await empty.find('[data-testid="x1-refresh-empty"]').trigger('click')

    await vi.waitFor(
      () => expect(wrapper.find('[data-testid="x1-table-skipped"]').exists()).toBe(true),
      { timeout: 3000 },
    )
    expect(calls).toBe(2)
    expect(wrapper.find('[data-testid="x1-refresh-empty"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="x1-refresh"]').exists()).toBe(true)
  })

  it('エラー・見つかりませんでは、空状態の更新ボタンを出さない', async () => {
    const error = await mountDocuments('/documents?source=demo-handbook', {
      [DOCS]: apiErrorResponse(503, 'unavailable', { retryable: true }),
    })
    expect(error.wrapper.find('[data-testid="x1-refresh-empty"]').exists()).toBe(false)
    const notFound = await mountDocuments('/documents?source=ghost', {
      'GET /sources/ghost/documents': apiErrorResponse(404, 'source_config_not_found'),
    })
    expect(notFound.wrapper.find('[data-testid="x1-refresh-empty"]').exists()).toBe(false)
  })

  it('窓(window_limit)を超える件数は、「表示できるのは先頭 10,000 件までです」を出す', async () => {
    const { wrapper } = await mountDocuments('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.overWindow()),
    })

    expect(wrapper.text()).toContain('25,000 件')
    expect(wrapper.text()).toContain('表示できるのは先頭 10,000 件までです')
  })
})

describe('DocumentsPage: タブごとに独立した状態(documents 8 章)', () => {
  it('1 つのタブの取得に失敗: そのパネルだけエラーブロック(role=alert)+再試行+ダッシュボードを開く。タブ・選択は操作できる', async () => {
    const { wrapper, router } = await mountDocuments(
      '/documents?source=demo-handbook&tab=extract-failed',
      {
        [DOCS]: (request) =>
          request.search.includes('tab=extract_failed')
            ? apiErrorResponse(503, 'unavailable', { retryable: true })
            : jsonResponse(documents.skipped()),
      },
    )

    const error = wrapper.find('[data-testid="x1-state-error"]')
    expect(error.attributes('role')).toBe('alert')
    expect(error.find('h2').text()).toBe('抽出に失敗した文書を取得できません')
    expect(error.text()).toContain('再試行')
    expect(error.find('a[href="/"]').text()).toBe('ダッシュボードを開く')
    // タブはあり、失敗したタブの数字は「—」
    expect(tabNames(wrapper)[1]).toBe('抽出失敗 —件数を取得できません')
    expect(wrapper.find('[role="tablist"]').exists()).toBe(true)

    // ほかのタブへ移れて、そのタブは表示できる
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCS]: jsonResponse(documents.skipped()),
    })
    await wrapper.findAll('[role="tab"]')[0]?.trigger('click')
    await vi.waitFor(
      () => expect(router.currentRoute.value.query).toEqual({ source: 'demo-handbook' }),
      { timeout: 3000 },
    )
    await vi.waitFor(
      () => expect(wrapper.find('[data-testid="x1-table-skipped"]').exists()).toBe(true),
      { timeout: 3000 },
    )
  })

  it('エラーの「再試行」で、そのタブを取得し直す', async () => {
    let failing = true
    const { wrapper } = await mountDocuments('/documents?source=demo-handbook', {
      [DOCS]: () =>
        failing
          ? apiErrorResponse(503, 'unavailable', { retryable: true })
          : jsonResponse(documents.skipped()),
    })
    expect(wrapper.find('[data-testid="x1-state-error"]').exists()).toBe(true)

    failing = false
    const retry = wrapper.findAll('button').find((button) => button.text() === '再試行')
    await retry?.trigger('click')
    await flushPromises()

    expect(wrapper.find('[data-testid="x1-state-error"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="x1-table-skipped"]').exists()).toBe(true)
  })

  it('再取得の失敗(前回データあり): パネル上部に stale の警告+前回の表。最終更新は(成功)', async () => {
    const { wrapper } = await mountDocuments('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.skipped()),
    })
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCS]: apiErrorResponse(500, 'internal_error'),
    })
    const refresh = wrapper.findAll('button').find((button) => button.text() === '更新')
    await refresh?.trigger('click')
    await flushPromises()

    const stale = wrapper.find('[data-testid="x1-state-stale"]')
    expect(stale.attributes('role')).toBe('alert')
    expect(stale.text()).toContain('最新の状態を取得できませんでした')
    expect(stale.text()).toContain('最新のクロールの結果と異なる可能性があります。')
    expect(wrapper.find('[data-testid="x1-table-skipped"]').exists()).toBe(true)
    expect(wrapper.text()).toMatch(/最終更新\(成功\) \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}/)
  })
})

describe('DocumentsPage: 見つかりません(0013 4 章)', () => {
  it('404: 「データソースが見つかりません」。タブ・登録文書数・データソースの詳細へのリンクを出さない(選択は残る)', async () => {
    const { wrapper } = await mountDocuments('/documents?source=ghost', {
      'GET /sources/ghost/documents': apiErrorResponse(404, 'source_config_not_found'),
    })

    expect(wrapper.find('[data-testid="x1-state-notfound"]').text()).toContain(
      'データソースが見つかりません',
    )
    expect(wrapper.find('[role="tablist"]').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('登録文書数')
    expect(wrapper.text()).not.toContain('データソースの詳細')
    expect(wrapper.find('.filter-bar').exists()).toBe(true)
  })

  it('一度表示できたあと、再取得が 404 になったら、前回のタブ・件数・表を残さない', async () => {
    const { wrapper } = await mountDocuments('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.skipped()),
    })
    expect(wrapper.find('[role="tablist"]').exists()).toBe(true)
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCS]: apiErrorResponse(404, 'source_config_not_found'),
    })

    const refresh = wrapper.findAll('button').find((button) => button.text() === '更新')
    await refresh?.trigger('click')
    await flushPromises()

    expect(wrapper.find('[data-testid="x1-state-notfound"]').exists()).toBe(true)
    expect(wrapper.find('[role="tablist"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="x1-table-skipped"]').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('登録文書数')
  })
})

describe('DocumentsPage: データソースが未選択', () => {
  it('登録が 2 件以上: 「データソースを選んでください」+選択肢のリスト。タブ・件数は出さず、文書の一覧も取得しない', async () => {
    const { wrapper } = await mountDocuments('/documents')

    expect(wrapper.find('[data-testid="x1-state-no-source"]').text()).toContain(
      'データソースを選んでください',
    )
    expect(wrapper.findAll('ul[aria-label="データソースの選択"] li')).toHaveLength(2)
    expect(wrapper.find('[role="tablist"]').exists()).toBe(false)
    expect(stub.requests.some((request) => request.pathname.endsWith('/documents'))).toBe(false)
  })

  it('登録が 0 件: 「データソースがまだ登録されていません」', async () => {
    const { wrapper } = await mountDocuments('/documents', {
      'GET /sources': jsonResponse(sourceList.empty()),
    })

    expect(wrapper.find('[data-testid="x1-state-no-sources"]').exists()).toBe(true)
  })

  it('データソース一覧の取得に失敗: エラーブロック(x1-state-error)+再試行', async () => {
    const { wrapper } = await mountDocuments('/documents', {
      'GET /sources': apiErrorResponse(503, 'unavailable', { retryable: true }),
    })

    const error = wrapper.find('[data-testid="x1-state-error"]')
    expect(error.find('h2').text()).toBe('データソースを取得できません')
    expect(error.text()).toContain('再試行')
  })
})

describe('DocumentsPage: タブ移動時のスクロール(documents 9 章)', () => {
  async function clickOtherTab(top: number) {
    const mounted = await mountDocuments('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.skipped()),
    })
    const anchor = mounted.wrapper.find('.documents-page__tabs').element
    vi.spyOn(anchor, 'getBoundingClientRect').mockReturnValue({ top } as DOMRect)
    const scroll = vi.spyOn(anchor, 'scrollIntoView')
    await mounted.wrapper.findAll('[role="tab"]')[1]?.trigger('click')
    // URL が変わり、タブの切替が終わるまで待つ(その後に、画面がスクロールの要否を決める)
    await vi.waitFor(
      () => expect(mounted.router.currentRoute.value.query.tab).toBe('extract-failed'),
      { timeout: 3000 },
    )
    await flushPromises()
    return scroll
  }

  it('表の上端が画面の上に外れているときは、タブの位置まで戻す(先頭までは戻さない)', async () => {
    const scroll = await clickOtherTab(-120)

    await vi.waitFor(() => expect(scroll).toHaveBeenCalledTimes(1), { timeout: 3000 })
    expect(scroll).toHaveBeenCalledWith({ block: 'start' })
  })

  it('タブが画面内に見えているときは、スクロールしない', async () => {
    const scroll = await clickOtherTab(40)

    expect(scroll).not.toHaveBeenCalled()
  })
})
