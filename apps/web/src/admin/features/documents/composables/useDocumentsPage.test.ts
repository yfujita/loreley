// X1 のページの状態: 件数の保持(データソースが同じ間だけ)・404 でタブと件数を残さない(0013 4 章)・想定外の応答・自動選択・URL の更新。
import type { QueryClient } from '@tanstack/vue-query'
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { DocumentListResponse } from '@/admin/api'

import { apiErrorResponse, jsonResponse } from '../../../../../tests/support/admin/apiErrors'
import { runComposable } from '../../../../../tests/support/admin/composableTesting'
import { useFetchStub } from '../../../../../tests/support/admin/fetchStub'
import {
  documentListOf,
  documents,
  manyDocuments,
  skippedDocument,
} from '../../../../../tests/support/admin/fixtures/documents'
import {
  sourceList,
  sourceListItem,
  sourceListOf,
} from '../../../../../tests/support/admin/fixtures/sources'
import { createTestQueryClient } from '../../../../../tests/support/shared/queryTesting'
import { ROUTE_STUBS } from '../../../../../tests/support/admin/routeStubs'
import { keys } from '@/admin/queries/keys'

import { useDocumentsPage } from './useDocumentsPage'

const stub = useFetchStub()
const DOCS = 'GET /sources/demo-handbook/documents'
const SKIPPED = { tab: 'skipped', page: 1, itemsPerPage: 25, sort: null } as const
const EXTRACT_FAILED = { tab: 'extract_failed', page: 1, itemsPerPage: 25, sort: null } as const

type Table = Parameters<typeof stub.routes>[0]

async function mountPage(
  path: string,
  table: Table,
  options: { previousPath?: string; queryClient?: QueryClient } = {},
) {
  stub.routes({ 'GET /sources': jsonResponse(sourceList.normal()), ...table })
  const mounted = await runComposable(() => useDocumentsPage(), {
    routes: ROUTE_STUBS,
    initialPath: path,
    ...options,
  })
  await flushPromises()
  return { ...mounted, page: mounted.result }
}

/** 文書の一覧(EP-11)の要求に付いた `page` を、要求順に返す */
const pageRequests = () =>
  stub.requests
    .filter((request) => request.pathname.endsWith('/documents'))
    .map((request) => new URLSearchParams(request.search).get('page'))

const countsOf = (page: Awaited<ReturnType<typeof mountPage>>['page']) =>
  Object.fromEntries(page.tabItems.value.map((item) => [item.id, item.count]))

describe('useDocumentsPage: 取得と状態', () => {
  it('選んだタブの行・件数・登録文書数・並べ替えを返す', async () => {
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.skipped()),
    })

    expect(page.viewState.value.kind).toBe('ready')
    expect(page.tab.value.id).toBe('skipped')
    expect(page.rows.value).toHaveLength(2)
    expect(page.total.value).toBe(2)
    expect(countsOf(page)['skipped']).toEqual({ kind: 'value', value: 2 })
    expect(page.counts.value.documentCount).toEqual({ kind: 'value', value: 1284 })
    expect(page.sort.value).toEqual({ key: 'last_skipped_at', order: 'desc' })
    expect(page.showTabs.value).toBe(true)
    // tab は必須。API の値(snake_case)で送る
    expect(stub.requests.at(-1)?.search).toBe('?tab=skipped&page=1&items_per_page=25')
  })

  it('URL の tab(kebab)を、API の tab(snake)にして送る。sort は昇順のときだけ送る', async () => {
    await mountPage(
      '/documents?source=demo-handbook&tab=extract-failed&sort=last_seen_at&size=50',
      {
        [DOCS]: jsonResponse(documents.extractFailed()),
      },
    )

    const search = new URLSearchParams(stub.requests.at(-1)?.search)
    expect(Object.fromEntries(search)).toEqual({
      tab: 'extract_failed',
      page: '1',
      items_per_page: '50',
      sort: 'last_seen_at',
    })
  })

  it('0 件は empty。タブの件数は 0', async () => {
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.empty()),
    })

    expect(page.viewState.value.kind).toBe('empty')
    expect(page.rows.value).toEqual([])
    expect(countsOf(page)['skipped']).toEqual({ kind: 'value', value: 0 })
  })

  it('取得できる窓(window_limit)を超える件数は、ページングが数える件数を切り詰め、超過を示す', async () => {
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.overWindow()),
    })

    expect(page.total.value).toBe(25_000)
    expect(page.itemsLength.value).toBe(10_000)
    expect(page.windowExceeded.value).toBe(true)
    expect(page.windowLimit.value).toBe(10_000)
  })

  it('データソースが未選択なら、取得しない(登録が 2 件以上)', async () => {
    const { page } = await mountPage('/documents', {})

    expect(page.sourceId.value).toBeNull()
    expect(page.showTabs.value).toBe(false)
    expect(stub.requests.map((r) => r.pathname)).toEqual(['/api/admin/v1/sources'])
  })

  it('source が `.`・`..`(パス値として不正)なら、取得せず notfound(別の EP に化けさせない。FMOD-U-9)', async () => {
    const { page } = await mountPage('/documents?source=..', {})

    expect(page.viewState.value.kind).toBe('notfound')
    expect(page.showTabs.value).toBe(false)
    expect(stub.requests.some((r) => r.pathname.includes('/documents'))).toBe(false)
  })
})

