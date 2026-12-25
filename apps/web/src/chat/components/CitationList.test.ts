import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { Citation } from '@/chat/api'
import { setupVuetify } from '@/chat/app/setupVuetify'

import { citation } from '../../../tests/support/chat/events'
import CitationList from './CitationList.vue'

function mountList(citations: Citation[]) {
  return mount(CitationList, {
    attachTo: document.body,
    props: { citations },
    global: { plugins: [setupVuetify()] },
  })
}

describe('CitationList', () => {
  it.each([
    ['javascript: の URL', 'javascript:alert(1)'],
    ['認証情報つきの URL', 'https://user:password@wiki.example.com/a'],
  ])('%sはリンクにせず、文字で示す', (_name, url) => {
    const list = mountList([citation({ url })])

    expect(list.find('a').exists()).toBe(false)
    expect(list.text()).toContain('在宅勤務規程(見本)')
    expect(list.text()).toContain(url)
  })

  it('URL がなければ、パスを示してリンクにしない', () => {
    const list = mountList([citation({ url: null, path: 'share/rules/remote.docx' })])

    expect(list.find('a').exists()).toBe(false)
    expect(list.text()).toContain('share/rules/remote.docx')
  })

  it.each([
    ['URL がある', 'https://wiki.example.com/a', true],
    ['URL がない', null, false],
  ])('タイトルが空で%sときは「(タイトルなし)」', (_name, url, isLink) => {
    const list = mountList([citation({ title: '', url })])

    expect(list.text()).toContain('(タイトルなし)')
    expect(list.find('a').exists()).toBe(isLink)
  })

  it('番号は飛んでいてもそのまま出し、指定した番号へ移れる', () => {
    const list = mountList([citation({ number: 2 }), citation({ number: 5 })])

    expect(list.findAll('li').map((item) => item.get('[aria-hidden="true"]').text())).toEqual([
      '2',
      '5',
    ])
    expect(list.findAll('li > div > .sr-only').map((label) => label.text())).toEqual([
      '出典2',
      '出典5',
    ])
    ;(list.vm as unknown as InstanceType<typeof CitationList>).focusCitation(5)
    expect(document.activeElement).toBe(list.get('li[data-number="5"]').element)
  })
})
