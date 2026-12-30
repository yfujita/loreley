// ユーザーの登録(U2)・編集(U3)のフォームの値と、要求の組み立て(認証の画面仕様 5.2)。
import type { Role, SourceAccessBody, SourceAccessMode, User } from '@/admin/api'

export type UserFormMode = 'create' | 'edit'

export type UserFormValues = {
  username: string
  password: string
  role: Role
  enabled: boolean
  accessMode: SourceAccessMode
  /** 「すべて」に切り替えても残す(戻したときに選び直さなくてよいように) */
  sourceIds: string[]
}

export type UserFormErrors = Partial<Record<'username' | 'password', string>>

const USERNAME_PATTERN = /^[a-z0-9][a-z0-9._-]{0,63}$/
/** 組み込みの未ログインの利用者のユーザー名。組み込みかどうかは、名前ではなく `is_guest` で見分ける */
export const GUEST_USERNAME = 'guest'
/** `new` は登録画面のパス(`/users/new`)と重なり、`guest` は組み込みの利用者の名前なので、登録できない */
const RESERVED_USERNAMES: ReadonlySet<string> = new Set(['new', GUEST_USERNAME])

export const USERNAME_FORMAT_MESSAGE =
  '半角の英小文字か数字で始め、英小文字・数字と . _ - で 64 文字までで入力してください'
export function usernameReservedMessage(username: string): string {
  return `「${username}」はユーザー名に使えません`
}

export function findUsernameProblem(username: string): string | null {
  if (username === '') return 'ユーザー名を入力してください'
  if (!USERNAME_PATTERN.test(username)) return USERNAME_FORMAT_MESSAGE
  return RESERVED_USERNAMES.has(username) ? usernameReservedMessage(username) : null
}

/** 登録は「選んだものだけ」で始める(権限なしを全件許可にしない)。 */
export function toFormValues(user: User | null): UserFormValues {
  return {
    username: user?.username ?? '',
    password: '',
    role: user?.role ?? 'user',
    enabled: user?.enabled ?? true,
    accessMode: user?.source_access.mode ?? 'selected',
    sourceIds: [...(user?.source_access.source_ids ?? [])],
  }
}

/**
 * 送る閲覧範囲。`listedIds` はデータソースの一覧の ID(読み込み中・取得失敗は null)。
 * - 一覧がないとき、編集では保存済みの値のまま送る(無効化などを急ぐときに止めないため)
 * - 一覧にない保存済みの ID は外す(API は、登録されていない ID を受け付けない)
 */
export function toSourceAccessBody(
  values: UserFormValues,
  listedIds: readonly string[] | null,
  saved: User['source_access'] | null,
): SourceAccessBody {
  if (listedIds === null && saved !== null) {
    return { mode: saved.mode, source_ids: [...saved.source_ids] }
  }
  if (values.accessMode === 'all') return { mode: 'all', source_ids: [] }
  return {
    mode: 'selected',
    source_ids: values.sourceIds.filter((id) => listedIds?.includes(id) === true),
  }
}

/** 仮パスワードの設定の前後で、編集画面が書き換える項目が変わっていないか。 */
export function hasSameSettings(before: User, after: User): boolean {
  const sortedIds = (user: User) => [...user.source_access.source_ids].sort().join(' ')
  return (
    before.role === after.role &&
    before.enabled === after.enabled &&
    before.source_access.mode === after.source_access.mode &&
    sortedIds(before) === sortedIds(after)
  )
}
