// Search の Router(SFE 4.2)。route は 1 つで、`meta`・ガード・テンプレートは使わない。
// `base` は vite.search.config.ts の `base`('/search/')と一致する。
import { createRouter, createWebHistory, type Router, type RouterHistory } from 'vue-router'

import SearchPage from '@/search/pages/SearchPage.vue'

/** `history` を渡せるのはテスト(メモリ履歴)のため。 */
export function createSearchRouter(
  history: RouterHistory = createWebHistory(import.meta.env.BASE_URL),
): Router {
  return createRouter({
    history,
    routes: [
      { name: 'search', path: '/', component: SearchPage },
      // 未知のパス(`/search/foo` など)は、条件(クエリ)を残して `/search/` に置き換える。
      // Search は 1 ページで、UI に 404 の画面がないため。
      { path: '/:pathMatch(.*)*', redirect: (to) => ({ path: '/', query: to.query }) },
    ],
  })
}
