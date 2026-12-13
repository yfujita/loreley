// 読み込んだ本文(UI 6.3・6.4)。区切り・最後・続きの失敗・本文がない文書。フォーカスの移動はページのテストと E2E。
import { describe, expect, it } from 'vitest'

import type { DocumentContentResponse } from '@/search/api'
import type { SearchErrorView } from '@/search/lib/errorView'

import { documentContent } from '../../../tests/support/search/fixtures/documentContent'
import { mountSearch } from '../../../tests/support/search/mount'
import PreviewBody from './PreviewBody.vue'

async function mountBody({
  pages = [documentContent.firstPage()],
  moreError = null,
  isLoadingMore = false,
}: {
  pages?: DocumentContentResponse[]
  moreError?: SearchErrorView | null
  isLoadingMore?: boolean
} = {}) {
  const { wrapper } = await mountSearch(PreviewBody, {
    props: { pages, moreError, isLoadingMore },
  })
  return wrapper
}

const statusText = (wrapper: Awaited<ReturnType<typeof mountBody>>) =>
  wrapper.get('[role="status"]').text()

describe('本文', () => {
  it('範囲ごとに 1 つの span にし、間に文字を足さない', async () => {
    const pages = [documentContent.firstPage(), documentContent.lastPage()]

    const wrapper = await mountBody({ pages })

    const spans = wrapper.findAll('[data-testid="q2-content"] > span')
    expect(spans.map((span) => span.element.textContent)).toEqual(pages.map((page) => page.content))
    expect(wrapper.get('[data-testid="q2-content"]').element.textContent).toBe(
      pages.map((page) => page.content).join(''),
    )
  })

  it('HTML の断片は、要素にせず文字として出す', async () => {
    const wrapper = await mountBody({
      pages: [{ ...documentContent.firstPage(), content: '<img src=x onerror=alert(1)>' }],
    })

    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.get('[data-testid="q2-content"]').text()).toBe('<img src=x onerror=alert(1)>')
  })
})

describe('続きと最後', () => {
  it('続きがあるときは、読み込んだ量と「続きを読み込む」を出し、何も知らせない', async () => {
    const page = { ...documentContent.firstPage(), next_offset: 10000, total_length: 48213 }

    const wrapper = await mountBody({ pages: [page] })

    expect(wrapper.text()).toContain('48,213 文字のうち 10,000 文字を表示しています。')
    await wrapper.get('[data-testid="q2-load-more"]').trigger('click')
    expect(wrapper.emitted('loadMore')).toHaveLength(1)
    expect(statusText(wrapper)).toBe('')
  })

  it('取得中は `aria-disabled` にして押しても送らず、status は `aria-busy` の外に置く', async () => {
    const wrapper = await mountBody({ isLoadingMore: true })

    const button = wrapper.get('[data-testid="q2-load-more"]')
    expect(button.text()).toBe('読み込んでいます')
    expect(button.attributes('aria-disabled')).toBe('true')
    expect(button.attributes('disabled')).toBeUndefined()
    await button.trigger('click')
    expect(wrapper.emitted('loadMore')).toBeUndefined()
    expect(wrapper.get('[aria-busy="true"]').find('[role="status"]').exists()).toBe(false)
    expect(statusText(wrapper)).toBe('続きを読み込んでいます')
  })

  it('最後まで読んだら、ボタンを消して終わりの文にし、知らせる', async () => {
    const pages = [documentContent.firstPage(), documentContent.lastPage()]
    const total = documentContent.lastPage().total_length

    const wrapper = await mountBody({ pages })

    expect(wrapper.find('[data-testid="q2-load-more"]').exists()).toBe(false)
    expect(wrapper.text()).toContain(`本文の終わりです(${total} 文字)。`)
    expect(statusText(wrapper)).toBe(`続きを読み込みました。本文の終わりです(${total} 文字)`)
    expect(wrapper.find('[data-testid="q2-truncated"]').exists()).toBe(false)
  })

  it('途中の追記は、読み込んだ量を知らせる', async () => {
    const pages = [
      { ...documentContent.firstPage(), next_offset: 10000, total_length: 48213 },
      { ...documentContent.lastPage(), offset: 10000, next_offset: 20000, total_length: 48213 },
    ]

    const wrapper = await mountBody({ pages })

    expect(statusText(wrapper)).toBe('続きを読み込みました(20,000 / 48,213 文字)')
  })

  it('切り詰めた文書は、終わりの後に案内を出す(role は付けない)', async () => {
    const wrapper = await mountBody({
      pages: [{ ...documentContent.lastPage(), truncated: true }],
    })

    const notice = wrapper.get('[data-testid="q2-truncated"]')
    expect(notice.text()).toContain('これより後ろの本文は保存されていません。')
    expect(notice.attributes('role')).toBeUndefined()
  })
})

describe('続きの失敗', () => {
  it.each([
    {
      kind: 'unavailable',
      isRetryable: true,
      message: '検索サービスが一時的に利用できません。しばらくしてから再試行してください。',
    },
    {
      kind: 'unexpected_rejection',
      isRetryable: false,
      message: '予期しないエラーが発生しました。ダイアログを閉じて、開き直してください。',
    },
    {
      kind: 'document_not_found',
      isRetryable: false,
      message: 'この文書は削除されたか、見つかりません。',
    },
  ] as const)('$kind は本文を残してアラートにする', async ({ kind, isRetryable, message }) => {
    const wrapper = await mountBody({ moreError: { kind, isRetryable, note: 'HTTP 000' } })

    const alert = wrapper.get('[data-testid="q2-more-error"]')
    expect(alert.attributes('role')).toBe('alert')
    expect(alert.findAll('p').map((line) => line.text())).toEqual([
      '続きを読み込めませんでした',
      message,
      'HTTP 000',
    ])
    expect(alert.find('button').exists()).toBe(isRetryable)
    expect(wrapper.find('[data-testid="q2-content"]').exists()).toBe(true)
    expect(wrapper.find('[data-testid="q2-load-more"]').exists()).toBe(false)
    expect(statusText(wrapper)).toBe('')
  })

  it('「再試行」は同じ取得を頼み、送信中は押しても送らない', async () => {
    const moreError = { kind: 'network', isRetryable: true, note: null } as const
    const wrapper = await mountBody({ moreError })
    const retry = wrapper.get('[data-testid="q2-more-error"] button')

    await retry.trigger('click')
    expect(wrapper.emitted('loadMore')).toHaveLength(1)

    await wrapper.setProps({ isLoadingMore: true })
    expect(retry.text()).toBe('再試行しています')
    expect(retry.attributes('aria-disabled')).toBe('true')
    await retry.trigger('click')
    expect(wrapper.emitted('loadMore')).toHaveLength(1)
  })
})

describe('本文がない文書', () => {
  it('抽出できない(content=null)', async () => {
    const wrapper = await mountBody({ pages: [documentContent.noContent()] })

    const block = wrapper.get('[data-testid="q2-state-no-content"]')
    expect(block.text()).toContain('本文を抽出できなかったため、プレビューできません')
    expect(block.attributes('role')).toBeUndefined()
    expect(wrapper.find('[data-testid="q2-content"]').exists()).toBe(false)
  })

  it('本文が空', async () => {
    const wrapper = await mountBody({
      pages: [{ ...documentContent.lastPage(), content: '', total_length: 0, offset: 0 }],
    })

    expect(wrapper.get('[data-testid="q2-state-empty"]').text()).toContain('本文が空です')
    expect(wrapper.find('[data-testid="q2-content"]').exists()).toBe(false)
  })
})
