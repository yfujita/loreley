// EP-16〜20 のフィクスチャ(ユーザー管理)。状態ごとの関数として集め、Vitest と Playwright で共有する。
import type { User, UserListResponse } from '@/admin/api'

export function userOf(overrides: Partial<User> = {}): User {
  return {
    username: 'tanaka',
    role: 'user',
    enabled: true,
    password_change_required: false,
    is_guest: false,
    needs_public_approval: false,
    source_access: { mode: 'selected', source_ids: ['demo-handbook'] },
    created_at: '2026-11-20T00:00:00.000Z',
    updated_at: '2026-11-21T00:00:00.000Z',
    version: 'v1',
    ...overrides,
  } satisfies User
}

/** 組み込みの guest(未ログインの利用者)。 */
export function guestOf(overrides: Partial<User> = {}): User {
  return userOf({
    username: 'guest',
    is_guest: true,
    source_access: { mode: 'all', source_ids: [] },
    ...overrides,
  })
}

export function userListOf(items: User[]): UserListResponse {
  return { items } satisfies UserListResponse
}

/** ログイン中の `admin`(E2E の `me`)と、3 つの状態・閲覧範囲の利用者。ユーザー名の昇順。 */
export const userList = {
  normal: () =>
    userListOf([
      userOf({ username: 'admin', role: 'admin', source_access: { mode: 'all', source_ids: [] } }),
      userOf({
        username: 'sato',
        password_change_required: true,
        source_access: { mode: 'selected', source_ids: [] },
      }),
      userOf({ username: 'suzuki', enabled: false, password_change_required: true }),
      userOf(),
    ]),
}
