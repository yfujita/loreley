// 再取得の結果で画面の状態が変わったとき、見出し(本文の外)に出る `detail` 由来の操作・タグが追従すること。
import { flushPromises } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { runComposable } from '../../../../../tests/support/admin/composableTesting'
import { apiErrorResponse, jsonResponse } from '../../../../../tests/support/admin/apiErrors'
import { useFetchStub } from '../../../../../tests/support/admin/fetchStub'
import { meta } from '../../../../../tests/support/admin/fixtures/meta'
import { sourceDetails } from '../../../../../tests/support/admin/fixtures/sources'
import { EMPTY_ROUTE_STUBS } from '../../../../../tests/support/admin/routeStubs'

import { useSourceDetailPage } from './useSourceDetailPage'

const stub = useFetchStub()
const ROUTE = 'GET /sources/demo-handbook'
/** 詳細の応答を差し替える(cron のタイムゾーンの EP-14 も取るので、常に添える)。 */
const respondDetail = (response: ReturnType<typeof jsonResponse>) =>
  stub.routes({ 'GET /meta': jsonResponse(meta.normal()), [ROUTE]: response })

async function mountPage() {
  respondDetail(jsonResponse(sourceDetails.normal()))
  const { result } = await runComposable(() => useSourceDetailPage(), {
    routes: EMPTY_ROUTE_STUBS,
    initialPath: '/sources/demo-handbook',
  })
  await flushPromises()
  return result
}

const visibleActionIds = (page: Awaited<ReturnType<typeof mountPage>>) =>
  page.actions.value.filter((action) => action.visible).map((action) => action.id)

describe('useSourceDetailPage の detail(見出しの操作・タグの元)', () => {
  it('ready: detail があり、操作を出す', async () => {
    const page = await mountPage()

    expect(page.viewState.value.kind).toBe('ready')
    expect(page.detail.value?.source_id).toBe('demo-handbook')
    expect(visibleActionIds(page)).toEqual(['edit', 'crawl-start', 'delete'])
  })

  it('stale(再取得の失敗): 前回の detail と操作を残す(操作は無効にしない)', async () => {
    const page = await mountPage()
    respondDetail(apiErrorResponse(500, 'internal_error'))

    await page.reload()
    await flushPromises()

    expect(page.viewState.value.kind).toBe('stale')
    expect(page.detail.value).not.toBeNull()
    expect(visibleActionIds(page)).toEqual(['edit', 'crawl-start', 'delete'])
  })

  it('ready → 再取得が 404(notfound): キャッシュに前回のデータがあっても、detail・操作・ロック状態を空にする', async () => {
    const page = await mountPage()
    respondDetail(apiErrorResponse(404, 'source_config_not_found'))

    await page.reload()
    await flushPromises()

    expect(page.viewState.value.kind).toBe('notfound')
    expect(page.detail.value).toBeNull()
    expect(page.actions.value).toEqual([])
    expect(page.lockView.value).toBeNull()
  })
})

