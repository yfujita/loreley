import { describe, expect, it } from 'vitest'

import type { Deletion } from '@/admin/api'

import { jobDetails } from '../../../../../tests/support/admin/fixtures/jobs'
import { deletionView } from './deletionView'

function deletion(overrides: Partial<Deletion> = {}): Deletion {
  return {
    current_state: 'available',
    fetched_at: '2026-11-22T01:06:00.000Z',
    current: {
      status: 'deleted',
      target_count: 3,
      deleted_count: 3,
      denominator: 100,
      forced: false,
      reason: null,
      reason_detail: null,
      ended_at: '2026-11-22T01:05:30.000Z',
    },
    summary: null,
    settings: { ttl_seconds: 2_592_000, ratio_threshold_percent: 20, min_delete_count: 10 },
    confirmation: 'confirmed',
    ...overrides,
  }
}

function currentOf(view: ReturnType<typeof deletionView>) {
  if (view.kind !== 'shown' || view.current.kind !== 'result') throw new Error('現在値がありません')
  return view.current
}

describe('deletionView(削除結果。jobs 2.9)', () => {
  it('削除完了: 状態タグと削除件数', () => {
    const view = deletionView(deletion(), 'succeeded')

    expect(view).toMatchObject({ kind: 'shown', recorded: null })
    expect(currentOf(view).result).toMatchObject({
      status: 'deleted',
      items: [{ key: 'deleted', label: '削除件数', value: '3 件' }],
      note: null,
    })
  })

  it('割合ルールで削除なし: 理由・しきい値・削除対象 / 削除前の登録文書数(件・割合)・削除件数 0 件・補足', () => {
    const view = deletionView(
      deletion({
        current: {
          ...deletion().current!,
          status: 'skipped_by_ratio',
          target_count: 45,
          denominator: 210,
          deleted_count: 0,
        },
      }),
      'partially_succeeded',
    )

    const { result } = currentOf(view)
    expect(result.status).toBe('skipped_by_ratio')
    expect(Object.fromEntries(result.items.map((item) => [item.key, item.value]))).toEqual({
      reason: '削除対象が割合のしきい値を超えたため、このクロールでは削除しませんでした。',
      threshold: '20 %',
      ratio: '45 件 / 210 件(21.4 %)',
      deleted: '0 件',
    })
    expect(result.note).toContain('承認・却下の操作はありません。')
  })

  it('割合ルール: 分母が 0・読めないときは割合を書かない(0 除算しない)。しきい値がなければ「—」', () => {
    const view = deletionView(
      deletion({
        current: {
          ...deletion().current!,
          status: 'skipped_by_ratio',
          target_count: 5,
          denominator: 0,
        },
        settings: null,
      }),
      'succeeded',
    )

    const items = Object.fromEntries(
      currentOf(view).result.items.map((item) => [item.key, item.value]),
    )
    expect(items.ratio).toBeNull()
    expect(items.threshold).toBeNull()
  })

  it('削除なし(失敗): 理由コードの文言。delete_error は詳細も出す。未知の理由は一般的な文言', () => {
    const failed = (reason: string | null, detail: string | null = null) =>
      currentOf(
        deletionView(
          deletion({
            current: { ...deletion().current!, status: 'failed', reason, reason_detail: detail },
          }),
          'failed',
        ),
      ).result.items

    expect(failed('outcome_failed')).toEqual([
      { key: 'reason', label: '理由', value: 'クロールが失敗したため、削除は行われませんでした。' },
    ])
    expect(failed('delete_error', 'timeout')).toEqual([
      { key: 'reason', label: '理由', value: '削除でエラーが発生しました。' },
      { key: 'detail', label: '詳細', value: 'timeout' },
    ])
    expect(failed('brand_new')[0]?.value).toContain('理由コード: brand_new')
    expect(failed(null)[0]?.value).toBeNull()
  })

  it('検証エラー・破棄: 詳細(なければ理由コード)', () => {
    const view = (status: string, reason: string | null, detail: string | null) =>
      currentOf(
        deletionView(
          deletion({ current: { ...deletion().current!, status, reason, reason_detail: detail } }),
          'failed',
        ),
      ).result.items

    expect(view('validation_failed', 'id_limit_exceeded', 'too many')).toEqual([
      { key: 'detail', label: '詳細', value: 'too many' },
    ])
    expect(view('discarded', 'superseded', null)).toEqual([
      { key: 'detail', label: '詳細', value: 'superseded' },
    ])
  })

  it('実行中: 「削除の判断を実行しています」', () => {
    const view = deletionView(
      deletion({ current: { ...deletion().current!, status: 'running' } }),
      'running',
    )

    expect(currentOf(view).result.items[0]?.value).toBe('削除の判断を実行しています')
  })

  it('未知の状態・読めない状態は、タグにせず一般的な文言', () => {
    const state = (status: string | null) =>
      currentOf(
        deletionView(deletion({ current: { ...deletion().current!, status } }), 'succeeded'),
      ).result

    expect(state('paused')).toMatchObject({ status: null, statusFallback: '不明な状態(paused)' })
    expect(state(null)).toMatchObject({ status: null, statusFallback: '状態を確認できません' })
  })

  it('実行待ち・実行中のクロールで現在値がまだない(not_found): 「クロールが完了すると…」', () => {
    const notFound = deletion({ current_state: 'not_found', current: null })

    expect(deletionView(notFound, 'queued')).toEqual({ kind: 'waiting' })
    expect(deletionView(notFound, 'running')).toEqual({ kind: 'waiting' })
  })

  it('終了したジョブで記録がない(not_found): 記録なし。読み取り失敗(unavailable)は取得できない', () => {
    expect(
      deletionView(deletion({ current_state: 'not_found', current: null }), 'succeeded'),
    ).toEqual({ kind: 'shown', recorded: null, current: { kind: 'not-found' } })
    expect(
      deletionView(deletion({ current_state: 'unavailable', current: null }), 'failed'),
    ).toEqual({ kind: 'shown', recorded: null, current: { kind: 'unavailable' } })
  })

  it('結果未確認: Crawler の記録と、現在値(取得時刻つき)を併記する', () => {
    const view = deletionView(deletion({ confirmation: 'unconfirmed' }), 'cancelled')

    expect(view).toMatchObject({ kind: 'shown', recorded: '結果未確認' })
    expect(currentOf(view)).toMatchObject({ fetchedAt: '2026-11-22T01:06:00.000Z' })
    expect(currentOf(view).result.deletedCount).toBe(3)
  })

  it('結果不明で現在値の記録がない: 現在値は「—」(記録が見つかりません)。実行中でも待ちにしない', () => {
    const view = deletionView(
      deletion({ confirmation: 'unknown', current_state: 'not_found', current: null }),
      'running',
    )

    expect(view).toEqual({ kind: 'shown', recorded: '結果不明', current: { kind: 'not-found' } })
  })

  it('取得時刻は、現在値を読めた(available)ときだけ。unavailable・not_found では fetched_at があっても出さない(J-E10)', () => {
    for (const fixture of [jobDetails.deletionUnavailable(), jobDetails.deletionNotFound()]) {
      const view = deletionView({ ...fixture.deletion!, confirmation: 'unknown' }, fixture.status)

      expect(view).toMatchObject({ kind: 'shown', recorded: '結果不明' })
      expect(JSON.stringify(view)).not.toContain('fetchedAt')
      expect(JSON.stringify(view)).not.toContain('2026-11-22T01:06')
    }
  })

  it('confirmed・確認に入っていない(null)は併記しない', () => {
    expect(deletionView(deletion({ confirmation: 'confirmed' }), 'succeeded')).toMatchObject({
      recorded: null,
    })
    expect(deletionView(deletion({ confirmation: null }), 'succeeded')).toMatchObject({
      recorded: null,
    })
  })
})
