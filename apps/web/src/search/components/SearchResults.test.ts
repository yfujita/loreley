// 結果の領域の状態(UI 5.5・5.8・5.9)。
import { describe, expect, it } from 'vitest'

import type { DocumentSearchResponse } from '@/search/api'
import type { SearchErrorKind } from '@/search/lib/errorView'
import type { ResultState } from '@/search/lib/resultState'

import { searchResults } from '../../../tests/support/search/fixtures/searchResults'
import { mountSearch } from '../../../tests/support/search/mount'
import SearchResults from './SearchResults.vue'

type Props = InstanceType<typeof SearchResults>['$props']

const ready = (
  response: DocumentSearchResponse = searchResults.page(0, 128),
  isRefetching = false,
): ResultState => ({
  status: 'ready',
  response,
  isRefetching,
})

const failed = (kind: SearchErrorKind, isRetryable: boolean, isRetrying = false): ResultState => ({
  status: 'error',
  error: { kind, isRetryable, note: 'HTTP 503' },
  isRetrying,
})

async function mountResults(overrides: Partial<Props> = {}) {
  const { wrapper } = await mountSearch(SearchResults, {
    props: {
      result: ready(),
      keyword: '経費',
      page: 1,
      hasSelection: false,
      isSourceUnregistered: false,
      isGuest: false,
      canChooseSources: true,
      isSourceLimitNoticeShown: false,
      pageCorrectionNotice: null,
      ...overrides,
    },
  })
  return wrapper
}

type Results = Awaited<ReturnType<typeof mountResults>>

const statusOf = (wrapper: Results) => wrapper.get('[data-testid="q1-result-count"]')
const statusText = (wrapper: Results) => statusOf(wrapper).text().replace(/\s+/g, ' ')
const has = (wrapper: Results, testId: string) => wrapper.find(`[data-testid="${testId}"]`).exists()
const buttonNamed = (wrapper: Results, name: string) =>
  wrapper.findAll('button').find((button) => button.text() === name)

describe('件数行', () => {
  it('見出しで領域に名前を付け、件数と何件目かを status で知らせる', async () => {
    const wrapper = await mountResults()

    const heading = wrapper.get('h2')
    expect(heading.text()).toBe('「経費」の検索結果')
    expect(heading.attributes('tabindex')).toBe('-1')
    expect(wrapper.get('section').attributes('aria-labelledby')).toBe(heading.attributes('id'))
    expect(statusOf(wrapper).attributes('role')).toBe('status')
    expect(statusText(wrapper)).toBe('128 件 見つかりました。1 から 10 件目を表示しています。')
    expect(wrapper.get('.result-header__range').text()).toBe('1–10 件目を表示')
    expect(wrapper.get('.result-header__range').attributes('aria-hidden')).toBe('true')
    expect(wrapper.get('.result-header__note').text()).toContain('スコアは、この検索の中で')
  })

  it('キーワードがないときは、並び順を補足する', async () => {
    const wrapper = await mountResults({ keyword: '' })

    expect(wrapper.get('h2').text()).toBe('選んだデータソースの文書')
    expect(wrapper.get('.result-header__note').text()).toBe('更新日の新しい順に並んでいます。')
  })

  it('スコアがなければ、スコアの説明を出さない', async () => {
    const response = searchResults.page(0, 1)
    const wrapper = await mountResults({
      result: ready({ ...response, items: response.items.map((i) => ({ ...i, score: null })) }),
    })

    expect(wrapper.find('.result-header__note').exists()).toBe(false)
  })

  it('10,000 件を超えるときは、上限を案内する(ロールは付けない)', async () => {
    const wrapper = await mountResults({ result: ready(searchResults.page(0, 24_816)) })

    const notice = wrapper.get('[data-testid="q1-notice-over-limit"]')
    expect(notice.text()).toContain('先頭の 10,000 件(1,000 ページ)まで')
    expect(notice.attributes('role')).toBeUndefined()
  })

  it('範囲外と 50 件超の案内は、status で知らせる', async () => {
    const wrapper = await mountResults({
      isSourceLimitNoticeShown: true,
      pageCorrectionNotice: { requestedPage: 9, lastPage: 3 },
    })

    for (const [testId, text] of [
      ['q1-notice-out-of-range', '指定のページ(9 ページ目)はないため、最後のページ(3 ページ目)'],
      ['q1-notice-url-sources', '50 件を超えたため、先頭の 50 件で検索しています。'],
    ]) {
      const notice = wrapper.get(`[data-testid="${testId}"]`)
      expect(notice.attributes('role')).toBe('status')
      expect(notice.text().replace(/\s+/g, '')).toContain(text?.replace(/\s+/g, ''))
    }
  })
})

