import { describe, expect, it } from 'vitest'

import { jobDetails } from '../../../../../tests/support/admin/fixtures/jobs'
import { RESUME_ADVICE } from '../catalogs/failureReasons'
import { cancelAfterFinishNoticeAlert, jobAlertView } from './jobAlerts'

const OFFERED = { rerunOffered: true }
const NOT_OFFERED = { rerunOffered: false }
const SOURCE_DETAIL_LINK = { kind: 'source-detail', label: 'データソースの詳細を確認' }

describe('jobAlertView(jobs 2.3・2.5・2.6)', () => {
  it('失敗(クロール): 理由の見出し・詳細・次の行動。error', () => {
    const alert = jobAlertView(jobDetails.failedRerunnable(), OFFERED)

    expect(alert).toEqual({
      type: 'error',
      title: '設定が正しくありません',
      paragraphs: ['詳細: root: `/` で始まる絶対パスでない', '設定を確認してください。'],
      link: { kind: 'source-edit', label: '設定を確認' },
      testid: 'j2-alert-failed',
    })
  })

  it('失敗の理由が読めない(null)・未知のコード: 一般的な見出し。失敗の詳細がなければ詳細の行を出さない', () => {
    const unknown = jobAlertView(
      {
        ...jobDetails.failedRerunnable(),
        failure_reason: 'new_reason',
        failure_detail: null,
      },
      OFFERED,
    )
    const missing = jobAlertView(
      {
        ...jobDetails.failedRerunnable(),
        failure_reason: null,
        failure_detail: null,
      },
      OFFERED,
    )

    expect(unknown).toMatchObject({ title: '失敗しました(new_reason)', paragraphs: [], link: null })
    expect(missing).toMatchObject({ title: '失敗しました', paragraphs: [] })
  })

  it('メンテナンス中(AF-19): 失敗の理由として表示', () => {
    const alert = jobAlertView(
      { ...jobDetails.failedRerunnable(), failure_reason: 'maintenance' },
      OFFERED,
    )

    expect(alert?.title).toBe('メンテナンス中のため実行できませんでした')
    expect(alert?.paragraphs).toContain('メンテナンスの解除後に、再実行してください。')
  })

  it('失敗(ソース削除): 「削除を完了できませんでした」。削除を再実行・取消できない旨', () => {
    const alert = jobAlertView(
      {
        ...jobDetails.sourceDelete(),
        status: 'failed',
        failure_reason: 'store_unavailable',
        failure_detail: 'store_unavailable',
      },
      OFFERED,
    )

    expect(alert).toMatchObject({ type: 'error', title: '削除を完了できませんでした' })
    expect(alert?.paragraphs).toEqual([
      '詳細: store_unavailable',
      '「削除を再実行」で再開してください。ソース削除ジョブは取消できません。',
    ])
  })

  it('リース切れ: warning。リース期限(日時)を添える。期限が読めないときは日時を書かない', () => {
    const withExpiry = jobAlertView(jobDetails.stalledWithLeaseExpiry(), OFFERED)
    const without = jobAlertView(jobDetails.stalledWithoutLeaseExpiry(), OFFERED)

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

  it('リース切れ(ソース削除): クロールを起動できない、とは書かない。削除が進まない旨(解放後の再実行は約束しない)', () => {
    const alert = jobAlertView(
      {
        ...jobDetails.stalledWithLeaseExpiry(),
        job_type: 'source_delete',
      },
      OFFERED,
    )

    expect(alert?.paragraphs[0]).toContain('このデータソースの削除は進みません。')
    // 解放した後に「削除を再実行」が出るかは、解放後の状態(現在のデータソース)で決まる。ここでは約束しない
    expect(alert?.paragraphs[0]).not.toContain('削除を再実行')
    expect(alert?.paragraphs[0]).not.toContain('クロールを起動できません')
  })

  it('種別が読めない(job_type=null): 操作を出さないので、ロック解放・再実行を案内しない中立の文', () => {
    const stale = jobAlertView({ ...jobDetails.stalledWithLeaseExpiry(), job_type: null }, OFFERED)
    const failed = jobAlertView(
      {
        ...jobDetails.failedRerunnable(),
        job_type: null,
        failure_reason: 'config_invalid',
        failure_detail: 'root が不正',
      },
      OFFERED,
    )
    const released = jobAlertView(
      {
        ...jobDetails.failedRerunnable(),
        job_type: null,
        failure_reason: 'lock_released',
      },
      OFFERED,
    )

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
    const alert = jobAlertView(
      {
        ...jobDetails.failedRerunnable(),
        failure_reason: 'lock_released',
        finished_at: '2026-11-21T01:50:00.000Z',
      },
      OFFERED,
    )

    expect(alert).toMatchObject({ type: 'info', testid: 'j2-alert-lock-released' })
    expect(alert?.title).toMatch(/^ロックを解放しました\(\d{4}-\d{2}-\d{2} \d{2}:\d{2}\)$/)
    expect(alert?.paragraphs).toEqual([
      'ジョブは再起動されません。「再実行」でクロールを起動し直してください。',
      RESUME_ADVICE,
    ])
    expect(alert?.link).toEqual(SOURCE_DETAIL_LINK)
  })

  it('実行中・実行待ち・成功・一部成功・取消: アラートなし(終了通知後の取消は別のアラート)', () => {
    for (const job of [
      jobDetails.running(),
      jobDetails.queued(),
      jobDetails.succeeded(),
      jobDetails.cancelledAfterFinishNotice(),
    ]) {
      expect(jobAlertView(job, OFFERED)).toBeNull()
    }
    expect(cancelAfterFinishNoticeAlert()).toMatchObject({
      type: 'info',
      title: '取消は、削除を止めていません',
    })
  })

  describe('次の行動の文は、画面に出ている操作と合わせる(再実行の操作が出ていないときは、再実行を案内しない)', () => {
    const NO_RERUN_ADVICE = '再実行'

    it.each([
      ['より新しいジョブがある(superseded)', jobDetails.failedSuperseded()],
      ['データソースがない(source_missing)', jobDetails.failedSourceMissing()],
    ])(
      '失敗(クロール・%s): 「しばらくしてから再実行」を案内しない。見出し・詳細は出す',
      (_name, base) => {
        const alert = jobAlertView(
          {
            ...base,
            failure_reason: 'indexer_unavailable',
            failure_detail: 'unavailable',
          },
          NOT_OFFERED,
        )

        expect(alert).toMatchObject({ type: 'error', testid: 'j2-alert-failed' })
        expect(alert?.title).not.toContain('失敗しました(')
        expect(alert?.paragraphs).toEqual(['詳細: unavailable'])
        expect(alert?.paragraphs.join('')).not.toContain(NO_RERUN_ADVICE)
      },
    )

    it('失敗(クロール・再実行の操作が出ていない): 設定へのリンクなど、再実行に関係しない次の行動はそのまま出す', () => {
      const alert = jobAlertView(jobDetails.failedSuperseded(), NOT_OFFERED)
      const config = jobAlertView(
        { ...jobDetails.failedSuperseded(), failure_reason: 'config_invalid' },
        NOT_OFFERED,
      )

      expect(alert?.paragraphs).toEqual([])
      expect(config?.paragraphs).toContain('設定を確認してください。')
      expect(config?.link).toEqual({ kind: 'source-edit', label: '設定を確認' })
    })

    it('失敗(クロール・列挙の失敗): 取得元に依らない案内と、設定へのリンク(JOB-P-2)', () => {
      const alert = jobAlertView(
        { ...jobDetails.failedSuperseded(), failure_reason: 'enumeration_failed' },
        NOT_OFFERED,
      )

      expect(alert?.paragraphs).toContain('取得元の設定とアクセスを確認してください。')
      expect(alert?.link).toEqual({ kind: 'source-edit', label: '設定を確認' })
    })

    it('失敗(クロール・再実行の手順つき): 手順だけ残して「再実行してください」を外す', () => {
      const alert = jobAlertView(
        { ...jobDetails.failedSuperseded(), failure_reason: 'skip_limit_exceeded' },
        NOT_OFFERED,
      )

      expect(alert?.paragraphs).toEqual(['文書の確認で原因を解消してください。'])
      expect(alert?.link).toEqual({ kind: 'documents', label: '文書の確認' })
    })

    it('失敗(クロール・再実行できる): 再実行を案内する(従来どおり)', () => {
      const alert = jobAlertView(
        { ...jobDetails.failedRerunnable(), failure_reason: 'indexer_unavailable' },
        OFFERED,
      )

      expect(alert?.paragraphs).toContain('しばらくしてから再実行してください。')
      expect(alert?.paragraphs).toContain(RESUME_ADVICE)
    })

    it('失敗(ソース削除): 「削除を再実行」が出ていなければ案内しない(取消できない旨は残す)。出ていれば案内する', () => {
      const failed = {
        ...jobDetails.sourceDelete(),
        status: 'failed' as const,
        failure_detail: 'store_unavailable',
      }

      expect(jobAlertView(failed, NOT_OFFERED)?.paragraphs).toEqual([
        '詳細: store_unavailable',
        'ソース削除ジョブは取消できません。',
      ])
      expect(jobAlertView(failed, OFFERED)?.paragraphs).toEqual([
        '詳細: store_unavailable',
        '「削除を再実行」で再開してください。ソース削除ジョブは取消できません。',
      ])
    })

    it('ロック解放済み: 再実行の操作が出ていなければ「再実行でクロールを起動し直して」を案内しない(情報は出す)', () => {
      for (const jobType of ['crawl', 'source_delete'] as const) {
        const released = {
          ...jobDetails.failedRerunnable(),
          job_type: jobType,
          failure_reason: 'lock_released',
        }

        expect(jobAlertView(released, NOT_OFFERED)).toMatchObject({
          type: 'info',
          paragraphs: ['ジョブは再起動されません。'],
          link: null,
        })
        expect(jobAlertView(released, OFFERED)?.paragraphs[0]).toContain('再実行')
      }
    })

    it('ロック解放済み(ソース削除): 再開の案内と導線は出さない(削除に途中再開の指定はない)', () => {
      const alert = jobAlertView(
        {
          ...jobDetails.failedRerunnable(),
          job_type: 'source_delete',
          failure_reason: 'lock_released',
        },
        OFFERED,
      )

      expect(alert?.paragraphs).toEqual([
        'ジョブは再起動されません。「削除を再実行」で削除をやり直してください。',
      ])
      expect(alert?.link).toBeNull()
    })

    it('失敗(クロール・再開できる理由で、ほかに導線がない): 再開の方法を案内し、データソースの詳細へ導く', () => {
      const failed = { ...jobDetails.failedRerunnable(), failure_reason: 'crawler_restart' }

      expect(jobAlertView(failed, OFFERED)).toMatchObject({
        paragraphs: [expect.any(String), '再実行してください。', RESUME_ADVICE],
        link: SOURCE_DETAIL_LINK,
      })
      expect(jobAlertView(failed, NOT_OFFERED)).toMatchObject({
        paragraphs: [expect.any(String)],
        link: null,
      })
    })

    it('失敗(クロール・再開できる理由で、原因を直す導線がある): 再開の方法を案内し、導線は原因を直す画面のまま', () => {
      const alert = jobAlertView(
        { ...jobDetails.failedRerunnable(), failure_reason: 'skip_limit_exceeded' },
        OFFERED,
      )

      expect(alert?.paragraphs).toContain(RESUME_ADVICE)
      expect(alert?.link).toEqual({ kind: 'documents', label: '文書の確認' })
    })

    it('リース切れ: 解放した後の再実行を約束しない(クロール・ソース削除とも)', () => {
      for (const jobType of ['crawl', 'source_delete'] as const) {
        const alert = jobAlertView(
          { ...jobDetails.stalledWithLeaseExpiry(), job_type: jobType },
          NOT_OFFERED,
        )

        expect(alert?.paragraphs[0]).toContain(
          'ロックを解放すると、ジョブは「失敗(ロック解放済み)」になります。',
        )
        expect(alert?.paragraphs[0]).not.toContain('再実行')
      }
    })

    it('種別が読めない(job_type=null): 再実行の操作が出ていても(出ない前提だが)、次の行動を案内しない', () => {
      const alert = jobAlertView(
        { ...jobDetails.failedRerunnable(), job_type: null, failure_reason: 'indexer_unavailable' },
        OFFERED,
      )

      expect(alert?.paragraphs).toEqual(['詳細: root: `/` で始まる絶対パスでない'])
    })
  })
})
