// `web` Connector の取得設定(`connector_config`)の項目定義(sources v0.4 2.3.1・F 3.9)。
// 項目・型・範囲・既定は Web Connector 設計書 3.1 が正本で、本画面は追加・変更しない(認証の項目はない)。
import { formatCount } from '@/shared/lib/number'
import {
  DEFAULT_MAX_PAGES,
  DEFAULT_REQUEST_INTERVAL_SECONDS,
  MAX_EXCLUDE_PREFIXES,
  MAX_INCLUDE_PREFIXES,
  MAX_LOGIN_URL_PREFIXES,
  MAX_START_URLS,
} from '@/admin/lib/validation/limits'
import {
  isMaxPagesInRange,
  isRequestIntervalInRange,
  parseMaxPages,
  parseRequestInterval,
  URL_MESSAGES,
  validateUrl,
} from '@/admin/lib/validation/webConfig'

import { toListErrors } from '@/admin/features/sources/form/connectors/listErrors'
import type { SourceFormErrors } from '@/admin/features/sources/form/sourceFormModel'

export const WEB_CONNECTOR_TYPE = 'web'
export const WEB_TYPE_LABEL = 'Web サイト'
export const WEB_TYPE_DESCRIPTION =
  '公開されている Web サイトのページを、起点の URL から辿って取り込みます。'

/** フォームの値(入力欄の値そのもの。`connector_config` の 7 項目)。数値は検証してから数値にするので文字列で持つ。 */
export type WebFormConfig = {
  startUrls: string[]
  includePrefixes: string[]
  excludePrefixes: string[]
  loginUrlPrefixes: string[]
  requestIntervalSeconds: string
  maxPages: string
  obeyRobots: boolean
}

export type UrlListKey = 'startUrls' | 'includePrefixes' | 'excludePrefixes' | 'loginUrlPrefixes'

const URL_LIST_KEYS: readonly UrlListKey[] = [
  'startUrls',
  'includePrefixes',
  'excludePrefixes',
  'loginUrlPrefixes',
]

/** S3 の初期値。起点の URL は空の 1 行から、数値は既定値を入れて始める(WU-P-3・4)。 */
export function emptyWebConfig(): WebFormConfig {
  return {
    startUrls: [''],
    includePrefixes: [],
    excludePrefixes: [],
    loginUrlPrefixes: [],
    requestIntervalSeconds: String(DEFAULT_REQUEST_INTERVAL_SECONDS),
    maxPages: String(DEFAULT_MAX_PAGES),
    obeyRobots: true,
  }
}

/** 説明文の断片。太字にする部分は `strong` で持つ。 */
export type HelpSegment = string | { strong: string }

type UrlListField = {
  label: string
  help: readonly HelpSegment[]
  placeholder: string
  testid: string
  maxItems: number
  emptyText: string
  tooManyMessage: string
}

type NumberField = { label: string; unit: string; help: readonly HelpSegment[]; testid: string }
type SwitchField = { label: string; help: string; warning: string; testid: string }

type WebFields = Record<UrlListKey, UrlListField> & {
  requestIntervalSeconds: NumberField
  maxPages: NumberField
  obeyRobots: SwitchField
}

const PREFIX_UNWRITABLE =
  'クエリと、「;token=…」などの認証値、「;jsessionid=…」などのセッション ID は書けません。'

