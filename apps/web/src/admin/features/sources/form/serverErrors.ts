// 保存(EP-03・04)の失敗 → フォームの 3 つの表示先(項目別・上部アラート・S4 の削除中)への振り分け(E 6.3・6.4・6.5・F 3.9)。
// `describeError` の結果(`ErrorDescription`)を読む純関数。画面は結果を表示するだけで、`error.code` を判定しない。
//
// - 項目別: `details.errors[]` の `field` を `fieldMap` で入力欄・行に、`reason`(と `config_invalid` の `detail`)を画面の文言にする
// - 上部アラート: 想定外の応答・Crawler の固定文・接続エラー・結果不明。入力内容は残し、消えない
// - 本文の違反は 2 段階で返る(形 → 範囲・桁・排他)ので、返ってきた分だけを出す。直したあとに別の違反が出うる(S-D4)
import type { ErrorDescription, FieldErrorEntry } from '@/admin/api'
import { MAX_PATTERN_BYTES } from '@/admin/lib/validation/limits'
import { PATTERN_MESSAGES } from '@/admin/lib/validation/patterns'
import { RULE_MESSAGES } from '@/admin/lib/validation/rules'
import { URL_MESSAGES, WEB_NUMBER_MESSAGES } from '@/admin/lib/validation/webConfig'
import { formatCount } from '@/shared/lib/number'

import type { PatternListKey } from '@/admin/features/sources/form/connectors/fileSystem'
import {
  CONNECTORS,
  type ConfigFieldKey,
  type ConnectorType,
  type ListKey,
} from '@/admin/features/sources/form/connectors/registry'
import { WEB_FIELDS, type UrlListKey } from '@/admin/features/sources/form/connectors/web'
import { isListKey } from '@/admin/features/sources/form/fieldIds'
import { resolveFieldTarget, type FieldKey } from '@/admin/features/sources/form/fieldMap'
import type {
  ListErrors,
  SourceFormErrors,
  SourceFormMode,
  SourceFormValues,
} from '@/admin/features/sources/form/sourceFormModel'

export type FormAlertAction =
  // 「データソースの詳細で確認」(S2)
  | 'check-detail'
  // 「もう一度保存」(保存系は再送しても同じ内容なら安全。E 6.5)
  | 'resend'
  // 「データソース一覧へ」
  | 'back-to-list'

export type FormAlertKind =
  | 'config-message'
  | 'unexpected-response'
  | 'unexpected-error'
  | 'rejected-at-entrance'
  | 'unreachable'
  | 'store-unavailable'
  | 'outcome-unknown'
  | 'not-found'

export type FormAlert = {
  kind: FormAlertKind
  variant: 'error' | 'warning'
  title: string
  paragraphs: readonly string[]
  /** 想定外のとき、`code: … / HTTP …` や項目名(値・`message` は出さない。E 6.1) */
  diagnostic: string | null
  actions: readonly FormAlertAction[]
}

export type FormFailure = {
  /** 項目別のエラー(サーバーが返したもの) */
  fieldErrors: SourceFormErrors
  /** フォーム上部の消えないアラート(なければ null) */
  alert: FormAlert | null
  /** S4: 409 `source_deleting`。編集不可の状態に切り替え、入力は残す */
  deleting: boolean
}

export type FailureContext = {
  mode: SourceFormMode
  /** 送った種別(取得設定のエラーを、どの種別の項目に結ぶか) */
  connectorType: ConnectorType
}