describe('useDocumentsPage: 想定外の応答(アダプタ)', () => {
  it('応答の行が、選んだタブの行型に合わないときは、診断つきのエラー(再試行できる)。行は返さない', async () => {
    const mismatched = documentListOf('skipped', [
      {
        ...skippedDocument(),
        existence: undefined,
      } as unknown as DocumentListResponse['items'][number],
    ])
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(mismatched),
    })

    expect(page.viewState.value).toMatchObject({
      kind: 'error',
      canRetry: true,
      diagnostic: { code: 'unexpected_documents_response', status: 200 },
    })
    expect(page.rows.value).toEqual([])
    // 見出し側のタブ・件数は、応答の値のまま残る(エラーはパネルだけ)
    expect(page.showTabs.value).toBe(true)
  })

  it('行の変換が例外を投げる応答(title のキー欠落)も、画面を壊さず、再試行できる診断つきのエラーにする', async () => {
    const broken = documentListOf('extract_failed', [
      { last_seen_at: null, unavailable: {} } as unknown as DocumentListResponse['items'][number],
    ])
    const { page } = await mountPage('/documents?source=demo-handbook&tab=extract-failed', {
      [DOCS]: jsonResponse(broken),
    })

    expect(page.viewState.value).toMatchObject({
      kind: 'error',
      canRetry: true,
      diagnostic: { code: 'unexpected_documents_response', status: 200 },
    })
    expect(page.rows.value).toEqual([])
  })

  it('応答の tab が、求めたタブと違うときも想定外', async () => {
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.oversize()),
    })

    expect(page.viewState.value.kind).toBe('error')
  })
})