/** 項目定義の表(ラベル・説明文・`data-testid`・件数の上限)。画面の検証は `admin/lib/validation`。 */
export const WEB_FIELDS = {
  startUrls: {
    label: '起点の URL',
    help: [
      `巡回を始める URL です(http:// または https:// で始まる絶対 URL)。ここから辿れるページが対象になります。1 行に 1 件、${MAX_START_URLS} 件まで。認証値やセッション ID を含む URL は登録できません。`,
    ],
    placeholder: '例: https://wiki.example/docs/',
    testid: 'source-form-start-urls',
    maxItems: MAX_START_URLS,
    emptyText: '起点の URL がありません。1 件以上必要です。',
    tooManyMessage: `起点の URL は ${MAX_START_URLS} 件までです`,
  },
  includePrefixes: {
    label: '巡回する範囲(URL の先頭部分)',
    // FS の「追加で対象にするパターン」と意味が逆(置き換え)なので、先頭を太字にして区別する
    help: [
      { strong: '指定すると、自動の範囲の代わりになります。' },
      '足されるのではありません。空のままなら、各起点の URL の場所から自動で決まります。ここに書いた先頭部分で始まる URL だけが対象です。「?」以降(クエリ)と、「;token=…」などの認証値、「;jsessionid=…」などのセッション ID は書けません。',
    ],
    placeholder: '例: https://wiki.example/docs/',
    testid: 'source-form-include-prefixes',
    maxItems: MAX_INCLUDE_PREFIXES,
    emptyText: '指定していません(起点の URL から自動で決まります)',
    tooManyMessage: `巡回する範囲は ${MAX_INCLUDE_PREFIXES} 件までです`,
  },
  excludePrefixes: {
    label: '除外する URL(先頭部分)',
    help: [
      'この先頭部分で始まる URL は巡回しません。',
      { strong: '巡回する範囲より優先されます。' },
      `範囲の外へ転送されるページや、恒久的にアクセスを拒否されるページを除くのにも使えます。${PREFIX_UNWRITABLE}`,
    ],
    placeholder: '例: https://wiki.example/docs/archive/',
    testid: 'source-form-exclude-prefixes',
    maxItems: MAX_EXCLUDE_PREFIXES,
    emptyText: '指定していません',
    tooManyMessage: `除外する URL は ${MAX_EXCLUDE_PREFIXES} 件までです`,
  },
  loginUrlPrefixes: {
    label: 'ログイン画面の URL(先頭部分)',
    help: [
      `範囲内のページがここへ転送されたとき、そのページを飛ばし、ジョブの警告に「アクセス権がない・ログインが必要」として出します(原因が分かりやすくなります)。起点の URL が転送されたときは、クロールが失敗します。範囲の外のホストを書けます(そこへは接続しません)。${PREFIX_UNWRITABLE}`,
    ],
    placeholder: '例: https://sso.example/login',
    testid: 'source-form-login-url-prefixes',
    maxItems: MAX_LOGIN_URL_PREFIXES,
    emptyText: '指定していません',
    tooManyMessage: `ログイン画面の URL は ${MAX_LOGIN_URL_PREFIXES} 件までです`,
  },
  requestIntervalSeconds: {
    label: 'リクエストの間隔',
    unit: '秒',
    help: [
      '同じサイトへの要求の最小の間隔です。0.5 以上 60 以下(既定: 1 秒)。サイトの robots.txt に Crawl-delay があれば、長いほう(最大 30 秒)が使われます。短くすると取得は速くなりますが、サイトへの負荷が増えます。',
    ],
    testid: 'source-form-request-interval-seconds',
  },
  maxPages: {
    label: 'ページ数の上限',
    unit: 'ページ',
    help: [
      '1 回のクロールで取得する範囲内のページ数の上限です。1 以上 100,000 以下(既定: 10,000 ページ)。上限を超える分があると、上限で打ち切って完了し(失敗にはなりません)、ジョブの詳細に警告が出ます。',
      {
        strong:
          '上限の外になったページは取り込まれません。そのうち以前に取り込んだ文書は、期限(TTL)を過ぎると削除されることがあります。',
      },
      '必要なページを取り込むには、範囲を絞るか、上限を上げてください。',
    ],
    testid: 'source-form-max-pages',
  },
  obeyRobots: {
    label: 'robots.txt に従う',
    help: 'サイトの robots.txt が禁止している URL は取得せず、ページが noindex を指定している場合は文書にしません。',
    warning:
      'オフにすると、サイトの robots.txt が禁止している URL や、ページが noindex を指定している文書も取得・登録します。サイトの運営者の意思に反する取得になりえます。意図して許可を得ている場合だけオフにしてください。',
    testid: 'source-form-obey-robots',
  },
} as const satisfies WebFields

