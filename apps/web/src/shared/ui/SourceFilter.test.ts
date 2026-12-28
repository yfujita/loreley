// データソースの絞り込みの行(UI 5.4)。SEP-03 の状態ごとの見せ方と、選択を外す操作。
import type { VueWrapper } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { SourceListState } from '@/shared/lib/sourceFilter'

import { mountWithVuetify } from '../../../tests/support/shared/mountWithVuetify'
import { sourceOptions } from '../../../tests/support/shared/sourceOptions'
import SourceFilter from './SourceFilter.vue'

const READY: SourceListState = { status: 'ready', sources: sourceOptions() }
const UNREGISTERED: SourceListState = { status: 'ready', sources: [] }
const LOADING: SourceListState = { status: 'loading' }

function failed(status: number, code: string, isRetrying = false): SourceListState {
  return {
    status: 'error',
    error: { isRetryable: status >= 500, note: `HTTP ${status}(${code})` },
    isRetrying,
  }
}

function mountFilter(
  listState: SourceListState,
  selectedIds: string[] = [],
  extraProps: Record<string, unknown> = {},
) {
  return mountWithVuetify(SourceFilter, { listState, selectedIds, ...extraProps })
}

const buttonNamed = (wrapper: VueWrapper, name: string) =>
  wrapper.findAll('button').find((button) => button.text() === name)
const focusOperation = (wrapper: VueWrapper): boolean =>
  (wrapper.vm as unknown as { focusOperation: () => boolean }).focusOperation()

describe('一覧を取得できたとき', () => {
  it('選択がなければ「すべて」と「選ぶ」だけ', async () => {
    const wrapper = mountFilter(READY)

    expect(wrapper.text()).toContain('すべて')
    expect(buttonNamed(wrapper, 'データソースを選ぶ')?.attributes('aria-haspopup')).toBe('dialog')
    expect(buttonNamed(wrapper, 'データソースの選択を外す')).toBeUndefined()
    expect(wrapper.get('[role="group"]').attributes('data-testid')).toBe('q1-source-filter')
  })

  it('選択中はタグを並べ、削除中は印を付ける。一覧にない ID もそのまま出す', async () => {
    const wrapper = mountFilter(READY, ['demo-archive', 'demo-handbook', 'unknown'])

    const list = wrapper.get('ul')
    expect(list.attributes('aria-label')).toBe('選択中のデータソース(3 件)')
    expect(list.findAll('li').map((item) => item.text())).toEqual([
      'demo-archive削除中',
      'demo-handbook',
      'unknown',
    ])
    expect(wrapper.text()).not.toContain('すべて')
  })

  it('「選択を外す」は clear を送る', async () => {
    const wrapper = mountFilter(READY, ['demo-handbook'])

    await buttonNamed(wrapper, 'データソースの選択を外す')?.trigger('click')

    expect(wrapper.emitted('clear')).toHaveLength(1)
  })

  it('`focusOperation` は「選ぶ」にフォーカスする', async () => {
    const wrapper = mountFilter(READY)

    expect(focusOperation(wrapper)).toBe(true)
    expect(document.activeElement).toBe(buttonNamed(wrapper, 'データソースを選ぶ')?.element)
  })
})

describe('読み込み中', () => {
  it('「選ぶ」は無効で、理由の文を結ぶ。選択は外せる', async () => {
    const wrapper = mountFilter(LOADING, ['demo-handbook'])

    const button = buttonNamed(wrapper, 'データソースを選ぶ')
    expect(button?.attributes('disabled')).toBeDefined()
    const message = wrapper.get(`[id="${button?.attributes('aria-describedby')}"]`)
    expect(message.text()).toBe('データソースの一覧を読み込んでいます')
    expect(message.attributes('role')).toBe('status')
    expect(wrapper.get('li').text()).toBe('demo-handbook')
    expect(buttonNamed(wrapper, 'データソースの選択を外す')).toBeDefined()
    expect(focusOperation(wrapper)).toBe(false)
  })
})

