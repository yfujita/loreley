// ログイン・パスワード変更の後の戻り先 `next`(認証の設計 10.2)。
// 利用者が自由に書ける値なので、解決した後のパスが許可したものだけを使う(外部への転送を防ぐ)。

export const DEFAULT_NEXT = '/search/'
const PASSWORD_PATH = '/account/password'

const ALLOWED_PREFIXES = ['/search/', '/chat/', '/admin/']
const ALLOWED_PATHS = ['/account/tokens', PASSWORD_PATH]

/** `?next=` より後ろの全部を 1 つの値として読む(nginx が符号化せずに置くため)。なければ null。 */
export function readNext(href: string): string | null {
  const marker = '?next='
  const start = href.indexOf(marker)
  return start === -1 ? null : href.slice(start + marker.length)
}

/** 移ってよい戻り先(Origin を除いた、解決後の URL)。使えない値は検索画面にする。 */
export function resolveNext(raw: string | null, origin: string): string {
  if (raw === null || !URL.canParse(raw, origin)) return DEFAULT_NEXT
  const url = new URL(raw, origin)
  if (url.origin !== origin) return DEFAULT_NEXT

  const isAllowed =
    ALLOWED_PREFIXES.some((prefix) => url.pathname.startsWith(prefix)) ||
    ALLOWED_PATHS.includes(url.pathname)
  // 検査した値と移動先を一致させるため、受け取った文字列ではなく解決した結果から作る。
  return isAllowed ? `${url.pathname}${url.search}${url.hash}` : DEFAULT_NEXT
}

/** ログインせずに使うときの移り先。未ログインで使えるのは Search と Chat だけ。 */
export function resolveAnonymousDestination(next: string): string {
  const isOpenToGuest = next.startsWith('/search/') || next.startsWith('/chat/')
  return isOpenToGuest ? next : DEFAULT_NEXT
}

/** `resolveNext` の結果が、パスワード変更の画面か。 */
export function isPasswordPage(next: string): boolean {
  return next.split(/[?#]/)[0] === PASSWORD_PATH
}