/** 既定と違う値があるか。S4 の「詳細な取得設定」を開いて始めるかの判定。 */
export function hasNonDefaultWebAdvancedConfig(config: WebFormConfig): boolean {
  return (
    config.includePrefixes.length > 0 ||
    config.excludePrefixes.length > 0 ||
    config.loginUrlPrefixes.length > 0 ||
    Number(config.requestIntervalSeconds) !== DEFAULT_REQUEST_INTERVAL_SECONDS ||
    Number(config.maxPages) !== DEFAULT_MAX_PAGES ||
    !config.obeyRobots
  )
}

/**
 * 「詳細な取得設定」の見出し行に出す現在の設定の要約。robots.txt がオフのときは、目立たせるために
 * ここに含めず、別に出す(`ROBOTS_OFF_SUMMARY`)。
 */
export function summarizeWebAdvancedConfig(config: WebFormConfig): string {
  const scope =
    config.includePrefixes.length === 0
      ? '自動'
      : `指定 ${formatCount(config.includePrefixes.length)} 件`
  const maxPages = parseMaxPages(config.maxPages)
  const maxPagesText = maxPages.ok ? formatCount(maxPages.value) : config.maxPages.trim() || '—'
  return [
    `範囲: ${scope}`,
    `除外 ${formatCount(config.excludePrefixes.length)} 件`,
    `ログイン画面 ${formatCount(config.loginUrlPrefixes.length)} 件`,
    `間隔 ${config.requestIntervalSeconds.trim() || '—'} 秒`,
    `上限 ${maxPagesText} ページ`,
    ...(config.obeyRobots ? ['robots.txt: 従う'] : []),
  ].join(' / ')
}

export const ROBOTS_OFF_SUMMARY = 'robots.txt: 従わない'

/** 画面の検証(sources v0.4 2.3.4)。 */
export function validateWebConfig(config: WebFormConfig): SourceFormErrors {
  const errors: SourceFormErrors = {}
  for (const list of URL_LIST_KEYS) {
    const urls = config[list]
    const rowMessages = urls.map(validateUrl)
    if (list === 'startUrls' && rowMessages[0] === URL_MESSAGES.empty) {
      rowMessages[0] = URL_MESSAGES.firstStartUrlEmpty
    }
    let listMessage: string | null = null
    if (urls.length > WEB_FIELDS[list].maxItems) listMessage = WEB_FIELDS[list].tooManyMessage
    else if (list === 'startUrls' && urls.length === 0) {
      listMessage = URL_MESSAGES.startUrlsRequired
    }
    const listErrors = toListErrors(listMessage, rowMessages)
    if (listErrors !== undefined) errors[list] = listErrors
  }
  const interval = parseRequestInterval(config.requestIntervalSeconds)
  if (!interval.ok) errors.requestIntervalSeconds = interval.message
  const maxPages = parseMaxPages(config.maxPages)
  if (!maxPages.ok) errors.maxPages = maxPages.message
  return errors
}

/** URL の前後の空白を除く(WU-P-6。Crawler は空白を含む URL を拒否する)。 */
export function trimWebUrls(config: WebFormConfig): void {
  for (const list of URL_LIST_KEYS) config[list] = config[list].map((url) => url.trim())
}

/**
 * 保存されている値から、起点・範囲・除外が変わったか(S4 の影響の注意。WU-P-8)。
 * 並べ替えと、まだ何も入力していない行は、変更に数えない。
 */
export function hasScopeChanged(saved: WebFormConfig, current: WebFormConfig): boolean {
  const normalized = (urls: readonly string[]) =>
    JSON.stringify(
      urls
        .map((url) => url.trim())
        .filter((url) => url !== '')
        .sort(),
    )
  return (['startUrls', 'includePrefixes', 'excludePrefixes'] as const).some(
    (list) => normalized(saved[list]) !== normalized(current[list]),
  )
}

/**
 * 保存されている値より、ページ数の上限を下げたか(S4 の影響の注意。下げると、上限の外になった文書が
 * 削除されうる)。数値として読めない入力の間は、下げたとみなさない。
 */
export function isMaxPagesLowered(saved: WebFormConfig, current: WebFormConfig): boolean {
  const savedMaxPages = parseMaxPages(saved.maxPages)
  const currentMaxPages = parseMaxPages(current.maxPages)
  return savedMaxPages.ok && currentMaxPages.ok && currentMaxPages.value < savedMaxPages.value
}

