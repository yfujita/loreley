// X1 の表のセル(documents 6 章): 値がない(取得できません・読み取れません・なし)の見せ方と、固有の表示。
import { describe, expect, it } from 'vitest'
import type { Component } from 'vue'

import type { CellState } from '@/admin/lib/unavailable'

import { mountInLayout } from '../../../../../../tests/support/admin/mount'
import { ROUTE_STUBS } from '../../../../../../tests/support/admin/routeStubs'
import {
  extractFailedDocument,
  oversizeDocument,
  skippedDocument,
} from '../../../../../../tests/support/admin/fixtures/documents'
import { toExtractFailedRow, toOversizeRow, toSkippedRow } from '../../models/documentRows'
import ByteSizeCell from './ByteSizeCell.vue'
import DateCell from './DateCell.vue'
import DetectedByCell from './DetectedByCell.vue'
import ExistenceCell from './ExistenceCell.vue'
import JobLink from './JobLink.vue'
import MissingMark from './MissingMark.vue'
import OversizeSizeCell from './OversizeSizeCell.vue'
import SkipReasonCell from './SkipReasonCell.vue'
import SkippedAtCell from './SkippedAtCell.vue'
import TextCell from './TextCell.vue'
import TitledDocumentCell from './TitledDocumentCell.vue'

function mountCell(component: Component, props: Record<string, unknown>) {
  return mountInLayout(component, { routes: ROUTE_STUBS, props })
}

const UNAVAILABLE: CellState<string> = { kind: 'unavailable', reason: 'timeout' }
const UNREADABLE: CellState<string> = { kind: 'unreadable' }
const NONE: CellState<string> = { kind: 'none' }

describe('値がないセル(MissingMark・TextCell・DateCell・JobLink・ByteSizeCell)', () => {
  it('DateCell の noneText: 値がないときは「—」を付けずに文字で出し、読み取れないときは従来どおり(DOC-P-1)', async () => {
    const none = await mountCell(DateCell, { cell: NONE, noneText: 'なし' })
    expect(none.wrapper.text()).toBe('なし')
    expect(none.wrapper.find('.sr-only').exists()).toBe(false)

    const unreadable = await mountCell(DateCell, { cell: UNREADABLE, noneText: 'なし' })
    expect(unreadable.wrapper.text()).toBe('—読み取れません')
  })

  it('「—」+視覚的に隠した理由: 取得できません / 読み取れません / なし(none の文言は指定できる)', async () => {
    const cases: [CellState<string>, string][] = [
      [UNAVAILABLE, '取得できません'],
      [UNREADABLE, '読み取れません'],
      [NONE, 'なし'],
    ]
    for (const [cell, reason] of cases) {
      for (const component of [TextCell, DateCell, JobLink]) {
        const { wrapper } = await mountCell(component, { cell })
        expect(wrapper.text()).toBe(`—${reason}`)
        expect(wrapper.find('.sr-only').text()).toBe(reason)
      }
    }
    const custom = await mountCell(MissingMark, { kind: 'none', noneLabel: '指定なし' })
    expect(custom.wrapper.find('.sr-only').text()).toBe('指定なし')
  })

  it('バイト数のセルも、値がなければ「—」+理由。値があれば MB / KB 表記', async () => {
    const missing = await mountCell(ByteSizeCell, { cell: UNREADABLE })
    expect(missing.wrapper.text()).toBe('—読み取れません')
    const value = await mountCell(ByteSizeCell, { cell: { kind: 'value', value: 655_360 } })
    expect(value.wrapper.text()).toBe('640 KB')
  })

  it('値があれば、文字列(識別子は等幅)・日時(YYYY-MM-DD HH:mm)・ジョブ(J2 へのリンク)', async () => {
    const mono = await mountCell(TextCell, {
      cell: { kind: 'value', value: 'a/b.pdf' },
      mono: true,
    })
    expect(mono.wrapper.find('.text-id').text()).toBe('a/b.pdf')
    const plain = await mountCell(TextCell, { cell: { kind: 'value', value: 'a/b.pdf' } })
    expect(plain.wrapper.find('.text-id').exists()).toBe(false)

    const date = await mountCell(DateCell, {
      cell: { kind: 'value', value: '2026-11-22T03:00:12.000Z' },
    })
    expect(date.wrapper.find('time').attributes('datetime')).toBe('2026-11-22T03:00:12.000Z')

    const job = await mountCell(JobLink, { cell: { kind: 'value', value: 'job-9' } })
    expect(job.wrapper.find('a').attributes('href')).toBe('/jobs/job-9')
  })
})

describe('SkipReasonCell(documents 6.1)', () => {
  it('分類名は `_` の後で折り返せる(<wbr>)。単語の途中では切らない', async () => {
    const row = toSkippedRow(skippedDocument(), 'k')
    const { wrapper } = await mountCell(SkipReasonCell, { row })

    const code = wrapper.find('.skip-reason__code')
    expect(code.text()).toBe('fetch_permission_denied')
    expect(code.findAll('wbr')).toHaveLength(2)
  })

  it('分類名がない理由(形が違う)は、段階だけを 2 行目に出す。段階も無ければ 2 行目を出さない', async () => {
    const onlyStage = await mountCell(SkipReasonCell, {
      row: toSkippedRow(skippedDocument({ reason: '不明な失敗' }), 'k'),
    })
    expect(onlyStage.wrapper.find('.skip-reason__sub').text()).toBe('取得段階')
    expect(onlyStage.wrapper.find('.skip-reason__code').exists()).toBe(false)

    const none = await mountCell(SkipReasonCell, {
      row: toSkippedRow(skippedDocument({ reason: '不明な失敗', stage: null }), 'k'),
    })
    expect(none.wrapper.find('.skip-reason__sub').exists()).toBe(false)
  })

  it('理由が読めない行は「—」+読み取れません', async () => {
    const { wrapper } = await mountCell(SkipReasonCell, {
      row: toSkippedRow(skippedDocument({ reason: null }), 'k'),
    })
    expect(wrapper.text()).toBe('—読み取れません')
  })
})