describe('useDocumentsPage: タブごとの独立したエラーと、件数の保持(E 5.6)', () => {
  it('1 つのタブの取得に失敗しても、そのタブのパネルだけエラー。そのタブの数字は「—」、ほかのタブは前回の値を残す', async () => {
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: (request) =>
        request.search.includes('tab=extract_failed')
          ? apiErrorResponse(503, 'unavailable', { retryable: true })
          : jsonResponse(documents.skipped()),
    })
    await page.selectTab('extract-failed')
    await flushPromises()

    expect(page.tab.value.id).toBe('extract-failed')
    expect(page.viewState.value.kind).toBe('error')
    expect(page.showTabs.value).toBe(true)
    expect(countsOf(page)).toEqual({
      skipped: { kind: 'value', value: 2 },
      'extract-failed': { kind: 'unavailable' },
      oversize: { kind: 'value', value: 1 },
      'summary-pending': { kind: 'value', value: 0 },
    })
    expect(page.counts.value.documentCount).toEqual({ kind: 'value', value: 1284 })
  })

  it('最初の取得に失敗(前回の値がない)なら、全タブ・登録文書数が「—」', async () => {
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: apiErrorResponse(503, 'unavailable', { retryable: true }),
    })

    expect(page.viewState.value.kind).toBe('error')
    expect(Object.values(countsOf(page))).toEqual(Array(4).fill({ kind: 'unavailable' }))
    expect(page.counts.value.documentCount).toEqual({ kind: 'unavailable' })
  })

  it('取得中(前回の値がない)は、スケルトン。別のタブへ移った取得中は、同じデータソースの前回の値を残す', async () => {
    let release: (() => void) | undefined
    const gate = new Promise<void>((resolve) => (release = resolve))
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: async (request) => {
        if (request.search.includes('tab=oversize')) {
          await gate
          return jsonResponse(documents.oversize())
        }
        return jsonResponse(documents.skipped())
      },
    })

    await page.selectTab('oversize')
    await flushPromises()

    // 次のタブを取得している間も、数字はスケルトンに戻さず前回の値(スキップ 2)のまま
    expect(page.viewState.value.kind).toBe('loading')
    expect(countsOf(page)['skipped']).toEqual({ kind: 'value', value: 2 })
    expect(page.counts.value.documentCount).toEqual({ kind: 'value', value: 1284 })
    release?.()
    await flushPromises()
    expect(page.viewState.value.kind).toBe('ready')
  })

  it('別のデータソースへ変えたら、前回の件数は見せない(スケルトンに戻る)', async () => {
    let release: (() => void) | undefined
    const gate = new Promise<void>((resolve) => (release = resolve))
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.skipped()),
      'GET /sources/demo-wiki/documents': async () => {
        await gate
        return jsonResponse(documents.empty())
      },
    })

    await page.selectSource('demo-wiki')
    await flushPromises()

    expect(page.viewState.value.kind).toBe('loading')
    expect(Object.values(countsOf(page))).toEqual(Array(4).fill({ kind: 'loading' }))
    expect(page.counts.value.documentCount).toEqual({ kind: 'loading' })
    release?.()
    await flushPromises()
  })

  it('取得できない件数(最上位の unavailable)は、そのタブだけ「—」', async () => {
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.countsUnavailable()),
    })

    expect(countsOf(page)['summary-pending']).toEqual({ kind: 'unavailable' })
    expect(countsOf(page)['skipped']).toEqual({ kind: 'value', value: 2 })
    expect(page.counts.value.documentCount).toEqual({ kind: 'unavailable' })
  })

  it('stale(再取得の失敗): 前回の行・件数を残す', async () => {
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.skipped()),
    })
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCS]: apiErrorResponse(500, 'internal_error'),
    })

    await page.refresh()
    await flushPromises()

    expect(page.viewState.value.kind).toBe('stale')
    expect(page.rows.value).toHaveLength(2)
    expect(countsOf(page)['skipped']).toEqual({ kind: 'value', value: 2 })
  })
})

