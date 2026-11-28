// 再取得の結果で画面の状態が変わったとき、見出し(本文の外)に出る `detail` 由来の操作・タグが追従すること。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { runComposable } from '../../../../../tests/support/composableTesting'
import { apiErrorResponse, jsonResponse } from '../../../../../tests/support/apiErrors'
import { useFetchStub } from '../../../../../tests/support/fetchStub'
import { meta } from '../../../../../tests/support/fixtures/meta'
import { sourceDetails } from '../../../../../tests/support/fixtures/sources'
import { EMPTY_ROUTE_STUBS } from '../../../../../tests/support/routeStubs'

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
