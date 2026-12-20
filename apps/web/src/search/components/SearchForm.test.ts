// 検索フォーム(UI v0.2 5.3)。Enter の暗黙の送信は jsdom が行わないので、E2E で確かめる。
import { flushPromises, type VueWrapper } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { mountSearch } from '../../../tests/support/search/mount'
import SearchForm from './SearchForm.vue'

const TOO_LONG = 'あ'.repeat(101)
const AT_LIMIT = 'あ'.repeat(100)

async function mountForm(props: { keyword?: string; isKeywordTooLong?: boolean } = {}) {
  const { wrapper } = await mountSearch(SearchForm, {
    props: { keyword: '', isKeywordTooLong: false, ...props },
  })
  return wrapper
}

const inputOf = (wrapper: VueWrapper) => wrapper.get<HTMLInputElement>('input[type="search"]')
const errorOf = (wrapper: VueWrapper) => wrapper.find('.search-form__error')
const clickSearch = (wrapper: VueWrapper) => wrapper.get('button[type="submit"]').trigger('click')

describe('SearchForm', () => {
  it('検索のランドマークと、名前「キーワード」の入力欄がある', async () => {
    const wrapper = await mountForm({ keyword: '経費' })

    const form = wrapper.get('form')
    expect(form.attributes('role')).toBe('search')
    expect(form.attributes('aria-label')).toBe('文書の検索')
    const input = inputOf(wrapper)
    expect(wrapper.get(`label[for="${input.attributes('id')}"]`).text()).toBe('キーワード')
    expect(input.attributes('autocomplete')).toBe('off')
    expect(input.element.value).toBe('経費')
  })

  it('「検索」を押すと、入力のままの値を 1 回送る', async () => {
    const wrapper = await mountForm()

    await inputOf(wrapper).setValue(' 経費精算 ')
    await clickSearch(wrapper)

    expect(wrapper.emitted('submit')).toEqual([[' 経費精算 ']])
  })

  it('入力しただけでは、送らない・エラーを出さない', async () => {
    const wrapper = await mountForm()

    await inputOf(wrapper).setValue(TOO_LONG)

    expect(wrapper.emitted('submit')).toBeUndefined()
    expect(errorOf(wrapper).exists()).toBe(false)
  })

  it('長すぎる値で実行すると、文字数つきのエラーを出し、入力欄に結び付ける', async () => {
    const wrapper = await mountForm()

    await inputOf(wrapper).setValue(TOO_LONG)
    await clickSearch(wrapper)

    expect(errorOf(wrapper).text()).toBe(
      'キーワードは 100 文字以内で入力してください(いまは 101 文字)。',
    )
    const input = inputOf(wrapper)
    expect(input.attributes('aria-invalid')).toBe('true')
    expect(input.attributes('aria-describedby')).toBe(errorOf(wrapper).attributes('id'))
  })

  it('エラーの文字数は入力のたびに数え直し、上限以内で消える。実行するまで出し直さない', async () => {
    const wrapper = await mountForm()
    await inputOf(wrapper).setValue(TOO_LONG)
    await clickSearch(wrapper)

    await inputOf(wrapper).setValue(`${TOO_LONG}いう`)
    expect(errorOf(wrapper).text()).toContain('いまは 103 文字')

    await inputOf(wrapper).setValue(AT_LIMIT)
    expect(errorOf(wrapper).exists()).toBe(false)
    expect(inputOf(wrapper).attributes('aria-invalid')).toBeUndefined()

    await inputOf(wrapper).setValue(TOO_LONG)
    expect(errorOf(wrapper).exists()).toBe(false)
  })

  it('URL から来た長すぎるキーワードは、実行しなくてもエラーを出す', async () => {
    const wrapper = await mountForm({ keyword: TOO_LONG, isKeywordTooLong: true })

    expect(errorOf(wrapper).text()).toContain('いまは 101 文字')
  })

  it('URL のキーワードが変わったときは、入力欄とエラーを合わせる', async () => {
    const wrapper = await mountForm({ keyword: TOO_LONG, isKeywordTooLong: true })

    await wrapper.setProps({ keyword: '別の語', isKeywordTooLong: false })
    await flushPromises()

    expect(inputOf(wrapper).element.value).toBe('別の語')
    expect(errorOf(wrapper).exists()).toBe(false)
  })

  it('`focusKeyword` で入力欄にフォーカスする', async () => {
    const wrapper = await mountForm()

    ;(wrapper.vm as unknown as { focusKeyword: () => void }).focusKeyword()

    expect(document.activeElement).toBe(inputOf(wrapper).element)
  })
})