describe('ExistenceCell(documents 6.1・7.2)', () => {
  const text = async (existence: 'existing' | 'new' | 'unknown', layout = 'full') => {
    const { wrapper } = await mountCell(ExistenceCell, {
      row: toSkippedRow(skippedDocument({ existence }), 'k'),
      layout,
    })
    return wrapper
  }

  it('既存(warning の枠線タグ)+古い内容で検索に残る / 新規+検索に未登録 / 「—」+確認できません', async () => {
    const existing = await text('existing')
    expect(existing.text()).toBe('既存古い内容で検索に残る')
    expect(existing.find('.v-chip').exists()).toBe(true)
    expect((await text('new')).text()).toBe('新規検索に未登録')
    const unknown = await text('unknown')
    expect(unknown.text()).toBe('—確認できません')
    expect(unknown.find('.v-chip').exists()).toBe(false)
  })

  it('補足文は 840〜1144px(compact)だけ視覚的に隠す(読み上げ用に残す)', async () => {
    expect((await text('existing', 'compact')).find('.existence-cell__note').classes()).toContain(
      'sr-only',
    )
    expect((await text('existing', 'full')).find('.existence-cell__note').classes()).not.toContain(
      'sr-only',
    )
    expect(
      (await text('existing', 'stacked')).find('.existence-cell__note').classes(),
    ).not.toContain('sr-only')
  })
})

describe('SkippedAtCell(documents 6.1・10 章)', () => {
  const lines = async (layout: string) => {
    const { wrapper } = await mountCell(SkippedAtCell, {
      row: toSkippedRow(skippedDocument(), 'k'),
      layout,
    })
    return wrapper.findAll('.skipped-at-cell__line').map((line) => line.text().split(' ')[0])
  }

  it('初回(1 行目)と直近(2 行目)。840〜1144px は直近だけ', async () => {
    expect(await lines('full')).toEqual(['初回', '直近'])
    expect(await lines('stacked')).toEqual(['初回', '直近'])
    expect(await lines('compact')).toEqual(['直近'])
  })
})

describe('TitledDocumentCell(documents 6.2・6.4)', () => {
  const row = toExtractFailedRow(extractFailedDocument(), 'k')

  it('タイトル(太字)+パス(等幅)。形式の補足行は 840〜1144px だけ', async () => {
    const compact = await mountCell(TitledDocumentCell, {
      title: row.title,
      externalId: row.externalId,
      mimeType: row.mimeType,
      layout: 'compact',
    })
    expect(compact.wrapper.find('.titled-document-cell__title').text()).toBe('Broken PDF')
    expect(compact.wrapper.find('.titled-document-cell__sub').text()).toBe('application/pdf')

    const full = await mountCell(TitledDocumentCell, {
      title: row.title,
      externalId: row.externalId,
      mimeType: row.mimeType,
      layout: 'full',
    })
    expect(full.wrapper.find('.titled-document-cell__sub').exists()).toBe(false)
  })

  it('タイトルがなければ「(タイトルなし)」', async () => {
    const { wrapper } = await mountCell(TitledDocumentCell, {
      title: null,
      externalId: row.externalId,
      mimeType: row.mimeType,
      layout: 'full',
    })
    expect(wrapper.find('.titled-document-cell__title').text()).toBe('(タイトルなし)')
  })
})

describe('OversizeSizeCell・DetectedByCell(documents 6.3)', () => {
  it('サイズ: MB 表記+バイト値。なければ「不明」+補足', async () => {
    const known = await mountCell(OversizeSizeCell, {
      row: toOversizeRow(oversizeDocument({ size: 432_653_312 }), 'k'),
    })
    expect(known.wrapper.text()).toBe('412.6 MB432,653,312 B')
    const unknown = await mountCell(OversizeSizeCell, {
      row: toOversizeRow(oversizeDocument({ size: null }), 'k'),
    })
    expect(unknown.wrapper.text()).toBe('不明サイズが分かる場合だけ表示')
  })

  it('拒否した側: Crawler・Indexer のタグ。未知は記録のまま。読めなければ「—」', async () => {
    const text = async (detected_by: 'crawler' | 'indexer' | null | 'proxy') => {
      const { wrapper } = await mountCell(DetectedByCell, {
        row: toOversizeRow(oversizeDocument({ detected_by: detected_by as 'crawler' }), 'k'),
      })
      return wrapper.text()
    }
    expect(await text('crawler')).toBe('Crawler')
    expect(await text('indexer')).toBe('Indexer')
    expect(await text('proxy')).toBe('proxy')
    expect(await text(null)).toBe('—読み取れません')
  })
})
