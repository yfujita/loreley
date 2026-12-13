// 要約の 4 行の切り詰めと開閉(UI 5.6)。jsdom にはレイアウトがないので、高さは偽物で与える。
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { mountSearch } from '../../../tests/support/search/mount'
import { useResizeObserverStub } from '../../../tests/support/shared/resizeObserverStub'
import ResultSummary from './ResultSummary.vue'

const VISIBLE_HEIGHT = 88
const observers = useResizeObserverStub()
let contentHeight = VISIBLE_HEIGHT

beforeEach(() => {
  Object.defineProperty(HTMLElement.prototype, 'scrollHeight', {
    configurable: true,
    get: () => contentHeight,
  })
  Object.defineProperty(HTMLElement.prototype, 'clientHeight', {
    configurable: true,
    get: () => VISIBLE_HEIGHT,
  })
})
afterEach(() => {
  Reflect.deleteProperty(HTMLElement.prototype, 'scrollHeight')
  Reflect.deleteProperty(HTMLElement.prototype, 'clientHeight')
})

async function mountSummary(height: number) {
  contentHeight = height
  const { wrapper } = await mountSearch(ResultSummary, {
    props: { summary: '要約の 1 行目\n2 行目', isBusy: false },
  })
  await flushPromises()
  return wrapper
}

type Summary = Awaited<ReturnType<typeof mountSummary>>

const isClamped = (wrapper: Summary) =>
  wrapper.get('p').classes().includes('result-summary__text--clamped')

describe('ResultSummary', () => {
  it('4 行に収まる要約には、ボタンを出さない', async () => {
    const wrapper = await mountSummary(VISIBLE_HEIGHT)

    expect(isClamped(wrapper)).toBe(true)
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('はみ出すときは「要約をすべて表示」で開き、同じボタンで閉じる', async () => {
    const wrapper = await mountSummary(VISIBLE_HEIGHT * 2)
    const button = wrapper.get('button')

    expect(button.text()).toBe('要約をすべて表示')
    expect(button.attributes('aria-expanded')).toBe('false')
    expect(button.attributes('aria-controls')).toBe(wrapper.get('p').attributes('id'))

    await button.trigger('click')

    expect(button.text()).toBe('要約を折りたたむ')
    expect(button.attributes('aria-expanded')).toBe('true')
    expect(isClamped(wrapper)).toBe(false)

    await button.trigger('click')

    expect(button.text()).toBe('要約をすべて表示')
    expect(isClamped(wrapper)).toBe(true)
  })

  it('幅が変わったら測り直す', async () => {
    const wrapper = await mountSummary(VISIBLE_HEIGHT)

    contentHeight = VISIBLE_HEIGHT * 2
    observers.resize('.result-summary__text', 320)
    await flushPromises()

    expect(wrapper.find('button').exists()).toBe(true)
  })

  it('取得が終わったら、閉じた状態に戻す', async () => {
    const wrapper = await mountSummary(VISIBLE_HEIGHT * 2)
    await wrapper.get('button').trigger('click')

    await wrapper.setProps({ isBusy: true })
    expect(isClamped(wrapper)).toBe(false)
    await wrapper.setProps({ isBusy: false })
    await flushPromises()

    expect(isClamped(wrapper)).toBe(true)
  })
})
