// 画面の形(SFE v0.2 4.3)。`data-view` を切り替えても中の要素を作り直さない。
import { describe, expect, it } from 'vitest'

import jumpUrl from '@/shared/assets/mascot/mascot-jump.jpg'

import { mountSearch } from '../../../tests/support/search/mount'
import SearchShell from './SearchShell.vue'

async function mountShell(props: { view: 'idle' | 'results'; isMascotShown: boolean }) {
  const { wrapper } = await mountSearch(SearchShell, {
    props,
    slots: { search: '<input id="probe" />', default: '<p id="content">本文</p>' },
  })
  return wrapper
}

describe('SearchShell', () => {
  it('`header` にロゴと検索、`main` の最初に `h1` を置く', async () => {
    const wrapper = await mountShell({ view: 'idle', isMascotShown: false })

    expect(wrapper.get('[data-view]').attributes('data-view')).toBe('idle')
    expect(wrapper.find('header #probe').exists()).toBe(true)
    expect(wrapper.get('main').element.firstElementChild?.tagName).toBe('H1')
    expect(wrapper.get('h1').text()).toBe('文書を検索')
    expect(wrapper.get('main #content').text()).toBe('本文')
  })

  it('未入力の画面のロゴは、見出しにもリンクにもしない', async () => {
    const wrapper = await mountShell({ view: 'idle', isMascotShown: false })

    const header = wrapper.get('header')
    expect(header.text()).toContain('Loreley')
    expect(header.findAll('a, h1, h2, h3, button')).toHaveLength(0)
  })

  it('検索後のロゴは、検索のトップへのリンクで、見出しにはしない', async () => {
    const wrapper = await mountShell({ view: 'results', isMascotShown: false })

    const links = wrapper.findAll('header a')
    expect(links).toHaveLength(1)
    expect(links[0].attributes('href')).toBe('/search/')
    expect(links[0].text()).toContain('Loreley')
    expect(links[0].text()).toContain('(トップページへ戻る)')
    expect(wrapper.findAll('header :is(h1, h2, h3)')).toHaveLength(0)
  })

  it('形を切り替えても、検索の欄は同じ要素で、フォーカスが残る', async () => {
    const wrapper = await mountShell({ view: 'idle', isMascotShown: true })
    const input = wrapper.get<HTMLInputElement>('#probe').element
    input.focus()

    await wrapper.setProps({ view: 'results', isMascotShown: false })

    expect(wrapper.get('[data-view]').attributes('data-view')).toBe('results')
    expect(wrapper.get('#probe').element).toBe(input)
    expect(document.activeElement).toBe(input)
  })

  it('キャラクターは装飾の画像(`alt` は空)で、指定されたときだけ出す', async () => {
    const wrapper = await mountShell({ view: 'idle', isMascotShown: true })

    const image = wrapper.get('header img')
    expect(image.attributes('alt')).toBe('')
    expect(image.attributes('src')).toBe(jumpUrl)

    await wrapper.setProps({ isMascotShown: false })
    expect(wrapper.find('img').exists()).toBe(false)
  })
})
