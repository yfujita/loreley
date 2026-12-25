// Q1 の部品の組み立て(SFE 9.1・v0.2 9.1)。取得は `fetch` を差し替えて、生成クライアントを実際に通す。
import { DOMWrapper, flushPromises, type VueWrapper } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import {
  apiErrorResponse,
  jsonResponse,
  useSearchFetchStub,
  type Responder,
} from '../../../tests/support/search/fetchStub'
import { searchResults } from '../../../tests/support/search/fixtures/searchResults'
import { sources } from '../../../tests/support/search/fixtures/sources'
import { mountSearch } from '../../../tests/support/search/mount'
import SearchPage from './SearchPage.vue'

const stub = useSearchFetchStub()
const TOO_LONG = 'あ'.repeat(101)

function respondWithSources(sourcesResponder: Responder = jsonResponse(sources.list())): void {
  const documents = jsonResponse(searchResults.mixed())
  stub.respondWith((request) =>
    new URL(request.url).pathname.endsWith('/sources')
      ? sourcesResponder(request)
      : documents(request),
  )
}

const documentRequests = () =>
  stub.requests
    .map((request) => new URL(request.url))
    .filter((url) => url.pathname.endsWith('/documents'))

async function mountPage(initialPath = '/') {
  const mounted = await mountSearch(SearchPage, { initialPath })
  await flushPromises()
  return mounted
}

const viewOf = (wrapper: VueWrapper) => wrapper.get('[data-view]').attributes('data-view')
const inputOf = (wrapper: VueWrapper) => wrapper.get<HTMLInputElement>('input[type="search"]')
const mascotOf = (wrapper: VueWrapper) => wrapper.find('header img')
const buttonNamed = (wrapper: VueWrapper, name: string) => {
  const button = wrapper.findAll('button').find((candidate) => candidate.text() === name)
  if (button === undefined) throw new Error(`no button: ${name}`)
  return button
}

async function search(wrapper: VueWrapper, keyword: string): Promise<void> {
  await inputOf(wrapper).setValue(keyword)
  await buttonNamed(wrapper, '検索').trigger('click')
  await flushPromises()
}

describe('未入力', () => {
  it('中央の形で、案内・キャラクター・`h1` を出し、SEP-01 は呼ばない', async () => {
    respondWithSources()

    const { wrapper } = await mountPage()

    expect(viewOf(wrapper)).toBe('idle')
    expect(wrapper.get('h1').text()).toBe('文書を検索')
    expect(wrapper.get('[data-testid="q1-state-idle"]').text()).toContain('更新日の新しい順')
    expect(mascotOf(wrapper).exists()).toBe(true)
    expect(document.title).toBe('文書を検索 - Loreley')
    expect(documentRequests()).toHaveLength(0)
  })

  it.each([
    ['空白だけ', '   '],
    ['長すぎる', TOO_LONG],
  ])('%s のキーワードで実行しても、SEP-01 を呼ばない', async (_name, keyword) => {
    respondWithSources()
    const { wrapper, router } = await mountPage()

    await search(wrapper, keyword)

    expect(documentRequests()).toHaveLength(0)
    expect(router.currentRoute.value.query).toEqual({})
    expect(viewOf(wrapper)).toBe('idle')
  })
})

describe('Chat View への導線(CEP-02)', () => {
  const chatLink = (wrapper: VueWrapper) => wrapper.find('a[href="/chat/"]')

  it('有効なときだけ出す', async () => {
    respondWithSources()
    stub.respondChatStatusWith(
      jsonResponse({ enabled: true, llm_host: 'llm.example.com', llm_model: 'm' }),
    )

    const { wrapper } = await mountPage()

    expect(chatLink(wrapper).text()).toBe('チャットで質問')
  })

  it.each([
    ['無効', jsonResponse({ enabled: false, llm_host: null, llm_model: null })],
    ['読み込みに失敗', apiErrorResponse(502, 'bad_gateway')],
  ])('%sなら出さず、再試行もしない', async (_name, response) => {
    respondWithSources()
    let statusRequests = 0
    stub.respondChatStatusWith((request) => {
      statusRequests++
      return response(request)
    })

    const { wrapper } = await mountPage()

    expect(chatLink(wrapper).exists()).toBe(false)
    expect(statusRequests).toBe(1)
  })
})