/**
 * リクエストの `connector_config`。7 項目を常に全部送る(空の一覧は `[]`。sources v0.4 2.5)。
 * 数値として送れない入力があれば null。
 */
export function toWebConnectorConfig(config: WebFormConfig): Record<string, unknown> | null {
  const interval = parseRequestInterval(config.requestIntervalSeconds)
  const maxPages = parseMaxPages(config.maxPages)
  if (!interval.ok || !maxPages.ok) return null
  const trimmed = (urls: readonly string[]) => urls.map((url) => url.trim())
  return {
    start_urls: trimmed(config.startUrls),
    include_prefixes: trimmed(config.includePrefixes),
    exclude_prefixes: trimmed(config.excludePrefixes),
    login_url_prefixes: trimmed(config.loginUrlPrefixes),
    request_interval_seconds: interval.value,
    max_pages: maxPages.value,
    obey_robots: config.obeyRobots,
  }
}

const WEB_CONFIG_KEYS: ReadonlySet<string> = new Set([
  'start_urls',
  'include_prefixes',
  'exclude_prefixes',
  'login_url_prefixes',
  'request_interval_seconds',
  'max_pages',
  'obey_robots',
])

// 保存値の項目ごとの読み取り(S2 の設定値カードと S4 で共有)。キーがないときは既定、読めなければ null。

/** `start_urls` は必須なので、キーがないときも読めない。 */
export function readStartUrls(record: Record<string, unknown>): string[] | null {
  return isStringArray(record.start_urls) ? [...record.start_urls] : null
}

export function readPrefixes(
  record: Record<string, unknown>,
  key: 'include_prefixes' | 'exclude_prefixes' | 'login_url_prefixes',
): string[] | null {
  const value = key in record ? record[key] : []
  return isStringArray(value) ? [...value] : null
}

export function readRequestIntervalSeconds(record: Record<string, unknown>): number | null {
  const value =
    'request_interval_seconds' in record
      ? record.request_interval_seconds
      : DEFAULT_REQUEST_INTERVAL_SECONDS
  return typeof value === 'number' && isRequestIntervalInRange(value) ? value : null
}

export function readMaxPages(record: Record<string, unknown>): number | null {
  const value = 'max_pages' in record ? record.max_pages : DEFAULT_MAX_PAGES
  return typeof value === 'number' && isMaxPagesInRange(value) ? value : null
}

export function readObeyRobots(record: Record<string, unknown>): boolean | null {
  const value = 'obey_robots' in record ? record.obey_robots : true
  return typeof value === 'boolean' ? value : null
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === 'string')
}

/**
 * EP-02 の `connector_config`(保存値。信用しない)をフォームの値にする。読めなければ null(S4 はフォームを出さない)。
 * 未知の項目があるときも読めない扱いにする: 7 項目だけを送る全置換で、知らない設定を黙って消さないため。
 */
export function readWebConfig(raw: unknown): WebFormConfig | null {
  if (typeof raw !== 'object' || raw === null || Array.isArray(raw)) return null
  const record = raw as Record<string, unknown>
  if (Object.keys(record).some((key) => !WEB_CONFIG_KEYS.has(key))) return null

  const startUrls = readStartUrls(record)
  const includePrefixes = readPrefixes(record, 'include_prefixes')
  const excludePrefixes = readPrefixes(record, 'exclude_prefixes')
  const loginUrlPrefixes = readPrefixes(record, 'login_url_prefixes')
  const interval = readRequestIntervalSeconds(record)
  const maxPages = readMaxPages(record)
  const obeyRobots = readObeyRobots(record)
  if (
    startUrls === null ||
    includePrefixes === null ||
    excludePrefixes === null ||
    loginUrlPrefixes === null ||
    interval === null ||
    maxPages === null ||
    obeyRobots === null
  ) {
    return null
  }
  return {
    startUrls,
    includePrefixes,
    excludePrefixes,
    loginUrlPrefixes,
    requestIntervalSeconds: String(interval),
    maxPages: String(maxPages),
    obeyRobots,
  }
}
