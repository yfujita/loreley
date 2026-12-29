import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import type { WriteOperation } from '@/admin/api'
import type { ApiError } from '@/shared/api/apiError'

import {
  apiErrorResponse,
  jsonResponse,
  networkErrorResponse,
  nginxHtmlResponse,
} from '../../../tests/support/admin/apiErrors'
import { runComposable } from '../../../tests/support/admin/composableTesting'
import { useFetchStub } from '../../../tests/support/admin/fetchStub'
import {
  jobAccepted,
  jobDetails,
  releaseLockResponses,
} from '../../../tests/support/admin/fixtures/jobs'
import {
  savedSettings,
  sourceDetails,
  sourceList,
} from '../../../tests/support/admin/fixtures/sources'
import { createTestQueryClient } from '../../../tests/support/shared/queryTesting'
import { QueryObserver } from '@tanstack/vue-query'

import { discardSourceQueries, INVALIDATION_TABLE, invalidateAfter } from './invalidation'
import { keys } from './keys'
import { useCancelJobMutation } from './mutations/cancelJob'
import { useCreateSourceMutation } from './mutations/createSource'
import { useDeleteSourceMutation } from './mutations/deleteSource'
import { useReleaseLockMutation } from './mutations/releaseLock'
import { useStartCrawlMutation } from './mutations/startCrawl'
import { useUpdateSourceMutation } from './mutations/updateSource'
import { useSourceDetailQuery, useSourceEditQuery, useSourcesListQuery } from './sources'
import { useJobDetailQuery } from './jobs'
import { createAppQueryClient } from './queryClient'

const stub = useFetchStub()

describe('invalidate の表(E 5.8)', () => {
  it('操作ごとの prefix(順も含めて表のとおり)', () => {
    expect(INVALIDATION_TABLE).toEqual({
      startCrawl: [['sources'], ['jobs']],
      startSourceDelete: [['sources'], ['jobs']],
      cancelJob: [['jobs'], ['sources']],
      releaseLock: [['sources'], ['jobs']],
      registerSource: [['sources']],
      updateSource: [['sources']],
      createUser: [keys.users.all],
      updateUser: [keys.users.all],
      setUserPassword: [keys.users.all],
    } satisfies Record<WriteOperation, unknown>)
  })

  it('invalidateAfter は、表の prefix に一致するクエリだけを invalid にして再取得する', async () => {
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      'GET /sources/a': jsonResponse(sourceDetails.normal()),
      'GET /jobs/j': jsonResponse(jobDetails.succeeded()),
    })
    const queryClient = createTestQueryClient()
    await runComposable(
      () => ({
        list: useSourcesListQuery(),
        detail: useSourceDetailQuery('a'),
        job: useJobDetailQuery('j'),
      }),
      { queryClient },
    )
    await flushPromises()
    const before = stub.requests.length

    invalidateAfter(queryClient, 'registerSource')
    await flushPromises()

    const refetched = stub.requests
      .slice(before)
      .map((request) => request.pathname)
      .sort()
    expect(refetched).toEqual(['/api/admin/v1/sources', '/api/admin/v1/sources/a'])
  })
})

