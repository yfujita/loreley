// 仮パスワードの設定の失敗の組み立て(認証の画面仕様 5.3)。
import { describe, expect, it } from 'vitest'

import { describeError } from '@/admin/api'
import { isRefusedFailure } from '@/admin/dialogs/operationFailure'
import type { ApiError } from '@/shared/api/apiError'

import { userPasswordFailure } from './refusal'

const apiError = (status: number, code: string, retryable = false): ApiError => ({
  kind: 'api',
  status,
  code,
  retryable,
  outcomeUnknown: false,
})

const failureOf = (error: ApiError) =>
  userPasswordFailure(describeError(error, { operation: 'setUserPassword' }))

describe('userPasswordFailure', () => {
  it('結果が分からないときは、再実行させず一覧で確認してもらう', () => {
    const failure = failureOf({ kind: 'timeout' })

    expect(failure).toMatchObject({
      variant: 'warning',
      title: '操作が実行されたか確認できません',
      actions: [{ kind: 'users' }],
    })
    expect(isRefusedFailure(failure)).toBe(true)
  })

  it.each([
    [409, 'cannot_modify_self', '仮パスワードを設定できませんでした'],
    [404, 'user_not_found', '仮パスワードを設定できませんでした: ユーザーが見つかりません'],
    [403, 'forbidden', 'この操作を行う権限がありません'],
    [403, 'origin_not_allowed', 'この URL からは操作できません'],
  ])('%i %s は、理由を示して実行させない', (status, code, title) => {
    const failure = failureOf(apiError(status, code))

    expect(failure.title).toBe(title)
    expect(isRefusedFailure(failure)).toBe(true)
  })

  it('保存先の障害は、再試行できる', () => {
    const failure = failureOf(apiError(503, 'unavailable', true))

    expect(failure).toMatchObject({ title: 'サーバーに接続できません', canRetry: true })
  })
})
