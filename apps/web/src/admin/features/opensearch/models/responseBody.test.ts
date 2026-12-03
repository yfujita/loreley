// 応答の本文の整形(opensearch 2.5.2・E 7.8)。整形は元のトークンを変えない再インデント(`JSON.stringify` を使わない)。
import { describe, expect, it } from 'vitest'

import { formatJson, NO_CONTENT_MESSAGES, toResponseContent } from './responseBody'

describe('formatJson: 2 スペースの整形', () => {
  it('ネストしたオブジェクト・配列を、1 要素 1 行・2 スペースの字下げにする', () => {
    const text = '{"a":1,"b":{"c":[1,2,{"d":null}],"e":true},"f":"x"}'

    expect(formatJson(text)).toBe(
      [
        '{',
        '  "a": 1,',
        '  "b": {',
        '    "c": [',
        '      1,',
        '      2,',
        '      {',
        '        "d": null',
        '      }',
        '    ],',
        '    "e": true',
        '  },',
        '  "f": "x"',
        '}',
      ].join('\n'),
    )
  })

  it('空のオブジェクト・配列は 1 行(`{}`・`[]`)。中に空白・改行があっても同じ', () => {
    expect(formatJson('{"a":{},"b":[],"c":{ \n }, "d":[ ]}')).toBe(
      ['{', '  "a": {},', '  "b": [],', '  "c": {},', '  "d": []', '}'].join('\n'),
    )
    expect(formatJson('{}')).toBe('{}')
    expect(formatJson('[]')).toBe('[]')
  })

  it('元の空白・改行・字下げが不揃いでも、同じ結果になる(冪等)', () => {
    const compact = '{"a":[1,2],"b":{"c":"d"}}'
    const messy = '  {\n\t"a" : [ 1 ,\n 2 ] ,"b":   {"c"\n:"d"}\r\n}  \n'

    const formatted = formatJson(compact)

    expect(formatJson(messy)).toBe(formatted)
    expect(formatJson(formatted!)).toBe(formatted)
  })

  it('文字列の中の `{` `}` `[` `]` `,` `:` `"`(エスケープ)・改行のエスケープは、そのまま通す', () => {
    const text = '{"k{,:}":"v,[x]{y}:\\"quoted\\" \\\\ \\n end","a":"\\\\"}'

    expect(formatJson(text)).toBe(
      ['{', '  "k{,:}": "v,[x]{y}:\\"quoted\\" \\\\ \\n end",', '  "a": "\\\\"', '}'].join('\n'),
    )
  })

  it('エスケープされた引用符の直後に `,` `:` `{` 空白が続いても、文字列全体が 1 トークンのまま(次のキーが次の行に出る)', () => {
    const text = '{"a":"say \\"hi, there\\" {ok}: [x]","k\\"e, y":"v","b":1}'

    expect(formatJson(text)).toBe(
      ['{', '  "a": "say \\"hi, there\\" {ok}: [x]",', '  "k\\"e, y": "v",', '  "b": 1', '}'].join(
        '\n',
      ),
    )
  })

  it('2^53 を超える数値・小数の表記・指数表記が変わらない(JSON.stringify を通さない)', () => {
    const text =
      '{"id":12345678901234567890,"f":1.0,"e":1e3,"neg":-0.50,"big":1.7976931348623157e+308,"int_like":{"2":"b","1":"a"}}'

    const formatted = formatJson(text)!

    expect(formatted).toContain('"id": 12345678901234567890,')
    expect(formatted).toContain('"f": 1.0,')
    expect(formatted).toContain('"e": 1e3,')
    expect(formatted).toContain('"neg": -0.50,')
    expect(formatted).toContain('"big": 1.7976931348623157e+308,')
    // 整数に見えるキーの並びも変えない(JavaScript のオブジェクトにすると 1・2 の順になる)
    expect(formatted.indexOf('"2": "b"')).toBeLessThan(formatted.indexOf('"1": "a"'))
    // 対照: JSON.stringify を通すと変わる
    expect(JSON.stringify(JSON.parse('12345678901234567890'))).not.toBe('12345678901234567890')
  })

  it('トップレベルが配列・文字列・数値・真偽値・null のときも整形できる', () => {
    expect(formatJson('[1,[2,3],{"a":[]}]')).toBe(
      ['[', '  1,', '  [', '    2,', '    3', '  ],', '  {', '    "a": []', '  }', ']'].join('\n'),
    )
    expect(formatJson('  "text"  ')).toBe('"text"')
    expect(formatJson('42')).toBe('42')
    expect(formatJson('true')).toBe('true')
    expect(formatJson('null')).toBe('null')
  })

  it('日本語・絵文字・制御文字のエスケープをそのまま通す', () => {
    expect(formatJson('{"名前":"日本語😀\\u0000"}')).toBe('{\n  "名前": "日本語😀\\u0000"\n}')
  })

  it('JSON として読めない本文は null(呼び出し側がそのまま出す)', () => {
    for (const text of [
      '',
      'green open demo\n',
      '{"a":',
      '{a:1}',
      '{"a":1,}',
      "{'a':1}",
      '{"a":1}x',
    ]) {
      expect(formatJson(text), text).toBeNull()
    }
  })

  it('約 800 KB の実用的な JSON(1 万要素の配列)は、整形される(上限で打ち切られない)', () => {
    const items = Array.from({ length: 10_000 }, (_, id) => ({
      id,
      name: `document-${id}`,
      tags: ['a', 'b'],
      note: 'x'.repeat(30),
    }))
    const text = JSON.stringify(items)

    const formatted = formatJson(text)

    expect(text.length).toBeGreaterThan(700_000)
    expect(formatted).not.toBeNull()
    expect(formatted!.split('\n').length).toBeGreaterThan(80_000)
    expect(JSON.parse(formatted!)).toEqual(items)
  })

  it('整形後の長さの上限(8 MiB = UTF-16 の 8,388,608 文字)ちょうどは整形され、1 文字超えると null(最後のトークンで超えても)', () => {
    const limit = 8 * 1024 * 1024
    // 1 つの文字列リテラルは、整形しても長さが変わらない。ループの先頭の確認をすり抜ける(最初で超える)形
    const atLimit = `"${'a'.repeat(limit - 2)}"`
    const overLimit = `"${'a'.repeat(limit - 1)}"`

    expect(atLimit).toHaveLength(limit)
    expect(formatJson(atLimit)).toHaveLength(limit)
    expect(overLimit).toHaveLength(limit + 1)
    expect(formatJson(overLimit)).toBeNull()
  })

  it('深くネストして整形後が大きくなりすぎる本文は、整形せず null(そのまま出す)', () => {
    // 1 MiB 近い `[[[…]]]` は、行ごとに深さに比例して字下げが増え、整形後が数十 GB になる
    const depth = 20_000
    const text = '['.repeat(depth) + ']'.repeat(depth)

    expect(formatJson(text)).toBeNull()
  })
})

