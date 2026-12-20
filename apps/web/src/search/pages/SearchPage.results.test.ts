// Q1 の結果の組み立て(UI 5.7〜5.9、SFE 5.6・8 章)。ページの移動・補正・フォーカス・回復の操作。
import { DOMWrapper, flushPromises, type VueWrapper } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import {
  apiErrorResponse,
  deferredResponse,
  jsonResponse,
  useSearchFetchStub,
  type Responder,
} from '../../../tests/support/search/fetchStub'
import { searchResults } from '../../../tests/support/search/fixtures/searchResults'
import { sources } from '../../../tests/support/search/fixtures/sources'
import { mountSearch } from '../../../tests/support/search/mount'
import SearchPage from './SearchPage.vue'

const stub = useSearchFetchStub()
const TOTAL = 25

/** `offset` に合わせたページを返す。 */
const paged: Responder = (request) => {
  const offset = Number(new URL(request.url).searchParams.get('offset') ?? 0)
  return jsonResponse(searchResults.page(offset, TOTAL))(request)
}

function respond({
  documents = paged,
  sourceList = jsonResponse(sources.list()),
}: { documents?: Responder; sourceList?: Responder } = {}): void {
  stub.respondWith((request) =>
    new URL(request.url).pathname.endsWith('/sources') ? sourceList(request) : documents(request),
  )
}

async function mountPage(initialPath: string) {
  const mounted = await mountSearch(SearchPage, { initialPath, previousPath: '/' })
  await flushPromises()
  return mounted
}

const has = (wrapper: VueWrapper, testId: string) =>
  wrapper.find(`[data-testid="${testId}"]`).exists()
const heading = (wrapper: VueWrapper) => wrapper.get('h2').element
const rowsOf = (wrapper: VueWrapper) => wrapper.findAll('article h3').map((title) => title.text())
const buttonNamed = (wrapper: VueWrapper, name: string) => {
  const button = wrapper.findAll('button').find((candidate) => candidate.text() === name)
  if (button === undefined) throw new Error(`no button: ${name}`)
  return button
}
const goToPage = async (wrapper: VueWrapper, page: number) => {
  await wrapper.get(`button[aria-label="${page}ページ目に移動"]`).trigger('click')
  await flushPromises()
}

describe('ページの移動', () => {
  it('取得が終わってから、件数行の見出しへフォーカスを移す', async () => {
    respond()
    const { wrapper, router } = await mountPage('/?q=a')
    const next = deferredResponse()
    respond({ documents: next.responder })

    await goToPage(wrapper, 2)

    expect(router.currentRoute.value.query).toEqual({ q: 'a', page: '2' })
    expect(rowsOf(wrapper)[0]).toBe('手順書 1')
    expect(document.activeElement).not.toBe(heading(wrapper))

    next.resolveJson(searchResults.page(10, TOTAL))
    await flushPromises()

    expect(rowsOf(wrapper)[0]).toBe('手順書 11')
    expect(document.activeElement).toBe(heading(wrapper))
  })

  it('移動先の取得が失敗しても、見出しへ移す(ページ番号は消える)', async () => {
    respond()
    const { wrapper } = await mountPage('/?q=a')
    respond({ documents: apiErrorResponse(503, 'unavailable', true) })

    await goToPage(wrapper, 2)

    expect(has(wrapper, 'q1-state-error')).toBe(true)
    expect(document.activeElement).toBe(heading(wrapper))
  })

  it('移動の取得中に別の検索をしたら、フォーカスを移さない', async () => {
    respond()
    const { wrapper } = await mountPage('/?q=a')
    respond({ documents: deferredResponse().responder })
    await goToPage(wrapper, 2)
    respond()

    await wrapper.get('input[type="search"]').setValue('b')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(rowsOf(wrapper)).toHaveLength(10)
    expect(document.activeElement).not.toBe(heading(wrapper))
  })

  it('移動の取得中に「戻る」をしたら、フォーカスを移さない', async () => {
    respond()
    const { wrapper, router } = await mountPage('/?q=a')
    respond({ documents: deferredResponse().responder })
    await goToPage(wrapper, 2)
    respond()

    router.back()
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ q: 'a' })
    expect(rowsOf(wrapper)[0]).toBe('手順書 1')
    expect(document.activeElement).not.toBe(heading(wrapper))
  })

  it('移動先が範囲外で最後のページへ置き換えても、見出しへ移す', async () => {
    respond()
    const { wrapper, router } = await mountPage('/?q=a')
    // 移動するまでの間に、件数が 2 ページ分に減った。
    respond({
      documents: (request) => {
        const offset = Number(new URL(request.url).searchParams.get('offset') ?? 0)
        return jsonResponse(searchResults.page(offset, 15))(request)
      },
    })

    await goToPage(wrapper, 3)
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ q: 'a', page: '2' })
    expect(rowsOf(wrapper)[0]).toBe('手順書 11')
    expect(document.activeElement).toBe(heading(wrapper))
  })

  it('範囲外の `page` は、履歴を積まずに最後のページへ置き換えて案内する', async () => {
    respond()

    const { wrapper, router } = await mountPage('/?q=a&page=9')

    expect(router.currentRoute.value.query).toEqual({ q: 'a', page: '3' })
    expect(rowsOf(wrapper)[0]).toBe('手順書 21')
    expect(wrapper.get('[data-testid="q1-notice-out-of-range"]').text()).toContain('9')
    router.back()
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({})
  })
})

