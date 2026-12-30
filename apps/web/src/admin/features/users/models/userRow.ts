// U1 の行モデル(認証の画面仕様 5.1)。
import type { Role, User } from '@/admin/api'
import { formatCount } from '@/shared/lib/number'

export const ROLE_LABELS: Readonly<Record<Role, string>> = { admin: '管理者', user: '一般' }

export type UserStatus =
  'needs_public_approval' | 'disabled' | 'password_change_required' | 'enabled'

export type UserRow = {
  username: string
  isSelf: boolean
  /** 組み込みの guest(未ログインの利用者) */
  isGuest: boolean
  roleLabel: string
  status: UserStatus
  sourceScopeLabel: string
  updatedAt: string
}

function statusOf(user: User): UserStatus {
  if (user.needs_public_approval) return 'needs_public_approval'
  if (!user.enabled) return 'disabled'
  return user.password_change_required ? 'password_change_required' : 'enabled'
}

function sourceScopeLabel({ mode, source_ids }: User['source_access']): string {
  if (mode === 'all') return 'すべて'
  return source_ids.length === 0 ? 'なし' : `${formatCount(source_ids.length)} 件`
}

export function toUserRow(user: User, selfUsername: string | null): UserRow {
  return {
    username: user.username,
    isSelf: user.username === selfUsername,
    isGuest: user.is_guest,
    roleLabel: user.is_guest ? 'ゲスト' : ROLE_LABELS[user.role],
    status: statusOf(user),
    sourceScopeLabel: sourceScopeLabel(user.source_access),
    updatedAt: user.updated_at,
  }
}