// ── `config_invalid` の固定文(Crawler の Connector が返す `detail`)→ 画面の文言(`file_system` は sources 2.3.2、
// `web` は sources v0.4 2.3.4)。
// 完全一致で照合する。照合できない固定文は、上部アラートに Crawler の固定文をそのまま出す。
// 文字数の上限(1,024 バイト・100 件)は Crawler の設定値の既定。設定が違えば照合できず、上部アラートに落ちる(安全側)。
export const ROOT_DETAIL_MESSAGES: Readonly<Record<string, string>> = {
  文字列でない: '取得元のパスの形式が正しくありません',
  必須の項目がない: PATTERN_MESSAGES.rootEmpty,
  '`/` で始まる絶対パスでない': PATTERN_MESSAGES.rootNotAbsolute,
  'NUL を含む': PATTERN_MESSAGES.nul,
  孤立サロゲートを含む: PATTERN_MESSAGES.loneSurrogate,
  '連続する `/` を含む': PATTERN_MESSAGES.rootDoubleSlash,
  '`.` または `..` のセグメントを含む': PATTERN_MESSAGES.dotSegment,
}

export const PATTERN_ROW_DETAIL_MESSAGES: Readonly<Record<string, string>> = {
  文字列でない: 'パターンの形式が正しくありません',
  孤立サロゲートを含む: PATTERN_MESSAGES.loneSurrogate,
  [`長さが 1〜${MAX_PATTERN_BYTES} バイトの範囲外`]: `1 つのパターンは 1〜${formatCount(MAX_PATTERN_BYTES)} バイト(UTF-8)です`,
  'NUL を含む': PATTERN_MESSAGES.nul,
  '`\\` を含む(エスケープはない)': PATTERN_MESSAGES.patternBackslash,
  '空のセグメントがある(先頭・末尾・連続する `/`)': PATTERN_MESSAGES.patternEmptySegment,
  '`.` または `..` のセグメントがある': PATTERN_MESSAGES.dotSegment,
  '`**` が単独のセグメントでない': PATTERN_MESSAGES.patternDoubleStarNotAlone,
  '`**` のセグメントが隣り合っている': PATTERN_MESSAGES.patternDoubleStarAdjacent,
}

/** 添字のない配列のエラー(一覧の下に出す)。 */
export const PATTERN_LIST_DETAIL_MESSAGES: Readonly<Record<string, string>> = {
  文字列の配列でない: 'パターンの形式が正しくありません',
  '100 件を超えている': PATTERN_MESSAGES.tooManyPatterns,
}

// `web` の固定文は、Web Connector 設計書 3.2 の表と完全一致させる(どちらかを変えるときは両方を変える)。
const URL_DETAIL_MESSAGES: Readonly<Record<string, string>> = {
  // 上限は固定文のとおり。画面はサーバーの値を数えていないので「現在 N バイト」は付けない
  '2048 バイトを超えている': URL_MESSAGES.tooLong,
  'URL の形式でない':
    'URL の形式が正しくありません。例: https://wiki.example/docs/(ホストは半角英数字で入力してください。日本語ドメインは使えません)',
  'http または https でない': URL_MESSAGES.notHttp,
  ユーザー情報を含む:
    'ユーザー名・パスワード(user:pass@)は使えません。認証が必要なサイトは対象外です',
  フラグメントを含む: '「#」以降(フラグメント)は使えません',
  秘密情報を含みうるパラメータを含む:
    'URL に認証値(token・password・signature・api_key など)が含まれています。認証値を除いた URL を指定してください。認証が必要なサイトは対象外です',
  'セッション ID を含む':
    'URL にセッション ID(jsessionid・phpsessid・sid など)が含まれています。セッション ID を除いた URL を指定してください',
}

const QUERY_DETAIL_MESSAGES: Readonly<Record<string, string>> = {
  クエリを含む: '「?」以降(クエリ)は指定できません。URL の先頭部分(パスまで)を入力してください',
}

const UNCONNECTABLE_DETAIL_MESSAGES: Readonly<Record<string, string>> = {
  接続できないホスト:
    '接続できないアドレスです。localhost・ループバック・リンクローカルなど、固定で拒否しているアドレスは指定できません',
}

// 起点の行の「範囲の外にある」は、範囲の指定(巡回する範囲・除外する URL)が原因のことがある
const START_URL_OUT_OF_SCOPE =
  'この起点は、巡回する範囲の外にあります。「巡回する範囲」・「除外する URL」の設定と、対象外の拡張子(画像・動画・圧縮ファイルなど)を確認してください'

