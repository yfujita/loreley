// Search の Router(SFE 4.2): route は `search`・`/` の 1 つ。未知のパスは条件(クエリ)を残して `/` に置き換える。
import { describe, expect, it } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import { createSearchRouter } from './router'

async function navigate(path: string) {
  const router = createSearchRouter(createMemoryHistory())
  await router.push(path)
  return router.currentRoute.value
}

describe('createSearchRouter', () => {
  it('`/` は route `search`(クエリはそのまま)', async () => {
    const route = await navigate('/?q=設計&page=2')

    expect(route.name).toBe('search')
    expect(route.query).toEqual({ q: '設計', page: '2' })
  })

  it.each(['/foo', '/foo/bar', '/index.html'])(
    '未知のパス %s は、クエリを残して `/` に置き換える',
    async (path) => {
      const route = await navigate(`${path}?x=1&source=a&source=b`)

      expect(route.name).toBe('search')
      expect(route.path).toBe('/')
      expect(route.query).toEqual({ x: '1', source: ['a', 'b'] })
      expect(route.redirectedFrom?.path).toBe(path)
    },
  )
})
