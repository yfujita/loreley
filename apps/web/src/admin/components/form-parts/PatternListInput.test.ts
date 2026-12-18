import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { defineComponent, h, ref } from 'vue'

import { mountInLayout } from '../../../../tests/support/admin/mount'
import PatternListInput from './PatternListInput.vue'

type Props = Partial<InstanceType<typeof PatternListInput>['$props']>

/** v-model を持つ親でマウントする。`model` は親が持つ配列(更新を確かめる)。 */
async function mountList(initial: string[] = [], props: Props = {}) {
  const model = ref<string[]>([...initial])
  const Host = defineComponent({
    setup: () => () =>
      h(PatternListInput, {
        modelValue: model.value,
        'onUpdate:modelValue': (value: string[]) => (model.value = value),
        label: '追加で対象にするパターン',
        help: '説明文',
        testid: 'list',
        max: 3,
        emptyText: 'パターンはありません',
        ...props,
      }),
  })
  const mounted = await mountInLayout(Host)
  return { ...mounted, model }
}

const input = (wrapper: Awaited<ReturnType<typeof mountList>>['wrapper'], index: number) =>
  wrapper.get(`input#list-${index}`)
const addButton = (wrapper: Awaited<ReturnType<typeof mountList>>['wrapper']) =>
  wrapper.get('[data-testid="list-add"]')