const URL_ROW_DETAIL_MESSAGES: Readonly<Record<UrlListKey, Readonly<Record<string, string>>>> = {
  startUrls: {
    ...URL_DETAIL_MESSAGES,
    ...UNCONNECTABLE_DETAIL_MESSAGES,
    重複している:
      '他の行と同じ URL です(スキーム・ホストの大文字小文字・既定のポートなどをそろえたあとで一致します)',
    範囲の外にある: START_URL_OUT_OF_SCOPE,
  },
  includePrefixes: {
    ...URL_DETAIL_MESSAGES,
    ...QUERY_DETAIL_MESSAGES,
    ...UNCONNECTABLE_DETAIL_MESSAGES,
  },
  excludePrefixes: { ...URL_DETAIL_MESSAGES, ...QUERY_DETAIL_MESSAGES },
  loginUrlPrefixes: { ...URL_DETAIL_MESSAGES, ...QUERY_DETAIL_MESSAGES },
}

const WEB_NUMBER_DETAIL_MESSAGES = {
  requestIntervalSeconds: {
    数値でない: WEB_NUMBER_MESSAGES.intervalNotNumber,
    範囲外: WEB_NUMBER_MESSAGES.intervalOutOfRange,
  },
  maxPages: {
    整数でない: WEB_NUMBER_MESSAGES.maxPagesNotInteger,
    範囲外: WEB_NUMBER_MESSAGES.maxPagesOutOfRange,
  },
} as const

/** 件数の超過の固定文(`{n} 件を超えている`。n は Crawler の設定値なので、数値は見ない)。 */
const TOO_MANY_DETAIL = /^\d+ 件を超えている$/

/**
 * 画面の操作では起きない型の違反。項目には出さず「想定外の応答です」にする(sources v0.4 2.3.4)。
 * `file_system` は従来どおり(照合できれば項目に、できなければ Crawler の固定文を出す)。
 */
const UNEXPECTED_VIOLATIONS: Readonly<Record<ConnectorType, ReadonlySet<string>>> = {
  file_system: new Set(),
  web: new Set([
    '真偽値でない',
    '文字列でない',
    '文字列の配列でない',
    'オブジェクトでない',
    '未知の項目がある',
    '必須の項目がない',
  ]),
}

function lookup(table: Readonly<Record<string, string>>, detail: string): string | undefined {
  return Object.hasOwn(table, detail) ? table[detail] : undefined
}

function isPatternList(list: ListKey): list is PatternListKey {
  return list === 'includePatterns' || list === 'excludePatterns'
}

function rowDetailMessage(list: ListKey, detail: string): string | undefined {
  return lookup(
    isPatternList(list) ? PATTERN_ROW_DETAIL_MESSAGES : URL_ROW_DETAIL_MESSAGES[list],
    detail,
  )
}

function listDetailMessage(list: ListKey, detail: string): string | undefined {
  if (isPatternList(list)) return lookup(PATTERN_LIST_DETAIL_MESSAGES, detail)
  if (TOO_MANY_DETAIL.test(detail)) return WEB_FIELDS[list].tooManyMessage
  return list === 'startUrls' && detail === '空の配列' ? URL_MESSAGES.startUrlsRequired : undefined
}

function configFieldDetailMessage(key: ConfigFieldKey, detail: string): string | undefined {
  return lookup(key === 'root' ? ROOT_DETAIL_MESSAGES : WEB_NUMBER_DETAIL_MESSAGES[key], detail)
}

const CRON_FORMAT_MESSAGE = '5 項目の cron 式で入力してください(例: 0 3 * * *)'

