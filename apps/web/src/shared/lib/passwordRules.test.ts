import { describe, expect, it } from 'vitest'

import {
  findPasswordProblem,
  PASSWORD_CONTROL_MESSAGE,
  PASSWORD_LENGTH_MESSAGE,
  PASSWORD_USERNAME_MESSAGE,
} from './passwordRules'

describe('findPasswordProblem(認証の設計 5.1)', () => {
  it.each<[string, string, string | null]>([
    ['11 文字', 'a'.repeat(11), PASSWORD_LENGTH_MESSAGE],
    ['12 文字', 'a'.repeat(12), null],
    ['128 文字', 'a'.repeat(128), null],
    ['129 文字', 'a'.repeat(129), PASSWORD_LENGTH_MESSAGE],
    // サロゲートペアは 1 文字(サーバーと同じ数え方)。
    ['絵文字 11 文字', '\u{1F600}'.repeat(11), PASSWORD_LENGTH_MESSAGE],
    ['絵文字 12 文字', '\u{1F600}'.repeat(12), null],
    ['制御文字', `abcdefghijk\t`, PASSWORD_CONTROL_MESSAGE],
    ['ユーザー名と同じ', 'administrator', PASSWORD_USERNAME_MESSAGE],
    ['前後の空白は文字に数える', '  abcdefgh  ', null],
  ])('%s', (_name, password, expected) => {
    expect(findPasswordProblem(password, 'administrator')).toBe(expected)
  })
})