describe('useDocumentsPage: 再取得が 404 のとき、タブ・件数・行を残さない(0013 4 章)', () => {
  it('ready → 再取得が 404 source_config_not_found(notfound): キャッシュに前回のデータが残っていても、行・タブを出さない', async () => {
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.skipped()),
    })
    expect(page.showTabs.value).toBe(true)
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCS]: apiErrorResponse(404, 'source_config_not_found'),
    })

    await page.refresh()
    await flushPromises()

    expect(page.viewState.value.kind).toBe('notfound')
    expect(page.showTabs.value).toBe(false)
    expect(page.rows.value).toEqual([])
    // 件数・ページングも、前回のデータから出さない
    expect(page.total.value).toBe(0)
    expect(page.itemsLength.value).toBe(0)
    expect(page.windowLimit.value).toBeNull()
    expect(page.windowExceeded.value).toBe(false)
    expect(page.counts.value.documentCount).toEqual({ kind: 'loading' })
    expect(Object.values(countsOf(page))).toEqual(Array(4).fill({ kind: 'loading' }))
  })

  it('ready → notfound になったら、そのデータソースの別タブ・別ページのキャッシュを破棄する(表示中のタブと他のデータソースは残す)', async () => {
    const { page, queryClient } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.skipped()),
    })
    // 別のデータソースのキャッシュ(触れない)
    queryClient.setQueryData(keys.documents.list('other', SKIPPED), 'other-source')
    // 別のタブ(A=スキップ)を残したまま、抽出失敗(B)を表示する
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCS]: jsonResponse(documents.extractFailed()),
    })
    await page.selectTab('extract-failed')
    await flushPromises()
    expect(queryClient.getQueryData(keys.documents.list('demo-handbook', SKIPPED))).toBeDefined()
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCS]: apiErrorResponse(404, 'source_config_not_found'),
    })

    await page.refresh()
    await flushPromises()

    expect(page.viewState.value.kind).toBe('notfound')
    // A のキャッシュは破棄された。表示中の B(notfound を出している側)は残る(再取得を繰り返さない)
    expect(queryClient.getQueryData(keys.documents.list('demo-handbook', SKIPPED))).toBeUndefined()
    expect(
      queryClient.getQueryState(keys.documents.list('demo-handbook', EXTRACT_FAILED)),
    ).toBeDefined()
    expect(queryClient.getQueryData(keys.documents.list('other', SKIPPED))).toBe('other-source')
    const requestsBefore = stub.requests.length
    await flushPromises()
    expect(stub.requests).toHaveLength(requestsBefore)
  })

  it('404(notfound)のキャッシュが残ったまま再マウントしても、前回の件数を引き継がない。別のページへ移っても、取得が終わるまで古い件数を出さない(PR #32 I-2)', async () => {
    const queryClient = createTestQueryClient()
    const first = await mountPage(
      '/documents?source=demo-handbook&page=2',
      { [DOCS]: jsonResponse(documents.skipped()) },
      { queryClient },
    )
    // ページ 2 の再取得が 404(P2 は表示中なので破棄されず、古い成功データを保ったまま error になる)
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCS]: apiErrorResponse(404, 'source_config_not_found'),
    })
    await first.page.refresh()
    await flushPromises()
    expect(first.page.viewState.value.kind).toBe('notfound')
    first.wrapper.unmount()

    // 別の画面へ移って、X1 のページ 2 へ戻る(再マウント)。キャッシュの error が残り、最初から notfound になる
    const second = await mountPage(
      '/documents?source=demo-handbook&page=2',
      { [DOCS]: apiErrorResponse(404, 'source_config_not_found') },
      { queryClient },
    )
    expect(second.page.viewState.value.kind).toBe('notfound')

    // ページ 1 へ移る(未取得。応答は保留)。取得が終わるまで、古い件数(タブ・登録文書数)を出さない
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCS]: { kind: 'hang' },
    })
    await second.page.setPage(1)
    await flushPromises()

    expect(second.page.counts.value.documentCount).toEqual({ kind: 'loading' })
    expect(Object.values(countsOf(second.page))).toEqual(Array(4).fill({ kind: 'loading' }))
  })

  it('notfound の後に同じデータソースが見つかるようになるまで、前回の件数を引き継がない(再登録された別のデータソース)', async () => {
    const { page } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(documents.skipped()),
    })
    // 404 になった後、別のタブへ移る(キャッシュのない取得)。前回の件数(スキップ 2)を見せない
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCS]: (request) =>
        request.search.includes('tab=oversize')
          ? { kind: 'hang' }
          : apiErrorResponse(404, 'source_config_not_found'),
    })
    await page.refresh()
    await flushPromises()
    expect(page.viewState.value.kind).toBe('notfound')

    await page.selectTab('oversize')
    await flushPromises()

    expect(Object.values(countsOf(page))).toEqual(Array(4).fill({ kind: 'loading' }))
  })
})

