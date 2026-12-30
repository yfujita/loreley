// このタブの利用者と、同じ Origin の全タブへのログイン・ログアウトの通知(認証の設計 11 章)。
// Cookie は全タブで共通なので、別のタブで利用者が替わると、前の利用者の画面から新しい利用者の要求が出る。
import { computed, shallowRef, type ComputedRef } from 'vue'

import { currentPagePath, loginUrl } from '@/shared/api/authRedirect'
import { discardPage } from '@/shared/lib/pageNavigation'

const CHANNEL_NAME = 'loreley-session'
/** Search API が付ける、応答が guest のものか(`1`)、ログイン済みの利用者のものか(`0`)の目印。 */
const GUEST_MARK_HEADER = 'x-loreley-guest'

/** `isGuest` も持つのは、名前だけでは組み込みの guest と同名の一般ユーザーを区別できないため。 */
export type TabUser = { username: string; isGuest: boolean }

type SessionMessage = { type: 'login'; username: string } | { type: 'logout' }

const tabUser = shallowRef<TabUser | null>(null)
// このタブの内容が guest のものか。`me` を読めない間も Search API の目印で決まるので、`tabUser` と別に持つ。
let isGuestContent: boolean | null = null
let isGuestAllowed = true
let isLeavingForLogin = false
let channel: BroadcastChannel | null = null

/** このタブの利用者が、未ログイン(guest)と分かっているか。未確定の間は false。 */
export function useIsGuestTab(): ComputedRef<boolean> {
  return computed(() => tabUser.value?.isGuest === true)
}

// 送信と受信で 1 つを使う。`BroadcastChannel` は送ったオブジェクトには届けないので、自分の通知では読み直さない。
function sessionChannel(): BroadcastChannel {
  channel ??= new BroadcastChannel(CHANNEL_NAME)
  return channel
}

/** guest が使わない画面(Admin View と `/account/`)が、起動時に呼ぶ。 */
export function disallowGuestInTab(): void {
  isGuestAllowed = false
}

/**
 * guest が使わない画面で `me` が guest なら、画面を捨ててログイン画面へ移り、true を返す。
 * `/account/` は nginx が guest を断らないので、同じパスを読み直すと繰り返しうる。ログイン画面へ直接移る。
 */
export function leaveIfGuestIsRejected({ isGuest }: TabUser): boolean {
  if (isGuestAllowed || !isGuest) return false
  // 利用者メニューと画面の両方が `me` を読む。移動を重ねると先の移動が中断されるので、1 回にする。
  if (!isLeavingForLogin) {
    isLeavingForLogin = true
    // 前の利用者が分かっていれば、その人のクエリは引き継がない(`discardPage` の読み直しと同じ)。
    const next = tabUser.value === null ? currentPagePath() : window.location.pathname
    discardPage(loginUrl(next))
  }
  return true
}

/**
 * `me` で読めた利用者を、このタブの内容の持ち主と照合する。持ち主が未確定ならその利用者を覚え(最初に
 * 覚えた利用者から変えない)、持ち主と違えば画面を捨てて false を返す。
 */
export function checkTabUser(user: TabUser): boolean {
  if (leaveIfGuestIsRejected(user)) return false
  if (!keepPageOnlyForGuestState(user.isGuest)) return false
  tabUser.value ??= { username: user.username, isGuest: user.isGuest }
  return keepPageOnlyFor(user)
}

/**
 * このタブの内容が guest のものかを覚え(最初の値から変えない)、`isGuest` が食い違えば画面を捨てて false を
 * 返す。読み直した直後は何も覚えていないので、同じ応答が届いても繰り返し捨てることはない。
 */
function keepPageOnlyForGuestState(isGuest: boolean): boolean {
  isGuestContent ??= isGuest
  if (isGuestContent === isGuest) return true
  discardPage()
  return false
}

/** `user` がこのタブの利用者でなければ(未確定を含む)、画面を捨てて false を返す。 */
function keepPageOnlyFor({ username, isGuest }: TabUser): boolean {
  if (tabUser.value?.username === username && tabUser.value.isGuest === isGuest) return true
  discardPage()
  return false
}

/**
 * Search API の応答の目印を、このタブの内容と照合する。Cookie が期限切れで消えると、401 ではなく guest の
 * 結果が返るため。食い違えば画面を捨てて、決着しない Promise を返す(応答の内容も失敗の文言も出さない)。
 * 目印のない応答(認証で断った応答や、プロキシが落とした環境)は照合しない(読み直しを繰り返さないため)。
 */
export function holdBackOtherUsersResponse(response: Response): Response | Promise<never> {
  const mark = response.headers.get(GUEST_MARK_HEADER)
  if (mark !== '0' && mark !== '1') return response
  if (keepPageOnlyForGuestState(mark === '1')) return response

  return new Promise<never>(() => {})
}

export function announceLogin(username: string): void {
  sessionChannel().postMessage({ type: 'login', username } satisfies SessionMessage)
}

export function announceLogout(): void {
  sessionChannel().postMessage({ type: 'logout' } satisfies SessionMessage)
}

/** 別のタブのログアウトと、別の利用者のログインで、画面を捨てる。 */
export function discardPageOnAnnouncedSwitch(): void {
  sessionChannel().addEventListener('message', ({ data }: MessageEvent<SessionMessage>) => {
    // guest としてログインすることはないので、通知された利用者は常にログイン済みの利用者。
    if (data.type === 'logout') discardPage()
    else keepPageOnlyFor({ username: data.username, isGuest: false })
  })
}
