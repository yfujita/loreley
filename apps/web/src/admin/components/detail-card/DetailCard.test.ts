import { describe, expect, it } from 'vitest'
import { h } from 'vue'

import { mountInLayout } from '../../../../tests/support/admin/mount'
import DetailCard from './DetailCard.vue'

describe('DetailCard(DS 6.2)', () => {
  it('見出し(h2)に aria-labelledby を結ぶ。本文と、あれば末尾のリンク', async () => {
    const { wrapper } = await mountInLayout(DetailCard, {
      props: { title: '概要', testid: 'x-card' },
      slots: {
        default: () => h('p', { id: 'body' }, '本文'),
        footer: () => h('a', { id: 'footer' }, 'リンク'),
      },
    })

    const section = wrapper.find('[data-testid="x-card"]')
    const heading = section.find('h2')
    expect(heading.text()).toBe('概要')
    expect(section.attributes('aria-labelledby')).toBe(heading.attributes('id'))
    expect(section.find('#body').exists()).toBe(true)
    expect(section.find('#footer').exists()).toBe(true)
  })

  it('title-aside(登録結果の「確定」など)は見出しの右に置き、見出し(h2)の名前には含めない', async () => {
    const { wrapper } = await mountInLayout(DetailCard, {
      props: { title: '登録結果' },
      slots: { 'title-aside': () => h('span', { id: 'aside' }, '集計の途中') },
    })

    expect(wrapper.find('h2').text()).toBe('登録結果')
    expect(wrapper.find('h2 #aside').exists()).toBe(false)
    expect(wrapper.find('.detail-card__header #aside').exists()).toBe(true)
  })

  it('footer・title-aside がなければ出さない', async () => {
    const { wrapper } = await mountInLayout(DetailCard, { props: { title: '概要' } })

    expect(wrapper.find('.detail-card__footer').exists()).toBe(false)
    expect(wrapper.find('.detail-card__header').element.children).toHaveLength(1)
  })
})
