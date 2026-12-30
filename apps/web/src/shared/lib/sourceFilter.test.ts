import { describe, expect, it } from 'vitest'

import {
  hasNoSources,
  hasSourceRow,
  listedSources,
  noSourcesAdvice,
  type SourceListState,
} from './sourceFilter'

const SOURCE = { source_id: 'a', status: 'active', description: null, document_count: 1 }
const READY: SourceListState = { status: 'ready', sources: [SOURCE] }
const UNREGISTERED: SourceListState = { status: 'ready', sources: [] }
const LOADING: SourceListState = { status: 'loading' }
const FAILED: SourceListState = {
  status: 'error',
  error: { isRetryable: true, note: null },
  isRetrying: false,
}

describe('listedSources', () => {
  it('取得できているときだけ、一覧を返す', () => {
    expect(listedSources(READY)).toEqual([SOURCE])
    expect(listedSources(LOADING)).toEqual([])
    expect(listedSources(FAILED)).toEqual([])
  })
})

describe('hasNoSources', () => {
  it('取得に成功して 0 件のときだけ true', () => {
    expect(hasNoSources(UNREGISTERED)).toBe(true)
    expect(hasNoSources(LOADING)).toBe(false)
    expect(hasNoSources(FAILED)).toBe(false)
  })
})

describe('hasSourceRow', () => {
  it('未登録で選択もないときだけ、行を出さない', () => {
    expect(hasSourceRow(UNREGISTERED, [])).toBe(false)
    expect(hasSourceRow(UNREGISTERED, ['gone'])).toBe(true)
    expect(hasSourceRow(LOADING, [])).toBe(true)
    expect(hasSourceRow(FAILED, [])).toBe(true)
  })
})

describe('noSourcesAdvice', () => {
  it('ログイン済みには管理者への依頼を、未ログインにはログインを勧める', () => {
    expect(noSourcesAdvice(false)).toBe('必要なら管理者に依頼してください。')
    expect(noSourcesAdvice(true)).toBe('ログインすると、閲覧できる場合があります。')
  })
})
