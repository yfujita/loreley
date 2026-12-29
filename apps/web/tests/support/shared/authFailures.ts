/** ページごと移る認証の失敗(認証の設計 11 章)。`next` は、今の画面の Origin を除いた URL。 */
export const authFailuresAt = (next: string) => [
  { status: 401, code: 'unauthenticated', url: `/account/login?next=${next}` },
  { status: 403, code: 'password_change_required', url: `/account/password?next=${next}` },
]
