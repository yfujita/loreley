import { describe, expect, it } from 'vitest'

import { parseAnswer, type MarkdownNode } from './markdown'

const CITED = new Set([1])

/** 木を短い文字列にする(要素は `tag(...)`、印は `#n`)。 */
function outline(nodes: MarkdownNode[]): string {
  return nodes
    .map((node) => {
      switch (node.type) {
        case 'text':
          return node.text
        case 'marker':
          return `#${node.number}`
        case 'break':
          return 'br'
        case 'rule':
          return 'hr'
        case 'code':
        case 'codeBlock':
          return `${node.type}(${outline(node.children)})`
        case 'element':
          return `${node.tag}(${outline(node.children)})`
      }
    })
    .join('')
}

const parse = (text: string) => outline(parseAnswer(text, CITED))

describe('parseAnswer', () => {
  it('段落・強調・箇条書き・引用・水平線・改行', () => {
    expect(parse('**強** *斜*\n\n- a\n- b\n\n> 引用\n\n---\n\n行1  \n行2')).toBe(
      'p(strong(強) em(斜))ul(li(a)li(b))blockquote(p(引用))hrp(行1br行2)',
    )
  })

  it('番号つきの箇条書きは開始の番号を持つ', () => {
    expect(parseAnswer('3. a', CITED)).toMatchObject([{ tag: 'ol', start: 3 }])
  })

  it('見出しは h3 以下に下げる', () => {
    expect(parse('# a\n## b\n##### c')).toBe('h3(a)h4(b)h6(c)')
  })

  it('表', () => {
    expect(parse('| a | b |\n| - | - |\n| 1 | 2 |')).toBe(
      'table(thead(tr(th(a)th(b)))tbody(tr(td(1)td(2))))',
    )
  })

  it.each([
    ['生の HTML', '<img src=x onerror=alert(1)>', 'p(<img src=x onerror=alert(1)>)'],
    ['script の塊', '<script>alert(1)</script>', 'p(<script>alert(1)</script>)'],
    ['画像は代替テキストだけ', '![図](https://evil.example/?q=1)', 'p(図)'],
    [
      'リンクは文字(URL)',
      '[詳細](https://wiki.example.com/a)',
      'p(詳細(https://wiki.example.com/a))',
    ],
    ['URL だけのリンクは 1 回', '<https://wiki.example.com/a>', 'p(https://wiki.example.com/a)'],
    ['URL は自動でリンクにしない', 'https://wiki.example.com/a', 'p(https://wiki.example.com/a)'],
    ['javascript: はリンクにしない', '[x](javascript:alert(1))', 'p([x](javascript:alert(1)))'],
    ['打ち消し線は文字だけ', '~~消~~', 'p(消)'],
  ])('%s', (_name, text, expected) => {
    expect(parse(text)).toBe(expected)
  })

  it.each([
    [
      '括弧が続いても印のまま',
      '前[出典1](https://wiki.example.com/a)',
      'p(前#1(https://wiki.example.com/a))',
    ],
    [
      'citations にない番号は残さない',
      '前[出典9](https://wiki.example.com/a)後',
      'p(前(https://wiki.example.com/a)後)',
    ],
    [
      'リンクの文字の中の印',
      '[詳細[出典1]](https://wiki.example.com/a)',
      'p(詳細#1(https://wiki.example.com/a))',
    ],
    ['画像の記号の後', '重要![出典1]', 'p(重要!#1)'],
  ])('%s', (_name, text, expected) => {
    expect(parse(text)).toBe(expected)
  })

  it('印の行はリンクの定義にせず、印として扱う', () => {
    expect(parse('[出典1]: 手引き')).toBe('p(#1: 手引き)')
  })

  it('本文・表・コードの中の印に同じ規則を使う', () => {
    expect(parse('a[出典1][出典2]\n\n`b[出典1][出典2]`\n\n```\nc[出典1][出典2]\n```')).toBe(
      'p(a#1)p(code(b#1))codeBlock(c#1\n)',
    )
  })

  it('出典がなければ、すべての印を除く', () => {
    expect(outline(parseAnswer('a[出典1]', new Set()))).toBe('p(a)')
  })
})