describe('PatternListInput(DS 4.18)', () => {
  it('0 行のときは「…はありません」の文と、追加ボタン・件数「0 / 3 件」を出す', async () => {
    const { wrapper } = await mountList()

    expect(wrapper.text()).toContain('パターンはありません')
    expect(wrapper.find('input').exists()).toBe(false)
    expect(wrapper.get('[data-testid="list-count"]').text()).toBe('0 / 3 件')
  })

  it('グループ(role=group)がラベルと説明に結ばれ、「任意」はグループの名前に含めない(aria-hidden)', async () => {
    const { wrapper } = await mountList(['a'])

    const group = wrapper.get('[role="group"]')
    expect(group.attributes('aria-labelledby')).toBe('list-label')
    expect(group.attributes('aria-describedby')).toBe('list-help')
    expect(wrapper.get('#list-label span[aria-hidden="true"]').text()).toBe('任意')
  })

  it('各行: 行番号(1 起点)・視覚的に隠した label「…n 行目」・testid の添字は 0 起点', async () => {
    const { wrapper } = await mountList(['a', 'b'])

    expect(wrapper.get('label[for="list-1"]').text()).toBe('追加で対象にするパターン 2 行目')
    expect(wrapper.find('[data-testid="list-0"]').exists()).toBe(true)
    expect(wrapper.find('[data-testid="list-remove-1"]').attributes('aria-label')).toBe(
      '追加で対象にするパターン 2 行目を削除',
    )
  })

  describe('追加', () => {
    it('「パターンを追加」で末尾に空の行を足し、その入力欄にフォーカスして通知する', async () => {
      const { wrapper, model } = await mountList(['a'])

      await addButton(wrapper).trigger('click')
      await flushPromises()

      expect(model.value).toEqual(['a', ''])
      expect(document.activeElement).toBe(input(wrapper, 1).element)
      expect(wrapper.get('[role="status"]').text()).toBe('2 行目を追加しました(全 2 件)')
    })

    it('入力欄で Enter: フォームを送信せず、下に新しい行を足して移る', async () => {
      const { wrapper, model } = await mountList(['a', 'c'])
      const event = new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })

      input(wrapper, 0).element.dispatchEvent(event)
      await flushPromises()

      expect(event.defaultPrevented).toBe(true)
      expect(model.value).toEqual(['a', '', 'c'])
      expect(document.activeElement).toBe(input(wrapper, 1).element)
    })

    it('IME の変換の確定の Enter(isComposing・keyCode 229)は、行を足さない(送信の抑止もしない)', async () => {
      const { wrapper, model } = await mountList(['あ'])

      for (const init of [{ isComposing: true }, { keyCode: 229 }]) {
        const event = new KeyboardEvent('keydown', {
          key: 'Enter',
          bubbles: true,
          cancelable: true,
          ...init,
        })
        input(wrapper, 0).element.dispatchEvent(event)
        expect(event.defaultPrevented).toBe(false)
      }
      await flushPromises()

      expect(model.value).toEqual(['あ'])
    })

    it('入力が空のときの Enter は、何もしない(送信もしない)', async () => {
      const { wrapper, model } = await mountList([''])
      const event = new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })

      input(wrapper, 0).element.dispatchEvent(event)
      await flushPromises()

      expect(event.defaultPrevented).toBe(true)
      expect(model.value).toEqual([''])
    })
  })

  describe('上限', () => {
    it('上限に達したら、追加ボタンは aria-disabled(フォーカスできるまま、押しても何も起きない)。件数は「(上限)」+警告文', async () => {
      const { wrapper, model } = await mountList(['a', 'b', 'c'])

      const button = addButton(wrapper)
      expect(button.attributes('aria-disabled')).toBe('true')
      expect(button.attributes('disabled')).toBeUndefined()
      expect(wrapper.get('[data-testid="list-count"]').text()).toBe('3 / 3 件(上限)')
      expect(wrapper.text()).toContain(
        '上限の 3 件に達しました。追加するには、不要な行を削除してください。',
      )

      await button.trigger('click')
      expect(model.value).toEqual(['a', 'b', 'c'])
    })

    it('上限での Enter も、行を足さない', async () => {
      const { wrapper, model } = await mountList(['a', 'b', 'c'])

      await input(wrapper, 2).trigger('keydown', { key: 'Enter' })

      expect(model.value).toEqual(['a', 'b', 'c'])
    })

    it('上限に達する追加の通知に「上限」を含める', async () => {
      const { wrapper } = await mountList(['a', 'b'])

      await addButton(wrapper).trigger('click')

      expect(wrapper.get('[role="status"]').text()).toBe(
        '3 行目を追加しました(全 3 件。上限に達しました)',
      )
    })
  })

  describe('削除とフォーカス', () => {
    it('削除すると、次の行の入力欄にフォーカスを移す', async () => {
      const { wrapper, model } = await mountList(['a', 'b', 'c'])

      await wrapper.get('[data-testid="list-remove-0"]').trigger('click')
      await flushPromises()

      expect(model.value).toEqual(['b', 'c'])
      expect(document.activeElement).toBe(input(wrapper, 0).element)
      expect(wrapper.get('[role="status"]').text()).toBe('1 行目を削除しました(残り 2 件)')
    })

    it('最後の行を削除すると、前の行にフォーカスを移す', async () => {
      const { wrapper } = await mountList(['a', 'b'])

      await wrapper.get('[data-testid="list-remove-1"]').trigger('click')
      await flushPromises()

      expect(document.activeElement).toBe(input(wrapper, 0).element)
    })

    it('行がなくなったら、追加ボタンにフォーカスを移す', async () => {
      const { wrapper, model } = await mountList(['a'])

      await wrapper.get('[data-testid="list-remove-0"]').trigger('click')
      await flushPromises()

      expect(model.value).toEqual([])
      expect(document.activeElement).toBe(addButton(wrapper).element)
    })
  })

  describe('エラーの表示', () => {
    it('クライアントの検証のエラーは、触れた行だけ出す。追加しただけで離れた空の行には出さない', async () => {
      const { wrapper } = await mountList([], {
        clientRowErrors: { 0: 'パターンを入力するか、この行を削除してください' },
      })
      await addButton(wrapper).trigger('click')
      await flushPromises()

      await input(wrapper, 0).trigger('blur')

      expect(wrapper.text()).not.toContain('パターンを入力するか')
      expect(input(wrapper, 0).attributes('aria-invalid')).toBeUndefined()
    })

    it('一度入力のあった行を空にして離れたら、エラーを出す(aria-invalid・aria-describedby も)', async () => {
      const { wrapper } = await mountList([], {
        clientRowErrors: { 0: 'パターンを入力するか、この行を削除してください' },
      })
      await addButton(wrapper).trigger('click')
      await flushPromises()

      await input(wrapper, 0).setValue('a')
      await input(wrapper, 0).setValue('')
      await input(wrapper, 0).trigger('blur')

      expect(wrapper.get('#list-0-error').text()).toBe(
        'パターンを入力するか、この行を削除してください',
      )
      expect(input(wrapper, 0).attributes('aria-invalid')).toBe('true')
      expect(input(wrapper, 0).attributes('aria-describedby')).toBe('list-0-error')
    })

    it('入力のある行は、離れたときにエラーを出す。ほかの行には出さない', async () => {
      const { wrapper } = await mountList(['/bad', 'ok'], {
        clientRowErrors: { 0: '先頭・末尾・連続する「/」は使えません' },
      })

      await input(wrapper, 1).trigger('blur')
      expect(wrapper.find('#list-0-error').exists()).toBe(false)

      await input(wrapper, 0).trigger('blur')
      expect(wrapper.get('#list-0-error').text()).toBe('先頭・末尾・連続する「/」は使えません')
      expect(wrapper.find('#list-1-error').exists()).toBe(false)
    })

    it('送信を試みた(showAllErrors)ら、触れていない行も出す', async () => {
      const { wrapper } = await mountList(['', ''], {
        clientRowErrors: { 0: 'エラー 0', 1: 'エラー 1' },
        showAllErrors: true,
      })

      expect(wrapper.text()).toContain('エラー 0')
      expect(wrapper.text()).toContain('エラー 1')
    })

    it('サーバーのエラーは、すぐに該当の行に出す', async () => {
      const { wrapper } = await mountList(['a', 'b'], {
        serverRowErrors: { 1: '「\\」は使えません' },
      })

      expect(wrapper.get('#list-1-error').text()).toBe('「\\」は使えません')
      expect(wrapper.find('#list-0-error').exists()).toBe(false)
    })

    it('添字のない配列のエラーは、一覧の下(追加ボタンと件数の行の下)に出し、一覧の aria-describedby に結ぶ', async () => {
      const { wrapper } = await mountList(['a'], { listError: 'パターンは 100 件までです' })

      expect(wrapper.get('#list-list-error').text()).toBe('パターンは 100 件までです')
      expect(wrapper.get('[role="group"]').attributes('aria-describedby')).toBe(
        'list-help list-list-error',
      )
      const listError = wrapper.get('#list-list-error').element
      const add = addButton(wrapper).element
      expect(add.compareDocumentPosition(listError) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    })
  })

  describe('注記(エラーにしない)と aria-describedby', () => {
    it('前後に空白があるパターンは、その行の下に注意を出す(値は自動で除かない)', async () => {
      const { wrapper, model } = await mountList([' a'])

      expect(wrapper.get('#list-0-whitespace').text()).toContain(
        '前後の空白も、パターンの一部として扱われます。',
      )
      expect(input(wrapper, 0).attributes('aria-describedby')).toBe('list-0-whitespace')
      expect(model.value).toEqual([' a'])
    })

    it('800 バイトを超えたら「n / 1,024 バイト」を出す(UTF-8 のバイト数)', async () => {
      const { wrapper } = await mountList(['あ'.repeat(300), 'a'.repeat(800)])

      // 「あ」は 3 バイト: 900 バイト。800 バイトちょうどは出さない
      expect(wrapper.get('#list-0-bytes').text()).toBe('900 / 1,024 バイト')
      expect(wrapper.find('#list-1-bytes').exists()).toBe(false)
    })

    it('バイト数・注記・エラーの id を、表示しているものだけまとめて結ぶ', async () => {
      const { wrapper } = await mountList([` ${'a'.repeat(900)}`], {
        serverRowErrors: { 0: 'エラー' },
      })

      expect(input(wrapper, 0).attributes('aria-describedby')).toBe(
        'list-0-bytes list-0-whitespace list-0-error',
      )
    })
  })

  describe('複数行の貼り付け', () => {
    function paste(target: Element, text: string) {
      const event = new Event('paste', { bubbles: true, cancelable: true })
      Object.defineProperty(event, 'clipboardData', { value: { getData: () => text } })
      target.dispatchEvent(event)
      return event
    }

    it('空の行に貼り付けると、1 行ずつの行に分ける(末尾の改行だけの行は行にしない)', async () => {
      const { wrapper, model } = await mountList([''], { max: 10 })

      const event = paste(input(wrapper, 0).element, 'a/**\r\nb/**\n**/*.md\n')
      await flushPromises()

      expect(event.defaultPrevented).toBe(true)
      expect(model.value).toEqual(['a/**', 'b/**', '**/*.md'])
    })

    it('入力のある行に貼り付けると、下に足す', async () => {
      const { wrapper, model } = await mountList(['x', 'z'], { max: 10 })

      paste(input(wrapper, 0).element, 'a\nb')
      await flushPromises()

      expect(model.value).toEqual(['x', 'a', 'b', 'z'])
    })

    it('1 行だけの貼り付けは、通常の入力に任せる', async () => {
      const { wrapper, model } = await mountList([''])

      const event = paste(input(wrapper, 0).element, 'a/**')

      expect(event.defaultPrevented).toBe(false)
      expect(model.value).toEqual([''])
    })

    it('上限を超えたときの件数表示は、実際の行数(「4 / 2 件(上限超過)」)', async () => {
      const { wrapper } = await mountList([''], { max: 2 })

      paste(input(wrapper, 0).element, 'a\nb\nc\nd')
      await flushPromises()

      expect(wrapper.get('[data-testid="list-count"]').text()).toBe('4 / 2 件(上限超過)')
    })

    it('上限を超えて貼り付けた分は、そのまま残す(一覧のエラー「100 件まで」を出すため。切り捨てない)', async () => {
      const { wrapper, model } = await mountList([''], { max: 2 })

      paste(input(wrapper, 0).element, 'a\nb\nc')
      await flushPromises()

      expect(model.value).toEqual(['a', 'b', 'c'])
    })
  })

  it('無効(削除中の S4)のときは、入力・削除・追加ができない', async () => {
    const { wrapper, model } = await mountList(['a'], { disabled: true })

    expect(input(wrapper, 0).attributes('disabled')).toBeDefined()
    expect(wrapper.get('[data-testid="list-remove-0"]').attributes('disabled')).toBeDefined()
    await addButton(wrapper).trigger('click')
    expect(model.value).toEqual(['a'])
  })
})

