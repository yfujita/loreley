import { describe, expect, it } from 'vitest'

import {
  RERUN_STALLED_REASON,
  RERUN_SUPERSEDED_REASON,
  rerunBlockedText,
} from './rerunBlockedReason'

describe('rerunBlockedText', () => {
  it.each([
    ['superseded', RERUN_SUPERSEDED_REASON],
    ['stalled', RERUN_STALLED_REASON],
    ['source_deleting', 'データソースは削除中のため、再実行できません。'],
    ['source_missing', 'データソースが登録されていないため、再実行できません。'],
  ] as const)('%s: 理由に合った文', (reason, text) => {
    expect(rerunBlockedText(reason)).toBe(text)
  })

  it.each(['not_failed', 'not_crawl', null] as const)(
    '%s: 一般的な文(理由を断定しない)',
    (reason) => {
      expect(rerunBlockedText(reason)).toBe(
        '再実行できない状態になっています。最新の状態を確認してください。',
      )
    },
  )
})
