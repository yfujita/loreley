// X1 の行モデル(EP-11 の 4 つの行型 → 表の値)。取得できなかった(行の unavailable)・値がない・保存値が読めない(値があるはず)を区別する。
// 「値があるはず」の項目の確定(FMOD-U-13)は、expectedFields.test.ts の表と、ここの null の扱いで確かめる。
import { describe, expect, it } from 'vitest'

import {
  extractFailedDocument,
  oversizeDocument,
  skippedDocument,
  summaryPendingDocument,
} from '../../../../../tests/support/admin/fixtures/documents'
import {
  toExtractFailedRow,
  toOversizeRow,
  toSkippedRow,
  toSummaryPendingRow,
} from './documentRows'

describe('toSkippedRow(documents 6.1)', () => {
  it('理由は、既知の分類名を日本語に、段階を「取得段階」に、分類名を 2 行目に出す', () => {
    const row = toSkippedRow(skippedDocument(), '1-0')

    expect(row.rowKey).toBe('1-0')
    expect(row.externalId).toEqual({ kind: 'value', value: 'manuals/2026/guide.pdf' })
    expect(row.reason).toEqual({
      kind: 'value',
      summary: '取得の権限がなかった',
      stageLabel: '取得段階',
      code: 'fetch_permission_denied',
    })
  })

  it('stage=index は「登録段階」。段階が読めない・未知のときは段階を出さない(分類名は出す)', () => {
    expect(toSkippedRow(skippedDocument({ stage: 'index' }), 'k').reason).toMatchObject({
      stageLabel: '登録段階',
    })
    expect(toSkippedRow(skippedDocument({ stage: null }), 'k').reason).toMatchObject({
      stageLabel: null,
      code: 'fetch_permission_denied',
    })
    expect(toSkippedRow(skippedDocument({ stage: 'other' as 'fetch' }), 'k').reason).toMatchObject({
      stageLabel: null,
    })
  })

  it('reason が読めない(null)ときは、理由全体を「読み取れません」にする', () => {
    expect(toSkippedRow(skippedDocument({ reason: null }), 'k').reason).toEqual({
      kind: 'unreadable',
    })
  })

  it('形が違う reason は、そのまま 1 行目に出し、分類名を出さない', () => {
    expect(toSkippedRow(skippedDocument({ reason: '不明な失敗' }), 'k').reason).toMatchObject({
      summary: '不明な失敗',
      code: null,
    })
  })

  it('既存・新規・確認できません: existing / new はそのまま。unknown・未知の値・行の unavailable は「確認できません」', () => {
    expect(toSkippedRow(skippedDocument({ existence: 'existing' }), 'k').existence).toBe('existing')
    expect(toSkippedRow(skippedDocument({ existence: 'new' }), 'k').existence).toBe('new')
    expect(toSkippedRow(skippedDocument({ existence: 'unknown' }), 'k').existence).toBe('unknown')
    expect(toSkippedRow(skippedDocument({ existence: 'bogus' as 'new' }), 'k').existence).toBe(
      'unknown',
    )
    // 一括検索の失敗(行の unavailable に existence)
    expect(
      toSkippedRow(
        skippedDocument({
          existence: 'unknown',
          unavailable: { existence: 'search_index_unavailable' },
        }),
        'k',
      ).existence,
    ).toBe('unknown')
  })

  it('回数: 「試行 3 回」「連続 5 回」。読めないときは「—」(桁区切りあり)', () => {
    const row = toSkippedRow(skippedDocument({ attempts: 1200, consecutive_skips: 5 }), 'k')
    expect(row.attemptsLabel).toBe('試行 1,200 回')
    expect(row.consecutiveSkipsLabel).toBe('連続 5 回')

    const unreadable = toSkippedRow(
      skippedDocument({ attempts: null, consecutive_skips: null }),
      'k',
    )
    expect(unreadable.attemptsLabel).toBe('試行 — 回')
    expect(unreadable.consecutiveSkipsLabel).toBe('連続 — 回')
  })

  it('値があるはずの項目(external_id・日時・last_job_id)が null なら、読み取れません。行の unavailable に同名のキーがあれば取得できません', () => {
    const row = toSkippedRow(
      skippedDocument({
        external_id: null,
        first_skipped_at: null,
        last_skipped_at: null,
        last_job_id: null,
        unavailable: { last_job_id: 'store_unavailable' },
      }),
      'k',
    )

    expect(row.externalId).toEqual({ kind: 'unreadable' })
    expect(row.firstSkippedAt).toEqual({ kind: 'unreadable' })
    expect(row.lastSkippedAt).toEqual({ kind: 'unreadable' })
    expect(row.lastJobId).toMatchObject({ kind: 'unavailable' })
  })
})