describe('useSourceDetailPage の見出しの右の「最終更新+更新」(#33)', () => {
  afterEach(() => vi.useRealTimers())

  /** 日時だけ偽装する(Promise・タイマーは本物のまま)。 */
  function setNow(iso: string): number {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(iso))
    return Date.now()
  }

  it('ready: 最終更新は取得に成功した時刻。失敗(stale)では更新せず、「最終更新(成功)」の扱いにする', async () => {
    const firstAt = setNow('2026-11-21T01:44:30Z')
    const page = await mountPage()

    expect(page.refreshView.value).toEqual({ updatedAt: firstAt, isStale: false })

    setNow('2026-11-21T01:50:00Z')
    respondDetail(apiErrorResponse(500, 'internal_error'))
    await page.refresh()
    await flushPromises()

    expect(page.viewState.value.kind).toBe('stale')
    expect(page.refreshView.value).toEqual({ updatedAt: firstAt, isStale: true })

    const recoveredAt = setNow('2026-11-21T01:55:00Z')
    respondDetail(jsonResponse(sourceDetails.normal()))
    await page.refresh()
    await flushPromises()

    expect(page.refreshView.value).toEqual({ updatedAt: recoveredAt, isStale: false })
  })

  it('操作の後の再取得(reload)でも、最終更新は新しくなる', async () => {
    setNow('2026-11-21T01:44:30Z')
    const page = await mountPage()

    const reloadedAt = setNow('2026-11-21T02:00:00Z')
    await page.reload()
    await flushPromises()

    expect(page.refreshView.value?.updatedAt).toBe(reloadedAt)
  })

  it('初回の読み込み中: 日時なし・更新あり', async () => {
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [ROUTE]: () => new Promise(() => {}),
    })
    const { result } = await runComposable(() => useSourceDetailPage(), {
      routes: EMPTY_ROUTE_STUBS,
      initialPath: '/sources/demo-handbook',
    })
    await flushPromises()

    expect(result.viewState.value.kind).toBe('loading')
    expect(result.refreshView.value).toEqual({ updatedAt: null, isStale: false })
  })

  it('エラー(データなし): 日時なし・更新あり', async () => {
    respondDetail(apiErrorResponse(500, 'internal_error'))
    const { result } = await runComposable(() => useSourceDetailPage(), {
      routes: EMPTY_ROUTE_STUBS,
      initialPath: '/sources/demo-handbook',
    })
    await flushPromises()

    expect(result.viewState.value.kind).toBe('error')
    expect(result.refreshView.value).toEqual({ updatedAt: null, isStale: false })
  })

  it('見つからない(404): 日時も更新も出さない(前回のデータがあっても)', async () => {
    const page = await mountPage()
    respondDetail(apiErrorResponse(404, 'source_config_not_found'))

    await page.refresh()
    await flushPromises()

    expect(page.viewState.value.kind).toBe('notfound')
    expect(page.refreshView.value).toBeNull()
  })

  it('不正な識別子は、取得せず「見つからない」(更新を出さない)', async () => {
    stub.routes({ 'GET /meta': jsonResponse(meta.normal()) })
    const { result } = await runComposable(() => useSourceDetailPage(), {
      routes: EMPTY_ROUTE_STUBS,
      initialPath: '/sources/..',
    })
    await flushPromises()

    expect(result.refreshView.value).toBeNull()
  })

  it('削除中: 日時・更新とも出す(削除ジョブの終了を確かめるため)', async () => {
    respondDetail(jsonResponse(sourceDetails.deleting()))
    const { result } = await runComposable(() => useSourceDetailPage(), {
      routes: EMPTY_ROUTE_STUBS,
      initialPath: '/sources/demo-handbook',
    })
    await flushPromises()

    expect(result.actionState.value?.status).toBe('deleting')
    expect(result.refreshView.value?.updatedAt).not.toBeNull()
  })

  it('refresh: 成功したときだけ通知する。初回の取得・reload では通知しない。押すたびに空にしてから入れ直す', async () => {
    const page = await mountPage()
    expect(page.refreshAnnouncement.value).toBe('')

    await page.reload()
    await flushPromises()
    expect(page.refreshAnnouncement.value).toBe('')

    await page.refresh()
    await flushPromises()
    expect(page.refreshAnnouncement.value).toBe('データソース詳細を更新しました')

    // 次の押下: 取得が終わるまでは空(同じ文言が続いても、読み上げが落ちない)
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [ROUTE]: async () => {
        await gate
        return jsonResponse(sourceDetails.normal())
      },
    })
    const pending = page.refresh()
    expect(page.refreshAnnouncement.value).toBe('')
    release()
    await pending
    expect(page.refreshAnnouncement.value).toBe('データソース詳細を更新しました')
  })

  it('refresh: 失敗したときは通知しない(失敗は既存の stale のアラートが伝える)', async () => {
    const page = await mountPage()
    respondDetail(apiErrorResponse(500, 'internal_error'))

    await page.refresh()
    await flushPromises()

    expect(page.refreshAnnouncement.value).toBe('')
  })

  it('取得中の押下は二重に取得しない(EP-02 は 1 回)', async () => {
    const page = await mountPage()
    const detailCalls = () =>
      stub.requests.filter((r) => r.pathname.endsWith('/sources/demo-handbook'))
    const before = detailCalls().length
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [ROUTE]: async () => {
        await gate
        return jsonResponse(sourceDetails.normal())
      },
    })

    const first = page.refresh()
    // 1 回目の要求が出てから 2 回目を押す(同期で続けると、`cancelRefetch: true` でも 1 回に見える)
    await flushPromises()
    const second = page.refresh()
    await flushPromises()
    release()
    await Promise.all([first, second])

    expect(detailCalls().length - before).toBe(1)
  })
})
