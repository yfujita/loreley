// URL と条件の同期(SFE 5.6)。ルーターの `push`・`replace` を記録して確かめる。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import type { Router } from 'vue-router'

import { runComposable } from '../../../tests/support/search/runComposable'
import { useSearchConditions } from './useSearchConditions'

const OVER_LIMIT_SOURCES = Array.from({ length: 51 }, (_, i) => `s${String(i).padStart(2, '0')}`)
const overLimitPath = `/?${OVER_LIMIT_SOURCES.map((id) => `source=${id}`).join('&')}`
const TOO_LONG = 'あ'.repeat(101)

async function mountAt(initialPath: string) {
  const refetchSearch = vi.fn()
  const mounted = await runComposable(() => useSearchConditions({ refetchSearch }), {
    previousPath: '/?q=previous',
    initialPath,
  })
  await flushPromises()
  return { ...mounted, search: mounted.result, refetchSearch }
}

const queryOf = (router: Router) => router.currentRoute.value.query

async function goBack(router: Router): Promise<void> {
  router.go(-1)
  await flushPromises()
}

describe('URL → 条件', () => {
  it('正規の形の URL は、置き換えない', async () => {
    const { search, push, replace } = await mountAt('/?q=経費&source=a&source=b&page=2')

    expect(search.conditions.value).toEqual({
      keyword: '経費',
      isKeywordTooLong: false,
      sourceIds: ['a', 'b'],
      page: 2,
    })
    expect(push).not.toHaveBeenCalled()
    expect(replace).not.toHaveBeenCalled()
  })

  it('正規の形でない URL は、履歴を積まずに 1 回だけ置き換える', async () => {
    const { router, push, replace } = await mountAt('/?q= 経費 &source=b&source=a&page=0&foo=x')

    expect(replace).toHaveBeenCalledExactlyOnceWith({ query: { q: '経費', source: ['a', 'b'] } })
    expect(push).not.toHaveBeenCalled()
    await goBack(router)
    expect(queryOf(router)).toEqual({ q: 'previous' })
  })

  it('URL が変わると(戻る・直接の変更)、条件も変わり、正規化もする', async () => {
    const { search, router, replace } = await mountAt('/?q=経費')

    await router.push('/?q=出張&page=1')
    await flushPromises()

    expect(search.conditions.value.keyword).toBe('出張')
    expect(replace).toHaveBeenCalledExactlyOnceWith({ query: { q: '出張' } })
    await goBack(router)
    expect(search.conditions.value.keyword).toBe('経費')
  })
})

describe('submit(「検索」の実行)', () => {
  it('キーワードを正規化して、1 ページ目を push する。データソースは保つ', async () => {
    const { search, router, push, refetchSearch } = await mountAt('/?q=経費&source=a&page=3')

    await search.submit('　出張 ')

    expect(push).toHaveBeenCalledExactlyOnceWith({ query: { q: '出張', source: ['a'] } })
    expect(refetchSearch).not.toHaveBeenCalled()
    await goBack(router)
    expect(queryOf(router)).toEqual({ q: '経費', source: 'a', page: '3' })
  })

  it('同じキーワードでも 2 ページ目以降にいれば、1 ページ目を push する', async () => {
    const { search, push, refetchSearch } = await mountAt('/?q=経費&page=3')

    await search.submit('経費')

    expect(push).toHaveBeenCalledExactlyOnceWith({ query: { q: '経費' } })
    expect(refetchSearch).not.toHaveBeenCalled()
  })

  it('キーワードを空にして実行すると、q を外して push する', async () => {
    const { search, push } = await mountAt('/?q=経費')

    await search.submit('  ')

    expect(push).toHaveBeenCalledExactlyOnceWith({ query: {} })
  })

  it.each([
    ['キーワード', '/?q=経費', ' 経費 '],
    ['データソースだけ', '/?source=a', ''],
  ])('URL が変わらない%sの検索は、push せず取り直す', async (_name, path, input) => {
    const { search, push, replace, refetchSearch } = await mountAt(path)

    await search.submit(input)

    expect(refetchSearch).toHaveBeenCalledOnce()
    expect(push).not.toHaveBeenCalled()
    expect(replace).not.toHaveBeenCalled()
  })

  it('未入力のままの実行は、何もしない', async () => {
    const { search, push, refetchSearch } = await mountAt('/')

    await search.submit('　')

    expect(push).not.toHaveBeenCalled()
    expect(refetchSearch).not.toHaveBeenCalled()
  })

  it.each([
    ['結果の表示中', '/?q=経費'],
    ['URL から長すぎるキーワードを復元した状態', `/?q=${TOO_LONG}&source=a`],
  ])('入力が長すぎるときは、URL を変えず、取り直しもしない(%s)', async (_name, path) => {
    const { search, push, replace, refetchSearch } = await mountAt(path)

    await search.submit(TOO_LONG)

    expect(push).not.toHaveBeenCalled()
    expect(replace).not.toHaveBeenCalled()
    expect(refetchSearch).not.toHaveBeenCalled()
  })

  it('長すぎるキーワードの URL から、短いキーワードを実行すると push する', async () => {
    const { search, push } = await mountAt(`/?q=${TOO_LONG}`)
    expect(search.conditions.value.isKeywordTooLong).toBe(true)

    await search.submit('経費')

    expect(push).toHaveBeenCalledExactlyOnceWith({ query: { q: '経費' } })
  })
})

