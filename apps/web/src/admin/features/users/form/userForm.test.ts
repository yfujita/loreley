// ユーザー名の検査と、送る閲覧範囲の組み立て(認証の画面仕様 5.2)。
import { describe, expect, it } from 'vitest'

import { userOf } from '../../../../../tests/support/admin/fixtures/users'
import { findUsernameProblem, hasSameSettings, toFormValues, toSourceAccessBody } from './userForm'

describe('findUsernameProblem', () => {
  it.each(['a', '0', 'tanaka.taro_1-x', 'a'.repeat(64)])('%s は使える', (username) => {
    expect(findUsernameProblem(username)).toBeNull()
  })

  it.each(['', '.tanaka', '-a', 'Tanaka', 'ta naka', 'たなか', 'a'.repeat(65), 'new', 'guest'])(
    '%j は使えない',
    (username) => {
      expect(findUsernameProblem(username)).not.toBeNull()
    },
  )

  it.each(['new', 'guest'])('予約名 %s は、入力した名前を文言に出す', (username) => {
    expect(findUsernameProblem(username)).toBe(`「${username}」はユーザー名に使えません`)
  })
})

describe('toFormValues', () => {
  it('登録は「選んだデータソースだけ」で、何も選ばずに始める', () => {
    expect(toFormValues(null)).toMatchObject({
      role: 'user',
      enabled: true,
      accessMode: 'selected',
      sourceIds: [],
    })
  })
})

describe('toSourceAccessBody', () => {
  const values = { ...toFormValues(null), sourceIds: ['a', 'gone'] }
  const saved = { mode: 'selected' as const, source_ids: ['gone'] }

  it('一覧にない ID は外す', () => {
    expect(toSourceAccessBody(values, ['a', 'b'], saved)).toEqual({
      mode: 'selected',
      source_ids: ['a'],
    })
  })

  it('「すべて」は空の配列を送る', () => {
    expect(toSourceAccessBody({ ...values, accessMode: 'all' }, ['a'], saved)).toEqual({
      mode: 'all',
      source_ids: [],
    })
  })

  it('一覧がないとき、編集は保存済みの値のまま、登録は空を送る', () => {
    expect(toSourceAccessBody(values, null, saved)).toEqual(saved)
    expect(toSourceAccessBody(values, null, null)).toEqual({ mode: 'selected', source_ids: [] })
  })
})

describe('hasSameSettings', () => {
  const before = userOf({ source_access: { mode: 'selected', source_ids: ['a', 'b'] } })

  it('version・ID の順の違いは、同じとみなす', () => {
    const after = userOf({
      version: 'v2',
      password_change_required: true,
      source_access: { mode: 'selected', source_ids: ['b', 'a'] },
    })
    expect(hasSameSettings(before, after)).toBe(true)
  })

  it.each([
    { role: 'admin' as const },
    { enabled: false },
    { source_access: { mode: 'all' as const, source_ids: [] } },
  ])('%j の違いは、変更ありとみなす', (override) => {
    expect(hasSameSettings(before, userOf({ ...before, ...override }))).toBe(false)
  })
})
