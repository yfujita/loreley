import { describe, expect, it } from 'vitest'

import {
  failureNote,
  shouldReloadDestination,
  toFailureKind,
  type FailedResult,
  type FailureKind,
} from './failure'

const rejected = (status: number, code: string | null): FailedResult => ({
  type: 'rejected',
  status,
  code,
})
const error = (code: string): FailedResult => ({ type: 'error', code })

describe('toFailureKind・shouldReloadDestination(CF 4.3、CFE 5 章)', () => {
  it.each<[string, FailedResult, FailureKind, boolean]>([
    ['chat_disabled', rejected(503, 'chat_disabled'), 'chat_disabled', false],
    ['invalid_request', rejected(400, 'invalid_request'), 'request_rejected', false],
    ['403(HTML)', rejected(403, null), 'request_rejected', true],
    ['403 origin_not_allowed', rejected(403, 'origin_not_allowed'), 'origin_not_allowed', false],
    ['421', rejected(421, 'host_not_allowed'), 'request_rejected', false],
    ['413(HTML)', rejected(413, null), 'too_long', false],
    ['502(HTML)', rejected(502, null), 'server', true],
    ['500(JSON)', rejected(500, 'internal_error'), 'server', true],
    ['応答前の失敗', { type: 'server' }, 'server', true],
    ['途中切断', { type: 'disconnected' }, 'disconnected', true],
    ['search_failed', error('search_failed'), 'search_failed', false],
    ['llm_call_limit', error('llm_call_limit'), 'llm_call_limit', false],
    ['llm_unavailable', error('llm_unavailable'), 'generation_failed', false],
    ['llm_invalid_response', error('llm_invalid_response'), 'generation_failed', false],
    ['llm_rejected', error('llm_rejected'), 'llm_rejected', false],
    ['context_too_long', error('context_too_long'), 'too_long', false],
    ['answer_truncated', error('answer_truncated'), 'answer_truncated', false],
    ['internal_error', error('internal_error'), 'server', false],
    ['知らない code', error('something_new'), 'server', false],
    // オブジェクトが継承している名前は、分類の表にあるとみなさない。
    ['code が constructor', error('constructor'), 'server', false],
    ['code が toString', error('toString'), 'server', false],
    ['code が __proto__', error('__proto__'), 'server', false],
  ])('%s', (_name, result, kind, isReloaded) => {
    expect(toFailureKind(result)).toBe(kind)
    expect(shouldReloadDestination(result)).toBe(isReloaded)
  })

  it('注記は、無効では出さず、送り先の変更では「完了していません」と言わない', () => {
    expect(failureNote('chat_disabled', false)).toBe('')
    expect(failureNote('destination_changed', true)).toBe(
      'このやり取りは、次の質問に引き継ぎません。質問は入力欄に戻してあります。',
    )
    expect(failureNote('search_failed', false)).toBe(
      'この回答は完了していません。出典は確認できていません。このやり取りは、次の質問に引き継ぎません。',
    )
  })
})
