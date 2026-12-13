// Q1 と Q2 のつなぎ(UI 6 章、SFE 5.8)。開閉・取得・破棄と、フォーカスの移動。
// 閉じ方ごとのフォーカスの戻り・Tab の順・全画面は、実ブラウザ(E2E)で確かめる。
import { DOMWrapper, flushPromises, type VueWrapper } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  apiErrorResponse,
  deferredResponse,
  jsonResponse,
  useSearchFetchStub,
  type Responder,
} from '../../../tests/support/search/fetchStub'
import { documentContent } from '../../../tests/support/search/fixtures/documentContent'
import { searchResults } from '../../../tests/support/search/fixtures/searchResults'
import { sources } from '../../../tests/support/search/fixtures/sources'
import { mountSearch } from '../../../tests/support/search/mount'
import SearchPage from './SearchPage.vue'

const stub = useSearchFetchStub()

function respond({
  document: content = jsonResponse(documentContent.firstPage()),
  documents = jsonResponse(searchResults.mixed()),
  sourceList = jsonResponse(sources.list()),
}: { document?: Responder; documents?: Responder; sourceList?: Responder } = {}): void {
  stub.respondWith((request) => {
    const { pathname } = new URL(request.url)
    if (pathname.endsWith('/sources')) return sourceList(request)
    if (pathname.endsWith('/documents')) return documents(request)
    return content(request)
  })
}

const documentRequests = () =>
  stub.requests.filter((request) => request.url.includes('/documents/'))
const offsetOf = (request: Request | undefined) =>
  new URL(request?.url ?? '').searchParams.get('offset')

const body = () => new DOMWrapper(document.body)
const dialog = () => body().find('[data-testid="dlg-preview"]')
const inDialog = (selector: string) => body().get(`[data-testid="dlg-preview"] ${selector}`)
const loadMoreButton = () => inDialog('[data-testid="q2-load-more"]')
const isShown = (testId: string) => body().find(`[data-testid="${testId}"]`).exists()

async function mountPage(initialPath = '/?q=a', previousPath = '/') {
  const mounted = await mountSearch(SearchPage, { initialPath, previousPath })
  await flushPromises()
  return mounted
}

async function openPreview(wrapper: VueWrapper, documentId = 'doc-expense') {
  const opener = wrapper.get(`[data-testid="q1-row-${documentId}"] .result-row__actions button`)
  ;(opener.element as HTMLButtonElement).focus()
  await opener.trigger('click')
  await flushPromises()
  // 開く動きが終わると見出しにフォーカスする。待たないと、後の操作のフォーカスを奪う。
  await vi.waitFor(() => expect(document.activeElement).toBe(inDialog('h2').element))
  return opener
}

async function closePreview(): Promise<void> {
  await inDialog('button[aria-label="閉じる"]').trigger('click')
  await vi.waitFor(() => expect(dialog().exists()).toBe(false))
}

async function pressAndSettle(button: Omit<DOMWrapper<Element>, 'exists'>): Promise<void> {
  ;(button.element as HTMLButtonElement).focus()
  await button.trigger('click')
  await flushPromises()
}

describe('開く・閉じる', () => {
  it('開くと本文を取得し、見出しにフォーカスする', async () => {
    respond()
    const { wrapper } = await mountPage()

    await openPreview(wrapper)

    expect(documentRequests().map(offsetOf)).toEqual(['0'])
    expect(inDialog('[data-testid="q2-content"]').element.textContent).toBe(
      documentContent.firstPage().content,
    )
    expect(document.activeElement).toBe(inDialog('h2').element)
  })

  it('閉じると、開いたボタンへフォーカスを戻し、本文を捨てる', async () => {
    respond()
    const { wrapper, queryClient } = await mountPage()
    const opener = await openPreview(wrapper)
    respond({ document: jsonResponse(documentContent.lastPage()) })
    await pressAndSettle(loadMoreButton())

    await closePreview()

    expect(document.activeElement).toBe(opener.element)
    await vi.waitFor(() =>
      expect(
        queryClient.getQueryCache().find({ queryKey: ['search', 'document', 'doc-expense'] }),
      ).toBeUndefined(),
    )

    respond()
    await openPreview(wrapper)

    expect(documentRequests().map(offsetOf).at(-1)).toBe('0')
    expect(inDialog('[data-testid="q2-content"]').element.textContent).toBe(
      documentContent.firstPage().content,
    )
  })

  it('取得中に閉じると、要求を中断する', async () => {
    respond({ document: deferredResponse().responder })
    const { wrapper } = await mountPage()
    await openPreview(wrapper)

    await closePreview()

    await vi.waitFor(() => expect(documentRequests()[0]?.signal.aborted).toBe(true))
  })

  it('開いている間に条件が変わったら(「戻る」)、閉じる', async () => {
    respond()
    const { wrapper, router } = await mountPage()
    await openPreview(wrapper)

    router.back()

    await vi.waitFor(() => expect(dialog().exists()).toBe(false))
  })
})