describe('検索の実行', () => {
  it('検索後の形になっても、入力欄は同じ要素でフォーカスが残る', async () => {
    respondWithSources()
    const { wrapper, router } = await mountPage()
    const input = inputOf(wrapper).element
    input.focus()

    await inputOf(wrapper).setValue(' 経費精算 ')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(viewOf(wrapper)).toBe('results')
    expect(inputOf(wrapper).element).toBe(input)
    expect(document.activeElement).toBe(input)
    expect(input.value).toBe('経費精算')
    expect(router.currentRoute.value.query).toEqual({ q: '経費精算' })
    expect(documentRequests().map((url) => url.searchParams.get('q'))).toEqual(['経費精算'])
    expect(mascotOf(wrapper).exists()).toBe(false)
    expect(wrapper.find('[data-testid="q1-state-idle"]').exists()).toBe(false)
    expect(document.title).toBe('経費精算 の検索結果 - Loreley')
  })

  it('「検索」のクリックでも送信し、同じ条件でもう一度押すと取り直す', async () => {
    respondWithSources()
    const { wrapper } = await mountPage()

    await search(wrapper, '経費')
    await search(wrapper, '経費')

    expect(documentRequests()).toHaveLength(2)
  })

  it('URL に条件があれば、最初から検索後の形で、入力欄に値を入れる', async () => {
    respondWithSources()

    const { wrapper } = await mountPage('/?q=経費&source=demo-handbook')

    expect(viewOf(wrapper)).toBe('results')
    expect(inputOf(wrapper).element.value).toBe('経費')
    expect(wrapper.get('li').text()).toBe('demo-handbook')
    expect(documentRequests()[0]?.searchParams.getAll('source_ids')).toEqual(['demo-handbook'])
  })

  it('URL の長すぎるキーワードは、検索後の形でエラーを出し、検索しない', async () => {
    respondWithSources()

    const { wrapper } = await mountPage(`/?q=${TOO_LONG}`)

    expect(viewOf(wrapper)).toBe('results')
    expect(wrapper.text()).toContain('いまは 101 文字')
    expect(documentRequests()).toHaveLength(0)
  })
})

describe('データソース', () => {
  it('行の操作は `form` を送信しない', async () => {
    respondWithSources()
    const { wrapper } = await mountPage('/?source=demo-handbook')
    let numSubmits = 0
    wrapper.get('form').element.addEventListener('submit', () => {
      numSubmits += 1
    })

    await buttonNamed(wrapper, 'データソースを選ぶ').trigger('click')
    await buttonNamed(wrapper, 'データソースの選択を外す').trigger('click')
    await flushPromises()

    expect(numSubmits).toBe(0)
  })

  it('メニューを閉じると URL に反映し、SEP-01 を 1 回呼ぶ', async () => {
    respondWithSources()
    const { wrapper, router } = await mountPage()
    const body = new DOMWrapper(document.body)

    await buttonNamed(wrapper, 'データソースを選ぶ').trigger('click')
    await flushPromises()
    await body.get('[data-testid="q1-source-option-demo-handbook"] input').setValue(true)
    expect(documentRequests()).toHaveLength(0)

    await body
      .findAll('[data-testid="q1-source-menu"] button')
      .find((button) => button.text() === '閉じる')
      ?.trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ source: ['demo-handbook'] })
    expect(documentRequests()).toHaveLength(1)
    expect(viewOf(wrapper)).toBe('results')
    expect(document.title).toBe('選んだデータソースの文書 - Loreley')
  })

  it('「選択を外す」で未入力に戻り、フォーカスは「選ぶ」に移る', async () => {
    respondWithSources()
    const { wrapper, router } = await mountPage('/?source=demo-handbook')

    await buttonNamed(wrapper, 'データソースの選択を外す').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({})
    expect(viewOf(wrapper)).toBe('idle')
    expect(document.activeElement).toBe(buttonNamed(wrapper, 'データソースを選ぶ').element)
  })

  it('未登録で行が消えるときは、フォーカスを入力欄に移す', async () => {
    respondWithSources(jsonResponse(sources.none()))
    const { wrapper } = await mountPage('/?source=gone')

    await buttonNamed(wrapper, 'データソースの選択を外す').trigger('click')
    await flushPromises()

    expect(wrapper.find('[data-testid="q1-source-filter"]').exists()).toBe(false)
    expect(document.activeElement).toBe(inputOf(wrapper).element)
  })

  it('未登録のときは、キャラクターと未入力の案内を出さない', async () => {
    respondWithSources(jsonResponse(sources.none()))

    const { wrapper } = await mountPage()

    expect(viewOf(wrapper)).toBe('idle')
    expect(mascotOf(wrapper).exists()).toBe(false)
    expect(wrapper.find('[data-testid="q1-state-idle"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="q1-source-filter"]').exists()).toBe(false)
  })

  it('SEP-03 が失敗しても、キャラクターを出し、キーワード検索ができる', async () => {
    respondWithSources(apiErrorResponse(503, 'unavailable'))

    const { wrapper } = await mountPage()

    expect(mascotOf(wrapper).exists()).toBe(true)
    expect(wrapper.find('[data-testid="q1-source-filter-error"]').exists()).toBe(true)

    await search(wrapper, '経費')
    expect(documentRequests()).toHaveLength(1)
  })

  it('「再試行」で取り直す', async () => {
    respondWithSources(apiErrorResponse(503, 'unavailable'))
    const { wrapper } = await mountPage()
    respondWithSources()

    await buttonNamed(wrapper, '再試行').trigger('click')
    await flushPromises()

    expect(wrapper.find('[data-testid="q1-source-filter-error"]').exists()).toBe(false)
    expect(buttonNamed(wrapper, 'データソースを選ぶ').attributes('disabled')).toBeUndefined()
  })
})
