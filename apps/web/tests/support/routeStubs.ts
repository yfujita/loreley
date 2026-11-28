// 名前つき route の最小のスタブ(画面は空)。`router-link` / `:to="{ name }"` を含む部品を、本番の route 名・パスと同じ形で解決させる。
// 画面の本物の route 定義(`admin/router/routes.ts`)は、ページを import するので使わない。
import type { RouteRecordRaw } from 'vue-router'

import { ROUTE_NAMES } from '@/admin/lib/routeNames'

const EMPTY_PAGE = { render: () => null }

export const ROUTE_STUBS: RouteRecordRaw[] = [
  { path: '/', name: ROUTE_NAMES.dashboard, component: EMPTY_PAGE },
  { path: '/sources', name: ROUTE_NAMES.sources, component: EMPTY_PAGE },
  { path: '/sources/new', name: ROUTE_NAMES.sourceNew, component: EMPTY_PAGE },
  { path: '/sources/:sourceId', name: ROUTE_NAMES.sourceDetail, component: EMPTY_PAGE },
  { path: '/sources/:sourceId/edit', name: ROUTE_NAMES.sourceEdit, component: EMPTY_PAGE },
  { path: '/jobs', name: ROUTE_NAMES.jobs, component: EMPTY_PAGE },
  { path: '/jobs/:jobId', name: ROUTE_NAMES.jobDetail, component: EMPTY_PAGE },
  { path: '/documents', name: ROUTE_NAMES.documents, component: EMPTY_PAGE },
  { path: '/opensearch', name: ROUTE_NAMES.opensearch, component: EMPTY_PAGE },
]

/** `/sources/:sourceId` だけを持つ route(composable がパラメータを読むテスト用)。 */
export const EMPTY_ROUTE_STUBS: RouteRecordRaw[] = [
  { path: '/sources/:sourceId', name: ROUTE_NAMES.sourceDetail, component: EMPTY_PAGE },
]
