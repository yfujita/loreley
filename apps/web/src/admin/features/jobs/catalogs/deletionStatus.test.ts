import { describe, expect, it } from 'vitest'

import { confirmationLabel, failedReasonText, isDeletionStatus } from './deletionStatus'

describe('isDeletionStatus', () => {
  it('対応表にある状態だけ(未知の値・null・プロトタイプのキーは偽)', () => {
    for (const status of [
      'deleted',
      'skipped_by_ratio',
      'failed',
      'validation_failed',
      'discarded',
      'running',
    ]) {
      expect(isDeletionStatus(status)).toBe(true)
    }
    for (const value of ['paused', null, 3, 'constructor'])
      expect(isDeletionStatus(value)).toBe(false)
  })
})

describe('failedReasonText(削除なし(失敗)の理由)', () => {
  it('既知の理由コード', () => {
    expect(failedReasonText('outcome_failed')).toContain('クロールが失敗したため')
    expect(failedReasonText('outcome_cancelled')).toContain('取消されたため')
    expect(failedReasonText('maintenance')).toContain('メンテナンス中')
    expect(failedReasonText('indexer_restart')).toContain('Indexer の再起動')
    expect(failedReasonText('delete_error')).toContain('削除でエラー')
  })

  it('未知のコードはコードを添えた一般的な文言。理由がなければ null', () => {
    expect(failedReasonText('brand_new')).toBe('削除は行われませんでした(理由コード: brand_new)。')
    expect(failedReasonText(null)).toBeNull()
    expect(failedReasonText('')).toBeNull()
  })
})

describe('confirmationLabel(Crawler の記録の確認結果の区分)', () => {
  it('結果未確認・結果不明だけ表示する。確認済み・確認に入っていない(null)は出さない', () => {
    expect(confirmationLabel('unconfirmed')).toBe('結果未確認')
    expect(confirmationLabel('unknown')).toBe('結果不明')
    expect(confirmationLabel('confirmed')).toBeNull()
    expect(confirmationLabel(null)).toBeNull()
  })
})
