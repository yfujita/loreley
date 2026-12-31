import { describe, expect, it } from 'vitest'

import { describeFailure, RESUME_ADVICE } from './failureReasons'

const OFFERED = { rerunOffered: true }
const NOT_OFFERED = { rerunOffered: false }

describe('describeFailure(jobs 2.5。失敗の見出し・詳細・次の行動)', () => {
  it('既知のコード: 見出し(日本語)・詳細(failure_detail)・次の行動', () => {
    expect(
      describeFailure('enumeration_failed', 'source_unreachable(dummy/wiki)', OFFERED),
    ).toEqual({
      title: '取得元の文書を列挙できませんでした',
      detail: 'source_unreachable(dummy/wiki)',
      advice: {
        text: '取得元の設定とアクセスを確認してから、再実行してください。',
        link: 'source-edit',
      },
      resumeAdvice: RESUME_ADVICE,
    })
  })

  it('config_invalid は設定(S4)、skip_limit_exceeded は文書の確認(X1)へ導く', () => {
    expect(describeFailure('config_invalid', null, OFFERED).advice).toEqual({
      text: '設定を確認してください。',
      link: 'source-edit',
    })
    expect(describeFailure('skip_limit_exceeded', null, OFFERED).advice?.link).toBe('documents')
  })

  it('未知のコード: 見出しは「失敗しました(コード)」。次の行動は出さない', () => {
    expect(describeFailure('brand_new_reason', 'x', OFFERED)).toEqual({
      title: '失敗しました(brand_new_reason)',
      detail: 'x',
      advice: null,
      resumeAdvice: null,
    })
  })

  it('コードがない(null)・詳細が空: 「失敗しました」。プロトタイプのキーは既知として扱わない', () => {
    expect(describeFailure(null, '', OFFERED)).toEqual({
      title: '失敗しました',
      detail: null,
      advice: null,
      resumeAdvice: null,
    })
    expect(describeFailure('constructor', null, OFFERED).advice).toBeNull()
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
      const failure = describeFailure(code, null, OFFERED)
      expect(failure.title, code).not.toContain('失敗しました(')
      expect(failure.advice, code).not.toBeNull()
    }
  })
})

describe('describeFailure: 「再実行」の操作が出ていないとき(rerunOffered=false)は、再実行を案内しない', () => {
  it('再実行に触れない次の行動(設定の確認など)は、そのまま出す', () => {
    expect(describeFailure('config_invalid', null, NOT_OFFERED).advice).toEqual({
      text: '設定を確認してください。',
      link: 'source-edit',
    })
    expect(describeFailure('indexer_rejected', null, NOT_OFFERED).advice).toEqual(
      describeFailure('indexer_rejected', null, OFFERED).advice,
    )
  })

  it('再実行の前の手順がある案内は、手順だけ残す(リンクも残る)', () => {
    expect(describeFailure('enumeration_failed', null, NOT_OFFERED).advice).toEqual({
      text: '取得元の設定とアクセスを確認してください。',
      link: 'source-edit',
    })
    expect(describeFailure('skip_limit_exceeded', null, NOT_OFFERED).advice).toEqual({
      text: '文書の確認で原因を解消してください。',
      link: 'documents',
    })
  })

  it('再実行しか案内がない理由は、次の行動を出さない(見出し・詳細は出す)', () => {
    for (const code of [
      'indexer_unavailable',
      'conflict_unresolved',
      'lock_lost',
      'maintenance',
      'internal_error',
      'store_unavailable',
      'crawler_restart',
      'lock_released',
    ]) {
      const failure = describeFailure(code, 'detail', NOT_OFFERED)
      expect(failure.advice, code).toBeNull()
      expect(failure.title, code).not.toContain('失敗しました(')
      expect(failure.detail, code).toBe('detail')
    }
  })

  it('案内に「再実行」を含む文は、rerunOffered=false では 1 つも出ない', () => {
    // すべての既知コード(上のテストと同じ一覧)。新しい理由を足したとき、withoutRerun の付け忘れに気づく。
    for (const code of [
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
    ]) {
      expect(describeFailure(code, null, NOT_OFFERED).advice?.text ?? '', code).not.toContain(
        '再実行',
      )
    }
  })
})

describe('describeFailure: 途中から再開する案内(crawl-state 2.2.1)', () => {
  it.each([
    'enumeration_failed',
    'indexer_unavailable',
    'indexer_rejected',
    'skip_limit_exceeded',
    'conflict_unresolved',
    'lock_lost',
    'maintenance',
    'finish_notice_failed',
    'internal_error',
    'store_unavailable',
    'crawler_restart',
    'lock_released',
  ])('再開できる理由(%s): 再実行できるときだけ出す', (code) => {
    expect(describeFailure(code, null, OFFERED).resumeAdvice).toBe(RESUME_ADVICE)
    expect(describeFailure(code, null, NOT_OFFERED).resumeAdvice).toBeNull()
  })

  it.each([
    'external_id_collision',
    'enumeration_too_large',
    'document_id_mismatch',
    'config_invalid',
    'brand_new_reason',
    'constructor',
  ])('再開できない・直すと最初からになる・未知の理由(%s): 出さない', (code) => {
    expect(describeFailure(code, null, OFFERED).resumeAdvice).toBeNull()
  })
})