/** Admin API 自身の検証・Crawler の `invalid_request` の `reason` → 項目の文言。対応できない組み合わせは undefined。 */
function topLevelMessage(key: FieldKey, reason: string): string | undefined {
  switch (key) {
    case 'sourceId':
      if (reason === 'required') return RULE_MESSAGES.sourceIdRequired
      if (reason === 'format' || reason === 'range') return RULE_MESSAGES.sourceIdFormat
      if (reason === 'type') return '識別子の形式が正しくありません'
      return undefined
    case 'connectorType':
      if (reason === 'unsupported') return 'この種別は選択できません'
      if (reason === 'required') return '種別を選択してください'
      if (reason === 'type' || reason === 'format') return '種別の形式が正しくありません'
      return undefined
    case 'description':
      // 画面は常に文字列を送るので、`type`・`format` は通常は出ない(`range` は数え方の食い違いで画面の検証をすり抜けた場合)
      if (reason === 'range') return RULE_MESSAGES.descriptionRange
      if (reason === 'type') return RULE_MESSAGES.descriptionType
      if (reason === 'format') return RULE_MESSAGES.descriptionFormat
      return undefined
    case 'ttl':
      // `exclusive`・`required` は `field` が `ttl_days` 固定で返る。画面は一方だけを送るので通常は出ない(S-D5)
      if (reason === 'required') return RULE_MESSAGES.ttlRequired
      if (reason === 'format' || reason === 'range') return RULE_MESSAGES.ttl
      if (reason === 'exclusive' || reason === 'type') return 'TTL の指定が正しくありません'
      return undefined
    case 'ratioThresholdPercent':
      if (reason === 'required') return RULE_MESSAGES.ratioRequired
      // `format` は小数第 2 位までの桁数の違反、`range` は 0 以上 100 未満の違反
      if (reason === 'format') return RULE_MESSAGES.ratioDecimals
      if (reason === 'range') return RULE_MESSAGES.ratio
      if (reason === 'type') return '削除の割合しきい値の形式が正しくありません'
      return undefined
    case 'minDeleteCount':
      if (reason === 'required') return RULE_MESSAGES.minDeleteCountRequired
      if (reason === 'format' || reason === 'range') return RULE_MESSAGES.minDeleteCount
      if (reason === 'type') return '最小件数の形式が正しくありません'
      return undefined
    case 'scheduleCron':
      // 書式の検証は Crawler(画面は複製しない)。ここで初めて出る
      if (reason === 'format' || reason === 'range') return CRON_FORMAT_MESSAGE
      if (reason === 'type') return 'cron 式の形式が正しくありません'
      return undefined
    case 'root':
    case 'requestIntervalSeconds':
    case 'maxPages':
      // 取得設定の違反は `config_invalid`(`detail` の固定文)だけ。ほかの reason は対応できない
      return undefined
  }
}

type Distribution = {
  fieldErrors: SourceFormErrors
  /** 対応できなかった項目名(想定外の応答の診断に出す) */
  unmappedFields: string[]
  /** 照合できない `config_invalid` の固定文がある(Crawler の固定文を上部アラートに出す) */
  configMessageNeeded: boolean
}

function addListError(
  errors: SourceFormErrors,
  list: ListKey,
  place: { index: number } | { list: true },
  message: string,
): void {
  const current: ListErrors = errors[list] ?? { rows: {} }
  if ('index' in place) {
    // 同じ行に複数あるときは最初の 1 件
    current.rows[place.index] ??= message
  } else {
    current.list ??= message
  }
  errors[list] = current
}