describe('mutation(EP-03〜08)', () => {
  const cases = [
    {
      name: 'S3 登録(EP-03)',
      use: useCreateSourceMutation,
      variables: {
        body: {
          source_id: 'demo-handbook',
          connector_type: 'file_system',
          connector_config: {},
          ttl_days: 30,
          ratio_threshold_percent: 20,
          min_delete_count: 10,
        },
      },
      response: jsonResponse(savedSettings.registered(), 201),
      expected: { method: 'POST', pathname: '/api/admin/v1/sources' },
      invalidated: ['sources'],
    },
    {
      name: 'S4 保存(EP-04)',
      use: useUpdateSourceMutation,
      variables: {
        path: { source_id: 'demo-handbook' },
        body: {
          connector_config: {},
          ttl_days: 30,
          ratio_threshold_percent: 25,
          min_delete_count: 10,
        },
      },
      response: jsonResponse(savedSettings.updated()),
      expected: { method: 'PUT', pathname: '/api/admin/v1/sources/demo-handbook' },
      invalidated: ['sources'],
    },
    {
      name: 'DLG-1・DLG-4 クロール起動(EP-06)',
      use: useStartCrawlMutation,
      variables: {
        path: { source_id: 'demo-handbook' },
        body: { force_delete: true, rewrite_mode: false },
      },
      response: jsonResponse(jobAccepted.crawl(), 202),
      expected: { method: 'POST', pathname: '/api/admin/v1/sources/demo-handbook/crawl-jobs' },
      invalidated: ['sources', 'jobs'],
    },
    {
      name: 'DLG-2 削除(EP-05)',
      use: useDeleteSourceMutation,
      variables: { path: { source_id: 'demo-handbook' } },
      response: jsonResponse(jobAccepted.sourceDelete(), 202),
      expected: { method: 'POST', pathname: '/api/admin/v1/sources/demo-handbook/delete-jobs' },
      invalidated: ['sources', 'jobs'],
    },
    {
      name: 'DLG-3 取消(EP-07)',
      use: useCancelJobMutation,
      variables: { path: { job_id: 'job-3' } },
      response: jsonResponse({ job_id: 'job-3', status: 'cancelled' }),
      expected: { method: 'POST', pathname: '/api/admin/v1/jobs/job-3/cancel' },
      invalidated: ['jobs', 'sources'],
    },
    {
      name: 'DLG-5 ロック解放(EP-08)',
      use: useReleaseLockMutation,
      variables: { path: { source_id: 'demo-handbook' } },
      response: jsonResponse(releaseLockResponses.released()),
      expected: { method: 'DELETE', pathname: '/api/admin/v1/sources/demo-handbook/lock' },
      invalidated: ['sources', 'jobs'],
    },
  ] as const

  it.each(cases)(
    '$name: 正しい EP へ送り、成功したら表の prefix を invalidate する',
    async (testCase) => {
      stub.respondWith(testCase.response)
      const queryClient = createTestQueryClient()
      const invalidate = vi.spyOn(queryClient, 'invalidateQueries')
      const { result } = await runComposable(() => testCase.use(), { queryClient })

      await (result.mutateAsync as (variables: unknown) => Promise<unknown>)(testCase.variables)

      expect(stub.requests).toHaveLength(1)
      expect(stub.requests[0]).toMatchObject(testCase.expected)
      expect(
        invalidate.mock.calls.map(
          ([filters]) => (filters as { queryKey: readonly unknown[] }).queryKey[0],
        ),
      ).toEqual(testCase.invalidated)
    },
  )

  it('成功したとき、表示中のクエリが取り直される(S2 のロック状態カードが held_delete になる経路)', async () => {
    stub.routes({
      'GET /sources/demo-handbook': () => jsonResponse(sourceDetails.withLock('held_delete')),
      'POST /sources/demo-handbook/delete-jobs': jsonResponse(jobAccepted.sourceDelete(), 202),
    })
    const queryClient = createTestQueryClient()
    // 最初は削除を受け付ける前の状態(ロックなし)
    queryClient.setQueryData(keys.sources.detail('demo-handbook'), sourceDetails.normal())
    const { result } = await runComposable(
      () => ({ detail: useSourceDetailQuery('demo-handbook'), remove: useDeleteSourceMutation() }),
      { queryClient },
    )
    await flushPromises()
    stub.requests.length = 0

    await result.remove.mutateAsync({ path: { source_id: 'demo-handbook' } })
    await vi.waitFor(() => expect(result.detail.data.value?.lock?.state).toBe('held_delete'))

    expect(stub.requests.map((request) => `${request.method} ${request.pathname}`)).toEqual([
      'POST /api/admin/v1/sources/demo-handbook/delete-jobs',
      'GET /api/admin/v1/sources/demo-handbook',
    ])
  })

  describe('失敗のあとの再取得(E 5.8 の拡張。状態が変わった・食い違っていたと言えるときだけ)', () => {
    async function failWith(response: ReturnType<typeof apiErrorResponse>) {
      stub.respondWith(response)
      const queryClient = createTestQueryClient()
      const invalidate = vi.spyOn(queryClient, 'invalidateQueries')
      const { result } = await runComposable(() => useStartCrawlMutation(), { queryClient })
      await result
        .mutateAsync({
          path: { source_id: 'demo-handbook' },
          body: { force_delete: false, rewrite_mode: false },
        })
        .catch(() => {})
      return invalidate
    }

    it.each([
      [
        '409 lock_held',
        apiErrorResponse(409, 'lock_held', { details: { lock_state: 'held_crawl' } }),
      ],
      ['409 source_deleting', apiErrorResponse(409, 'source_deleting')],
      ['404 source_config_not_found', apiErrorResponse(404, 'source_config_not_found')],
      ['Nginx の HTML の 504(結果不明)', nginxHtmlResponse(504)],
      ['通信断(結果不明)', networkErrorResponse()],
    ])('%s: 成功時と同じ prefix を invalidate する', async (_name, response) => {
      const invalidate = await failWith(response)

      expect(
        invalidate.mock.calls.map(
          ([filters]) => (filters as { queryKey: readonly unknown[] }).queryKey[0],
        ),
      ).toEqual(['sources', 'jobs'])
    })

    it.each([
      ['400 invalid_request', apiErrorResponse(400, 'invalid_request')],
      ['409 maintenance_enabled', apiErrorResponse(409, 'maintenance_enabled')],
      ['502 crawler_error', apiErrorResponse(502, 'crawler_error')],
    ])('%s: 状態が変わったとは言えないので invalidate しない', async (_name, response) => {
      expect(await failWith(response)).not.toHaveBeenCalled()
    })

    it('lock_in_use(EP-08)も invalidate する', async () => {
      stub.respondWith(
        apiErrorResponse(409, 'lock_in_use', { details: { lock_state: 'held_crawl' } }),
      )
      const queryClient = createTestQueryClient()
      const invalidate = vi.spyOn(queryClient, 'invalidateQueries')
      const { result } = await runComposable(() => useReleaseLockMutation(), { queryClient })

      await result.mutateAsync({ path: { source_id: 'demo-handbook' } }).catch(() => {})

      expect(invalidate).toHaveBeenCalledTimes(2)
    })
  })

  describe('S4 の編集用クエリは、失敗のあとの再取得の対象から外す(編集中の入力を失わない)', () => {
    const OPERATION_VARIABLES = {
      path: { source_id: 'a' },
      body: {
        connector_config: {},
        ttl_days: 30,
        ratio_threshold_percent: 20,
        min_delete_count: 10,
      },
    }

    /** 一覧・詳細(S2)・編集用(S4)が同時に表示中の状態で、S4 の保存を実行し、EP の呼び出しを数える。 */
    async function saveWithActiveQueries(saveResponse: Parameters<typeof stub.respondWith>[0]) {
      stub.routes({
        'GET /sources': () => jsonResponse(sourceList.normal()),
        'GET /sources/a': () => jsonResponse(sourceDetails.normal()),
        'PUT /sources/a': saveResponse,
      })
      const queryClient = createTestQueryClient()
      const { result } = await runComposable(
        () => ({
          list: useSourcesListQuery(),
          detail: useSourceDetailQuery('a'),
          edit: useSourceEditQuery('a'),
          save: useUpdateSourceMutation(),
        }),
        { queryClient },
      )
      await flushPromises()
      stub.requests.length = 0

      const error = await result.save.mutateAsync(OPERATION_VARIABLES).then(
        () => null,
        (caught: unknown) => caught,
      )
      await vi.waitFor(() => expect(stub.requests.length).toBeGreaterThan(1))
      await flushPromises()

      const gets = (pathname: string) =>
        stub.requests.filter((r) => r.method === 'GET' && r.pathname === pathname).length
      return {
        error,
        queryClient,
        list: gets('/api/admin/v1/sources'),
        // S2 の詳細と S4 の編集用は同じ EP-02。取り直されたクエリの数
        detailAndEdit: gets('/api/admin/v1/sources/a'),
      }
    }

    it.each([
      ['409 source_deleting', apiErrorResponse(409, 'source_deleting')],
      ['404 source_config_not_found', apiErrorResponse(404, 'source_config_not_found')],
      ['Nginx の HTML の 504(結果不明)', nginxHtmlResponse(504)],
      ['通信断(結果不明)', networkErrorResponse()],
    ])(
      '%s: 一覧・詳細は従来どおり取り直すが、編集用は取り直さない(無効化もしない)',
      async (_name, response) => {
        const { error, queryClient, list, detailAndEdit } = await saveWithActiveQueries(response)

        expect(error).not.toBeNull()
        expect(list).toBe(1)
        // EP-02 は S2 の詳細の 1 回だけ(編集用が取り直されると 2 回になる)
        expect(detailAndEdit).toBe(1)
        expect(queryClient.getQueryState(keys.sources.edit('a'))?.isInvalidated).toBe(false)
        expect(queryClient.getQueryState(keys.sources.detail('a'))?.isInvalidated).toBe(false)
      },
    )

    it('成功のあとも編集用は取り直さない(S2 へ移動する間の不要な EP-02)。一覧・S2 の詳細は従来どおり取り直す', async () => {
      const { error, list, detailAndEdit } = await saveWithActiveQueries(
        jsonResponse(savedSettings.updated()),
      )

      expect(error).toBeNull()
      expect(list).toBe(1)
      // EP-02 は S2 の詳細の 1 回だけ
      expect(detailAndEdit).toBe(1)
    })

    it('invalidateAfter の keepEditQueries: 編集用の key だけを外す(jobs など他の prefix・一覧・詳細には影響しない)', async () => {
      stub.routes({
        'GET /sources': jsonResponse(sourceList.normal()),
        'GET /sources/a': jsonResponse(sourceDetails.normal()),
        'GET /jobs/j': jsonResponse(jobDetails.succeeded()),
      })
      const queryClient = createTestQueryClient()
      await runComposable(
        () => ({
          list: useSourcesListQuery(),
          detail: useSourceDetailQuery('a'),
          edit: useSourceEditQuery('a'),
          job: useJobDetailQuery('j'),
        }),
        { queryClient },
      )
      await flushPromises()
      stub.requests.length = 0

      invalidateAfter(queryClient, 'startCrawl', { keepEditQueries: true })
      await flushPromises()

      expect(stub.requests.map((request) => request.pathname).sort()).toEqual([
        '/api/admin/v1/jobs/j',
        '/api/admin/v1/sources',
        '/api/admin/v1/sources/a',
      ])
    })
  })

  it('失敗は ApiError として error に載る(unknown として扱う。mutation の isPending は終わる)', async () => {
    stub.respondWith(
      apiErrorResponse(409, 'lock_held', { details: { lock_state: 'lease_expired' } }),
    )
    const { result } = await runComposable(() => useStartCrawlMutation())

    await result
      .mutateAsync({
        path: { source_id: 'demo-handbook' },
        body: { force_delete: false, rewrite_mode: false },
      })
      .catch(() => {})
    await flushPromises()

    const error: unknown = result.error.value
    expect(error).toMatchObject({
      kind: 'api',
      status: 409,
      code: 'lock_held',
      outcomeUnknown: false,
    })
    expect((error as ApiError & { kind: 'api' }).details).toEqual({ lock_state: 'lease_expired' })
    expect(result.isPending.value).toBe(false)
  })

  it('書き込みは再送しない(retry 0): 503 で失敗しても 1 回だけ送る', async () => {
    stub.respondWith(apiErrorResponse(503, 'crawler_unavailable', { retryable: true }))
    const { result } = await runComposable(() => useStartCrawlMutation(), {
      queryClient: createAppQueryClient(),
    })

    await result
      .mutateAsync({
        path: { source_id: 'demo-handbook' },
        body: { force_delete: false, rewrite_mode: false },
      })
      .catch(() => {})

    expect(stub.requests).toHaveLength(1)
  })

  it('Nginx の HTML の 504 でも再送しない(結果不明。error は invalid_response)', async () => {
    stub.respondWith(nginxHtmlResponse(504))
    const { result } = await runComposable(() => useCancelJobMutation(), {
      queryClient: createAppQueryClient(),
    })

    await result.mutateAsync({ path: { job_id: 'job-3' } }).catch(() => {})
    await flushPromises()

    expect(stub.requests).toHaveLength(1)
    expect(result.error.value).toEqual({ kind: 'invalid_response', status: 504 })
  })

  it('二重送信の防止は呼び出し側(isPending)。実行中は isPending が true', async () => {
    let release: () => void = () => {}
    stub.respondWith(async () => {
      await new Promise<void>((resolve) => (release = resolve))
      return jsonResponse(jobAccepted.crawl(), 202)
    })
    const { result } = await runComposable(() => useStartCrawlMutation())

    const pending = result.mutateAsync({
      path: { source_id: 'demo-handbook' },
      body: { force_delete: false, rewrite_mode: false },
    })
    await vi.waitFor(() => expect(stub.requests).toHaveLength(1))
    await flushPromises()
    expect(result.isPending.value).toBe(true)
    release()
    await pending

    expect(result.isPending.value).toBe(false)
  })
})

