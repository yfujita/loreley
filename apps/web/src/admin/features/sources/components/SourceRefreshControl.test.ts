// S2 の見出しの右の「最終更新 日時+更新」(sources 1.2・1.9・1.10。#33)。
import { describe, expect, it } from 'vitest'
import { defineComponent, h, nextTick, ref } from 'vue'

import { mountInLayout } from '../../../../../tests/support/admin/mount'
import SourceRefreshControl from './SourceRefreshControl.vue'

// ローカル時刻の 2026-11-21 10:44:30(表示はブラウザのローカル時刻)
const UPDATED_AT = new Date(2026, 10, 21, 10, 44, 30).getTime()

async function mountControl(props: {
  updatedAt: number | null
  isStale?: boolean
  announcement?: string
}) {
  return mountInLayout(SourceRefreshControl, {
    props: { isStale: false, announcement: '', ...props },
  })
}

describe('SourceRefreshControl', () => {
  it('「最終更新 日時(秒まで)」を <time> で出し、続けて「更新」ボタン(DOM の順 = 見た目の順)', async () => {
    const { wrapper } = await mountControl({ updatedAt: UPDATED_AT })

    const time = wrapper.find('[data-testid="s2-updated-at"]')
    expect(time.element.tagName).toBe('TIME')
    expect(time.text()).toBe('2026-11-21 10:44:30')
    expect(time.attributes('datetime')).toBe(new Date(UPDATED_AT).toISOString())
    expect(wrapper.find('.source-refresh__stamp').text()).toBe('最終更新 2026-11-21 10:44:30')
    const group = wrapper.find('.source-refresh').element
    expect(group.children[0]?.className).toContain('source-refresh__stamp')
    expect(group.children[1]?.tagName).toBe('BUTTON')
  })

  it('日時に aria-live を付けない(自動で変わる値を読み上げさせない)', async () => {
    const { wrapper } = await mountControl({ updatedAt: UPDATED_AT })

    expect(wrapper.find('.source-refresh__stamp [aria-live]').exists()).toBe(false)
    expect(wrapper.find('.source-refresh__stamp').attributes('aria-live')).toBeUndefined()
  })

  it('再取得に失敗している間は「最終更新(成功)」', async () => {
    const { wrapper } = await mountControl({ updatedAt: UPDATED_AT, isStale: true })

    expect(wrapper.find('.source-refresh__stamp').text()).toBe('最終更新(成功) 2026-11-21 10:44:30')
  })

  it('まだ取得できていない(updatedAt が null)ときは日時を出さず、「更新」だけ出す', async () => {
    const { wrapper } = await mountControl({ updatedAt: null })

    expect(wrapper.find('.source-refresh__stamp').exists()).toBe(false)
    expect(wrapper.findAll('button').map((b) => b.text())).toEqual(['更新'])
  })

  it('「更新」: アクセシブルネームは「更新」(アイコンは aria-hidden)。無効にせず、文言もスピナーも変えない。押すと refresh を通知する', async () => {
    const { wrapper } = await mountControl({ updatedAt: UPDATED_AT })
    const button = wrapper.get('button')

    expect(button.text()).toBe('更新')
    expect(button.attributes('disabled')).toBeUndefined()
    expect(button.find('.v-icon').attributes('aria-hidden')).toBe('true')
    expect(button.find('.v-progress-circular').exists()).toBe(false)
    await button.trigger('click')
    await button.trigger('click')

    expect(wrapper.findComponent(SourceRefreshControl).emitted('refresh')).toHaveLength(2)
  })

  it('role="status" は、視覚的に隠して常に DOM に置き、通知文だけを変える', async () => {
    const announcement = ref('')
    const Host = defineComponent({
      setup: () => () =>
        h(SourceRefreshControl, {
          updatedAt: UPDATED_AT,
          isStale: false,
          announcement: announcement.value,
        }),
    })
    const { wrapper } = await mountInLayout(Host)
    const status = wrapper.get('[role="status"]')

    expect(status.classes()).toContain('sr-only')
    expect(status.text()).toBe('')

    announcement.value = 'データソース詳細を更新しました'
    await nextTick()

    expect(wrapper.get('[role="status"]').element).toBe(status.element)
    expect(status.text()).toBe('データソース詳細を更新しました')
  })
})
