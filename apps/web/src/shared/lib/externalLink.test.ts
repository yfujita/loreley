import { describe, expect, it } from 'vitest'

import { toLinkHref } from './externalLink'

// 番号は SF v0.2 9 章の表の行。
describe('toLinkHref: リンクにする', () => {
  it.each([
    ['2', 'https://wiki.example.com/pages/1001', 'https://wiki.example.com/pages/1001'],
    ['2', 'http://intra.example/doc?id=1#top', 'http://intra.example/doc?id=1#top'],
    ['3 大文字', 'HTTPS://Wiki.Example.com/a', 'https://wiki.example.com/a'],
    ['4 前後の空白・改行', '  https://a.example/x \n', 'https://a.example/x'],
    ['4 前の C0 制御文字', '\u0000https://a.example/x', 'https://a.example/x'],
    ['9 // なし', 'http:foo', 'http://foo/'],
    ['10 途中のタブ・改行', 'h\tt\nt\rp://a.example/p\ta\nth', 'http://a.example/path'],
    ['11 クエリの空白', 'https://a.example/?a=b ~', 'https://a.example/?a=b%20~'],
    ['12b 国際化ドメイン', 'https://例え.jp/', 'https://xn--r8jz45g.jp/'],
  ])('%s: %j → 解析の結果', (_, url, href) => {
    expect(toLinkHref(url)).toBe(href)
  })
})

describe('toLinkHref: リンクにしない', () => {
  it.each([
    ['1', null],
    ['1', ''],
    ['5', 'javascript:alert(1)'],
    ['5', 'JaVaScRiPt:alert(1)'],
    ['5', ' javascript:alert(1)'],
    ['5', 'java\tscript:alert(1)'],
    ['5', 'java\nscript:alert(1)'],
    ['6', 'data:text/html,<script>alert(1)</script>'],
    ['6', 'vbscript:msgbox(1)'],
    ['6', 'file:///etc/passwd'],
    ['6', 'ftp://a.example/'],
    ['6', 'mailto:a@example.com'],
    ['6', 'smb://share/x'],
    ['7', '//evil.example/x'],
    ['7', '/docs/a'],
    ['7', 'docs/a'],
    ['7', 'www.example.com'],
    // 8 行目は実行結果で固定した値。2 つ目は Vitest(jsdom)・Node・WebKit・Firefox では解析に失敗するが、
    // Chromium は `http://exa%20mple.com/` として通す(この単体テストでは、ブラウザの差は確かめられない)。
    ['8', 'https://'],
    ['8', 'http://exa mple.com'],
    ['8', 'https://[::1'],
    ['12', 'https://user:pass@a.example/'],
    ['12', 'https://user@a.example/'],
    ['12', 'https://:pass@a.example/'],
    ['12', 'https://intranet.example@external.example/'],
  ])('%s: %j', (_, url) => {
    expect(toLinkHref(url)).toBeNull()
  })
})
