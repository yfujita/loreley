// データソースの選択のメニュー(UI 5.4)。閉じたときに 1 回だけ反映する。
// Tab の循環・外側のクリックは、実ブラウザ(E2E)で確かめる。
import { DOMWrapper, flushPromises, type VueWrapper } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { VCheckbox } from 'vuetify/components'

import type { SourceOption } from '@/shared/lib/sourceFilter'

import { mountWithVuetify } from '../../../tests/support/shared/mountWithVuetify'
import { sourceOptions } from '../../../tests/support/shared/sourceOptions'
import SourceMenu from './SourceMenu.vue'

const body = () => new DOMWrapper(document.body)
const menu = () => body().get('[data-testid="q1-source-menu"]')
const checkbox = (sourceId: string) =>
  menu().get<HTMLInputElement>(`[data-testid="q1-source-option-${sourceId}"] input`)
const menuButton = (name: string) => {
  const button = menu()
    .findAll('button')
    .find((candidate) => candidate.text() === name)
  if (button === undefined) throw new Error(`no button: ${name}`)
  return button
}
const statusText = () => menu().get('[role="status"]').text()

function manySources(numSources: number): SourceOption[] {
  const [template] = sourceOptions()
  return Array.from({ length: numSources }, (_, i) => ({
    ...template!,
    source_id: `src-${String(i).padStart(2, '0')}`,
    status: 'active',
  }))
}

async function openMenu(props: { selectedIds?: string[]; sources?: readonly SourceOption[] } = {}) {
  const wrapper = mountWithVuetify(SourceMenu, {
    sources: props.sources ?? sourceOptions(),
    selectedIds: props.selectedIds ?? [],
    isDisabled: false,
  })
  const activator = wrapper.get('button')
  await activator.trigger('click')
  await flushPromises()
  return { wrapper, activator }
}

async function closeMenu(): Promise<void> {
  await menuButton('閉じる').trigger('click')
  await flushPromises()
}

const appliedOf = (wrapper: VueWrapper) => wrapper.emitted('apply')

describe('開いたとき', () => {
  it('選択肢に、ID・削除中の印・文書数・説明を出し、反映済みの選択を付ける', async () => {
    await openMenu({ selectedIds: ['demo-handbook'] })

    expect(menu().attributes('role')).toBe('dialog')
    expect(checkbox('demo-handbook').element.checked).toBe(true)
    expect(checkbox('demo-archive').element.checked).toBe(false)
    const archive = menu().get('[data-testid="q1-source-option-demo-archive"]').text()
    expect(archive).toContain('削除中')
    expect(archive).toContain('412 件')
    expect(archive).toContain('旧システムから移した文書の見本。')
    expect(menu().get('[data-testid="q1-source-option-demo-handbook"]').text()).toContain(
      '1,284 件',
    )
    expect(
      menu()
        .get('[data-testid="q1-source-option-demo-new-source"]')
        .find('.source-menu__description')
        .exists(),
    ).toBe(false)
    expect(statusText()).toBe('1 件を選択中(最大 50 件)')
  })

  it('最初のチェックボックスにフォーカスする', async () => {
    await openMenu()

    await vi.waitFor(() => expect(document.activeElement).toBe(checkbox('demo-archive').element))
  })
})

describe('反映', () => {
  it('チェックのたびには反映せず、閉じたときに 1 回だけ送る', async () => {
    const { wrapper, activator } = await openMenu()

    await checkbox('demo-handbook').setValue(true)
    await checkbox('demo-archive').setValue(true)
    expect(appliedOf(wrapper)).toBeUndefined()
    expect(statusText()).toBe('2 件を選択中(最大 50 件)')

    await closeMenu()

    expect(appliedOf(wrapper)).toEqual([[['demo-archive', 'demo-handbook']]])
    expect(activator.attributes('aria-expanded')).toBe('false')
  })

  it('開いたときと同じ選択なら、送らない', async () => {
    const { wrapper } = await openMenu({ selectedIds: ['demo-handbook'] })

    await checkbox('demo-archive').setValue(true)
    await checkbox('demo-archive').setValue(false)
    await closeMenu()

    expect(appliedOf(wrapper)).toBeUndefined()
  })

  it('中の「選択を外す」はチェックを外すだけで、閉じたときに反映する', async () => {
    const { wrapper } = await openMenu({ selectedIds: ['demo-handbook', 'unknown'] })

    await menuButton('データソースの選択を外す').trigger('click')
    expect(checkbox('demo-handbook').element.checked).toBe(false)
    expect(appliedOf(wrapper)).toBeUndefined()

    await closeMenu()
    expect(appliedOf(wrapper)).toEqual([[[]]])
  })

  it('Esc で閉じても反映する', async () => {
    const { wrapper } = await openMenu()
    await checkbox('demo-handbook').setValue(true)

    await checkbox('demo-handbook').trigger('keydown', { key: 'Escape' })
    await flushPromises()

    expect(appliedOf(wrapper)).toEqual([[['demo-handbook']]])
  })

  it('開いている間に反映済みの選択が変わったら、そちらを正にして古い下書きを送らない', async () => {
    const { wrapper } = await openMenu({ selectedIds: ['demo-handbook'] })
    await checkbox('demo-archive').setValue(true)

    await wrapper.setProps({ selectedIds: [] })
    expect(checkbox('demo-handbook').element.checked).toBe(false)
    expect(checkbox('demo-archive').element.checked).toBe(false)
    await closeMenu()

    expect(appliedOf(wrapper)).toBeUndefined()
  })
})

