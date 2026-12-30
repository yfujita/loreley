// このタブの利用者と、同じ Origin の全タブへのログイン・ログアウトの通知(認証の設計 11 章)。
// Cookie は全タブで共通なので、別のタブで利用者が替わると、前の利用者の画面から新しい利用者の要求が出る。
import { computed, shallowRef, type ComputedRef } from 'vue'

import { discardPage } from '@/shared/lib/pageNavigation'

const CHANNEL_NAME = 'loreley-session'
/** Search API が付ける、応答が guest のものか(`1`)、ログイン済みの利用者のものか(`0`)の目印。 */
const GUEST_MARK_HEADER = 'x-loreley-guest'

/** `isGuest` も持つのは、名前だけでは組み込みの guest と同名の一般ユーザーを区別できないため。 */
export type TabUser = { username: string; isGuest: boolean }

type SessionMessage = { type: 'login'; username: string } | { type: 'logout' }

const tabUser = shallowRef<TabUser | null>(null)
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

/**
 * `me` で読めた利用者を、このタブの内容の持ち主と照合する。持ち主が未確定ならその利用者を覚え(最初に
 * 覚えた利用者から変えない)、持ち主と違えば画面を捨てて false を返す。
 */
export function checkTabUser(user: TabUser): boolean {
  tabUser.value ??= { username: user.username, isGuest: user.isGuest }
  return keepPageOnlyFor(user)
}

/** `user` がこのタブの利用者でなければ(未確定を含む)、画面を捨てて false を返す。 */
function keepPageOnlyFor({ username, isGuest }: TabUser): boolean {
  if (tabUser.value?.username === username && tabUser.value.isGuest === isGuest) return true
  discardPage()
  return false
}

/**
 * Search API の応答の目印を、このタブの利用者と照合する。Cookie が期限切れで消えると、401 ではなく guest の
 * 結果が返るため。食い違えば画面を捨てて、決着しない Promise を返す(応答の内容も失敗の文言も出さない)。
 * 目印のない応答(認証で断った応答や、プロキシが落とした環境)は照合しない(読み直しを繰り返さないため)。
 */
export function holdBackOtherUsersResponse(response: Response): Response | Promise<never> {
  const mark = response.headers.get(GUEST_MARK_HEADER)
  if (tabUser.value === null || (mark !== '0' && mark !== '1')) return response
  if (tabUser.value.isGuest === (mark === '1')) return response

  discardPage()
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