function distribute(
  entries: readonly FieldErrorEntry[],
  connectorType: ConnectorType,
): Distribution {
  const fieldErrors: SourceFormErrors = {}
  const unmappedFields: string[] = []
  let configMessageNeeded = false

  for (const entry of entries) {
    const target = resolveFieldTarget(entry.field, connectorType)
    const detail = entry.reason === 'config_invalid' ? entry.detail : null
    /** 画面の文言にできなかった項目を、上部アラートに回す。 */
    const unmatched = () => {
      if (entry.reason === 'config_invalid') configMessageNeeded = true
      else unmappedFields.push(entry.field)
    }
    if (detail !== null && UNEXPECTED_VIOLATIONS[connectorType].has(detail)) {
      unmappedFields.push(entry.field)
      continue
    }

    switch (target.kind) {
      case 'config-alert':
        configMessageNeeded = true
        break
      case 'unknown':
        unmappedFields.push(entry.field)
        break
      case 'list-row': {
        const message = detail === null ? undefined : rowDetailMessage(target.list, detail)
        if (message === undefined) unmatched()
        else addListError(fieldErrors, target.list, { index: target.index }, message)
        break
      }
      case 'list': {
        const message = detail === null ? undefined : listDetailMessage(target.list, detail)
        if (message === undefined) unmatched()
        else addListError(fieldErrors, target.list, { list: true }, message)
        break
      }
      case 'field': {
        const { key } = target
        const message =
          key === 'root' || key === 'requestIntervalSeconds' || key === 'maxPages'
            ? detail === null
              ? undefined
              : configFieldDetailMessage(key, detail)
            : topLevelMessage(key, entry.reason)
        // 同じ項目に複数あるときは最初の 1 件
        if (message === undefined) unmatched()
        else fieldErrors[key] ??= message
        break
      }
    }
  }
  return { fieldErrors, unmappedFields, configMessageNeeded }
}

/** 項目名は診断に出してよい形(英数字・`_`・`.`・`[]`)のときだけ出す。サーバーが返す文字列をそのまま画面に出さない。 */
const SAFE_FIELD_NAME = /^[A-Za-z0-9_.[\]]{1,100}$/

function diagnosticText(description: ErrorDescription, unmappedFields: readonly string[]): string {
  const { code, status } = description.diagnostic
  const base = `code: ${code ?? '—'} / HTTP ${status ?? '—'}`
  const fields = unmappedFields.filter((field) => SAFE_FIELD_NAME.test(field))
  return fields.length === 0 ? base : `${base} / 項目: ${fields.join(', ')}`
}

function saveVerb(mode: SourceFormMode): string {
  return mode === 'create' ? '登録' : '保存'
}

function failedTitle(mode: SourceFormMode): string {
  return mode === 'create' ? 'データソースを登録できませんでした' : '設定を保存できませんでした'
}

const NO_FIELD_ERRORS: SourceFormErrors = {}

function alertOnly(alert: FormAlert, deleting = false): FormFailure {
  return { fieldErrors: NO_FIELD_ERRORS, alert, deleting }
}

function unexpectedError(description: ErrorDescription, mode: SourceFormMode): FormFailure {
  return alertOnly({
    kind: 'unexpected-error',
    variant: 'error',
    title: failedTitle(mode),
    paragraphs: [
      '想定外のエラーが発生しました。入力内容はそのままです。しばらくしてから、もう一度お試しください。',
      '解消しない場合は、管理者に連絡してください。',
    ],
    diagnostic: diagnosticText(description, []),
    actions: [],
  })
}

/** 400 `invalid_request`・`config_invalid`: 項目別と上部アラートに振り分ける。 */
function invalidInput(description: ErrorDescription, context: FailureContext): FormFailure {
  const { mode, connectorType } = context
  const entries = description.fieldErrors
  // `details`・`errors` がない `invalid_request` は想定外(本文が JSON として読めない・Content-Type 違い・1 MiB 超など。S-E4)。
  // `config_invalid` で `errors` が空なのは、分解不能・切り詰め(Crawler の固定文を出す)。
  if (entries.length === 0 && description.diagnostic.code !== 'config_invalid') {
    return unexpectedResponse(description, [])
  }

  const { fieldErrors, unmappedFields, configMessageNeeded } = distribute(entries, connectorType)
  const hasFieldErrors = Object.keys(fieldErrors).length > 0

  if (unmappedFields.length > 0) {
    return {
      fieldErrors,
      alert: unexpectedResponseAlert(description, unmappedFields),
      deleting: false,
    }
  }
  if (
    configMessageNeeded ||
    (!hasFieldErrors && description.diagnostic.code === 'config_invalid')
  ) {
    // `crawler_message` は Crawler の固定文(入力値・パスを含まない)。そのまま出す(sources 2.4)
    const message = description.crawlerMessage
    if (message === null) {
      return { fieldErrors, alert: unexpectedResponseAlert(description, []), deleting: false }
    }
    return {
      fieldErrors,
      alert: {
        kind: 'config-message',
        variant: 'error',
        title: `${failedTitle(mode)}: 取得設定を確認してください`,
        paragraphs: [message, '入力内容はそのままです。'],
        diagnostic: null,
        actions: [],
      },
      deleting: false,
    }
  }
  return { fieldErrors, alert: null, deleting: false }
}