describe('useDocumentsPage: 条件の更新(URL が唯一の正)', () => {
  it('タブを切り替えると、tab(kebab)を URL に出し、1 ページ目に戻り、並べ替えを解除する', async () => {
    const { page, router } = await mountPage(
      '/documents?source=demo-handbook&page=3&sort=last_skipped_at',
      { [DOCS]: jsonResponse(manyDocuments('skipped', 25, 240)) },
    )

    await page.selectTab('extract-failed')

    expect(router.currentRoute.value.query).toEqual({
      source: 'demo-handbook',
      tab: 'extract-failed',
    })
  })

  it('スキップへ戻すと、tab は URL から省く(既定)', async () => {
    const { page, router } = await mountPage('/documents?source=demo-handbook&tab=oversize', {
      [DOCS]: jsonResponse(documents.oversize()),
    })

    await page.selectTab('skipped')

    expect(router.currentRoute.value.query).toEqual({ source: 'demo-handbook' })
  })

  it('いまのタブを選び直す・未知の id は、何もしない(履歴に積まない。page・sort も消えない)', async () => {
    const { page, router } = await mountPage(
      '/documents?source=demo-handbook&page=2&sort=last_skipped_at',
      { [DOCS]: jsonResponse(manyDocuments('skipped', 25, 240)) },
    )
    const before = router.currentRoute.value.fullPath

    await page.selectTab('skipped')
    await page.selectTab('extract_failed')
    await page.selectTab('constructor')

    expect(router.currentRoute.value.fullPath).toBe(before)
    expect(router.currentRoute.value.query).toEqual({
      source: 'demo-handbook',
      page: '2',
      sort: 'last_skipped_at',
    })
  })

  it('データソースを変えると、タブは保ったまま 1 ページ目に戻る', async () => {
    const { page, router } = await mountPage(
      '/documents?source=demo-handbook&tab=oversize&page=2&size=50',
      {
        [DOCS]: jsonResponse(manyDocuments('oversize', 50, 120)),
        'GET /sources/demo-wiki/documents': jsonResponse(documents.empty()),
      },
    )

    await page.selectSource('demo-wiki')

    expect(router.currentRoute.value.query).toEqual({
      source: 'demo-wiki',
      tab: 'oversize',
      size: '50',
    })
  })

  it('並べ替え: 昇順で sort(そのタブの列)を URL に出し、降順で外す。ページは保つ', async () => {
    const { page, router } = await mountPage('/documents?source=demo-handbook&page=2', {
      [DOCS]: jsonResponse(manyDocuments('skipped', 25, 240)),
    })

    await page.setSort({ key: 'last_skipped_at', order: 'asc' })
    expect(router.currentRoute.value.query).toEqual({
      source: 'demo-handbook',
      page: '2',
      sort: 'last_skipped_at',
    })
    await page.setSort({ key: 'last_skipped_at', order: 'desc' })
    expect(router.currentRoute.value.query).toEqual({ source: 'demo-handbook', page: '2' })
  })

  it('件数を変えると 1 ページ目に戻って size が付く。ページを変えると page が付く', async () => {
    const { page, router } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: jsonResponse(manyDocuments('skipped', 25, 240)),
    })

    await page.setPage(3)
    expect(router.currentRoute.value.query).toEqual({ source: 'demo-handbook', page: '3' })
    await page.setItemsPerPage(100)
    expect(router.currentRoute.value.query).toEqual({ source: 'demo-handbook', size: '100' })
  })
})