describe('toExtractFailedRow・toSummaryPendingRow(documents 6.2・6.4)', () => {
  it('抽出失敗の項目をそのまま持つ', () => {
    const row = toExtractFailedRow(extractFailedDocument(), '2-1')

    expect(row).toMatchObject({
      rowKey: '2-1',
      title: 'Broken PDF',
      externalId: { kind: 'value', value: 'manuals/broken.pdf' },
      mimeType: { kind: 'value', value: 'application/pdf' },
      size: { kind: 'value', value: 1_048_576 },
      sourceUpdatedAt: { kind: 'value', value: '2026-11-10T00:00:00.000Z' },
      lastSeenAt: { kind: 'value', value: '2026-11-22T03:00:00.000Z' },
    })
  })

  it('title は「なければ null」。null・空白だけは、タイトルなし(null)。サイズ 0 は値(0 B)', () => {
    expect(toExtractFailedRow(extractFailedDocument({ title: null }), 'k').title).toBeNull()
    expect(toExtractFailedRow(extractFailedDocument({ title: '  ' }), 'k').title).toBeNull()
    expect(toSummaryPendingRow(summaryPendingDocument({ title: '' }), 'k').title).toBeNull()
    expect(toExtractFailedRow(extractFailedDocument({ size: 0 }), 'k').size).toEqual({
      kind: 'value',
      value: 0,
    })
  })

  it('値があるはずの項目(形式・サイズ・存在確認日時・登録日時)が null なら読み取れません', () => {
    const failed = toExtractFailedRow(
      extractFailedDocument({
        mime_type: null,
        size: null,
        last_seen_at: null,
        external_id: null,
      }),
      'k',
    )
    expect(failed.mimeType).toEqual({ kind: 'unreadable' })
    expect(failed.size).toEqual({ kind: 'unreadable' })
    expect(failed.lastSeenAt).toEqual({ kind: 'unreadable' })
    expect(failed.externalId).toEqual({ kind: 'unreadable' })

    const pending = toSummaryPendingRow(
      summaryPendingDocument({ indexed_at: null, mime_type: null }),
      'k',
    )
    expect(pending.indexedAt).toEqual({ kind: 'unreadable' })
    expect(pending.mimeType).toEqual({ kind: 'unreadable' })
  })

  it('更新日が null の文書は「値がない」(読み取れないのではない。DOC-P-1)', () => {
    const failed = toExtractFailedRow(extractFailedDocument({ source_updated_at: null }), 'k')
    const pending = toSummaryPendingRow(summaryPendingDocument({ source_updated_at: null }), 'k')

    expect(failed.sourceUpdatedAt).toEqual({ kind: 'none' })
    expect(pending.sourceUpdatedAt).toEqual({ kind: 'none' })
  })

  it.each<[string, unknown]>([
    ['キーの欠落', undefined],
    ['文字列でない値', 20261110],
  ])('更新日の%sは、読み取れません', (_name, value) => {
    const override = { source_updated_at: value as string }

    expect(toExtractFailedRow(extractFailedDocument(override), 'k').sourceUpdatedAt).toEqual({
      kind: 'unreadable',
    })
    expect(toSummaryPendingRow(summaryPendingDocument(override), 'k').sourceUpdatedAt).toEqual({
      kind: 'unreadable',
    })
  })
})

describe('toOversizeRow(documents 6.3)', () => {
  it('拒否した側は crawler / indexer。サイズは分かる場合だけ(なければ null=「不明」)', () => {
    const crawler = toOversizeRow(oversizeDocument(), 'k')
    expect(crawler.detectedBy).toEqual({ kind: 'crawler' })
    expect(crawler.size).toBe(432_800_000)

    const indexer = toOversizeRow(oversizeDocument({ detected_by: 'indexer', size: null }), 'k')
    expect(indexer.detectedBy).toEqual({ kind: 'indexer' })
    expect(indexer.size).toBeNull()
  })

  it('未知の拒否した側は、記録の文字列のまま。null は読み取れません(値があるはずの項目)', () => {
    expect(
      toOversizeRow(oversizeDocument({ detected_by: 'proxy' as 'crawler' }), 'k').detectedBy,
    ).toEqual({ kind: 'other', text: 'proxy' })
    expect(toOversizeRow(oversizeDocument({ detected_by: null }), 'k').detectedBy).toBeNull()
  })

  it('サイズが null でも、読み取れませんにはしない(値があるはずの項目ではない)', () => {
    const row = toOversizeRow(oversizeDocument({ size: null, last_job_id: null }), 'k')
    expect(row.size).toBeNull()
    expect(row.lastJobId).toEqual({ kind: 'unreadable' })
  })
})
