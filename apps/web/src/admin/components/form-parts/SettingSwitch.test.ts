import { describe, expect, it } from 'vitest'
import { defineComponent, h, ref } from 'vue'

import { mountInLayout } from '../../../../tests/support/admin/mount'
import SettingSwitch from './SettingSwitch.vue'

async function mountSwitch(
  initial = false,
  overrides: Partial<InstanceType<typeof SettingSwitch>['$props']> = {},
) {
  const model = ref(initial)
  const Host = defineComponent({
    setup: () => () =>
      h(SettingSwitch, {
        modelValue: model.value,
        'onUpdate:modelValue': (value: boolean) => (model.value = value),
        label: 'シンボリックリンクをたどる',
        help: 'オフ(既定)のときは、たどりません。',
        warning: 'オンにすると、リンクの先も対象になります。',
        defaultValue: false,
        testid: 'switch',
        ...overrides,
      }),
  })
  const mounted = await mountInLayout(Host)
  return { ...mounted, model }
}

describe('SettingSwitch(DS 4.19)', () => {
  it('role="switch" の input。状態の文字は aria-hidden で、既定と同じときだけ「(既定)」', async () => {
    const { wrapper } = await mountSwitch(false)

    expect(wrapper.get('input').attributes('role')).toBe('switch')
    const state = wrapper.get('.setting-switch__state')
    expect(state.text()).toBe('オフ(既定)')
    expect(state.attributes('aria-hidden')).toBe('true')

    await wrapper.get('input').setValue(true)
    expect(wrapper.get('.setting-switch__state').text()).toBe('オン')
  })

  it('警告文は、オンにしたときだけ出す。説明文は常に出し、どちらも aria-describedby に結ぶ', async () => {
    const { wrapper, model } = await mountSwitch(false)
    expect(wrapper.text()).not.toContain('オンにすると、リンクの先も対象になります。')
    const helpId = wrapper.get('.setting-switch p').attributes('id') as string
    expect(wrapper.get('input').attributes('aria-describedby')).toBe(helpId)

    await wrapper.get('input').setValue(true)

    expect(model.value).toBe(true)
    const warning = wrapper.get('.setting-switch__warning')
    expect(warning.text()).toContain('オンにすると、リンクの先も対象になります。')
    expect(wrapper.get('input').attributes('aria-describedby')).toBe(
      `${helpId} ${warning.attributes('id')}`,
    )
  })

  it('ラベルを押しても切り替わる', async () => {
    const { wrapper, model } = await mountSwitch(false)

    await wrapper.get('label').trigger('click')

    expect(model.value).toBe(true)
  })
})

describe('SettingSwitch: 警告を出す側と、状態の文字の読み上げ(sources v0.4 2.7)', () => {
  it('warningValue=false なら、オフのときだけ警告を出し、状態の文字と合わせて aria-describedby に結ぶ', async () => {
    const { wrapper } = await mountSwitch(true, {
      help: '説明',
      warning: 'オフの警告',
      warningValue: false,
      describesState: true,
      defaultValue: true,
    })
    const describedTexts = () =>
      (wrapper.get('input').attributes('aria-describedby') ?? '')
        .split(' ')
        .map((id) => wrapper.get(`#${id}`).text())

    expect(describedTexts()).toEqual(['オン(既定)', '説明'])

    await wrapper.get('input').setValue(false)

    expect(describedTexts()).toEqual(['オフ', '説明', 'オフの警告'])
  })
})
