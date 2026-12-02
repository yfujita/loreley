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
import { formatCount } from '@/shared/lib/number'

import { resolveFieldTarget, type FieldKey } from '@/admin/features/sources/form/fieldMap'
import type {
  PatternListErrors,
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

export type FailureContext = { mode: SourceFormMode }

// ── `config_invalid` の固定文(Crawler の `file_system` Connector が返す `detail`)→ 画面の文言(sources 2.3.2)。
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
      // `connector_config.root` の違反は `config_invalid`(`detail` の固定文)だけ。ほかの reason は対応できない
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

function addPatternError(
  errors: SourceFormErrors,
  list: 'includePatterns' | 'excludePatterns',
  place: { index: number } | { list: true },
  message: string,
): void {
  const current: PatternListErrors = errors[list] ?? { rows: {} }
  if ('index' in place) {
    // 同じ行に複数あるときは最初の 1 件
    current.rows[place.index] ??= message
  } else {
    current.list ??= message
  }
  errors[list] = current
}

function distribute(entries: readonly FieldErrorEntry[]): Distribution {
  const fieldErrors: SourceFormErrors = {}
  const unmappedFields: string[] = []
  let configMessageNeeded = false

  for (const entry of entries) {
    const target = resolveFieldTarget(entry.field)
    switch (target.kind) {
      case 'config-alert':
        configMessageNeeded = true
        break
      case 'unknown':
        unmappedFields.push(entry.field)
        break
      case 'pattern-row': {
        const message =
          entry.reason === 'config_invalid' && entry.detail !== null
            ? PATTERN_ROW_DETAIL_MESSAGES[entry.detail]
            : undefined
        if (message === undefined) {
          if (entry.reason === 'config_invalid') configMessageNeeded = true
          else unmappedFields.push(entry.field)
          break
        }
        addPatternError(fieldErrors, target.list, { index: target.index }, message)
        break
      }
      case 'pattern-list': {
        const message =
          entry.reason === 'config_invalid' && entry.detail !== null
            ? PATTERN_LIST_DETAIL_MESSAGES[entry.detail]
            : undefined
        if (message === undefined) {
          if (entry.reason === 'config_invalid') configMessageNeeded = true
          else unmappedFields.push(entry.field)
          break
        }
        addPatternError(fieldErrors, target.list, { list: true }, message)
        break
      }
      case 'field': {
        const message =
          target.key === 'root'
            ? entry.reason === 'config_invalid' && entry.detail !== null
              ? ROOT_DETAIL_MESSAGES[entry.detail]
              : undefined
            : topLevelMessage(target.key, entry.reason)
        if (message === undefined) {
          if (entry.reason === 'config_invalid') configMessageNeeded = true
          else unmappedFields.push(entry.field)
          break
        }
        // 同じ項目に複数あるときは最初の 1 件
        fieldErrors[target.key] ??= message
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
function invalidInput(description: ErrorDescription, mode: SourceFormMode): FormFailure {
  const entries = description.fieldErrors
  // `details`・`errors` がない `invalid_request` は想定外(本文が JSON として読めない・Content-Type 違い・1 MiB 超など。S-E4)。
  // `config_invalid` で `errors` が空なのは、分解不能・切り詰め(Crawler の固定文を出す)。
  if (entries.length === 0 && description.diagnostic.code !== 'config_invalid') {
    return unexpectedResponse(description, [])
  }

  const { fieldErrors, unmappedFields, configMessageNeeded } = distribute(entries)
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

  switch (description.diagnostic.code) {
    case 'invalid_request':
    case 'config_invalid':
      return invalidInput(description, mode)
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

const SCALAR_KEYS = [
  'sourceId',
  'connectorType',
  'description',
  'root',
  'scheduleCron',
  'ratioThresholdPercent',
  'minDeleteCount',
] as const

function scalarValue(values: SourceFormValues, key: (typeof SCALAR_KEYS)[number]): string {
  switch (key) {
    case 'sourceId':
      return values.sourceId
    case 'connectorType':
      return values.connectorType
    case 'description':
      return values.description
    case 'root':
      return values.connectorConfig.root
    case 'scheduleCron':
      return values.scheduleCron
    case 'ratioThresholdPercent':
      return values.ratioThresholdPercent
    case 'minDeleteCount':
      return values.minDeleteCount
  }
}

function visiblePatternErrors(
  errors: PatternListErrors | undefined,
  snapshot: readonly string[],
  current: readonly string[],
): PatternListErrors | undefined {
  if (errors === undefined) return undefined
  // 行を足した・消した(件数が変わった)ら、添字がずれるので、サーバーのエラーはすべて古い。
  if (snapshot.length !== current.length) return undefined
  const rows: Record<number, string> = {}
  for (const [index, message] of Object.entries(errors.rows)) {
    if (snapshot[Number(index)] === current[Number(index)]) rows[Number(index)] = message
  }
  if (errors.list === undefined && Object.keys(rows).length === 0) return undefined
  return { ...(errors.list !== undefined && { list: errors.list }), rows }
}

/**
 * サーバーの項目別エラーのうち、まだ表示してよいもの。**その項目が編集されたら消す**(E 7.1)。
 * エラーを受けた時点の値(`snapshot`)と現在の値を比べて導く(編集のたびにエラーを消す処理を持たない。元の値に戻せば再び出る)。
 */
export function visibleServerErrors(
  errors: SourceFormErrors,
  snapshot: SourceFormValues,
  current: SourceFormValues,
): SourceFormErrors {
  const visible: SourceFormErrors = {}
  for (const key of SCALAR_KEYS) {
    const message = errors[key]
    if (message !== undefined && scalarValue(snapshot, key) === scalarValue(current, key)) {
      visible[key] = message
    }
  }
  if (
    errors.ttl !== undefined &&
    snapshot.ttlMode === current.ttlMode &&
    snapshot.ttlValue === current.ttlValue
  ) {
    visible.ttl = errors.ttl
  }
  const include = visiblePatternErrors(
    errors.includePatterns,
    snapshot.connectorConfig.includePatterns,
    current.connectorConfig.includePatterns,
  )
  if (include !== undefined) visible.includePatterns = include
  const exclude = visiblePatternErrors(
    errors.excludePatterns,
    snapshot.connectorConfig.excludePatterns,
    current.connectorConfig.excludePatterns,
  )
  if (exclude !== undefined) visible.excludePatterns = exclude
  return visible
}
