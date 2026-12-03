import { describe, expect, it } from 'vitest'

import { opensearchParams } from './opensearchParams'

describe('opensearchParams(tab・q・state。opensearch 1.5・3.5)', () => {
  it('URL なしは、名前なし・状態なし', () => {
    expect(opensearchParams.parse({})).toEqual({ tab: 'cluster', q: '', states: [] })
  })

  it('q と state(カンマ区切り)を読む。状態は red → yellow → green の順にそろえる', () => {
    expect(opensearchParams.parse({ q: 'logs', state: 'green,yellow' })).toEqual({
      tab: 'cluster',
      q: 'logs',
      states: ['yellow', 'green'],
    })
  })

  it('q の前後の空白は除く。空白だけは条件なし', () => {
    expect(opensearchParams.parse({ q: '  logs ' }).q).toBe('logs')
    expect(opensearchParams.parse({ q: '   ' }).q).toBe('')
  })

  it('未知の state の値・重複は無視する(3 つとも選んだ状態は、そのまま保つ)', () => {
    expect(opensearchParams.parse({ state: 'purple,yellow,yellow,,GREEN' }).states).toEqual([
      'yellow',
    ])
    expect(opensearchParams.parse({ state: 'red,yellow,green' }).states).toEqual([
      'red',
      'yellow',
      'green',
    ])
  })

  it('同じキーが繰り返されたときは最初の値、値が配列・null のときは条件なし', () => {
    expect(opensearchParams.parse({ q: ['a', 'b'] }).q).toBe('a')
    expect(opensearchParams.parse({ q: null }).q).toBe('')
    expect(opensearchParams.parse({ state: [null, 'red'] }).states).toEqual([])
  })

  it('serialize: 既定値(空)のキーは省略し、state は正規の順のカンマ区切り', () => {
    expect(opensearchParams.serialize({ tab: 'cluster', q: '', states: [] })).toEqual({})
    expect(
      opensearchParams.serialize({ tab: 'cluster', q: 'logs', states: ['green', 'yellow'] }),
    ).toEqual({
      q: 'logs',
      state: 'yellow,green',
    })
    expect(opensearchParams.serialize({ tab: 'cluster', q: '', states: ['red'] })).toEqual({
      state: 'red',
    })
  })

  it('page は URL に入れない(1 ページの列数が幅で決まるため)。入力・結果も URL に入れない', () => {
    expect(
      Object.keys(opensearchParams.serialize({ tab: 'request', q: 'a', states: ['red'] })),
    ).toEqual(['tab', 'q', 'state'])
    expect(opensearchParams.pageKey).toBeUndefined()
  })

  it('タブの切替は push(戻る・進むでタブが戻る)。q・state の更新は画面が replace で呼ぶ', () => {
    expect(opensearchParams.navigation).toBe('push')
  })
})

describe('opensearchParams の tab(opensearch 1.5)', () => {
  it('request のときリクエスト送信。tab なしは既定のクラスタ状態', () => {
    expect(opensearchParams.parse({ tab: 'request' }).tab).toBe('request')
    expect(opensearchParams.parse({}).tab).toBe('cluster')
  })

  it('未知の値・cluster・大文字違い・空は、クラスタ状態として扱う(URL からは正規化で除かれる)', () => {
    for (const value of ['cluster', 'Request', 'unknown', '', ' request']) {
      expect(opensearchParams.parse({ tab: value }).tab).toBe('cluster')
    }
    expect(opensearchParams.parse({ tab: ['request', 'cluster'] }).tab).toBe('request')
    expect(opensearchParams.parse({ tab: null }).tab).toBe('cluster')
  })

  it('serialize: request のときだけ tab を付ける(既定のクラスタ状態は付けない。?tab=cluster は使わない)', () => {
    expect(opensearchParams.serialize({ tab: 'cluster', q: '', states: [] })).toEqual({})
    expect(opensearchParams.serialize({ tab: 'request', q: '', states: [] })).toEqual({
      tab: 'request',
    })
  })

  it('q・state は両タブで保つ(tab=request でも q・state を読み書きする)', () => {
    const parsed = opensearchParams.parse({ tab: 'request', q: 'logs', state: 'red' })
    expect(parsed).toEqual({ tab: 'request', q: 'logs', states: ['red'] })
    expect(opensearchParams.serialize(parsed)).toEqual({
      tab: 'request',
      q: 'logs',
      state: 'red',
    })
  })
})
