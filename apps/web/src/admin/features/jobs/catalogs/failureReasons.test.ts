import { describe, expect, it } from 'vitest'

import { describeFailure } from './failureReasons'

describe('describeFailure(jobs 2.5。失敗の見出し・詳細・次の行動)', () => {
  it('既知のコード: 見出し(日本語)・詳細(failure_detail)・次の行動', () => {
    expect(describeFailure('enumeration_failed', 'source_unreachable(dummy/wiki)')).toEqual({
      title: '取得元の文書を列挙できませんでした',
      detail: 'source_unreachable(dummy/wiki)',
      advice: {
        text: '取得元のパスと共有のマウントを確認してから、再実行してください。',
        link: null,
      },
    })
  })

  it('config_invalid は設定(S4)、skip_limit_exceeded は文書の確認(X1)へ導く', () => {
    expect(describeFailure('config_invalid', null).advice).toEqual({
      text: '設定を確認してください。',
      link: 'source-edit',
    })
    expect(describeFailure('skip_limit_exceeded', null).advice?.link).toBe('documents')
  })

  it('未知のコード: 見出しは「失敗しました(コード)」。次の行動は出さない', () => {
    expect(describeFailure('brand_new_reason', 'x')).toEqual({
      title: '失敗しました(brand_new_reason)',
      detail: 'x',
      advice: null,
    })
  })

  it('コードがない(null)・詳細が空: 「失敗しました」。プロトタイプのキーは既知として扱わない', () => {
    expect(describeFailure(null, '')).toEqual({ title: '失敗しました', detail: null, advice: null })
    expect(describeFailure('constructor', null).advice).toBeNull()
  })

  it('lib の見出しにあるコードは、すべて次の行動を持つ(増えたときに片方だけ更新し忘れない)', () => {
    const codes = [
      'config_invalid',
      'enumeration_failed',
      'indexer_unavailable',
      'indexer_rejected',
      'external_id_collision',
      'enumeration_too_large',
      'skip_limit_exceeded',
      'conflict_unresolved',
      'lock_lost',
      'document_id_mismatch',
      'maintenance',
      'finish_notice_failed',
      'internal_error',
      'store_unavailable',
      'crawler_restart',
      'lock_released',
    ]
    for (const code of codes) {
      const failure = describeFailure(code, null)
      expect(failure.title, code).not.toContain('失敗しました(')
      expect(failure.advice, code).not.toBeNull()
    }
  })
})
