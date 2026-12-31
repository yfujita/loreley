import { describe, expect, it } from 'vitest'

import { inheritedOption, rerunAppearance, toStartOptions } from './rerunOptions'

describe('toStartOptions(EP-06 に送る指定。null は false。FARC-P-46)', () => {
  it('値があるときはそのまま渡す(requested と同じ値が options_applied で返る)', () => {
    expect(toStartOptions({ forceDelete: true, rewriteMode: false })).toEqual({
      resumeIfAvailable: false,
      forceDelete: true,
      rewriteMode: false,
    })
    expect(toStartOptions({ forceDelete: false, rewriteMode: true })).toEqual({
      resumeIfAvailable: false,
      forceDelete: false,
      rewriteMode: true,
    })
  })

  it('null(記録なし・読めない)は false。破壊的な指定(強制削除)を推測で付けない', () => {
    expect(toStartOptions({ forceDelete: null, rewriteMode: null })).toEqual({
      resumeIfAvailable: false,
      forceDelete: false,
      rewriteMode: false,
    })
    expect(toStartOptions({ forceDelete: null, rewriteMode: true })).toEqual({
      resumeIfAvailable: false,
      forceDelete: false,
      rewriteMode: true,
    })
  })
})

describe('inheritedOption(引き継ぐ指定の提示)', () => {
  it('あり・なし・記録なし(null)を区別する', () => {
    expect(inheritedOption(true)).toBe('on')
    expect(inheritedOption(false)).toBe('off')
    expect(inheritedOption(null)).toBe('unrecorded')
  })
})

describe('rerunAppearance(水準・色・実行ボタン・無効の理由。jobs 2.10)', () => {
  it('どちらも「なし」(null を含む): 要確認・標準。実行ボタンは指定がなくても「同じ指定で再実行」。確認チェックなしで実行できる', () => {
    for (const flags of [
      { forceDelete: false, rewriteMode: false },
      { forceDelete: null, rewriteMode: null },
    ]) {
      expect(rerunAppearance(flags, false)).toEqual({
        level: 'confirm',
        severities: [],
        executeLabel: '同じ指定で再実行',
        disabledReason: null,
      })
    }
  })

  it('強制削除あり: 要確認・警告つき(赤)。確認するまで実行できない(理由つき)', () => {
    const flags = { forceDelete: true, rewriteMode: false }

    expect(rerunAppearance(flags, false)).toEqual({
      level: 'confirm-warning',
      severities: ['danger'],
      executeLabel: '同じ指定で再実行',
      disabledReason: '確認にチェックすると再実行できます。',
    })
    expect(rerunAppearance(flags, true).disabledReason).toBeNull()
  })

  it('再書き込みのみ: 要確認・警告つき(琥珀)', () => {
    expect(rerunAppearance({ forceDelete: false, rewriteMode: true }, false)).toMatchObject({
      level: 'confirm-warning',
      severities: ['warning'],
      disabledReason: '確認にチェックすると再実行できます。',
    })
  })

  it('複数指定は最も重い指定の色(severities に両方入る)。null と指定ありの混在でも、ありの方だけ警告', () => {
    expect(rerunAppearance({ forceDelete: true, rewriteMode: true }, true).severities).toEqual([
      'danger',
      'warning',
    ])
    expect(rerunAppearance({ forceDelete: null, rewriteMode: true }, false).severities).toEqual([
      'warning',
    ])
  })
})
