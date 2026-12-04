// J1 のページの状態: 範囲外の page(ジョブが減ったあとのブックマーク)の置き換え。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { apiErrorResponse, jsonResponse } from '../../../../../tests/support/admin/apiErrors'
import { runComposable } from '../../../../../tests/support/admin/composableTesting'
import { useFetchStub } from '../../../../../tests/support/admin/fetchStub'
import { jobList } from '../../../../../tests/support/admin/fixtures/jobs'
import { sourceList } from '../../../../../tests/support/admin/fixtures/sources'
import { ROUTE_STUBS } from '../../../../../tests/support/admin/routeStubs'

import { useJobsListPage } from './useJobsListPage'

const stub = useFetchStub()

type Table = Parameters<typeof stub.routes>[0]

async function mountPage(path: string, table: Table) {
  stub.routes({ 'GET /sources': jsonResponse(sourceList.normal()), ...table })
  const mounted = await runComposable(() => useJobsListPage(), {
    routes: ROUTE_STUBS,
    initialPath: path,
    previousPath: '/',
  })
  await flushPromises()
  return mounted
}

const jobsOf = (total: number) => jsonResponse({ ...jobList.manyPages(), total })

/** `GET /jobs` の要求に付いた `page` を、要求順に返す */
const pageRequests = () =>
  stub.requests
    .filter((request) => request.pathname.endsWith('/jobs'))
    .map((request) => new URLSearchParams(request.search).get('page'))

describe('useJobsListPage: 範囲外の page(ジョブが減ったあとのブックマーク)', () => {
  it('総数に届かない page は、最終ページへ置き換えて取り直す(履歴を積まない)', async () => {
    const { router } = await mountPage('/jobs?page=99', { 'GET /jobs': jobsOf(20) })

    // 20 件・25 件ずつなので 1 ページ目(page を外す)
    expect(router.currentRoute.value.query).toEqual({})
    expect(new URLSearchParams(stub.requests.at(-1)?.search).get('page')).toBe('1')
    // 置き換えは 1 回だけ(初回 page=99 と、置換後 page=1)。範囲内の page は再び置き換えない(ループしない)
    expect(pageRequests()).toEqual(['99', '1'])
    router.go(-1)
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe('/')
  })

  it('総数がちょうどページ境界(50 件・25 件ずつ)のとき、3 ページ目は 2 ページ目へ。2 ページ目はそのまま', async () => {
    const outOfRange = await mountPage('/jobs?page=3', { 'GET /jobs': jobsOf(50) })
    expect(outOfRange.router.currentRoute.value.query).toEqual({ page: '2' })

    const inRange = await mountPage('/jobs?page=2', { 'GET /jobs': jobsOf(50) })
    expect(inRange.router.currentRoute.value.query).toEqual({ page: '2' })
  })

  it('総数 0 のときは 1 ページ目', async () => {
    const { router } = await mountPage('/jobs?page=5', {
      'GET /jobs': jsonResponse(jobList.empty()),
    })

    expect(router.currentRoute.value.query).toEqual({})
  })

  it('絞り込みと件数(size)を保ったまま、page だけを直す', async () => {
    const { router } = await mountPage('/jobs?status=failed&size=50&page=9', {
      'GET /jobs': jobsOf(120),
    })

    expect(router.currentRoute.value.query).toEqual({ status: 'failed', size: '50', page: '3' })
  })

  // `parsePage` が `page × size > 10,000` を先に 1 ページ目へ正規化するので、窓の切り詰め(`itemsLength`)で
  // 最終ページが変わる入力(窓の上限を超える page)は URL から到達できない。ここでは、総数が窓を超えても
  // 範囲内の page を直さないことだけを確かめる。
  it('総数が窓(10,000 件)を超えても、範囲内の page(窓の最終ページ)は直さない', async () => {
    const { router } = await mountPage('/jobs?page=400', { 'GET /jobs': jobsOf(12_345) })

    expect(router.currentRoute.value.query).toEqual({ page: '400' })
  })

  it('取得中の仮表示(前回の総数)では、page を直さない。取得が終わって範囲内なら、そのまま', async () => {
    let release: (() => void) | undefined
    const gate = new Promise<void>((resolve) => (release = resolve))
    const { router } = await mountPage('/jobs?page=1', {
      'GET /jobs': async (request) => {
        if (new URLSearchParams(request.search).get('page') !== '3') return jobsOf(20)
        await gate
        return jobsOf(60)
      },
    })

    // 1 ページ目(20 件)の総数のまま 3 ページ目を取得している間は、3 > 1 でも直さない
    await router.push('/jobs?page=3')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ page: '3' })

    release?.()
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ page: '3' })
    expect(pageRequests()).toEqual(['1', '3'])
  })

  it('取得に失敗したときは、page を直さない', async () => {
    const { router } = await mountPage('/jobs?page=9', {
      'GET /jobs': apiErrorResponse(500, 'internal_error'),
    })

    expect(router.currentRoute.value.query).toEqual({ page: '9' })
  })

  // 以前に page=9 を 60 件で取得した(範囲外 → 3 ページ目へ置き換えた)あと、件数が 250 件に増えた。
  // page=9 を開き直すと、キャッシュ(60 件)を出したまま再取得する。そのキャッシュの件数では直さない。
  describe('キャッシュの件数(以前の取得結果)', () => {
    async function visitedBefore(
      second: () => ReturnType<typeof jsonResponse> | Promise<ReturnType<typeof jsonResponse>>,
    ) {
      let calls = 0
      const mounted = await mountPage('/jobs?page=9', {
        'GET /jobs': () => (++calls === 1 ? jobsOf(60) : second()),
      })
      expect(mounted.router.currentRoute.value.query).toEqual({ page: '3' })
      return mounted
    }

    it('再取得の完了前は、page を直さない。最新の件数で範囲内なら、そのまま', async () => {
      let release: (() => void) | undefined
      const gate = new Promise<void>((resolve) => (release = resolve))
      const { router } = await visitedBefore(async () => {
        await gate
        return jobsOf(250)
      })

      await router.push('/jobs?page=9')
      await flushPromises()
      expect(router.currentRoute.value.query).toEqual({ page: '9' })

      release?.()
      await flushPromises()
      expect(router.currentRoute.value.query).toEqual({ page: '9' })
    })

    it('再取得に失敗したときは、キャッシュの件数で直さない', async () => {
      const { router } = await visitedBefore(() => apiErrorResponse(500, 'internal_error'))

      await router.push('/jobs?page=9')
      await flushPromises()
      expect(router.currentRoute.value.query).toEqual({ page: '9' })
    })
  })
})
