import { describe, expect, it } from 'vitest'

import { jobDetails } from '../../../../../tests/support/fixtures/jobs'
import { cancelAfterFinishNoticeAlert, jobAlertView } from './jobAlerts'

describe('jobAlertView(jobs 2.3・2.5・2.6)', () => {
  it('失敗(クロール): 理由の見出し・詳細・次の行動。error', () => {
    const alert = jobAlertView(jobDetails.failedRerunnable())

    expect(alert).toEqual({
      type: 'error',
      title: '設定が正しくありません',
      paragraphs: ['詳細: root: `/` で始まる絶対パスでない', '設定を確認してください。'],
      link: { kind: 'source-edit', label: '設定を確認' },
      testid: 'j2-alert-failed',
    })
  })

  it('失敗の理由が読めない(null)・未知のコード: 一般的な見出し。失敗の詳細がなければ詳細の行を出さない', () => {
    const unknown = jobAlertView({
      ...jobDetails.failedRerunnable(),
      failure_reason: 'new_reason',
      failure_detail: null,
    })
    const missing = jobAlertView({
      ...jobDetails.failedRerunnable(),
      failure_reason: null,
      failure_detail: null,
    })

    expect(unknown).toMatchObject({ title: '失敗しました(new_reason)', paragraphs: [], link: null })
    expect(missing).toMatchObject({ title: '失敗しました', paragraphs: [] })
  })

  it('メンテナンス中(AF-19): 失敗の理由として表示', () => {
    const alert = jobAlertView({ ...jobDetails.failedRerunnable(), failure_reason: 'maintenance' })

    expect(alert?.title).toBe('メンテナンス中のため実行できませんでした')
    expect(alert?.paragraphs).toContain('メンテナンスの解除後に、再実行してください。')
  })

  it('失敗(ソース削除): 「削除を完了できませんでした」。削除を再実行・取消できない旨', () => {
    const alert = jobAlertView({
      ...jobDetails.sourceDelete(),
      status: 'failed',
      failure_reason: 'store_unavailable',
      failure_detail: 'store_unavailable',
    })

    expect(alert).toMatchObject({ type: 'error', title: '削除を完了できませんでした' })
    expect(alert?.paragraphs).toEqual([
      '詳細: store_unavailable',
      '「削除を再実行」で再開してください。ソース削除ジョブは取消できません。',
    ])
  })

  it('リース切れ: warning。リース期限(日時)を添える。期限が読めないときは日時を書かない', () => {
    const withExpiry = jobAlertView(jobDetails.stalledWithLeaseExpiry())
    const without = jobAlertView(jobDetails.stalledWithoutLeaseExpiry())

    expect(withExpiry).toMatchObject({
      type: 'warning',
      title: 'このジョブは止まっています(リース切れ)',
    })
    expect(withExpiry?.paragraphs[0]).toMatch(
      /^リース期限\(\d{4}-\d{2}-\d{2} \d{2}:\d{2}\)を過ぎても終了していません。/,
    )
    expect(without?.paragraphs[0]).toMatch(/^リース期限を過ぎても終了していません。/)
    expect(withExpiry?.paragraphs[0]).toContain(
      'ロックを解放すると、ジョブは「失敗(ロック解放済み)」になります。',
    )
  })

  it('リース切れ(ソース削除): クロールを起動できない、とは書かない。削除が進まない旨と「削除を再実行」', () => {
    const alert = jobAlertView({
      ...jobDetails.stalledWithLeaseExpiry(),
      job_type: 'source_delete',
    })

    expect(alert?.paragraphs[0]).toContain('このデータソースの削除は進みません。')
    expect(alert?.paragraphs[0]).toContain('「削除を再実行」でやり直せます。')
    expect(alert?.paragraphs[0]).not.toContain('クロールを起動できません')
  })

  it('種別が読めない(job_type=null): 操作を出さないので、ロック解放・再実行を案内しない中立の文', () => {
    const stale = jobAlertView({ ...jobDetails.stalledWithLeaseExpiry(), job_type: null })
    const failed = jobAlertView({
      ...jobDetails.failedRerunnable(),
      job_type: null,
      failure_reason: 'config_invalid',
      failure_detail: 'root が不正',
    })
    const released = jobAlertView({
      ...jobDetails.failedRerunnable(),
      job_type: null,
      failure_reason: 'lock_released',
    })

    expect(stale?.paragraphs[0]).toContain(
      'ジョブの種別を読み取れないため、操作を表示していません。',
    )
    expect(stale?.paragraphs[0]).not.toContain('ロックを解放')
    // 理由の見出し・詳細は出すが、次の行動(「設定を確認」の導線など)は出さない
    expect(failed).toMatchObject({
      type: 'error',
      title: '設定が正しくありません',
      paragraphs: ['詳細: root が不正'],
      link: null,
    })
    expect(released?.paragraphs).toEqual(['ジョブは再起動されません。'])
  })

  it('ロック解放済み(失敗の理由が lock_released): info。失敗の error アラートは出さない', () => {
    const alert = jobAlertView({
      ...jobDetails.failedRerunnable(),
      failure_reason: 'lock_released',
      finished_at: '2026-11-21T01:50:00.000Z',
    })

    expect(alert).toMatchObject({ type: 'info', testid: 'j2-alert-lock-released' })
    expect(alert?.title).toMatch(/^ロックを解放しました\(\d{4}-\d{2}-\d{2} \d{2}:\d{2}\)$/)
    expect(alert?.paragraphs).toEqual([
      'ジョブは再起動されません。「再実行」でクロールを起動し直してください。',
    ])
  })

  it('実行中・実行待ち・成功・一部成功・取消: アラートなし(終了通知後の取消は別のアラート)', () => {
    for (const job of [
      jobDetails.running(),
      jobDetails.queued(),
      jobDetails.succeeded(),
      jobDetails.cancelledAfterFinishNotice(),
    ]) {
      expect(jobAlertView(job)).toBeNull()
    }
    expect(cancelAfterFinishNoticeAlert()).toMatchObject({
      type: 'info',
      title: '取消は、削除を止めていません',
    })
  })
})
