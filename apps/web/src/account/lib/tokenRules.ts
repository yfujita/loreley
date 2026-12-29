// API トークンの入力の規則(認証の設計 6.4)と、発行した後に示す登録コマンド(13.2)。
import { findControlCharacterOrLengthProblem } from '@/shared/lib/textRules'

export const MAX_TOKENS = 20
export const DEFAULT_EXPIRES_IN_DAYS = 90
const MAX_EXPIRES_IN_DAYS = 365
const MAX_NAME_LENGTH = 100

export const DAYS_MESSAGE = '1〜365 の整数で入力してください'
export const NAME_LENGTH_MESSAGE = '1〜100 文字で入力してください'

/** 違反の文言。違反がなければ null。 */
export function findTokenNameProblem(name: string): string | null {
  const problem = findControlCharacterOrLengthProblem(name, 1, MAX_NAME_LENGTH)
  if (problem === 'length') return NAME_LENGTH_MESSAGE
  return problem === 'control' ? '使えない文字(制御文字)が含まれています' : null
}

/** 1〜365 の整数。違えば null。 */
export function parseExpiresInDays(text: string): number | null {
  if (!/^\d+$/.test(text)) return null
  const days = Number(text)
  return days >= 1 && days <= MAX_EXPIRES_IN_DAYS ? days : null
}

const LOOPBACK_HOSTS = ['127.0.0.1', 'localhost', '[::1]']

/** Claude Code への登録コマンド。手元の構成では `mcp` を別のポートで公開している。 */
export function claudeMcpCommand(location: { hostname: string; origin: string }, token: string) {
  const url = LOOPBACK_HOSTS.includes(location.hostname)
    ? 'http://127.0.0.1:8003/mcp'
    : `${location.origin}/mcp`
  return `claude mcp add --transport http loreley ${url} --header "Authorization: Bearer ${token}"`
}
