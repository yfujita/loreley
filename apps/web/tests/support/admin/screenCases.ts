// 横断 E2E(tests/e2e/admin/cross-cutting/)が使う、全画面 × 状態の一覧(E 10.2。F 7.3)。
// 画面ごとの「データあり・空・エラー・見つかりません」などの状態を、同じ形で列挙して、
// 同一オリジン以外への要求・幅ごとの横スクロール・サイドバーの出し分けを、画面を増やしても漏れなく確かめられるようにする。
// 各画面の中身は、画面ごとの spec が確かめる。ここは「その状態が描かれた」ことを待つ locator だけを持つ。
import type { Locator, Page } from '@playwright/test'

import { apiErrorResponse, jsonResponse, type MockResponse } from './apiErrors'
import { documentsByTab } from './documentsByTab'
import { dashboard } from './fixtures/dashboard'
import { documents } from './fixtures/documents'
import { jobDetail, jobList } from './fixtures/jobs'
import { meta } from './fixtures/meta'
import { opensearch } from './fixtures/opensearch'
import { sourceDetails, sourceList, sourceListOf, WEB_CONFIG } from './fixtures/sources'
import { userList, userOf } from './fixtures/users'
import type { ApiRouteKey, MockApiTable } from './mockApi'

export type ScreenId =
  'D1' | 'S1' | 'S2' | 'S3' | 'S4' | 'J1' | 'J2' | 'X1' | 'O1' | 'U1' | 'U2' | 'U3' | '404'

export type ScreenState = 'data' | 'empty' | 'error' | 'notfound' | 'unselected'

export type ScreenCase = {
  screen: ScreenId
  state: ScreenState
  /** 同じ画面・状態で、中身の構成が違うもの(種別ごとの取得設定) */
  variant?: 'web'
  /** `baseURL`(`/admin/`)からの相対パス(先頭にスラッシュを付けない) */
  path: string
  /** この状態を作る API の応答。`GET /meta` は含まない(`withMeta` が足す) */
  api: MockApiTable
  /** この状態が描かれたことを示す要素 */
  ready: (page: Page) => Locator
}

const UNAVAILABLE: MockResponse = apiErrorResponse(503, 'unavailable')
const NOT_FOUND_SOURCE: MockResponse = apiErrorResponse(404, 'source_config_not_found')
const NOT_FOUND_JOB: MockResponse = apiErrorResponse(404, 'job_not_found')

const SOURCE: ApiRouteKey = 'GET /sources/demo-handbook'
const JOB: ApiRouteKey = 'GET /jobs/job-1'
const DOCUMENTS: ApiRouteKey = 'GET /sources/demo-handbook/documents'

const heading = (page: Page) => page.getByRole('heading', { level: 1 })
const byTestId = (testid: string) => (page: Page) => page.getByTestId(testid)

/** 横に長くなりやすい `web` のデータソース(長い URL と、robots.txt オフの警告)。 */
const WEB_SOURCE = sourceDetails.web({
  ...WEB_CONFIG,
  exclude_prefixes: [`https://wiki.example/docs/${'archive'.repeat(40)}/`],
  obey_robots: false,
})

/** データありの J2(成功したクロール)。データソースを取りに行かない。 */
const SUCCEEDED_JOB = jobDetail({ job_id: 'job-1', source_id: 'demo-handbook' })

