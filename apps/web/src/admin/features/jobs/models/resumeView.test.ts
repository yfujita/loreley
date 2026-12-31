import { describe, expect, it } from 'vitest'

import { resumeResult } from '../../../../../tests/support/admin/fixtures/jobs'

import { resumeView, type ResumeInput } from './resumeView'

const job = (overrides: Partial<ResumeInput> = {}): ResumeInput => ({
  job_type: 'crawl',
  status: 'succeeded',
  resume_if_available: true,
  resume: resumeResult(),
  ...overrides,
})

const headlineOnly = (headline: string) => ({ headline, resumedFromJobId: null, detail: null })

describe('resumeView(jobs 2.4)', () => {
  it.each([
    ['ソース削除', job({ job_type: 'source_delete' })],
    ['種別が読めない', job({ job_type: null })],
    ['項目のない古いジョブ', job({ resume_if_available: null, resume: null })],
  ])('%s: 行を出さない', (_, input) => {
    expect(resumeView(input)).toBeNull()
  })

  it.each([
    ['判定の結果なし', null],
    ['判定の結果あり', resumeResult({ mode: 'new' })],
  ])('指定なし(%s): 最初から開始', (_, resume) => {
    expect(resumeView(job({ resume_if_available: false, resume }))).toEqual(
      headlineOnly('指定なし(最初から開始)'),
    )
  })

  it.each([
    ['queued', '指定あり(再開できるかは、実行の開始時に決まります)'],
    ['running', '指定あり(再開できるかは、実行の開始時に決まります)'],
    ['failed', '指定あり(判定の前に終了しました)'],
    ['cancelled', '指定あり(判定の前に終了しました)'],
  ] as const)('指定あり・判定の結果なし(%s)', (status, headline) => {
    expect(resumeView(job({ status, resume: null }))).toEqual(headlineOnly(headline))
  })

  it('途中から再開: 回数・再開元・引き継いだ件数(桁区切り)', () => {
    expect(resumeView(job())).toEqual({
      headline: '途中から再開(3 回目の実行)',
      resumedFromJobId: 'job-20261121T080000Z-91bc0e77',
      detail: '引き継ぎ: 登録済み 41,230 件 / 未処理の文書 412 件 / 未探索の対象 1,890 件',
    })
  })

  it('読めない件数は省く(0 件は出す)', () => {
    const resume = resumeResult({
      inherited_registered_count: null,
      inherited_pending_document_count: 0,
      inherited_pending_target_count: null,
    })

    expect(resumeView(job({ resume }))?.detail).toBe('引き継ぎ: 未処理の文書 0 件')
  })

  it('件数が 3 つとも分からなければ、件数の行も再開元がなければその行も出さない', () => {
    const resume = resumeResult({
      resumed_from_job_id: null,
      inherited_registered_count: null,
      inherited_pending_document_count: null,
      inherited_pending_target_count: null,
    })

    expect(resumeView(job({ resume }))).toEqual(headlineOnly('途中から再開(3 回目の実行)'))
  })

  it.each([
    ['no_saved_state', '中断したクロールがありません'],
    ['crawler_changed', 'Crawler の版または設定が変わりました'],
    ['source_config_changed', 'データソースの設定が変わりました'],
    ['options_changed', '強制削除・再書き込みの指定が前回と違います'],
    ['expired', '中断から時間がたち、再開できる期間を過ぎました'],
    ['previous_run_not_resumable', '前回のクロールの状態は、再開に使えません'],
    ['brand_new_reason', 'brand_new_reason'],
    ['constructor', 'constructor'],
  ])('最初から開始した理由(%s)', (reason, label) => {
    const resume = resumeResult({ mode: 'new', new_run_reason: reason })

    expect(resumeView(job({ resume }))).toEqual({
      headline: '指定あり(最初から開始)',
      resumedFromJobId: null,
      detail: `理由: ${label}`,
    })
  })

  it('最初から開始で理由が読めなければ、理由の行を出さない', () => {
    const resume = resumeResult({ mode: 'new', new_run_reason: null })

    expect(resumeView(job({ resume }))).toEqual(headlineOnly('指定あり(最初から開始)'))
  })

  it('知らない mode は、コードをそのまま出す', () => {
    expect(resumeView(job({ resume: resumeResult({ mode: 'partial' }) }))).toEqual(
      headlineOnly('partial'),
    )
  })
})
