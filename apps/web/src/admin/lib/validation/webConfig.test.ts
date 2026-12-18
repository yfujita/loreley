import { describe, expect, it } from 'vitest'

import { parseMaxPages, parseRequestInterval, validateUrl } from './webConfig'

const NOT_HTTP = 'http:// または https:// で始まる URL で入力してください'
const WHITESPACE = 'URL に空白は使えません。必要なら「%20」に置き換えてください'

describe('validateUrl(画面はサーバーより緩くする。sources v0.4 2.3.2)', () => {
  it.each([
    'https://wiki.example/docs/',
    'HTTP://wiki.example',
    ' https://wiki.example/ ',
    // 次の違反は画面では調べず、Crawler の固定文で出す
    'https://user:pass@wiki.example/',
    'https://wiki.example/#a',
    'https://localhost/?token=x',
    'https://日本語.example/',
    // Crawler は `\` を `/` と読むので、API で登録できる。画面で拒むと、編集画面で保存し直せなくなる
    String.raw`https:\\wiki.example\docs`,
    String.raw`https:/\wiki.example/docs/`,
  ])('%s は通す', (url) => {
    expect(validateUrl(url)).toBeNull()
  })

  it.each([
    ['', 'URL を入力するか、この行を削除してください'],
    ['  ', 'URL を入力するか、この行を削除してください'],
    ['wiki.example/docs/', NOT_HTTP],
    ['ftp://wiki.example/', NOT_HTTP],
    ['https:/wiki.example/', NOT_HTTP],
    ['https://wiki.example/a b', WHITESPACE],
    ['https://wiki.example/a\u3000b', WHITESPACE],
    ['https://wiki.example/a\u00a0b', WHITESPACE],
    ['https://wiki.example/a\u0007b', WHITESPACE],
  ])('%j はエラー', (url, message) => {
    expect(validateUrl(url)).toBe(message)
  })

  it('2,048 バイト(UTF-8)まで。超えたら現在のバイト数を添える', () => {
    const base = 'https://a.example/'

    expect(validateUrl(base + 'a'.repeat(2048 - base.length))).toBeNull()
    expect(validateUrl(base + 'a'.repeat(2049 - base.length))).toBe(
      'URL が長すぎます(2,048 バイト以内。日本語などは符号化されると長くなります)(現在 2,049 バイト)',
    )
  })
})

describe('parseRequestInterval(0.5〜60 秒。小数可)', () => {
  it.each([
    ['0.5', 0.5],
    ['1', 1],
    [' 1.5 ', 1.5],
    ['60', 60],
  ])('%j → %d', (text, value) => {
    expect(parseRequestInterval(text)).toEqual({ ok: true, value })
  })

  it.each([
    ['', 'リクエストの間隔を入力してください'],
    ['1秒', '数値で入力してください'],
    ['1e1', '数値で入力してください'],
    ['0.4', '0.5 以上 60 以下で入力してください'],
    ['60.1', '0.5 以上 60 以下で入力してください'],
    ['-1', '0.5 以上 60 以下で入力してください'],
  ])('%j はエラー', (text, message) => {
    expect(parseRequestInterval(text)).toEqual({ ok: false, message })
  })
})

describe('parseMaxPages(1〜100,000 の整数)', () => {
  it.each([
    ['1', 1],
    ['100000', 100_000],
  ])('%j → %d', (text, value) => {
    expect(parseMaxPages(text)).toEqual({ ok: true, value })
  })

  it.each([
    ['', 'ページ数の上限を入力してください'],
    ['1.5', '整数で入力してください'],
    ['10,000', '整数で入力してください'],
    ['0', '1 以上 100,000 以下で入力してください'],
    ['100001', '1 以上 100,000 以下で入力してください'],
  ])('%j はエラー', (text, message) => {
    expect(parseMaxPages(text)).toEqual({ ok: false, message })
  })
})