export const SCREEN_CASES: readonly ScreenCase[] = [
  {
    screen: 'D1',
    state: 'data',
    path: './',
    api: { 'GET /dashboard': jsonResponse(dashboard.mixed()) },
    ready: byTestId('d1-summary'),
  },
  {
    screen: 'D1',
    state: 'error',
    path: './',
    api: { 'GET /dashboard': UNAVAILABLE },
    ready: byTestId('d1-state-error'),
  },
  {
    screen: 'S1',
    state: 'data',
    path: 'sources',
    api: {
      'GET /sources': jsonResponse(
        sourceListOf([...sourceList.normal().items, ...sourceList.deleting().items]),
      ),
    },
    ready: byTestId('s1-sources-table'),
  },
  {
    screen: 'S1',
    state: 'empty',
    path: 'sources',
    api: { 'GET /sources': jsonResponse(sourceList.empty()) },
    ready: byTestId('s1-state-empty'),
  },
  {
    screen: 'S1',
    state: 'error',
    path: 'sources',
    api: { 'GET /sources': UNAVAILABLE },
    ready: byTestId('s1-state-error'),
  },
  {
    screen: 'S2',
    state: 'data',
    path: 'sources/demo-handbook',
    api: { [SOURCE]: jsonResponse(sourceDetails.withPatterns()) },
    ready: byTestId('s2-lock-card'),
  },
  {
    screen: 'S2',
    state: 'data',
    variant: 'web',
    path: 'sources/demo-handbook',
    api: { [SOURCE]: jsonResponse(WEB_SOURCE) },
    ready: byTestId('s2-settings-card'),
  },
  {
    screen: 'S2',
    state: 'error',
    path: 'sources/demo-handbook',
    api: { [SOURCE]: UNAVAILABLE },
    ready: byTestId('s2-state-error'),
  },
  {
    screen: 'S2',
    state: 'notfound',
    path: 'sources/demo-handbook',
    api: { [SOURCE]: NOT_FOUND_SOURCE },
    ready: byTestId('s2-state-notfound'),
  },
  {
    screen: 'S3',
    state: 'data',
    path: 'sources/new',
    api: {},
    ready: (page) => page.getByLabel('識別子(source_id)'),
  },
  {
    screen: 'S4',
    state: 'data',
    path: 'sources/demo-handbook/edit',
    api: { [SOURCE]: jsonResponse(sourceDetails.withPatterns()) },
    ready: (page) => page.getByLabel('取得元のパス'),
  },
  {
    screen: 'S4',
    state: 'data',
    variant: 'web',
    path: 'sources/demo-handbook/edit',
    api: { [SOURCE]: jsonResponse(WEB_SOURCE) },
    ready: (page) => page.locator('#source-form-start-urls-0'),
  },
  {
    screen: 'S4',
    state: 'error',
    path: 'sources/demo-handbook/edit',
    api: { [SOURCE]: UNAVAILABLE },
    ready: byTestId('s4-state-error'),
  },
  {
    screen: 'S4',
    state: 'notfound',
    path: 'sources/demo-handbook/edit',
    api: { [SOURCE]: NOT_FOUND_SOURCE },
    ready: byTestId('s4-state-notfound'),
  },
  {
    screen: 'J1',
    state: 'data',
    path: 'jobs',
    api: {
      'GET /sources': jsonResponse(sourceList.normal()),
      'GET /jobs': jsonResponse(jobList.normal()),
    },
    ready: byTestId('j1-jobs-table'),
  },
  {
    screen: 'J1',
    state: 'empty',
    path: 'jobs',
    api: {
      'GET /sources': jsonResponse(sourceList.normal()),
      'GET /jobs': jsonResponse(jobList.empty()),
    },
    ready: byTestId('j1-state-empty'),
  },
  {
    screen: 'J1',
    state: 'error',
    path: 'jobs',
    api: { 'GET /sources': jsonResponse(sourceList.normal()), 'GET /jobs': UNAVAILABLE },
    ready: byTestId('j1-state-error'),
  },
  {
    screen: 'J2',
    state: 'data',
    path: 'jobs/job-1',
    api: { [JOB]: jsonResponse(SUCCEEDED_JOB) },
    ready: byTestId('j2-summary'),
  },
  {
    screen: 'J2',
    state: 'error',
    path: 'jobs/job-1',
    api: { [JOB]: UNAVAILABLE },
    ready: byTestId('j2-state-error'),
  },
  {
    screen: 'J2',
    state: 'notfound',
    path: 'jobs/job-1',
    api: { [JOB]: NOT_FOUND_JOB },
    ready: byTestId('j2-state-notfound'),
  },
  {
    screen: 'X1',
    state: 'data',
    path: 'documents?source=demo-handbook',
    api: {
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCUMENTS]: (request) => documentsByTab(request),
    },
    ready: byTestId('x1-table-skipped'),
  },
  {
    screen: 'X1',
    state: 'empty',
    path: 'documents?source=demo-handbook',
    api: {
      'GET /sources': jsonResponse(sourceList.normal()),
      [DOCUMENTS]: jsonResponse(documents.empty()),
    },
    ready: byTestId('x1-state-empty'),
  },
  {
    screen: 'X1',
    state: 'error',
    path: 'documents?source=demo-handbook',
    api: { 'GET /sources': jsonResponse(sourceList.normal()), [DOCUMENTS]: UNAVAILABLE },
    ready: byTestId('x1-state-error'),
  },
  {
    screen: 'X1',
    state: 'notfound',
    path: 'documents?source=demo-handbook',
    api: { 'GET /sources': jsonResponse(sourceList.normal()), [DOCUMENTS]: NOT_FOUND_SOURCE },
    ready: byTestId('x1-state-notfound'),
  },
  {
    screen: 'X1',
    state: 'unselected',
    path: 'documents',
    api: { 'GET /sources': jsonResponse(sourceList.normal()) },
    ready: byTestId('x1-state-no-source'),
  },
  {
    screen: 'O1',
    state: 'data',
    path: 'opensearch',
    api: { 'GET /opensearch/cluster': jsonResponse(opensearch.many()) },
    ready: byTestId('o1-summary'),
  },
  {
    screen: 'O1',
    state: 'empty',
    path: 'opensearch',
    api: { 'GET /opensearch/cluster': jsonResponse(opensearch.empty()) },
    ready: byTestId('o1-state-empty'),
  },
  {
    screen: 'O1',
    state: 'error',
    path: 'opensearch',
    api: { 'GET /opensearch/cluster': UNAVAILABLE },
    ready: byTestId('o1-state-error'),
  },
  {
    screen: 'U1',
    state: 'data',
    path: 'users',
    api: { 'GET /users': jsonResponse(userList.normal()) },
    ready: byTestId('u1-users-table'),
  },
  {
    screen: 'U1',
    state: 'error',
    path: 'users',
    api: { 'GET /users': UNAVAILABLE },
    ready: byTestId('u1-state-error'),
  },
  {
    screen: 'U2',
    state: 'data',
    path: 'users/new',
    api: { 'GET /sources': jsonResponse(sourceList.normal()) },
    ready: byTestId('user-form-source-demo-handbook'),
  },
  {
    screen: 'U3',
    state: 'data',
    path: 'users/tanaka',
    api: {
      'GET /users/tanaka': jsonResponse(userOf()),
      'GET /sources': jsonResponse(sourceList.normal()),
    },
    ready: byTestId('user-form-source-demo-handbook'),
  },
  {
    screen: 'U3',
    state: 'notfound',
    path: 'users/nobody',
    api: {
      'GET /users/nobody': apiErrorResponse(404, 'user_not_found'),
      'GET /sources': jsonResponse(sourceList.normal()),
    },
    ready: byTestId('u3-state-notfound'),
  },
  {
    screen: '404',
    state: 'notfound',
    path: 'no/such/page',
    api: {},
    ready: (page) => heading(page).filter({ hasText: 'ページが見つかりません' }),
  },
]

export const caseName = ({ screen, state, variant }: ScreenCase) =>
  `${screen}(${variant === undefined ? state : `${state}・${variant}`})`

/** 全画面で共通のシェルの EP-14 と、この状態の応答。 */
export function apiFor(screenCase: ScreenCase): MockApiTable {
  return { 'GET /meta': jsonResponse(meta.normal()), ...screenCase.api }
}