describe('再試行', () => {
  it('成功したら、件数行の見出しへフォーカスを移す', async () => {
    respond({ documents: apiErrorResponse(503, 'unavailable', true) })
    const { wrapper } = await mountPage('/?q=a')
    respond()

    await buttonNamed(wrapper, '再試行').trigger('click')
    await flushPromises()

    expect(has(wrapper, 'q1-results')).toBe(true)
    expect(document.activeElement).toBe(heading(wrapper))
  })

  it('送っている間はエラーの表示を保ち、また失敗したらフォーカスはボタンに残る', async () => {
    respond({ documents: apiErrorResponse(503, 'unavailable', true) })
    const { wrapper } = await mountPage('/?q=a')
    const retried = deferredResponse()
    respond({ documents: retried.responder })
    const button = buttonNamed(wrapper, '再試行')
    ;(button.element as HTMLButtonElement).focus()

    await button.trigger('click')
    await flushPromises()

    expect(button.text()).toBe('再試行しています')
    expect(has(wrapper, 'q1-state-loading')).toBe(false)

    retried.resolveJson({ error: { code: 'unavailable', message: 'x', retryable: true } })
    await flushPromises()

    expect(document.activeElement).toBe(button.element)
  })

  /** 503 を出して「再試行」にフォーカスして押し、応答を待たせる。 */
  async function retryAndHold(path = '/?q=a') {
    respond({ documents: apiErrorResponse(503, 'unavailable', true) })
    const mounted = await mountPage(path)
    const retried = deferredResponse()
    respond({ documents: retried.responder })
    const button = buttonNamed(mounted.wrapper, '再試行')
    ;(button.element as HTMLButtonElement).focus()
    await button.trigger('click')
    await flushPromises()
    return { ...mounted, retried }
  }
  const rejection = { error: { code: 'invalid_request', message: 'x', retryable: false } }
  const keywordInput = (wrapper: VueWrapper) => wrapper.get('input[type="search"]').element

  it('再試行できない失敗に変わってボタンが消えたら、件数行の見出しへ移す', async () => {
    const { wrapper, retried } = await retryAndHold()

    retried.resolveJson(rejection, 400)
    await flushPromises()

    expect(wrapper.find('[data-testid="q1-state-error"] button').exists()).toBe(false)
    expect(document.activeElement).toBe(heading(wrapper))
  })

  it('再試行できない失敗に変わっても、利用者が他の要素に移っていたら奪わない', async () => {
    const { wrapper, retried } = await retryAndHold()
    ;(keywordInput(wrapper) as HTMLInputElement).focus()

    retried.resolveJson(rejection, 400)
    await flushPromises()

    expect(document.activeElement).toBe(keywordInput(wrapper))
  })

  it('キーワードを断られて見出しがなくなったら、入力欄へ移す', async () => {
    const { wrapper, retried } = await retryAndHold()

    const keywordRejection = { ...rejection.error, details: { errors: [{ field: 'q' }] } }
    retried.resolveJson({ error: keywordRejection }, 400)
    await flushPromises()

    expect(wrapper.find('h2').exists()).toBe(false)
    expect(document.activeElement).toBe(keywordInput(wrapper))
  })

  it('最初の取得が再試行できない失敗でも、フォーカスは移さない', async () => {
    respond({ documents: apiErrorResponse(400, 'invalid_request') })

    await mountPage('/?q=a')

    expect(document.activeElement).toBe(document.body)
  })

  it('「戻る」で別の条件の失敗に切り替わったときは、見出しへ移さない', async () => {
    respond()
    const { wrapper, router } = await mountPage('/?q=b')
    // 同じ条件の検索し直しを失敗させて、応答とエラーの両方を持つ条件を作る。
    respond({ documents: apiErrorResponse(400, 'invalid_request') })
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    respond({ documents: apiErrorResponse(503, 'unavailable', true) })
    await wrapper.get('input[type="search"]').setValue('a')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    ;(buttonNamed(wrapper, '再試行').element as HTMLButtonElement).focus()
    respond({ documents: deferredResponse().responder })

    router.back()
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ q: 'b' })
    expect(has(wrapper, 'q1-state-error')).toBe(true)
    expect(document.activeElement).toBe(document.body)
  })

  it('送っている間に「戻る」で別の条件に移ったら、見出しへ移さない', async () => {
    respond()
    const { wrapper, router } = await mountPage('/?q=b')
    respond({ documents: apiErrorResponse(503, 'unavailable', true) })
    await wrapper.get('input[type="search"]').setValue('a')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    respond({ documents: deferredResponse().responder })
    await buttonNamed(wrapper, '再試行').trigger('click')
    await flushPromises()
    ;(keywordInput(wrapper) as HTMLInputElement).focus()

    router.back()
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ q: 'b' })
    expect(has(wrapper, 'q1-results')).toBe(true)
    expect(document.activeElement).toBe(keywordInput(wrapper))
  })
})

