// 選択中のデータソースのタグの一覧。あふれているときだけ、キーボードで止まる。
import { describe, expect, it } from 'vitest'
import { nextTick } from 'vue'

import { mountWithVuetify } from '../../../tests/support/shared/mountWithVuetify'
import { useResizeObserverStub } from '../../../tests/support/shared/resizeObserverStub'
import { sourceOptions } from '../../../tests/support/shared/sourceOptions'
import SourceTagList from './SourceTagList.vue'

const observer = useResizeObserverStub()

/** jsdom はレイアウトしないので、高さを与える。 */
function setHeights(element: Element, scrollHeight: number, clientHeight: number): void {
  Object.defineProperties(element, {
    scrollHeight: { configurable: true, value: scrollHeight },
    clientHeight: { configurable: true, value: clientHeight },
  })
}

const mountList = (sourceIds: string[], unlistedIds?: string[]) =>
  mountWithVuetify(SourceTagList, { sourceIds, sources: sourceOptions(), unlistedIds })

describe('SourceTagList', () => {
  it('件数を名前にし、削除中と一覧にないことの印を付ける', () => {
    const wrapper = mountList(['demo-archive', 'gone'], ['gone'])

    expect(wrapper.attributes('aria-label')).toBe('選択中のデータソース(2 件)')
    expect(wrapper.findAll('li').map((item) => item.text())).toEqual([
      'demo-archive削除中',
      'gone 一覧にありません',
    ])
  })

  it('あふれているときだけ `tabindex="0"`', async () => {
    const wrapper = mountList(['demo-handbook'])
    setHeights(wrapper.element, 68, 68)
    observer.resize('.source-tag-list', 300)
    await nextTick()
    expect(wrapper.attributes('tabindex')).toBeUndefined()

    setHeights(wrapper.element, 120, 68)
    observer.resize('.source-tag-list', 200)
    await nextTick()
    expect(wrapper.attributes('tabindex')).toBe('0')
  })

  it('高さが上限のままタグが増えたときも、判定し直す', async () => {
    const wrapper = mountList(['demo-handbook'])
    setHeights(wrapper.element, 120, 68)

    await wrapper.setProps({ sourceIds: ['demo-archive', 'demo-handbook'] })
    await nextTick()

    expect(wrapper.attributes('tabindex')).toBe('0')
  })
})
