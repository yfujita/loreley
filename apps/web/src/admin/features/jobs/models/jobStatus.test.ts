import { describe, expect, it } from 'vitest'

import { jobStatusView } from './jobStatus'

const view = (
  status: Parameters<typeof jobStatusView>[0]['status'],
  stalled: boolean | null = false,
  failureReason: string | null = null,
) => jobStatusView({ status, stalled, failureReason })

describe('jobStatusView(状態のタグ。jobs 1.3・2.6)', () => {
  it('保存上の状態はそのまま(補足なし)', () => {
    for (const status of [
      'queued',
      'running',
      'succeeded',
      'partially_succeeded',
      'failed',
      'cancelled',
    ] as const) {
      expect(view(status)).toEqual({ kind: 'tag', tag: status, note: null })
    }
  })

  it('実行中で stalled=true: 「失敗(リース切れ)」+補足「ロック未解放」', () => {
    expect(view('running', true)).toEqual({
      kind: 'tag',
      tag: 'failed_lease_expired',
      note: 'ロック未解放',
    })
  })

  it('stalled=true でも実行中でなければリース切れにしない(画面で再計算しない)', () => {
    expect(view('failed', true)).toMatchObject({ tag: 'failed' })
    expect(view('queued', true)).toMatchObject({ tag: 'queued' })
  })

  it('stalled=null(取得できない)の実行中は、そのまま「実行中」', () => {
    expect(view('running', null)).toEqual({ kind: 'tag', tag: 'running', note: null })
  })

  it('失敗で failure_reason=lock_released: 「失敗(ロック解放済み)」(補足なし)。他の理由は「失敗」', () => {
    expect(view('failed', false, 'lock_released')).toEqual({
      kind: 'tag',
      tag: 'failed_lock_released',
      note: null,
    })
    expect(view('failed', false, 'config_invalid')).toMatchObject({ tag: 'failed' })
    expect(view('succeeded', false, 'lock_released')).toMatchObject({ tag: 'succeeded' })
  })

  it('status=null: タグを出さない(読み取れません)', () => {
    expect(view(null)).toEqual({ kind: 'unreadable' })
  })
})
