import { describe, expect, it } from 'vitest'

import { parseSkipReason, skipStageLabel } from './skipReasons'

describe('parseSkipReason(documents 6.1)', () => {
  it('既知の 5 つの分類名は日本語にする', () => {
    const expected = {
      fetch_not_found: '取得時に文書が見つからなかった',
      fetch_permission_denied: '取得の権限がなかった',
      fetch_transient: '取得の一時的な失敗が続いた',
      connector_internal_error: 'Connector の想定外の例外',
      document_rejected: 'Indexer が文書を拒否した',
    }
    for (const [code, summary] of Object.entries(expected)) {
      // 記録の固定文は日本語表記と違っていても、既知の分類名は表の文言を使う
      expect(parseSkipReason(`${code}: 別の固定文`)).toEqual({ summary, code })
    }
  })

  it('未知の分類名は、記録の固定文をそのまま出す(コードの形式が変わっても壊れない)', () => {
    expect(parseSkipReason('quota_exceeded: 上限を超えた')).toEqual({
      summary: '上限を超えた',
      code: 'quota_exceeded',
    })
  })

  it('「分類名: 固定文」の形でないときは reason をそのまま 1 行目に出し、分類名は添えない', () => {
    for (const reason of ['なんらかの失敗', 'FETCH_FAILED: 大文字', 'fetch_failed:詰めた', '']) {
      expect(parseSkipReason(reason)).toEqual({ summary: reason, code: null })
    }
  })

  it('固定文に改行が含まれても、分類名と固定文に分ける', () => {
    expect(parseSkipReason('document_rejected: a\nb').code).toBe('document_rejected')
  })

  it('プロトタイプのキーは分類名として扱わない', () => {
    expect(parseSkipReason('constructor: 固定文')).toEqual({
      summary: '固定文',
      code: 'constructor',
    })
  })
})

describe('skipStageLabel', () => {
  it('fetch=取得段階、index=登録段階。未知の段階は null', () => {
    expect(skipStageLabel('fetch')).toBe('取得段階')
    expect(skipStageLabel('index')).toBe('登録段階')
    expect(skipStageLabel('other')).toBeNull()
    expect(skipStageLabel('toString')).toBeNull()
  })
})
