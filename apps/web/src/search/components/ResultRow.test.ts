// 結果 1 件の表示(UI 5.6、SF v0.2 9 章の「表示」)。
import { describe, expect, it } from 'vitest'

import type { DocumentSearchItem } from '@/search/api'

import { searchResults } from '../../../tests/support/search/fixtures/searchResults'
import { mountSearch } from '../../../tests/support/search/mount'
import ResultRow from './ResultRow.vue'

const [linkable] = searchResults.mixed().items
if (linkable === undefined) throw new Error('no fixture row')

async function mountRow(overrides: Partial<DocumentSearchItem> = {}) {
  const item: DocumentSearchItem = { ...linkable, ...overrides }
  const { wrapper } = await mountSearch(ResultRow, { props: { item, isBusy: false } })
  return wrapper
}

type Row = Awaited<ReturnType<typeof mountRow>>

const articleName = (wrapper: Row) =>
  wrapper.get(`#${wrapper.get('article').attributes('aria-labelledby')}`).element.textContent
const previewButton = (wrapper: Row) =>
  wrapper.findAll('button').find((button) => button.text().startsWith('本文をプレビュー'))
const terms = (wrapper: Row) => wrapper.findAll('dt').map((term) => term.text())

describe('タイトルのリンク', () => {
  it('開ける `url` の行は、新しいタブで開くリンクにし、リンクの名前だけに「(別タブで開く)」を入れる', async () => {
    const wrapper = await mountRow()

    const link = wrapper.get('h3 a')
    expect(link.attributes()).toMatchObject({
      href: 'https://wiki.example.com/pages/1001',
      target: '_blank',
      rel: 'noopener noreferrer',
    })
    expect(link.element.textContent).toBe('経費精算の手順(別タブで開く)')
    expect(link.get('.sr-only').text()).toBe('(別タブで開く)')
    expect(link.get('.v-icon').attributes('aria-hidden')).toBe('true')
    expect(articleName(wrapper)).toBe('経費精算の手順')
  })

  it.each([
    ['null', null, null],
    ['javascript:', 'javascript:alert(1)', null],
    ['相対', '/docs/a', null],
    ['null で `path` だけ', null, '/docs/a.md'],
  ])('`url` が %s の行は、リンクにせず、タイトルの文字は出す', async (_name, url, path) => {
    const wrapper = await mountRow({ url, path })

    expect(wrapper.find('[href]').exists()).toBe(false)
    expect(wrapper.get('h3').element.textContent).toBe('経費精算の手順')
    expect(articleName(wrapper)).toBe('経費精算の手順')
  })

  it('出典の `url`・`path` は、開ける `url` の行でもリンクにしない', async () => {
    const wrapper = await mountRow({ path: '規程/経費/精算.txt' })

    const location = wrapper.get('.document-origin__location')
    expect(location.findAll('span').map((span) => span.text())).toEqual([
      'https://wiki.example.com/pages/1001',
      '規程/経費/精算.txt',
    ])
    expect(location.find('a').exists()).toBe(false)
  })

  it.each([
    ['リンクになる行', 'https://a.example/', 'a'],
    ['リンクにならない行', null, 'span'],
  ])('タイトルが空の%sは「(タイトルなし)」を出す', async (_name, url, tag) => {
    const wrapper = await mountRow({ title: '', url })

    expect(wrapper.get(`h3 > ${tag}`).text()).toContain('(タイトルなし)')
    expect(articleName(wrapper)).toBe('(タイトルなし)')
    expect(previewButton(wrapper)?.text()).toBe('本文をプレビュー((タイトルなし))')
  })

  it('`title`・`url` の HTML の断片は、文字として出す', async () => {
    const fragment = '<img src=x onerror=alert(1)>'

    const wrapper = await mountRow({ title: fragment, url: fragment })

    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.get('h3').text()).toBe(fragment)
  })
})

describe('台帳と出典', () => {
  it('出典・スコア・更新日・関連箇所・要約・プレビューの操作を出す', async () => {
    const wrapper = await mountRow()

    expect(wrapper.get('.source-tag').text()).toBe('demo-handbook')
    expect(wrapper.get('.result-row__score').text()).toContain('7.43')
    expect(wrapper.get('time').attributes('datetime')).toBe('2026-11-20T01:02:00.000Z')
    expect(terms(wrapper)).toEqual(['関連箇所', '要約'])
    expect(wrapper.findAll('.result-row__fragments li')).toHaveLength(2)
    expect(previewButton(wrapper)?.text()).toBe('本文をプレビュー(経費精算の手順)')
  })

  it('値がない項目は、項目ごと出さない', async () => {
    const wrapper = await mountRow({
      score: null,
      source_updated_at: null,
      url: null,
      path: null,
      digest: [],
      summary: null,
    })

    expect(wrapper.find('.result-row__score').exists()).toBe(false)
    expect(wrapper.find('.document-origin__updated').exists()).toBe(false)
    expect(wrapper.find('.document-origin__location').exists()).toBe(false)
    expect(wrapper.find('dl').exists()).toBe(false)
  })

  it('抽出失敗の行は、その旨だけを出し、プレビューの操作はない(開ける `url` ならリンクはある)', async () => {
    const wrapper = await mountRow({ index_status: 'extract_failed' })

    expect(terms(wrapper)).toEqual(['本文'])
    expect(wrapper.get('dd').text()).toContain('本文を抽出できませんでした')
    expect(wrapper.get('dd').text()).toContain('関連箇所・要約・本文プレビューはありません。')
    expect(previewButton(wrapper)).toBeUndefined()
    expect(wrapper.find('h3 a').exists()).toBe(true)
  })

  it('「本文をプレビュー」は、行の文書と押したボタンを知らせる', async () => {
    const wrapper = await mountRow()

    await previewButton(wrapper)?.trigger('click')

    expect(wrapper.emitted('preview')).toEqual([[linkable, previewButton(wrapper)?.element]])
  })
})