/** `offset` に合わせたページを返す(全 25 件)。 */
const paged: Responder = (request) => {
  const offset = Number(new URL(request.url).searchParams.get('offset') ?? 0)
  return jsonResponse(searchResults.page(offset, 25))(request)
}

const countHeading = (wrapper: VueWrapper) => wrapper.get('h2').element as HTMLElement

describe('閉じた後のフォーカス', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('ページの移動の取得が開いている間に終わったら、閉じた後に件数行の見出しへ移す', async () => {
    respond({ documents: paged })
    const { wrapper } = await mountPage()
    const next = deferredResponse()
    respond({ documents: next.responder })
    await wrapper.get('button[aria-label="2ページ目に移動"]').trigger('click')
    await flushPromises()
    await openPreview(wrapper, 'doc-1')
    const scrollIntoView = vi.spyOn(Element.prototype, 'scrollIntoView')

    next.resolveJson(searchResults.page(10, 25))
    await flushPromises()

    expect(wrapper.find('[data-testid="q1-row-doc-11"]').exists()).toBe(true)
    expect(document.activeElement).toBe(inDialog('h2').element)
    expect(scrollIntoView).not.toHaveBeenCalled()

    await closePreview()

    await vi.waitFor(() => expect(document.activeElement).toBe(countHeading(wrapper)))
    expect(scrollIntoView).toHaveBeenCalledOnce()
  })

  it('「戻る」で閉じて開いたボタンがなくなったら、画面を動かさずに件数行の見出しへ移す', async () => {
    respond({
      documents: (request) =>
        new URL(request.url).searchParams.get('q') === 'b'
          ? paged(request)
          : jsonResponse(searchResults.mixed())(request),
    })
    const { wrapper, router } = await mountPage('/?q=a', '/?q=b')
    await openPreview(wrapper)
    const scrollIntoView = vi.spyOn(Element.prototype, 'scrollIntoView')
    const focus = vi.spyOn(HTMLElement.prototype, 'focus')

    router.back()
    await vi.waitFor(() => expect(dialog().exists()).toBe(false))

    expect(document.activeElement).toBe(countHeading(wrapper))
    expect(focus).toHaveBeenLastCalledWith({ preventScroll: true })
    expect(scrollIntoView).not.toHaveBeenCalled()
  })

  it('件数行の見出しもなければ、キーワードの入力欄へ移す', async () => {
    respond()
    const { wrapper, router } = await mountPage()
    await openPreview(wrapper)
    const focus = vi.spyOn(HTMLElement.prototype, 'focus')

    router.back()
    await vi.waitFor(() => expect(dialog().exists()).toBe(false))

    expect(wrapper.find('h2').exists()).toBe(false)
    expect(document.activeElement).toBe(wrapper.get('input[type="search"]').element)
    expect(focus).toHaveBeenLastCalledWith({ preventScroll: true })
  })
})

