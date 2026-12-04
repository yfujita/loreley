// S2 のロック状態カード: リース期限の文は、括弧が入れ子にならない(期限がないときも)。
import { describe, expect, it } from 'vitest'

import { lockStateView } from '@/admin/lib/lockStateView'

import { existingJob } from '../../../../../tests/support/admin/fixtures/jobs'
import { lock } from '../../../../../tests/support/admin/fixtures/sources'
import { mountInLayout } from '../../../../../tests/support/admin/mount'
import { ROUTE_STUBS } from '../../../../../tests/support/admin/routeStubs'
import LockStateCard from './LockStateCard.vue'

async function cardText(state: Parameters<typeof lock>[0], job: ReturnType<typeof existingJob>) {
  const value = lock(state, { job })
  const { wrapper } = await mountInLayout(LockStateCard, {
    props: { view: lockStateView(value, false), lock: value, canRelease: false },
    routes: ROUTE_STUBS,
  })
  return wrapper.text()
}

describe('LockStateCard のリース期限の文', () => {
  it('実行待ち(期限なし): 「リース期限: なし(実行待ち)」。括弧を入れ子にしない', async () => {
    const text = await cardText(
      'held_crawl',
      existingJob({ status: 'queued', lease_expires_at: null }),
    )

    expect(text).toContain('リース期限: なし(実行待ち)')
    expect(text).not.toMatch(/リース期限[^。]*\([^)]*\(/)
  })

  it('削除ジョブ(実行待ち): 「(ソース削除)。リース期限: なし(実行待ち)」', async () => {
    const text = await cardText(
      'held_delete',
      existingJob({ job_type: 'source_delete', status: 'queued', lease_expires_at: null }),
    )

    expect(text).toContain('(ソース削除)。リース期限: なし(実行待ち)')
    expect(text).not.toContain('リース期限 ')
  })

  it('期限があるとき: 日時をそのまま出す', async () => {
    const text = await cardText(
      'held_crawl',
      existingJob({ lease_expires_at: '2026-11-22T01:07:03.456Z' }),
    )

    expect(text).toMatch(/リース期限: 2026-11-22 \d\d:\d\d/)
  })
})

describe('LockStateCard のロックなしの案内', () => {
  async function noneText(deleting: boolean | undefined) {
    const none = lock('none')
    const { wrapper } = await mountInLayout(LockStateCard, {
      props: { view: lockStateView(none, false), lock: none, canRelease: false, deleting },
      routes: ROUTE_STUBS,
    })
    return wrapper.text()
  }

  it('通常: 「クロールを起動できます。」', async () => {
    expect(await noneText(undefined)).toContain('クロールを起動できます。')
  })

  it('削除中(削除ジョブが失敗してロックがない): クロールを起動できるとは案内しない', async () => {
    const text = await noneText(true)

    expect(text).toContain('ロックはありません')
    expect(text).toContain('削除が終わるまで、クロールは起動できません。')
    expect(text).not.toContain('クロールを起動できます。')
  })
})
