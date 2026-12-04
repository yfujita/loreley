// X1 のデータソース選択: 削除中は「(削除中)」を添えて選べない。未選択は「選択してください」。
import { describe, expect, it } from 'vitest'
import { defineComponent, h, nextTick } from 'vue'

import { mountInLayout } from '../../../../../tests/support/admin/mount'
import type { SourceOption } from '../models/sourceOptions'
import SourceSelect from './SourceSelect.vue'

const option = (sourceId: string, deleting = false): SourceOption => ({
  sourceId,
  deleting,
  documentCount: { kind: 'none' },
})

async function mountSelect(modelValue: string | null, options: SourceOption[], trailing = false) {
  const events: string[] = []
  const Host = defineComponent({
    setup: () => () =>
      h(
        SourceSelect,
        {
          modelValue,
          options,
          'onUpdate:modelValue': (value: string) => events.push(value),
        },
        trailing ? { trailing: () => h('span', { class: 'probe' }, '登録文書数') } : undefined,
      ),
  })
  const mounted = await mountInLayout(Host)
  return { ...mounted, events }
}

const listItems = () => [...document.querySelectorAll<HTMLElement>('.v-list-item')]

describe('SourceSelect', () => {
  it('ラベルは「データソース」。選択中の値を出す', async () => {
    const { wrapper } = await mountSelect('demo-b', [option('demo-a'), option('demo-b')])

    expect(wrapper.find('label').text()).toBe('データソース')
    expect(wrapper.find('.v-select__selection-text').text()).toBe('demo-b')
  })

  it('未選択のときだけ「選択してください」を選択肢に持つ(選択後は持たない)', async () => {
    const unselected = await mountSelect(null, [option('demo-a')])
    expect(unselected.wrapper.find('.v-select__selection-text').text()).toBe('選択してください')
    await unselected.wrapper.find('.v-field').trigger('mousedown')
    await nextTick()
    expect(listItems().map((item) => item.textContent?.trim())).toEqual([
      '選択してください',
      'demo-a',
    ])
  })

  it('削除中のデータソースは「(削除中)」を添え、選べない(選択しても通知しない)', async () => {
    const { wrapper, events } = await mountSelect('demo-a', [option('demo-a'), option('old', true)])

    await wrapper.find('.v-field').trigger('mousedown')
    await nextTick()
    const deleting = listItems().find((item) => item.textContent?.includes('old'))
    expect(deleting?.textContent?.trim()).toBe('old(削除中)')
    expect(deleting?.classList.contains('v-list-item--disabled')).toBe(true)
    deleting?.click()
    await nextTick()
    expect(events).toEqual([])
  })

  it('選べるデータソースを選ぶと、識別子で update:modelValue', async () => {
    const { wrapper, events } = await mountSelect('demo-a', [option('demo-a'), option('demo-b')])

    await wrapper.find('.v-field').trigger('mousedown')
    await nextTick()
    listItems()
      .find((item) => item.textContent?.trim() === 'demo-b')
      ?.click()
    await nextTick()

    expect(events).toEqual(['demo-b'])
  })

  it('「選択してください」を選んでも通知しない(未選択に戻せない)', async () => {
    const { wrapper, events } = await mountSelect(null, [option('demo-a')])

    await wrapper.find('.v-field').trigger('mousedown')
    await nextTick()
    listItems()
      .find((item) => item.textContent?.trim() === '選択してください')
      ?.click()
    await nextTick()

    expect(events).toEqual([])
  })

  it('trailing スロット(登録文書数など)を、条件の右に置く', async () => {
    const { wrapper } = await mountSelect('demo-a', [option('demo-a')], true)

    expect(wrapper.find('.filter-bar__trailing .probe').exists()).toBe(true)
  })
})