describe('setSources(データソースの反映・選択を外す)', () => {
  it('選択が変わったら、1 ページ目を push する(キーワードは URL の値を保つ)', async () => {
    const { search, push } = await mountAt('/?q=経費&source=a&page=3')

    await search.setSources(['c', 'b'])

    expect(push).toHaveBeenCalledExactlyOnceWith({ query: { q: '経費', source: ['b', 'c'] } })
  })

  it('選択を外すと、source を外して push する', async () => {
    const { search, push } = await mountAt('/?source=a&page=2')

    await search.setSources([])

    expect(push).toHaveBeenCalledExactlyOnceWith({ query: {} })
  })

  it('選択が同じ(順序・重複の違いを含む)なら、ページを変えず何もしない', async () => {
    const { search, push, refetchSearch } = await mountAt('/?source=a&source=b&page=3')

    await search.setSources(['b', 'a', 'a'])

    expect(push).not.toHaveBeenCalled()
    expect(refetchSearch).not.toHaveBeenCalled()
  })
})

describe('setPage・replacePage', () => {
  it('setPage は、ページだけを変えて push する', async () => {
    const { search, router, push } = await mountAt('/?q=経費&source=a')

    await search.setPage(2)

    expect(push).toHaveBeenCalledExactlyOnceWith({
      query: { q: '経費', source: ['a'], page: '2' },
    })
    await goBack(router)
    expect(search.conditions.value.page).toBe(1)
  })

  it('replacePage は、履歴を積まずにページを変える', async () => {
    const { search, router, push, replace } = await mountAt('/?q=経費&page=9')

    await search.replacePage(3)

    expect(replace).toHaveBeenCalledExactlyOnceWith({ query: { q: '経費', page: '3' } })
    expect(push).not.toHaveBeenCalled()
    expect(search.isSourceLimitNoticeShown.value).toBe(false)
    await goBack(router)
    expect(queryOf(router)).toEqual({ q: 'previous' })
  })
})

describe('データソースの上限超えの案内', () => {
  it('超えていなければ出さない', async () => {
    const { search } = await mountAt('/?source=a')

    expect(search.isSourceLimitNoticeShown.value).toBe(false)
  })

  it('先頭の 50 件に置き換えた後も出し、ページの補正でも残す', async () => {
    const { search, replace } = await mountAt(overLimitPath)

    expect(replace).toHaveBeenCalledOnce()
    expect(search.conditions.value.sourceIds).toEqual(OVER_LIMIT_SOURCES.slice(0, 50))
    expect(search.isSourceLimitNoticeShown.value).toBe(true)

    await search.replacePage(2)
    await flushPromises()
    expect(search.isSourceLimitNoticeShown.value).toBe(true)
  })

  it.each<[string, (search: ReturnType<typeof useSearchConditions>) => Promise<void>]>([
    ['キーワードの検索', (search) => search.submit('経費')],
    ['データソースの変更', (search) => search.setSources(['a'])],
    ['ページの移動', (search) => search.setPage(2)],
  ])('%sで消し、「戻る」でも出し直さない', async (_name, act) => {
    const { search, router } = await mountAt(overLimitPath)

    await act(search)
    await flushPromises()
    expect(search.isSourceLimitNoticeShown.value).toBe(false)

    await goBack(router)
    expect(search.conditions.value.sourceIds).toHaveLength(50)
    expect(search.isSourceLimitNoticeShown.value).toBe(false)
  })
})