function unexpectedResponseAlert(
  description: ErrorDescription,
  unmappedFields: readonly string[],
): FormAlert {
  return {
    kind: 'unexpected-response',
    variant: 'error',
    title: '想定外の応答です',
    paragraphs: [
      '入力内容は、サーバーに受け付けられませんでした。入力内容はそのままです。',
      '解消しない場合は、管理者に連絡してください。',
    ],
    diagnostic: diagnosticText(description, unmappedFields),
    actions: [],
  }
}

function unexpectedResponse(
  description: ErrorDescription,
  unmappedFields: readonly string[],
): FormFailure {
  return alertOnly(unexpectedResponseAlert(description, unmappedFields))
}

/** 結果不明(E 6.5): 保存系は再送しても同じ内容なら安全(200 の冪等応答か 409)なので、「確認」と「もう一度保存」の両方を出す。 */
function outcomeUnknown(mode: SourceFormMode): FormFailure {
  const verb = saveVerb(mode)
  return alertOnly({
    kind: 'outcome-unknown',
    variant: 'warning',
    title: '操作が実行されたか確認できません',
    paragraphs: [
      `通信が途中で切れたため、${verb}が受け付けられたかどうか分かりません。入力内容はそのままです。`,
      `詳細画面で確認するか、同じ内容でもう一度${verb}してください(同じ内容の再送は安全です)。`,
    ],
    diagnostic: null,
    actions: ['check-detail', 'resend'],
  })
}

/** 保存の失敗を、フォームの表示先に振り分ける。 */
export function describeSaveFailure(
  description: ErrorDescription,
  context: FailureContext,
): FormFailure {
  const { mode } = context
  if (description.outcomeUnknown) return outcomeUnknown(mode)
  if (description.entranceFailure !== undefined) {
    const { type, title, message } = description.entranceFailure
    return alertOnly({
      kind: 'rejected-at-entrance',
      variant: type,
      title,
      paragraphs: [message, '入力内容はそのままです。'],
      diagnostic: null,
      actions: [],
    })
  }

  switch (description.diagnostic.code) {
    case 'invalid_request':
    case 'config_invalid':
      return invalidInput(description, context)
    case 'source_already_exists': {
      // `status=deleting` のデータソースの識別子でも同じ 409 が返る(設定がまだ残っているため。sources 2.4)
      const base = 'この識別子は既に登録されています。別の識別子を入力してください'
      const message =
        description.existingSourceStatus === 'deleting'
          ? `${base}(削除中のデータソースと同じ識別子です。削除が完了してから登録してください)`
          : base
      return { fieldErrors: { sourceId: message }, alert: null, deleting: false }
    }
    case 'source_deleting':
      // S4 を編集不可(削除中)に切り替える。入力は残す
      return { fieldErrors: NO_FIELD_ERRORS, alert: null, deleting: true }
    case 'source_config_not_found':
      if (mode === 'edit') {
        return alertOnly({
          kind: 'not-found',
          variant: 'error',
          title: 'データソースが見つかりません',
          paragraphs: [
            '削除されたか、登録されていない可能性があります。入力内容はそのままです。一覧で確認してください。',
          ],
          diagnostic: null,
          actions: ['back-to-list'],
        })
      }
      return unexpectedError(description, mode)
    case 'crawler_unreachable':
      return alertOnly({
        kind: 'unreachable',
        variant: 'error',
        title: failedTitle(mode),
        paragraphs: [
          `Crawler に接続できません。入力内容はそのままです。時間をおいて、もう一度${saveVerb(mode)}してください。`,
        ],
        diagnostic: null,
        actions: [],
      })
    case 'crawler_unavailable':
      return alertOnly({
        kind: 'store-unavailable',
        variant: 'error',
        title: failedTitle(mode),
        paragraphs: [
          `Crawler の保存先で一時的な障害が起きています。入力内容はそのままです。しばらくしてから、もう一度${saveVerb(mode)}してください。`,
        ],
        diagnostic: null,
        actions: [],
      })
    default:
      return unexpectedError(description, mode)
  }
}