describe('useDocumentsPage: 範囲外の page(件数が減ったあとのブックマーク)', () => {
  it('総数に届かない page は、最終ページへ置き換えて取り直す(履歴を積まない)', async () => {
    const { page, router } = await mountPage(
      '/documents?source=demo-handbook&tab=extract-failed&page=9',
      { [DOCS]: jsonResponse(manyDocuments('extract_failed', 10, 60)) },
      { previousPath: '/' },
    )

    expect(router.currentRoute.value.query).toEqual({
      source: 'demo-handbook',
      tab: 'extract-failed',
      page: '3',
    })
    expect(new URLSearchParams(stub.requests.at(-1)?.search).get('page')).toBe('3')
    expect(page.params.value.page).toBe(3)
    // 置き換えは 1 回だけ(初回 page=9 と、置換後 page=3)。範囲内の page は再び置き換えない(ループしない)
    expect(pageRequests()).toEqual(['9', '3'])
    // replace なので、戻ると 1 つ前の画面に戻る
    router.go(-1)
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe('/')
  })

  it('総数がちょうどページ境界(50 件・25 件ずつ)のとき、3 ページ目は 2 ページ目へ。2 ページ目はそのまま', async () => {
    const outOfRange = await mountPage('/documents?source=demo-handbook&page=3', {
      [DOCS]: jsonResponse(manyDocuments('skipped', 25, 50)),
    })
    expect(outOfRange.router.currentRoute.value.query).toEqual({
      source: 'demo-handbook',
      page: '2',
    })

    const requestCount = stub.requests.length
    const inRange = await mountPage('/documents?source=demo-handbook&page=2', {
      [DOCS]: jsonResponse(manyDocuments('skipped', 25, 50)),
    })
    expect(inRange.router.currentRoute.value.query).toEqual({
      source: 'demo-handbook',
      page: '2',
    })
    // 置き換えなし: 取得は 1 回(+データソース一覧)だけ
    expect(stub.requests.length - requestCount).toBe(2)
  })

  it('総数 0 のときは 1 ページ目(page を外す)', async () => {
    const { router } = await mountPage('/documents?source=demo-handbook&page=5', {
      [DOCS]: jsonResponse(documents.empty()),
    })

    expect(router.currentRoute.value.query).toEqual({ source: 'demo-handbook' })
  })

  it('件数(size)も考慮する: 60 件・50 件ずつなら、3 ページ目は 2 ページ目へ', async () => {
    const { router } = await mountPage('/documents?source=demo-handbook&page=3&size=50', {
      [DOCS]: jsonResponse(manyDocuments('skipped', 50, 60)),
    })

    expect(router.currentRoute.value.query).toEqual({
      source: 'demo-handbook',
      size: '50',
      page: '2',
    })
  })

  it('取得できない(404)ときは、page を直さない', async () => {
    const { router } = await mountPage('/documents?source=demo-handbook&page=9', {
      [DOCS]: apiErrorResponse(404, 'source_config_not_found'),
    })

    expect(router.currentRoute.value.query).toEqual({ source: 'demo-handbook', page: '9' })
  })

  it('取得中の仮表示(前回の総数)では、page を直さない。取得が終わって範囲内なら、そのまま', async () => {
    let release: (() => void) | undefined
    const gate = new Promise<void>((resolve) => (release = resolve))
    const { page, router } = await mountPage('/documents?source=demo-handbook', {
      [DOCS]: async (request) => {
        if (new URLSearchParams(request.search).get('page') !== '3') {
          return jsonResponse(manyDocuments('skipped', 20, 20))
        }
        await gate
        return jsonResponse(manyDocuments('skipped', 25, 60))
      },
    })

    // 1 ページ目(20 件)の総数のまま 3 ページ目を取得している間は、3 > 1 でも直さない
    await page.setPage(3)
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ source: 'demo-handbook', page: '3' })

    release?.()
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ source: 'demo-handbook', page: '3' })
    expect(pageRequests()).toEqual(['1', '3'])
  })

  it('notfound のときは、キャッシュに前回のデータが残っていても、その件数で page を直さない', async () => {
    const queryClient = createTestQueryClient()
    // 1 回目: page=9 の取得で総数 60(最終ページ 3)が分かり、page=3 へ置き換わる。page=9 のキャッシュには 60 件が残る
    const first = await mountPage(
      '/documents?source=demo-handbook&page=9',
      { [DOCS]: jsonResponse(manyDocuments('skipped', 25, 60)) },
      { queryClient },
    )
    expect(first.router.currentRoute.value.query.page).toBe('3')
    first.wrapper.unmount()
    // page=9 のキャッシュを 404 で失敗させる(`query.data` は 60 件のまま、error になる)
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCS]: apiErrorResponse(404, 'source_config_not_found'),
    })
    await queryClient.refetchQueries({
      queryKey: keys.documents.list('demo-handbook', { ...SKIPPED, page: 9 }),
      type: 'all',
    })

    // 2 回目: キャッシュの error が残り、最初から notfound。前回の 60 件で page=9 を 3 へ直さない
    const second = await mountPage(
      '/documents?source=demo-handbook&page=9',
      { [DOCS]: apiErrorResponse(404, 'source_config_not_found') },
      { queryClient },
    )

    expect(second.page.viewState.value.kind).toBe('notfound')
    expect(second.router.currentRoute.value.query).toEqual({
      source: 'demo-handbook',
      page: '9',
    })
  })
})

