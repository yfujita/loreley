// 件数つきタブ(DS 4.14): タブ名に件数を添える(0 も出す・取得できないは「—」・読み込み中はスケルトン)。
// role・aria-controls・aria-selected、矢印キーで移動と同時に選択(documents 5 章)。
import { describe, expect, it } from 'vitest'
import { defineComponent, h, nextTick, ref } from 'vue'

import { mountInLayout } from '../../../../tests/support/admin/mount'
import CountTabs from './CountTabs.vue'
import { tabId, tabPanelId, type CountTabItem } from './countTabs'

const ITEMS: CountTabItem[] = [
  { id: 'skipped', label: 'スキップ', count: { kind: 'value', value: 1284 } },
  { id: 'extract-failed', label: '抽出失敗', count: { kind: 'value', value: 0 } },
  { id: 'oversize', label: '原本サイズ超過', count: { kind: 'unavailable' } },
  { id: 'summary-pending', label: '要約未生成', count: { kind: 'loading' } },
]

async function mountTabs(items: CountTabItem[] = ITEMS, selected = 'skipped') {
  const model = ref(selected)
  const events: string[] = []
  const Host = defineComponent({
    setup: () => () =>
      h(CountTabs, {
        modelValue: model.value,
        'onUpdate:modelValue': (value: string) => {
          events.push(value)
          model.value = value
        },
        items,
        label: '確認の種類',
        idPrefix: 'p',
      }),
  })
  const mounted = await mountInLayout(Host)
  return { ...mounted, model, events }
}

describe('CountTabs', () => {
  it('role=tablist(名前つき)の中に、role=tab を並べる。選択中だけ aria-selected=true', async () => {
    const { wrapper } = await mountTabs(ITEMS, 'oversize')

    const list = wrapper.find('[role="tablist"]')
    expect(list.attributes('aria-label')).toBe('確認の種類')
    const tabs = wrapper.findAll('[role="tab"]')
    expect(tabs.map((tab) => tab.attributes('aria-selected'))).toEqual([
      'false',
      'false',
      'true',
      'false',
    ])
  })

  it('タブの id と aria-controls(パネルの id)を、idPrefix から作る', async () => {
    const { wrapper } = await mountTabs()

    const first = wrapper.find('[role="tab"]')
    expect(first.attributes('id')).toBe(tabId('p', 'skipped'))
    expect(first.attributes('aria-controls')).toBe(tabPanelId('p'))
    expect(tabId('p', 'skipped')).toBe('p-tab-skipped')
    expect(tabPanelId('p')).toBe('p-panel')
  })

  it('件数: 3 桁区切り・0 は「0」・取得できないは「—」+視覚的に隠した文言・読み込み中はスケルトン+視覚的に隠した文言', async () => {
    const { wrapper } = await mountTabs()
    const tabs = wrapper.findAll('[role="tab"]')

    expect(tabs[0]?.text()).toBe('スキップ 1,284')
    expect(tabs[1]?.text()).toBe('抽出失敗 0')
    expect(tabs[2]?.text()).toBe('原本サイズ超過 —件数を取得できません')
    expect(tabs[2]?.find('.sr-only').text()).toBe('件数を取得できません')
    expect(tabs[3]?.text()).toBe('要約未生成 件数を読み込み中')
    expect(tabs[3]?.find('.skeleton-line').exists()).toBe(true)
    expect(tabs[0]?.find('.skeleton-line').exists()).toBe(false)
  })

  it('タブを押すと、その id で update:modelValue を 1 回だけ通知する。選択中を押しても通知しない', async () => {
    const { wrapper, model, events } = await mountTabs()
    const tabs = wrapper.findAll('[role="tab"]')

    await tabs[0]?.trigger('click')
    expect(events).toEqual([])
    // マウスで押すと、フォーカスも移る。フォーカスと押下の両方で通知しない(同じ選択を二重に通知しない)
    ;(tabs[1]?.element as HTMLElement).dispatchEvent(new FocusEvent('focus'))
    await tabs[1]?.trigger('click')
    await nextTick()
    expect(model.value).toBe('extract-failed')
    expect(events).toEqual(['extract-failed'])
  })

  it('矢印キーなどでタブにフォーカスが移ると、選択も移る(自動選択)', async () => {
    const { wrapper, model } = await mountTabs()
    const tabs = wrapper.findAll('[role="tab"]')

    ;(tabs[2]?.element as HTMLElement).focus()
    await nextTick()

    expect(model.value).toBe('oversize')
  })

  it('count を省略したタブは、数字ボックスを出さない(O1 のタブ。ラベルだけで、選択・矢印キーは同じ)', async () => {
    const items: CountTabItem[] = [
      { id: 'cluster', label: 'クラスタ状態' },
      { id: 'request', label: 'リクエスト送信' },
    ]
    const { wrapper, model } = await mountTabs(items, 'cluster')

    expect(wrapper.findAll('[role="tab"]').map((tab) => tab.text())).toEqual([
      'クラスタ状態',
      'リクエスト送信',
    ])
    expect(wrapper.find('.count-tabs__count').exists()).toBe(false)
    await wrapper.findAll('[role="tab"]')[1]!.trigger('click')
    expect(model.value).toBe('request')
  })
})