describe('データソースの一覧の再試行', () => {
  /** 一覧の 503 を出して「再試行」にフォーカスして押し、応答を待たせる。 */
  async function retrySourcesAndHold() {
    respond({ sourceList: apiErrorResponse(503, 'unavailable', true) })
    const { wrapper } = await mountPage('/')
    const retried = deferredResponse()
    respond({ sourceList: retried.responder })
    const button = buttonNamed(wrapper, '再試行')
    ;(button.element as HTMLButtonElement).focus()
    await button.trigger('click')
    await flushPromises()
    return { wrapper, retried }
  }
  const rejection = { error: { code: 'invalid_request', message: 'x', retryable: false } }

  it('再試行できない失敗に変わってボタンが消えたら、入力欄へ移す', async () => {
    const { wrapper, retried } = await retrySourcesAndHold()

    retried.resolveJson(rejection, 400)
    await flushPromises()

    expect(wrapper.find('[data-testid="q1-source-filter-error"] button').exists()).toBe(false)
    expect(document.activeElement).toBe(wrapper.get('input[type="search"]').element)
  })

  it('利用者が他の要素に移っていたら奪わない', async () => {
    const { wrapper, retried } = await retrySourcesAndHold()
    const submit = buttonNamed(wrapper, '検索').element as HTMLButtonElement
    submit.focus()

    retried.resolveJson(rejection, 400)
    await flushPromises()

    expect(document.activeElement).toBe(submit)
  })
})

describe('回復の操作', () => {
  it('0 件の「データソースの選択を外す」で選択を外し、「データソースを選ぶ」へ移す', async () => {
    respond({ documents: jsonResponse(searchResults.noMatches()) })
    const { wrapper, router } = await mountPage('/?q=a&source=demo-handbook')

    await wrapper.get('[data-testid="q1-state-empty"] button').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ q: 'a' })
    expect(document.activeElement?.textContent).toContain('データソースを選ぶ')
  })

  it('414 の「データソースを選ぶ」は、選ぶメニューを開く', async () => {
    respond({ documents: () => new Response('<html></html>', { status: 414 }) })
    const { wrapper } = await mountPage('/?q=a')

    await wrapper.get('[data-testid="q1-state-error"] button').trigger('click')
    await flushPromises()

    const menu = new DOMWrapper(document.body).find('[data-testid="q1-source-menu"]')
    expect(menu.exists()).toBe(true)
  })

  it('414 でデータソースの一覧が取れないときは、選択を外す', async () => {
    respond({
      documents: () => new Response('<html></html>', { status: 414 }),
      sourceList: apiErrorResponse(500, 'internal_error'),
    })
    const { wrapper, router } = await mountPage('/?q=a&source=demo-handbook')

    await wrapper.get('[data-testid="q1-state-error"] button').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ q: 'a' })
  })

  it('400 の `q` は、入力欄のエラーにして、結果の領域には何も出さない', async () => {
    respond({
      documents: jsonResponse(
        {
          error: {
            code: 'invalid_request',
            message: 'x',
            retryable: false,
            details: { errors: [{ field: 'q' }] },
          },
        },
        400,
      ),
    })

    const { wrapper } = await mountPage('/?q=a')

    expect(wrapper.get('.search-form__error').text()).toBe(
      'キーワードは 100 文字以内で入力してください。',
    )
    expect(wrapper.get('input[type="search"]').attributes('aria-invalid')).toBe('true')
    expect(wrapper.find('h2').exists()).toBe(false)
    expect(has(wrapper, 'q1-state-error')).toBe(false)
  })
})

describe('案内と未登録', () => {
  it('URL のデータソースが 51 件以上なら、先頭の 50 件で検索して案内する', async () => {
    respond()
    const query = Array.from({ length: 51 }, (_, i) => `source=s${String(i).padStart(2, '0')}`)

    const { wrapper } = await mountPage(`/?${query.join('&')}`)

    expect(has(wrapper, 'q1-notice-url-sources')).toBe(true)
    const documents = stub.requests.filter((request) => request.url.includes('/documents'))
    expect(new URL(documents[0]?.url ?? '').searchParams.getAll('source_ids')).toHaveLength(50)
  })

  it('データソースが未登録なら、未入力の案内の代わりに状態ブロックを出し、キャラクターを出さない', async () => {
    respond({ sourceList: jsonResponse(sources.none()) })

    const { wrapper } = await mountPage('/')

    expect(wrapper.get('[data-testid="q1-state-no-sources"] h2').text()).toBe(
      '検索できるデータソースがまだありません',
    )
    expect(has(wrapper, 'q1-state-idle')).toBe(false)
    expect(wrapper.find('header img').exists()).toBe(false)
  })
})
