// 登録結果カードの状態タグ(jobs 2.8): 確定・集計の途中・途中までの値。未知の値・プロトタイプのキーでは、空のタグを出さない。
import { describe, expect, it } from 'vitest'

import type { Registration } from '@/admin/api'

import { registration } from '../../../../../tests/support/admin/fixtures/jobs'
import { mountInLayout } from '../../../../../tests/support/admin/mount'
import { ROUTE_STUBS } from '../../../../../tests/support/admin/routeStubs'

import RegistrationCard from './RegistrationCard.vue'

async function mountCard(phase: Registration['phase']) {
  const { wrapper } = await mountInLayout(RegistrationCard, {
    routes: ROUTE_STUBS,
    props: { registration: registration({ phase }), sourceId: 'demo-handbook', queued: false },
  })
  return wrapper
}

describe('RegistrationCard: 状態タグ', () => {
  it.each([
    ['final', '確定'],
    ['in_progress', '集計の途中'],
    ['incomplete', '途中までの値'],
  ] as const)('phase=%s: 「%s」', async (phase, label) => {
    const wrapper = await mountCard(phase)

    expect(wrapper.find('.registration-card__phase').text()).toBe(label)
  })

  it.each([null, 'brand_new', 'constructor', 'toString'])(
    'phase=%s(読めない・未知・プロトタイプのキー): タグを出さない(空のタグにしない)',
    async (phase) => {
      const wrapper = await mountCard(phase as Registration['phase'])

      expect(wrapper.find('.registration-card__phase').exists()).toBe(false)
    },
  )
})