describe('続きの読み込み', () => {
  it('続きの失敗は、本文を残して末尾に出す(全体の失敗にしない)。同じ offset で再試行できる', async () => {
    respond()
    const { wrapper } = await mountPage()
    await openPreview(wrapper)
    respond({ document: apiErrorResponse(503, 'unavailable', true) })

    await pressAndSettle(loadMoreButton())

    expect(isShown('q2-more-error')).toBe(true)
    expect(isShown('q2-state-error')).toBe(false)
    expect(inDialog('[data-testid="q2-content"]').element.textContent).toBe(
      documentContent.firstPage().content,
    )
    const retry = inDialog('[data-testid="q2-more-error"] button')
    expect(document.activeElement).toBe(retry.element)

    respond({ document: jsonResponse(documentContent.lastPage()) })
    await pressAndSettle(retry)

    expect(documentRequests().map(offsetOf)).toEqual([
      '0',
      String(documentContent.firstPage().next_offset),
      String(documentContent.firstPage().next_offset),
    ])
    expect(isShown('q2-more-error')).toBe(false)
    expect(inDialog('[data-testid="q2-content"]').element.textContent).toBe(
      `${documentContent.firstPage().content}${documentContent.lastPage().content}`,
    )
  })

  it('取得中に何度押しても、要求は 1 回', async () => {
    respond()
    const { wrapper } = await mountPage()
    await openPreview(wrapper)
    respond({ document: deferredResponse().responder })

    await pressAndSettle(loadMoreButton())
    await pressAndSettle(loadMoreButton())

    expect(documentRequests()).toHaveLength(2)
    expect(document.activeElement).toBe(loadMoreButton().element)
  })

  it('最後まで読んでボタンが消えたら、本文の領域へフォーカスを移す', async () => {
    respond()
    const { wrapper } = await mountPage()
    await openPreview(wrapper)
    respond({ document: jsonResponse(documentContent.lastPage()) })

    await pressAndSettle(loadMoreButton())

    expect(document.activeElement).toBe(inDialog('[role="region"]').element)
  })

  it('利用者が他の操作に移っていたら、フォーカスを奪わない', async () => {
    respond()
    const { wrapper } = await mountPage()
    await openPreview(wrapper)
    const next = deferredResponse()
    respond({ document: next.responder })
    await pressAndSettle(loadMoreButton())
    const closeButton = inDialog('button[aria-label="閉じる"]').element as HTMLButtonElement
    closeButton.focus()

    next.resolveJson(documentContent.lastPage())
    await flushPromises()

    expect(document.activeElement).toBe(closeButton)
  })
})

describe('最初の読み込みの再試行', () => {
  it('成功してボタンが消えたら、見出しへフォーカスを移す', async () => {
    respond({ document: apiErrorResponse(503, 'unavailable', true) })
    const { wrapper } = await mountPage()
    await openPreview(wrapper)
    respond()

    await pressAndSettle(inDialog('[data-testid="q2-state-error"] button'))

    expect(isShown('q2-content')).toBe(true)
    expect(document.activeElement).toBe(inDialog('h2').element)
  })
})

describe('データソースの一覧の「再試行」', () => {
  const failed = apiErrorResponse(503, 'unavailable', true)

  async function retrySources(next: Responder) {
    respond({ sourceList: failed })
    const mounted = await mountPage()
    const retry = mounted.wrapper.get('[data-testid="q1-source-filter-error"] button')
    respond({ sourceList: next })
    await pressAndSettle(retry)
    return mounted
  }

  it('成功したら、「データソースを選ぶ」へフォーカスを移す', async () => {
    const { wrapper } = await retrySources(jsonResponse(sources.list()))

    expect(wrapper.find('[data-testid="q1-source-filter-error"]').exists()).toBe(false)
    expect(document.activeElement?.textContent).toContain('データソースを選ぶ')
  })

  it('待っている間に他の要素へ移っていたら、奪わない', async () => {
    const next = deferredResponse()
    const { wrapper } = await retrySources(next.responder)
    const keyword = wrapper.get('input[type="search"]').element as HTMLInputElement
    keyword.focus()

    next.resolveJson(sources.list())
    await flushPromises()

    expect(wrapper.find('[data-testid="q1-source-filter-error"]').exists()).toBe(false)
    expect(document.activeElement).toBe(keyword)
  })

  it('0 件で「選ぶ」がなければ、キーワードの入力欄へ移す', async () => {
    const { wrapper } = await retrySources(jsonResponse(sources.none()))

    expect(document.activeElement).toBe(wrapper.get('input[type="search"]').element)
  })

  it('また失敗したら、フォーカスは「再試行」に残る', async () => {
    const { wrapper } = await retrySources(failed)

    expect(document.activeElement).toBe(
      wrapper.get('[data-testid="q1-source-filter-error"] button').element,
    )
  })
})
