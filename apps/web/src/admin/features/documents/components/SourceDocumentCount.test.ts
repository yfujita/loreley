// 登録文書数(AF-15): 3 桁区切り+「件」。取得できないは「—」+隠した文言。読み込み中はスケルトン。
import { describe, expect, it } from 'vitest'

import type { CountTabCount } from '@/admin/components/count-tabs/countTabs'

import { mountInLayout } from '../../../../../tests/support/admin/mount'
import SourceDocumentCount from './SourceDocumentCount.vue'

async function mountCount(count: CountTabCount) {
  return mountInLayout(SourceDocumentCount, { props: { count } })
}

describe('SourceDocumentCount(AF-15)', () => {
  it('値: ラベル「登録文書数」+3 桁区切り+「件」。0 も出す', async () => {
    const { wrapper } = await mountCount({ kind: 'value', value: 1284 })
    expect(wrapper.text()).toBe('登録文書数1,284 件')

    const zero = await mountCount({ kind: 'value', value: 0 })
    expect(zero.wrapper.text()).toBe('登録文書数0 件')
  })

  it('取得できない: 「—」+視覚的に隠した「取得できません」(件は出さない)', async () => {
    const { wrapper } = await mountCount({ kind: 'unavailable' })

    expect(wrapper.text()).toBe('登録文書数—取得できません')
    expect(wrapper.find('.sr-only').text()).toBe('取得できません')
    expect(wrapper.text()).not.toContain('件')
  })

  it('読み込み中: スケルトン+role=status の隠した文言', async () => {
    const { wrapper } = await mountCount({ kind: 'loading' })

    expect(wrapper.find('.skeleton-line').exists()).toBe(true)
    expect(wrapper.find('[role="status"]').text()).toBe('登録文書数を読み込み中')
  })
})