describe('取得に失敗したとき', () => {
  it('再試行できる失敗: アラートと「再試行」を出し、「選ぶ」は出さない', async () => {
    const wrapper = mountFilter(failed(503, 'unavailable'))

    const alert = wrapper.get('[role="alert"]')
    expect(alert.attributes('data-testid')).toBe('q1-source-filter-error')
    expect(alert.get('p').text()).toBe(
      'データソースの一覧を取得できません。すべてのデータソースを対象に検索します。',
    )
    expect(buttonNamed(wrapper, 'データソースを選ぶ')).toBeUndefined()
    expect(wrapper.find('.source-filter__all').exists()).toBe(false)

    await buttonNamed(wrapper, '再試行')?.trigger('click')
    expect(wrapper.emitted('retry')).toHaveLength(1)
    expect(focusOperation(wrapper)).toBe(true)
    expect(document.activeElement).toBe(buttonNamed(wrapper, '再試行')?.element)
  })

  it('選択があるときは、選んだまま検索することを伝え、外せる', async () => {
    const wrapper = mountFilter(failed(503, 'unavailable'), ['demo-handbook'])

    expect(wrapper.get('[role="alert"] p').text()).toBe(
      'データソースの一覧を取得できません。選んだデータソースのまま検索します。',
    )
    expect(buttonNamed(wrapper, 'データソースの選択を外す')).toBeDefined()
  })

  it('再試行の送信中は `aria-disabled` にして、押しても送らない', async () => {
    const wrapper = mountFilter(failed(503, 'unavailable', true))

    const button = buttonNamed(wrapper, '再試行しています')
    expect(button?.attributes('aria-disabled')).toBe('true')
    expect(button?.attributes('disabled')).toBeUndefined()

    await button?.trigger('click')
    expect(wrapper.emitted('retry')).toBeUndefined()
  })

  it('想定外の 4xx: 補助文字を出し、「再試行」は出さない', async () => {
    const wrapper = mountFilter(failed(400, 'invalid_request'))

    expect(
      wrapper
        .get('[role="alert"]')
        .findAll('p')
        .map((line) => line.text()),
    ).toEqual([
      '予期しないエラーが発生したため、データソースを選べません。すべてのデータソースを対象に検索します。',
      'HTTP 400(invalid_request)',
    ])
    expect(buttonNamed(wrapper, '再試行')).toBeUndefined()
    expect(focusOperation(wrapper)).toBe(false)
  })
})

describe('データソースが未登録', () => {
  it('選択がなければ、行ごと出さない', async () => {
    const wrapper = mountFilter(UNREGISTERED)

    expect(wrapper.find('[data-testid="q1-source-filter"]').exists()).toBe(false)
    expect(focusOperation(wrapper)).toBe(false)
  })

  it('URL に選択があれば、タグと「選択を外す」だけの行を出す', async () => {
    const wrapper = mountFilter(UNREGISTERED, ['gone'])

    expect(wrapper.findAll('button').map((button) => button.text())).toEqual([
      'データソースの選択を外す',
    ])
    expect(wrapper.get('li').text()).toBe('gone')
  })
})

describe('呼び出し側が指定する表示', () => {
  const texts = {
    failureScopeTexts: { unselected: '全部が対象です。', selected: '選んだものが対象です。' },
  }

  it.each([
    [[], '全部が対象です。'],
    [['demo-handbook'], '選んだものが対象です。'],
  ])('一覧の失敗で、対象を示す文を差し替える(選択 %j)', (selectedIds, scope) => {
    const wrapper = mountFilter(failed(503, 'unavailable'), selectedIds, texts)

    expect(wrapper.get('[role="alert"] p').text()).toBe(
      `データソースの一覧を取得できません。${scope}`,
    )
  })

  it('一覧にない ID に印を付け、行の下に注記を出す', () => {
    const wrapper = mountFilter(READY, ['demo-handbook', 'gone'], {
      unlistedIds: ['gone'],
      unlistedNote: '注記です',
    })

    expect(wrapper.findAll('li').map((item) => item.text())).toEqual([
      'demo-handbook',
      'gone 一覧にありません',
    ])
    expect(wrapper.get('.source-filter__note').text()).toBe('注記です')
    expect(wrapper.get('.source-filter__note').attributes('role')).toBeUndefined()
  })

  it('指定しなければ、印も注記も出さない', () => {
    const wrapper = mountFilter(READY, ['gone'])

    expect(wrapper.text()).not.toContain('一覧にありません')
    expect(wrapper.find('.source-filter__note').exists()).toBe(false)
  })
})

describe('`focusMenuButton`', () => {
  const focusMenuButton = (wrapper: VueWrapper): boolean =>
    (wrapper.vm as unknown as { focusMenuButton: () => boolean }).focusMenuButton()

  it('「選ぶ」にフォーカスする。「再試行」しかないときは false', () => {
    expect(focusMenuButton(mountFilter(READY))).toBe(true)
    expect(focusMenuButton(mountFilter(failed(503, 'unavailable')))).toBe(false)
  })
})
