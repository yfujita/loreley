// API の入口の検査(認証の設計 5.4)が返す失敗のうち、全画面で同じ文言を出すもの(認証の画面仕様 1.3)。
// 401・要変更はページごと移る(authRedirect.ts)。`forbidden` の文言は管理画面だけのもの(admin/api)。

export type EntranceFailureText = {
  type: 'error' | 'warning'
  title: string
  message: string
}

export const SETUP_INCOMPLETE_FAILURE: EntranceFailureText = {
  type: 'warning',
  title: '初期設定が完了していません',
  message:
    '起動の直後は、少し待ってからお試しください。解消しない場合は、管理者が api コンテナのログを確認してください。',
}

export const ORIGIN_NOT_ALLOWED_FAILURE: EntranceFailureText = {
  type: 'error',
  title: 'この URL からは操作できません',
  message: '管理者から案内された URL で開いてください。',
}

const ENTRANCE_FAILURES: ReadonlyMap<string, EntranceFailureText> = new Map([
  ['setup_incomplete', SETUP_INCOMPLETE_FAILURE],
  ['origin_not_allowed', ORIGIN_NOT_ALLOWED_FAILURE],
])

export function findEntranceFailure(code: string): EntranceFailureText | null {
  return ENTRANCE_FAILURES.get(code) ?? null
}