describe('取消の 409 job_already_finished(成功扱い)でも invalidate する(E 5.8・6.3)', () => {
  async function cancelWith(mock: Parameters<typeof stub.respondWith>[0]) {
    stub.respondWith(mock)
    const queryClient = createTestQueryClient()
    const invalidate = vi.spyOn(queryClient, 'invalidateQueries')
    const { result } = await runComposable(() => useCancelJobMutation(), { queryClient })

    const error = await result.mutateAsync({ path: { job_id: 'job-3' } }).then(
      () => null,
      (caught: unknown) => caught,
    )
    await flushPromises()

    const prefixes = invalidate.mock.calls.map(
      ([filters]) => (filters as { queryKey: readonly unknown[] }).queryKey[0],
    )
    return { error, prefixes }
  }

  it('409 job_already_finished は、mutation としては失敗(呼び出し側が成功扱いにする)だが、jobs・sources を invalidate する', async () => {
    const { error, prefixes } = await cancelWith(
      apiErrorResponse(409, 'job_already_finished', { details: { status: 'failed' } }),
    )

    expect(error).toMatchObject({ kind: 'api', status: 409, code: 'job_already_finished' })
    expect(prefixes).toEqual(['jobs', 'sources'])
  })

  it.each([
    ['409 job_not_cancellable', apiErrorResponse(409, 'job_not_cancellable')],
    ['404 job_not_found', apiErrorResponse(404, 'job_not_found')],
  ])(
    '%s(画面の状態が実態と食い違っていた)も jobs・sources を invalidate する',
    async (_name, response) => {
      const { prefixes } = await cancelWith(response)

      expect(prefixes).toEqual(['jobs', 'sources'])
    },
  )

  it('400 invalid_request は状態が変わったとは言えないので invalidate しない', async () => {
    const { prefixes } = await cancelWith(apiErrorResponse(400, 'invalid_request'))

    expect(prefixes).toEqual([])
  })

  it('終端済みのジョブが J2 で running のまま残らない(409 の後、表示中の詳細が取り直される)', async () => {
    let calls = 0
    stub.routes({
      'GET /jobs/job-3': () =>
        jsonResponse(calls++ === 0 ? jobDetails.running() : jobDetails.succeeded()),
      'POST /jobs/job-3/cancel': apiErrorResponse(409, 'job_already_finished', {
        details: { status: 'succeeded' },
      }),
    })
    const { result } = await runComposable(() => ({
      detail: useJobDetailQuery('job-3'),
      cancel: useCancelJobMutation(),
    }))
    await flushPromises()
    expect(result.detail.data.value?.status).toBe('running')

    await result.cancel.mutateAsync({ path: { job_id: 'job-3' } }).catch(() => {})
    await vi.waitFor(() => expect(result.detail.data.value?.status).toBe('succeeded'))
  })

  it.each([
    ['503 crawler_unreachable', apiErrorResponse(503, 'crawler_unreachable', { retryable: true })],
  ])('他のエラーでは invalidate しない: %s', async (_name, mock) => {
    const { prefixes } = await cancelWith(mock)

    expect(prefixes).toEqual([])
  })

  it.each([
    ['504 crawler_response_lost', apiErrorResponse(504, 'crawler_response_lost')],
    ['Nginx の HTML の 502', nginxHtmlResponse(502)],
  ])(
    '結果不明(%s)は、取消が実行されたか分からないので invalidate する(E 6.5)',
    async (_name, mock) => {
      const { prefixes } = await cancelWith(mock)

      expect(prefixes).toEqual(['jobs', 'sources'])
    },
  )
})

