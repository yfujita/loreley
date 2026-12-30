import { describe, expect, it } from 'vitest'

import { isPasswordPage, readNext, resolveAnonymousDestination, resolveNext } from './next'

const ORIGIN = 'https://loreley.example.com'

describe('readNext(認証の設計 10.2)', () => {
  it('?next= より後ろの全部を 1 つの値として読む', () => {
    expect(readNext(`${ORIGIN}/account/login?next=/search/?q=a&source=b#top`)).toBe(
      '/search/?q=a&source=b#top',
    )
  })

  it('なければ null', () => {
    expect(readNext(`${ORIGIN}/account/login`)).toBeNull()
  })
})

describe('resolveNext', () => {
  it.each([
    '/search/',
    '/search/?q=a&source=b',
    '/chat/',
    '/admin/sources/x',
    '/account/tokens',
    '/account/password',
    '/account/password?next=/admin/',
  ])('%s は使う', (next) => {
    expect(resolveNext(next, ORIGIN)).toBe(next)
  })

  it('同じ Origin の絶対 URL は、パスにして使う', () => {
    expect(resolveNext(`${ORIGIN}/chat/`, ORIGIN)).toBe('/chat/')
  })

  it.each([
    ['なし', null],
    ['空', ''],
    ['外部の URL', 'https://evil.example.com/search/'],
    ['// で始まる', '//evil.example.com/search/'],
    ['バックスラッシュ 2 つ', '\\\\evil.example.com/search/'],
    ['/ とバックスラッシュ', '/\\evil.example.com/search/'],
    ['別のスキーム', 'javascript:alert(1)'],
    ['data', 'data:text/html,x'],
    ['解決すると API', '/search/../api/admin/v1/meta'],
    ['符号化した ..', '/search/%2e%2e/api/'],
    ['ログイン画面', '/account/login'],
    ['ログイン画面(クエリつき)', '/account/login?next=/search/'],
    ['許可していないパス', '/api/search/v1/documents'],
    ['前方一致だけのパス', '/searching/'],
    ['解決できない', 'http://['],
  ])('%sは検索画面にする', (_name, next) => {
    expect(resolveNext(next, ORIGIN)).toBe('/search/')
  })
})

describe('isPasswordPage', () => {
  it.each([
    ['/account/password', true],
    ['/account/password?next=/admin/', true],
    ['/account/tokens', false],
    ['/search/?next=/account/password', false],
  ])('%s → %s', (next, expected) => {
    expect(isPasswordPage(next)).toBe(expected)
  })
})

describe('resolveAnonymousDestination(ログインせずに使うときの移り先)', () => {
  it.each(['/search/?q=a', '/chat/'])('%s はそのまま使う', (next) => {
    expect(resolveAnonymousDestination(next)).toBe(next)
  })

  it.each(['/admin/', '/account/tokens', '/account/password?next=/chat/'])(
    '%s は検索画面にする',
    (next) => {
      expect(resolveAnonymousDestination(next)).toBe('/search/')
    },
  )
})