const COMMON_KEYS = [
  'sourceId',
  'connectorType',
  'description',
  'scheduleCron',
  'ratioThresholdPercent',
  'minDeleteCount',
] as const

function visibleListErrors(
  errors: ListErrors | undefined,
  snapshot: readonly string[],
  current: readonly string[],
  /** 行の値が同じでも、古いとみなすエラーの文言 */
  staleMessage: string | null,
): ListErrors | undefined {
  if (errors === undefined) return undefined
  // 行を足した・消した(件数が変わった)ら、添字がずれるので、サーバーのエラーはすべて古い。
  if (snapshot.length !== current.length) return undefined
  const rows: Record<number, string> = {}
  for (const [index, message] of Object.entries(errors.rows)) {
    const isUnedited = snapshot[Number(index)] === current[Number(index)]
    if (isUnedited && message !== staleMessage) rows[Number(index)] = message
  }
  if (errors.list === undefined && Object.keys(rows).length === 0) return undefined
  return { ...(errors.list !== undefined && { list: errors.list }), rows }
}

/** 起点の範囲を決める指定(巡回する範囲・除外する URL)を編集したか。 */
function isScopeEdited(snapshot: SourceFormValues, current: SourceFormValues): boolean {
  const sent = snapshot.connectorConfigs.web
  const now = current.connectorConfigs.web
  return (['includePrefixes', 'excludePrefixes'] as const).some(
    (key) => JSON.stringify(sent[key]) !== JSON.stringify(now[key]),
  )
}

/**
 * サーバーの項目別エラーのうち、まだ表示してよいもの。**その項目が編集されたら消す**(E 7.1)。
 * エラーを受けた時点の値(`snapshot`)と現在の値を比べて導く(編集のたびにエラーを消す処理を持たない。元の値に戻せば再び出る)。
 * 取得設定のエラーは、送ったときの種別を選んでいる間だけ出す(隠れた入力欄のエラーを要約に出さない)。
 */
export function visibleServerErrors(
  errors: SourceFormErrors,
  snapshot: SourceFormValues,
  current: SourceFormValues,
): SourceFormErrors {
  const visible: SourceFormErrors = {}
  for (const key of COMMON_KEYS) {
    const message = errors[key]
    if (message !== undefined && snapshot[key] === current[key]) visible[key] = message
  }
  if (
    errors.ttl !== undefined &&
    snapshot.ttlMode === current.ttlMode &&
    snapshot.ttlValue === current.ttlValue
  ) {
    visible.ttl = errors.ttl
  }
  if (snapshot.connectorType !== current.connectorType) return visible

  const sentConfig: Record<string, unknown> = snapshot.connectorConfigs[snapshot.connectorType]
  const currentConfig: Record<string, unknown> = current.connectorConfigs[current.connectorType]
  for (const key of CONNECTORS[current.connectorType].configKeys) {
    if (isListKey(key)) {
      const listErrors = visibleListErrors(
        errors[key],
        sentConfig[key] as string[],
        currentConfig[key] as string[],
        key === 'startUrls' && isScopeEdited(snapshot, current) ? START_URL_OUT_OF_SCOPE : null,
      )
      if (listErrors !== undefined) visible[key] = listErrors
    } else {
      const message = errors[key]
      if (message !== undefined && sentConfig[key] === currentConfig[key]) visible[key] = message
    }
  }
  return visible
}
