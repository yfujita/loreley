// ページ番号と何件目かの文(UI 5.7)。
import { afterEach, describe, expect, it } from 'vitest'

import { mountSearch } from '../../../tests/support/search/mount'
import ResultPagination from './ResultPagination.vue'

const originalWidth = window.innerWidth
afterEach(() => {
  window.innerWidth = originalWidth
})

async function mountPagination(props: { page: number; total: number }) {
  const { wrapper } = await mountSearch(ResultPagination, {
    props: { ...props, offset: (props.page - 1) * 10, limit: 10 },
  })
  return wrapper
}

type Pagination = Awaited<ReturnType<typeof mountPagination>>

const numbers = (wrapper: Pagination) =>
  wrapper
    .findAll('.v-pagination__item button')
    .map((button) => button.text())
    .filter((text) => text !== '…')
const buttonLabelled = (wrapper: Pagination, label: string) =>
  wrapper.get(`button[aria-label="${label}"]`)

describe('ResultPagination', () => {
  it('何件目かの文と、現在のページ・前後のボタンの名前を持つ', async () => {
    const wrapper = await mountPagination({ page: 2, total: 128 })

    expect(wrapper.get('nav').attributes('aria-label')).toBe('検索結果のページ')
    expect(wrapper.get('p').text()).toBe('11–20 件目 / 128 件')
    expect(wrapper.get('[aria-current="page"]').text()).toBe('2')
    expect(wrapper.findAll('[aria-current]')).toHaveLength(1)
    expect(buttonLabelled(wrapper, '前のページ').attributes('disabled')).toBeUndefined()
    expect(buttonLabelled(wrapper, '次のページ').attributes('disabled')).toBeUndefined()
    // ランドマークは外側の `nav` の 1 つだけ。
    expect(wrapper.find('[role="navigation"]').exists()).toBe(false)
  })

  it('番号と「次のページ」で、移動先を知らせる', async () => {
    const wrapper = await mountPagination({ page: 1, total: 128 })

    await buttonLabelled(wrapper, '3ページ目に移動').trigger('click')
    await buttonLabelled(wrapper, '次のページ').trigger('click')

    expect(wrapper.emitted('change')?.[0]).toEqual([3])
    expect(wrapper.emitted('change')).toHaveLength(2)
  })

  it('1 ページだけのときは、番号を出さない', async () => {
    const wrapper = await mountPagination({ page: 1, total: 10 })

    expect(wrapper.get('p').text()).toBe('1–10 件目 / 10 件')
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('10,000 件を超えても、ページは 1,000 まで', async () => {
    const wrapper = await mountPagination({ page: 1000, total: 24_816 })

    expect(wrapper.get('p').text()).toBe('9,991–10,000 件目 / 24,816 件')
    expect(buttonLabelled(wrapper, '次のページ').attributes('disabled')).toBeDefined()
  })

  it.each([
    [600, 7],
    [599, 3],
  ])('幅 %ipx では、番号を %i 個出す', async (width, numPages) => {
    window.innerWidth = width

    const wrapper = await mountPagination({ page: 7, total: 128 })

    expect(numbers(wrapper)).toHaveLength(numPages)
  })
})