describe('状態', () => {
  it.each([{ status: 'none' }, { status: 'keyword_rejected' }] satisfies ResultState[])(
    '$status では、空の status だけを置く',
    async (result) => {
      const wrapper = await mountResults({ result })

      expect(statusOf(wrapper).text()).toBe('')
      expect(wrapper.find('h2').exists()).toBe(false)
      expect(wrapper.get('section').attributes('aria-labelledby')).toBeUndefined()
      expect(has(wrapper, 'q1-pagination')).toBe(false)
    },
  )

  it('読み込み中は、スケルトンと「検索しています」', async () => {
    const wrapper = await mountResults({ result: { status: 'loading' } })

    expect(statusText(wrapper)).toBe('検索しています')
    const skeleton = wrapper.get('[data-testid="q1-state-loading"]')
    expect(skeleton.attributes('aria-busy')).toBe('true')
    expect(skeleton.find('[role="status"]').exists()).toBe(false)
    expect(has(wrapper, 'q1-results')).toBe(false)
    expect(has(wrapper, 'q1-pagination')).toBe(false)
  })

  it('取り直しの間は、結果を残して進行バーを出し、「検索しています」', async () => {
    const wrapper = await mountResults({ result: ready(searchResults.page(0, 128), true) })

    expect(statusText(wrapper)).toBe('検索しています')
    expect(wrapper.get('[data-testid="q1-results"]').attributes('aria-busy')).toBe('true')
    expect(wrapper.find('[role="progressbar"]').exists()).toBe(true)
    expect(has(wrapper, 'q1-pagination')).toBe(true)
    expect(wrapper.find('.result-header__range').exists()).toBe(false)
  })

  it.each([
    [false, false, false, '別のキーワードで検索し直してください。'],
    [
      true,
      false,
      false,
      '別のキーワードで検索するか、データソースの選択を外して検索し直してください。',
    ],
    [
      false,
      true,
      false,
      '別のキーワードで検索し直してください。閲覧できるデータソースがありません。必要なら管理者に依頼してください。',
    ],
    [false, false, true, '別のキーワードで検索し直してください。'],
    [
      false,
      true,
      true,
      '別のキーワードで検索し直してください。閲覧できるデータソースがありません。ログインすると、閲覧できる場合があります。',
    ],
  ])(
    '0 件(選択=%s、未登録=%s、未ログイン=%s)',
    async (hasSelection, isSourceUnregistered, isGuest, message) => {
      const wrapper = await mountResults({
        result: ready(searchResults.noMatches()),
        hasSelection,
        isSourceUnregistered,
        isGuest,
      })

      const empty = wrapper.get('[data-testid="q1-state-empty"]')
      expect(empty.get('h3').text()).toBe('条件に合う文書は見つかりませんでした')
      expect(empty.get('.state-block__message').text()).toBe(message)
      expect(empty.get('img').attributes('src')).toContain('face-think')
      expect(statusText(wrapper)).toBe('0 件条件に合う文書は見つかりませんでした。')
      expect(buttonNamed(wrapper, 'データソースの選択を外す') !== undefined).toBe(hasSelection)
      expect(has(wrapper, 'q1-pagination')).toBe(false)
      expect(wrapper.find('.result-header__note').exists()).toBe(false)
    },
  )

  // 行の順は UI 5.9 の表(文言は同じ表が正)。
  it.each([
    [
      'unavailable',
      '検索サービスが一時的に利用できません',
      'しばらくしてから再試行してください。',
      'face-surprised',
      true,
    ],
    [
      'unexpected_failure',
      '予期しないエラーが発生しました',
      '時間をおいて再試行してください。続く場合は管理者に連絡してください。',
      'face-surprised',
      true,
    ],
    [
      'gateway_unreachable',
      'サーバーに接続できません',
      'しばらくしてから再試行してください。',
      'face-surprised',
      true,
    ],
    [
      'no_response',
      'サーバーの応答がありません',
      'しばらくしてから再試行してください。',
      'face-surprised',
      true,
    ],
    [
      'network',
      'サーバーに接続できません',
      'ネットワークの接続を確かめてから、再試行してください。',
      'face-surprised',
      true,
    ],
    [
      'unexpected_rejection',
      '予期しないエラーが発生しました',
      '条件を変えて検索し直すか、ページを開き直してください。',
      'face-pout',
      false,
    ],
    [
      'invalid_sources',
      'データソースの指定が正しくありません',
      'データソースの選択を外して、検索し直してください。',
      'face-pout',
      false,
    ],
    [
      'query_too_long',
      '検索条件が長すぎます',
      '選ぶデータソースを減らして、検索し直してください。',
      'face-pout',
      false,
    ],
  ] as const)('%s の失敗', async (kind, title, message, face, isRetryable) => {
    const wrapper = await mountResults({ result: failed(kind, isRetryable) })

    const error = wrapper.get('[data-testid="q1-state-error"]')
    expect(error.attributes('role')).toBe('alert')
    expect(error.get('h3').text()).toBe(title)
    expect(error.get('.state-block__message').text()).toBe(message)
    expect(error.text()).toContain('HTTP 503')
    expect(error.get('img').attributes('src')).toContain(face)
    expect(buttonNamed(wrapper, '再試行') !== undefined).toBe(isRetryable)
    expect(statusOf(wrapper).text()).toBe('')
    expect(wrapper.find('h2').exists()).toBe(true)
    expect(has(wrapper, 'q1-pagination')).toBe(false)
  })

  it('400 の `source_ids` の回復操作は、「データソースの選択を外す」', async () => {
    const wrapper = await mountResults({ result: failed('invalid_sources', false) })

    await buttonNamed(wrapper, 'データソースの選択を外す')?.trigger('click')

    expect(wrapper.emitted('clearSources')).toHaveLength(1)
  })

  // UI 5.8「ページ内の行がない」(`offset < total` なのに `items` が空)。
  it('行がないページは、専用の表示を出さず、件数行とページングを出す', async () => {
    const wrapper = await mountResults({
      result: ready({ ...searchResults.page(0, 128), items: [] }),
    })

    expect(statusText(wrapper)).toContain('128 件')
    expect(wrapper.findAll('article')).toHaveLength(0)
    expect(has(wrapper, 'q1-state-empty')).toBe(false)
    expect(has(wrapper, 'q1-pagination')).toBe(true)
  })

  it('再試行を知らせ、送っている間は aria-disabled にして無視する', async () => {
    const wrapper = await mountResults({ result: failed('unavailable', true) })

    await buttonNamed(wrapper, '再試行')?.trigger('click')
    await wrapper.setProps({ result: failed('unavailable', true, true) })
    const button = buttonNamed(wrapper, '再試行しています')
    await button?.trigger('click')

    expect(button?.attributes('aria-disabled')).toBe('true')
    expect(button?.attributes('disabled')).toBeUndefined()
    expect(wrapper.emitted('retry')).toHaveLength(1)
  })

  it('414 の回復操作は、データソースを選べるかで切り替わり、フォーカスはボタンに残る', async () => {
    const wrapper = await mountResults({ result: failed('query_too_long', false) })
    const button = buttonNamed(wrapper, 'データソースを選ぶ')
    ;(button?.element as HTMLButtonElement).focus()
    await button?.trigger('click')

    await wrapper.setProps({ canChooseSources: false })

    expect(button?.text()).toBe('データソースの選択を外す')
    expect(document.activeElement).toBe(button?.element)
    expect(wrapper.get('[data-testid="q1-state-error"]').text()).toContain(
      'データソースの選択を外して、検索し直してください。',
    )
    await button?.trigger('click')
    expect(wrapper.emitted('chooseSources')).toHaveLength(1)
    expect(wrapper.emitted('clearSources')).toHaveLength(1)
  })
})
