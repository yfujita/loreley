import { describe, expect, it } from 'vitest'

import {
  claudeMcpCommand,
  findTokenNameProblem,
  NAME_LENGTH_MESSAGE,
  parseExpiresInDays,
} from './tokenRules'

describe('findTokenNameProblem', () => {
  it.each([
    ['', NAME_LENGTH_MESSAGE],
    ['a', null],
    ['a'.repeat(100), null],
    ['a'.repeat(101), NAME_LENGTH_MESSAGE],
    ['a\nb', '使えない文字(制御文字)が含まれています'],
  ])('%j', (name, expected) => {
    expect(findTokenNameProblem(name)).toBe(expected)
  })
})

describe('parseExpiresInDays', () => {
  it.each([
    ['1', 1],
    ['90', 90],
    ['365', 365],
    ['0', null],
    ['366', null],
    ['1.5', null],
    ['-1', null],
    ['1e2', null],
    ['', null],
  ])('%j → %s', (text, expected) => {
    expect(parseExpiresInDays(text)).toBe(expected)
  })
})

describe('claudeMcpCommand(認証の設計 13.2)', () => {
  it.each([
    ['localhost', 'http://localhost:8090', 'http://127.0.0.1:8003/mcp'],
    ['127.0.0.1', 'http://127.0.0.1:8090', 'http://127.0.0.1:8003/mcp'],
    ['[::1]', 'http://[::1]:8090', 'http://127.0.0.1:8003/mcp'],
    ['loreley.example.com', 'https://loreley.example.com', 'https://loreley.example.com/mcp'],
  ])('%s', (hostname, origin, url) => {
    expect(claudeMcpCommand({ hostname, origin }, 'lrly_x')).toBe(
      `claude mcp add --transport http loreley ${url} --header "Authorization: Bearer lrly_x"`,
    )
  })
})
