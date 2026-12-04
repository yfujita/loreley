// S1「最終クロール」列のセル: 「開始」と日時の間の空白(admin-view 7.3)。
import { describe, expect, it } from 'vitest'

import { jobBrief } from '../../../../../tests/support/admin/fixtures/jobs'
import { sourceListItem } from '../../../../../tests/support/admin/fixtures/sources'
import { mountInLayout } from '../../../../../tests/support/admin/mount'
import type { SourceRow } from '@/admin/features/sources/models/sourceRow'
import { toSourceRow } from '@/admin/features/sources/models/sourceRow'
import type { LastCrawlView } from '@/admin/features/sources/models/lastCrawl'

import LastCrawlCell from './LastCrawlCell.vue'

const JOB_VIEW = { job: jobBrief({ status: 'running' }), tag: 'running', note: null } as const

async function mountCell(lastCrawl: LastCrawlView) {
  const row: SourceRow = { ...toSourceRow(sourceListItem()), lastCrawl, deletion: null }
  return mountInLayout(LastCrawlCell, { props: { row } })
}

describe('LastCrawlCell', () => {
  it('実行中: 「開始」と日時の間に空白を置く', async () => {
    const { wrapper } = await mountCell({
      kind: 'job' as const,
      ...JOB_VIEW,
      time: { prefix: '開始', iso: '2026-11-22T01:00:05.000Z' },
    })

    // `text()` は空白を正規化するので使わない。空白は文字として DOM にある(見た目だけの余白ではない)
    const caption = wrapper.find('.text-caption-sm')
    expect(caption.element.textContent).toMatch(/^開始 \d{4}-\d{2}-\d{2} \d{2}:\d{2}$/)
  })

  it('終了済み(prefix なし): 日時だけを出し、先頭に空白を足さない', async () => {
    const { wrapper } = await mountCell({
      kind: 'job' as const,
      ...JOB_VIEW,
      time: { prefix: null, iso: '2026-11-22T01:05:00.000Z' },
    })

    expect(wrapper.find('.text-caption-sm').element.textContent).toMatch(/^\d{4}-\d{2}-\d{2}/)
  })

  it('補足と日時の間は「 · 」で区切る', async () => {
    const { wrapper } = await mountCell({
      kind: 'job' as const,
      ...JOB_VIEW,
      note: 'ロック未解放',
      time: { prefix: '開始', iso: '2026-11-22T01:00:05.000Z' },
    })

    expect(wrapper.find('.text-caption-sm').element.textContent).toMatch(
      /^ロック未解放 · 開始 \d{4}/,
    )
  })
})
