// S3・S4 のページ(`SourceCreatePage`・`SourceEditPage`)を、本番に近い route(見出し・遷移先つき)でマウントする道具(Vitest 用)。
import type { VueWrapper } from '@vue/test-utils'
import { RouterView, type RouteRecordRaw } from 'vue-router'

import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import SourceCreatePage from '@/admin/features/sources/pages/SourceCreatePage.vue'
import SourceEditPage from '@/admin/features/sources/pages/SourceEditPage.vue'

import { mountInLayout } from './mount'

const EMPTY_PAGE = { render: () => null }

const ROUTES: RouteRecordRaw[] = [
  {
    path: '/sources',
    name: ROUTE_NAMES.sources,
    component: EMPTY_PAGE,
    meta: { title: 'データソース', template: 'list' },
  },
  {
    path: '/sources/new',
    name: ROUTE_NAMES.sourceNew,
    component: SourceCreatePage,
    meta: { title: 'データソースを登録', template: 'form' },
  },
  {
    path: '/sources/:sourceId',
    name: ROUTE_NAMES.sourceDetail,
    component: EMPTY_PAGE,
    meta: { title: 'detail', template: 'detail' },
  },
  {
    path: '/sources/:sourceId/edit',
    name: ROUTE_NAMES.sourceEdit,
    component: SourceEditPage,
    meta: { title: '編集', template: 'form' },
  },
]

export async function mountSourceFormPage(initialPath: string) {
  return mountInLayout(RouterView, { routes: ROUTES, initialPath })
}

/** ラベルでなく id(`source-form-*`)で入力欄を引く(エラー要約のリンク先と同じ)。 */
export function field(wrapper: VueWrapper, id: string) {
  return wrapper.get(`#${id}`)
}

/** 入力欄の値を入れる(`input` イベントを送る)。 */
export async function fill(wrapper: VueWrapper, id: string, value: string): Promise<void> {
  await field(wrapper, id).setValue(value)
}