describe('jobs 一覧の取り直し(取消の後)', () => {
  it('取消の後、J2 の詳細が取り直される', async () => {
    stub.routes({
      'GET /jobs/job-3': jsonResponse(jobDetails.running()),
      'POST /jobs/job-3/cancel': jsonResponse({ job_id: 'job-3', status: 'running' }, 202),
    })
    const queryClient = createTestQueryClient()
    const { result } = await runComposable(
      () => ({ detail: useJobDetailQuery('job-3'), cancel: useCancelJobMutation() }),
      { queryClient },
    )
    await flushPromises()
    const before = stub.requests.filter((request) => request.method === 'GET').length

    await result.cancel.mutateAsync({ path: { job_id: 'job-3' } })
    await flushPromises()

    expect(stub.requests.filter((request) => request.method === 'GET').length).toBe(before + 1)
  })
})

describe('sources 一覧の取り直し', () => {
  it('登録の後、一覧が取り直される(EP-01 は反映が遅れうるが、取り直しは行う)', async () => {
    stub.routes({
      'GET /sources': jsonResponse(sourceList.normal()),
      'POST /sources': jsonResponse(savedSettings.registered(), 201),
    })
    const queryClient = createTestQueryClient()
    const { result } = await runComposable(
      () => ({ list: useSourcesListQuery(), create: useCreateSourceMutation() }),
      { queryClient },
    )
    await flushPromises()
    stub.requests.length = 0

    await result.create.mutateAsync({
      body: {
        source_id: 'demo-handbook',
        connector_type: 'file_system',
        connector_config: {},
        ttl_days: 30,
        ratio_threshold_percent: 20,
        min_delete_count: 10,
      },
    })
    await flushPromises()

    expect(stub.requests.map((request) => `${request.method} ${request.pathname}`)).toEqual([
      'POST /api/admin/v1/sources',
      'GET /api/admin/v1/sources',
    ])
  })
})

