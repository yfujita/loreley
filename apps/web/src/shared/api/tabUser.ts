// このタブの利用者と、同じ Origin の全タブへのログイン・ログアウトの通知(認証の設計 11 章)。
// Cookie は全タブで共通なので、別のタブで利用者が替わると、前の利用者の画面から新しい利用者の要求が出る。
import { discardPage } from '@/shared/lib/pageNavigation'

const CHANNEL_NAME = 'loreley-session'

type SessionMessage = { type: 'login'; username: string } | { type: 'logout' }

let tabUsername: string | null = null
let channel: BroadcastChannel | null = null

// 送信と受信で 1 つを使う。`BroadcastChannel` は送ったオブジェクトには届けないので、自分の通知では読み直さない。
function sessionChannel(): BroadcastChannel {
  channel ??= new BroadcastChannel(CHANNEL_NAME)
  return channel
}

/** このタブの内容の持ち主を覚える。最初に読めた利用者から変えない。 */
export function rememberTabUser(username: string): void {
  tabUsername ??= username
}

/** `username` がこのタブの利用者でなければ(未確定を含む)、画面を捨てて false を返す。 */
export function keepPageOnlyFor(username: string): boolean {
  if (username === tabUsername) return true
  discardPage()
  return false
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
    if (data.type === 'logout') discardPage()
    else keepPageOnlyFor(data.username)
  })
}
