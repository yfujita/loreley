import { describe, expect, it } from 'vitest'

import { crawlStartAppearance, optionNames } from './crawlOptions'

const NONE = { resumeIfAvailable: false, forceDelete: false, rewriteMode: false }
const UNCONFIRMED = { forceDelete: false, rewriteMode: false }

describe('crawlStartAppearance(admin-view 6 章・7.6。DS 4.8 の色の規則)', () => {
  it('指定なし: 要確認・標準。実行できる(確認チェックなし)', () => {
    expect(crawlStartAppearance(NONE, UNCONFIRMED)).toEqual({
      level: 'confirm',
      severities: [],
      executeLabel: 'クロールを起動',
      disabledReason: null,
    })
  })

  it('途中から再開だけをオンにしても、指定なしと同じ水準・文言で、確認は要らない', () => {
    const resumeOnly = { ...NONE, resumeIfAvailable: true }

    expect(crawlStartAppearance(resumeOnly, UNCONFIRMED)).toEqual(
      crawlStartAppearance(NONE, UNCONFIRMED),
    )
  })

  it.each([
    [{ forceDelete: true, rewriteMode: false }, ['danger'], '強制削除モードで起動'],
    [{ forceDelete: false, rewriteMode: true }, ['warning'], '再書き込みモードで起動'],
    [
      { forceDelete: true, rewriteMode: true },
      ['danger', 'warning'],
      '強制削除・再書き込みモードで起動',
    ],
  ])('%j: 要確認・警告つき。確認するまで実行できない', (options, severities, label) => {
    const appearance = crawlStartAppearance(options, UNCONFIRMED)

    expect(appearance).toMatchObject({
      level: 'confirm-warning',
      severities,
      executeLabel: label,
      disabledReason: '確認にチェックすると起動できます。',
    })
  })

  it('両方オンのときは、両方の確認が揃うまで実行できない(片方だけでは無効のまま)', () => {
    const both = { resumeIfAvailable: false, forceDelete: true, rewriteMode: true }

    expect(
      crawlStartAppearance(both, { forceDelete: true, rewriteMode: false }).disabledReason,
    ).not.toBeNull()
    expect(
      crawlStartAppearance(both, { forceDelete: false, rewriteMode: true }).disabledReason,
    ).not.toBeNull()
    expect(
      crawlStartAppearance(both, { forceDelete: true, rewriteMode: true }).disabledReason,
    ).toBeNull()
  })

  it('オンにしていない指定の確認は要らない(確認だけチェックが残っていても影響しない)', () => {
    const forceOnly = { resumeIfAvailable: false, forceDelete: true, rewriteMode: false }

    expect(
      crawlStartAppearance(forceOnly, { forceDelete: true, rewriteMode: false }).disabledReason,
    ).toBeNull()
  })
})

describe('optionNames(拒否の注記)', () => {
  it('オンにした指定の名前だけ', () => {
    expect(optionNames(NONE)).toEqual([])
    expect(optionNames({ resumeIfAvailable: true, forceDelete: true, rewriteMode: true })).toEqual([
      '途中からの再開',
      '強制削除モード',
      '再書き込みモード',
    ])
  })
})