describe('discardSourceQueries(404 のデータソースの、いま表示していないキャッシュの破棄。0019 6 章)', () => {
  const SKIPPED = { tab: 'skipped', page: 1, itemsPerPage: 25, sort: null } as const
  const OVERSIZE_P2 = { tab: 'oversize', page: 2, itemsPerPage: 25, sort: null } as const

  /** 表示中(observer がいる)にする。 */
  function activate(
    queryClient: ReturnType<typeof createTestQueryClient>,
    queryKey: readonly unknown[],
  ) {
    const observer = new QueryObserver(queryClient, { queryKey, queryFn: () => 'data' })
    return observer.subscribe(() => {})
  }

  it('そのデータソースの、表示していない documents(別タブ・別ページ)・S2 の詳細・S4 の編集用だけを破棄する', () => {
    const queryClient = createTestQueryClient()
    for (const queryKey of [
      keys.documents.list('demo', SKIPPED),
      keys.documents.list('demo', OVERSIZE_P2),
      keys.sources.detail('demo'),
      keys.sources.edit('demo'),
    ]) {
      queryClient.setQueryData(queryKey, 'old')
    }

    discardSourceQueries(queryClient, 'demo')

    expect(queryClient.getQueryCache().getAll()).toEqual([])
  })

  it('表示中(active)のクエリは破棄しない(notfound を出している側。再取得の繰り返し・表示崩れを避ける)', () => {
    const queryClient = createTestQueryClient()
    queryClient.setQueryData(keys.documents.list('demo', SKIPPED), 'old')
    queryClient.setQueryData(keys.documents.list('demo', OVERSIZE_P2), 'old')
    const unsubscribe = activate(queryClient, keys.documents.list('demo', OVERSIZE_P2))

    discardSourceQueries(queryClient, 'demo')

    expect(queryClient.getQueryData(keys.documents.list('demo', OVERSIZE_P2))).toBe('old')
    expect(queryClient.getQueryData(keys.documents.list('demo', SKIPPED))).toBeUndefined()
    unsubscribe()
  })

  it('他のデータソース・他のドメイン(jobs・sources の一覧・メタ)・同じ ID の別の文字列は残す', () => {
    const queryClient = createTestQueryClient()
    const kept = [
      keys.documents.list('other', SKIPPED),
      keys.documents.list('demo-2', SKIPPED), // 前方一致で巻き込まない
      keys.sources.detail('other'),
      keys.sources.edit('other'),
      keys.sources.list(),
      keys.jobs.list({ page: 1, itemsPerPage: 25, sort: null, status: null, sourceId: 'demo' }),
      keys.jobs.detail('demo'),
      keys.meta(),
    ]
    for (const queryKey of kept) queryClient.setQueryData(queryKey, 'kept')

    discardSourceQueries(queryClient, 'demo')

    expect(queryClient.getQueryCache().getAll()).toHaveLength(kept.length)
  })
})