describe('ブラウザの「戻る」', () => {
  it('下書きを反映せずに閉じる。次に開くと反映済みの選択から始まる', async () => {
    const { wrapper, activator } = await openMenu({ selectedIds: ['demo-handbook'] })
    await checkbox('demo-archive').setValue(true)

    window.dispatchEvent(new PopStateEvent('popstate'))
    await flushPromises()

    expect(activator.attributes('aria-expanded')).toBe('false')
    expect(appliedOf(wrapper)).toBeUndefined()

    // Vuetify は、閉じた直後の 50 ミリ秒は起動ボタンの押下を無視するので、開くまで押し直す。
    await vi.waitFor(async () => {
      await activator.trigger('click')
      expect(activator.attributes('aria-expanded')).toBe('true')
    })
    await flushPromises()
    expect(checkbox('demo-archive').element.checked).toBe(false)
    expect(checkbox('demo-handbook').element.checked).toBe(true)
  })
})

describe('50 件の上限', () => {
  const items = manySources(52)
  const fifty = items.slice(0, 50).map((source) => source.source_id)

  it('選んでいない選択肢を `aria-disabled` にして理由を結び、押しても選ばない', async () => {
    const { wrapper } = await openMenu({ sources: items, selectedIds: fifty })

    const rest = checkbox('src-50')
    expect(rest.attributes('aria-disabled')).toBe('true')
    expect(rest.attributes('disabled')).toBeUndefined()
    const reason = body().get(`[id="${rest.attributes('aria-describedby')}"]`)
    expect(reason.text()).toBe(
      '選べるのは 50 件までです。ほかを選ぶには、どれかの選択を外してください。',
    )

    rest.element.click()
    await menu().get('[data-testid="q1-source-option-src-50"] label').trigger('click')
    await flushPromises()

    expect(rest.element.checked).toBe(false)
    expect(statusText()).toBe('50 件を選択中(最大 50 件)')
    await closeMenu()
    expect(appliedOf(wrapper)).toBeUndefined()
  })

  it('選んでいない選択肢の `update:model-value` が届いても、選択を増やさない', async () => {
    const { wrapper } = await openMenu({ sources: items, selectedIds: fifty })

    wrapper.findAllComponents(VCheckbox)[50]!.vm.$emit('update:modelValue', true)
    await flushPromises()

    expect(statusText()).toBe('50 件を選択中(最大 50 件)')
    await closeMenu()
    expect(appliedOf(wrapper)).toBeUndefined()
  })

  it('1 件外せば選べるようになる', async () => {
    await openMenu({ sources: items, selectedIds: fifty })

    await checkbox('src-00').setValue(false)

    expect(checkbox('src-50').attributes('aria-disabled')).not.toBe('true')
    expect(menu().text()).not.toContain('選べるのは 50 件までです')
  })
})

describe('起動ボタン', () => {
  it('`isDisabled` のときは開けない', async () => {
    const wrapper = mountWithVuetify(SourceMenu, {
      sources: [],
      selectedIds: [],
      isDisabled: true,
    })

    expect(wrapper.get('button').attributes('disabled')).toBeDefined()
    expect((wrapper.vm as unknown as { focusButton: () => boolean }).focusButton()).toBe(false)
  })
})

describe('`commit()`', () => {
  const commit = async (wrapper: VueWrapper) => {
    ;(wrapper.vm as unknown as { commit: () => void }).commit()
    await flushPromises()
  }

  it('開いたまま呼ぶと、待たずに反映して閉じ、閉じる処理で重ねて送らない', async () => {
    const { wrapper, activator } = await openMenu()
    await checkbox('demo-handbook').setValue(true)

    ;(wrapper.vm as unknown as { commit: () => void }).commit()

    expect(appliedOf(wrapper)).toEqual([[['demo-handbook']]])
    await flushPromises()
    expect(appliedOf(wrapper)).toHaveLength(1)
    expect(activator.attributes('aria-expanded')).toBe('false')
  })

  it('閉じた直後(反映の前)に呼んでも、待たずに反映し、反映は 1 回', async () => {
    const { wrapper } = await openMenu()
    await checkbox('demo-handbook').setValue(true)

    // 閉じる操作の `watch` が動く前。送信する画面は、呼んだ直後に選択を読む。
    ;(menuButton('閉じる').element as HTMLButtonElement).click()
    ;(wrapper.vm as unknown as { commit: () => void }).commit()

    expect(appliedOf(wrapper)).toEqual([[['demo-handbook']]])
    await flushPromises()
    expect(appliedOf(wrapper)).toHaveLength(1)
  })

  it('変更がなければ送らない', async () => {
    const { wrapper } = await openMenu({ selectedIds: ['demo-handbook'] })

    await commit(wrapper)

    expect(appliedOf(wrapper)).toBeUndefined()
  })

  it('反映して閉じた後に選択を外しても、古い下書きを戻さない', async () => {
    const { wrapper } = await openMenu()
    await checkbox('demo-handbook').setValue(true)
    await closeMenu()
    await wrapper.setProps({ selectedIds: ['demo-handbook'] })
    await wrapper.setProps({ selectedIds: [] })

    await commit(wrapper)

    expect(appliedOf(wrapper)).toEqual([[['demo-handbook']]])
  })
})

describe('説明文', () => {
  it('指定がなければ Search View の文、指定すればその文', async () => {
    const { wrapper } = await openMenu()
    expect(menu().text()).toContain('複数選べます。閉じると結果に反映します。')

    await wrapper.setProps({ caption: '別の説明' })

    expect(menu().text()).toContain('別の説明')
    expect(menu().text()).not.toContain('結果に反映します')
  })
})