describe('PatternListInput: URL の一覧の指定(sources v0.4 2.3.2)', () => {
  const URL_PROPS: Props = {
    required: true,
    addLabel: 'URL を追加',
    placeholder: '例: https://wiki.example/docs/',
    byteNotice: { max: 2048, threshold: 1600 },
    holdsUrls: true,
  }

  it('「必須」はグループの名前に含め、追加ボタンの文言とプレースホルダーを指定できる', async () => {
    const { wrapper } = await mountList([''], URL_PROPS)

    const label = wrapper.get('#list-label')
    expect(label.text()).toContain('必須')
    expect(label.text()).not.toContain('任意')
    expect(label.find('[aria-hidden="true"]').exists()).toBe(false)
    expect(addButton(wrapper).text()).toBe('URL を追加')
    expect(input(wrapper, 0).attributes('placeholder')).toBe('例: https://wiki.example/docs/')
  })

  it('前後の空白は注意を出さず、フォーカスが外れたときに除く(行の数と順は変えない)', async () => {
    const { wrapper, model } = await mountList(['a', ''], URL_PROPS)

    await input(wrapper, 1).setValue(' https://a.example/\u3000')
    expect(wrapper.find('#list-1-whitespace').exists()).toBe(false)
    await input(wrapper, 1).trigger('blur')
    await flushPromises()

    expect(model.value).toEqual(['a', 'https://a.example/'])
  })

  it('入力欄は URL 向けのキーボードにし、先頭を大文字にしない(パターンの一覧には指定しない)', async () => {
    const urls = await mountList([''], URL_PROPS)
    const patterns = await mountList([''])

    expect(input(urls.wrapper, 0).attributes('inputmode')).toBe('url')
    expect(input(urls.wrapper, 0).attributes('autocapitalize')).toBe('off')
    expect(input(patterns.wrapper, 0).attributes('inputmode')).toBeUndefined()
    expect(input(patterns.wrapper, 0).attributes('autocapitalize')).toBeUndefined()
  })

  it('1,600 バイトを超えた行にだけ「n / 2,048 バイト」', async () => {
    const { wrapper } = await mountList(['a'.repeat(1600), 'a'.repeat(1601)], URL_PROPS)

    expect(wrapper.find('#list-0-bytes').exists()).toBe(false)
    expect(wrapper.get('#list-1-bytes').text()).toBe('1,601 / 2,048 バイト')
  })
})