describe('toResponseContent: 本文の見せ方', () => {
  it('JSON の本文は整形する(truncated=false)', () => {
    expect(toResponseContent('GET', { body: '{"a":1}', truncated: false })).toEqual({
      kind: 'text',
      text: '{\n  "a": 1\n}',
    })
  })

  it('JSON でない本文(_cat のテキストなど)はそのまま', () => {
    const body = 'health status index\ngreen  open   demo-docs-000001\n'

    expect(toResponseContent('GET', { body, truncated: false })).toEqual({
      kind: 'text',
      text: body,
    })
  })

  it('切り詰めた本文は、整形せずそのまま(JSON として閉じていなくても、閉じていても)', () => {
    const closed = '{"a":1}'
    const cut = '{"took":41,"hits":{"hits":[{"_id":"1","_sour'

    expect(toResponseContent('GET', { body: closed, truncated: true })).toEqual({
      kind: 'text',
      text: closed,
    })
    expect(toResponseContent('GET', { body: cut, truncated: true })).toEqual({
      kind: 'text',
      text: cut,
    })
  })

  it('HEAD は本文なし(本文が入っていても使わない)。GET で本文が空なら「空」', () => {
    expect(toResponseContent('HEAD', { body: '', truncated: false })).toEqual({
      kind: 'none',
      reason: 'head',
    })
    expect(toResponseContent('HEAD', { body: 'x', truncated: false })).toEqual({
      kind: 'none',
      reason: 'head',
    })
    expect(toResponseContent('GET', { body: '', truncated: false })).toEqual({
      kind: 'none',
      reason: 'empty',
    })
  })

  it('本文なしの文言', () => {
    expect(NO_CONTENT_MESSAGES.head).toBe('HEAD の応答には本文がありません。')
    expect(NO_CONTENT_MESSAGES.empty).toBe('応答の本文は空です。')
  })

  it('HTML・スクリプトを含む本文も、文字列のまま持つ(描画側が補間だけで出す)', () => {
    const body = '<img src=x onerror="alert(1)"><script>alert(2)</script>'

    expect(toResponseContent('GET', { body, truncated: false })).toEqual({
      kind: 'text',
      text: body,
    })
  })
})