describe('useDocumentsPage: データソースの選択', () => {
  it('登録が 1 件だけなら、そのデータソースを自動で選ぶ(履歴を積まない)', async () => {
    const { page, router } = await mountPage(
      '/documents',
      {
        'GET /sources': jsonResponse(sourceListOf([sourceListItem({ source_id: 'only' })])),
        'GET /sources/only/documents': jsonResponse(documents.skipped()),
      },
      { previousPath: '/' },
    )

    expect(page.sourceId.value).toBe('only')
    expect(router.currentRoute.value.query).toEqual({ source: 'only' })
    // replace なので、戻ると /documents(未選択)ではなく、1 つ前の画面('/')に戻る
    router.go(-1)
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe('/')
  })

  it('1 件でも削除中なら自動で選ばない。2 件以上でも選ばない', async () => {
    const deleting = await mountPage('/documents', {
      'GET /sources': jsonResponse(
        sourceListOf([sourceListItem({ source_id: 'old', status: 'deleting' })]),
      ),
    })
    expect(deleting.page.sourceId.value).toBeNull()

    const many = await mountPage('/documents', {})
    expect(many.page.sourceId.value).toBeNull()
  })

  it('URL で指定したデータソースが一覧にないときも、選択肢に残す(選択中の値を表示できる)', async () => {
    const { page } = await mountPage('/documents?source=ghost', {
      'GET /sources/ghost/documents': apiErrorResponse(404, 'source_config_not_found'),
    })

    expect(page.sourceOptions.value[0]?.sourceId).toBe('ghost')
    expect(page.viewState.value.kind).toBe('notfound')
  })

  it('削除中のデータソースの選択肢は deleting', async () => {
    const { page } = await mountPage('/documents', {
      'GET /sources': jsonResponse(sourceList.deleting()),
    })

    expect(page.sourceOptions.value.map((o) => [o.sourceId, o.deleting])).toEqual([
      ['source-deleting-running', true],
      ['source-deleting-failed', true],
    ])
  })

  // 以前に page=9 を 60 件で取得した(範囲外 → 3 ページ目へ置き換えた)あと、件数が増えた。
  // page=9 を開き直すと、キャッシュ(60 件)を出したまま再取得する。そのキャッシュの件数では直さない。
  describe('キャッシュの件数(以前の取得結果)', () => {
    const PATH = '/documents?source=demo-handbook&tab=extract-failed&page=9'
    async function visitedBefore(second: () => Promise<unknown> | unknown) {
      let calls = 0
      const mounted = await mountPage(PATH, {
        [DOCS]: () =>
          ++calls === 1
            ? jsonResponse(manyDocuments('extract_failed', 10, 60))
            : (second() as ReturnType<typeof jsonResponse>),
      })
      expect(mounted.router.currentRoute.value.query.page).toBe('3')
      return mounted
    }

    it('再取得の完了前は、page を直さない。最新の件数で範囲内なら、そのまま', async () => {
      let release: (() => void) | undefined
      const gate = new Promise<void>((resolve) => (release = resolve))
      const { router } = await visitedBefore(async () => {
        await gate
        return jsonResponse(manyDocuments('extract_failed', 25, 250))
      })

      await router.push(PATH)
      await flushPromises()
      expect(router.currentRoute.value.query.page).toBe('9')

      release?.()
      await flushPromises()
      expect(router.currentRoute.value.query.page).toBe('9')
    })

    it('再取得に失敗したときは、キャッシュの件数で直さない', async () => {
      const { router } = await visitedBefore(() => apiErrorResponse(500, 'internal_error'))

      await router.push(PATH)
      await flushPromises()
      expect(router.currentRoute.value.query.page).toBe('9')
    })
  })
})
