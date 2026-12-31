// S2「設定値」カードの表示モデル(AF-2・UC-19。sources 1.4): `SourceDetailResponse`(各項目が null 許容)を、カードが並べる行にする。
//
// - 保存値が読めない項目(`unavailable.<項目名>=malformed`、または値が null・型違い)は `unreadable`(「—」+保存されている値を読めません。E 6.7)
// - 説明は改行を保って見せる(`multiline`)。保存値がない・null・空白だけのときは補助色の「未設定」(読めないのではない)
// - `connector_config` の行は種別ごと(`file_system` の 5 項目、`web` の 7 項目)。未知の種別は `file_system` の行で出す
// - `connector_config` のキーがないときは既定(FS 2.1・Web Connector 設計 3.1)として読み、型が違う・範囲外なら読めない値にする
// - しきい値は保存値のまま表示する(丸めない。E 7.7。丸めるのは S4 の入力)
import type { SourceDetailResponse } from '@/admin/api'
import { formatCount } from '@/shared/lib/number'
import { topUnavailableReason } from '@/admin/lib/unavailable'
import { DEFAULT_MAX_PAGES, DEFAULT_REQUEST_INTERVAL_SECONDS } from '@/admin/lib/validation/limits'

import {
  CONNECTORS,
  isConnectorType,
  type ConnectorType,
} from '@/admin/features/sources/form/connectors/registry'
import { DEFAULT_EXTENSIONS } from '@/admin/features/sources/form/connectors/fileSystem'
import {
  readMaxPages,
  readObeyRobots,
  readPrefixes,
  readRequestIntervalSeconds,
  readStartUrls,
  WEB_FIELDS,
} from '@/admin/features/sources/form/connectors/web'

/** パターンの一覧は最初の 5 件を見せ、残りは「ほか n 件を表示」(開閉式)にする。 */
export const PATTERN_PREVIEW_COUNT = 5

const DEFAULT_EXTENSIONS_TEXT = DEFAULT_EXTENSIONS.join(' ')

export type SettingValue =
  // 保存値が読めない(「—」+「保存されている値を読めません」)
  | { kind: 'unreadable' }
  | {
      kind: 'text'
      text: string
      /** 識別子・パス・cron 式は等幅 */
      mono: boolean
      /** 補助の色で見せる(「手動のみ」) */
      muted: boolean
      /** 値に続く補助の語(「(既定)」) */
      suffix: string | null
      /** 値の下の補足(1 行ずつ) */
      notes: readonly string[]
      /** 注意が必要な値(警告アイコンを添えて目立たせる) */
      warning: boolean
    }
  // 複数行の文章(説明)。改行・空行を保って折り返して見せる(HTML として解釈しない)
  | { kind: 'multiline'; text: string }
  | {
      kind: 'patterns'
      count: number
      preview: readonly string[]
      rest: readonly string[]
      /** パターンがないときの文言 */
      emptyText: string
      note: string | null
    }

export type SettingRow = { key: string; label: string; value: SettingValue }

const UNREADABLE: SettingValue = { kind: 'unreadable' }

function text(
  value: string,
  options: {
    mono?: boolean
    muted?: boolean
    suffix?: string
    notes?: readonly string[]
    warning?: boolean
  } = {},
): SettingValue {
  return {
    kind: 'text',
    text: value,
    mono: options.mono ?? false,
    muted: options.muted ?? false,
    suffix: options.suffix ?? null,
    notes: options.notes ?? [],
    warning: options.warning ?? false,
  }
}

function isMalformed(detail: SourceDetailResponse, field: string): boolean {
  return topUnavailableReason(detail, field) !== undefined
}

function readDescription(detail: SourceDetailResponse): SettingValue {
  if (isMalformed(detail, 'description')) return UNREADABLE
  if (detail.description === null || detail.description.trim() === '') {
    return text('未設定', { muted: true })
  }
  return { kind: 'multiline', text: detail.description }
}

function readConfigString(config: Record<string, unknown>, key: string): SettingValue {
  const value = config[key]
  return typeof value === 'string' ? text(value, { mono: true }) : UNREADABLE
}

function readConfigBoolean(
  config: Record<string, unknown>,
  key: string,
  extraNote: string | null,
): SettingValue {
  const value = key in config ? config[key] : false
  if (typeof value !== 'boolean') return UNREADABLE
  const notes = [
    ...(value ? ['既定(いいえ)と異なります。'] : []),
    ...(extraNote ? [extraNote] : []),
  ]
  return value ? text('はい', { notes }) : text('いいえ', { suffix: '(既定)', notes })
}

function readConfigPatterns(
  config: Record<string, unknown>,
  key: string,
  options: { emptyText: string; emptyNote: string | null; filledNote: string | null },
): SettingValue {
  const value = key in config ? config[key] : []
  if (!Array.isArray(value) || !value.every((item): item is string => typeof item === 'string'))
    return UNREADABLE
  return list(value, options.emptyText, value.length === 0 ? options.emptyNote : options.filledNote)
}

function list(values: readonly string[], emptyText: string, note: string | null): SettingValue {
  return {
    kind: 'patterns',
    count: values.length,
    preview: values.slice(0, PATTERN_PREVIEW_COUNT),
    rest: values.slice(PATTERN_PREVIEW_COUNT),
    emptyText,
    note,
  }
}

function readSchedule(
  detail: SourceDetailResponse,
  timezone: string | null | 'loading',
): SettingValue {
  if (isMalformed(detail, 'schedule_cron')) return UNREADABLE
  // null は「手動のみ」(値がないのではなく、設定がない)
  if (detail.schedule_cron === null) return text('手動のみ', { muted: true })
  const notes =
    timezone === 'loading'
      ? []
      : [
          timezone === null
            ? '適用されるタイムゾーンを取得できません'
            : `${timezone}(Crawler の設定)で解釈`,
        ]
  return text(detail.schedule_cron, { mono: true, notes })
}

function readTtl(detail: SourceDetailResponse): SettingValue {
  if (isMalformed(detail, 'ttl_seconds') || isMalformed(detail, 'ttl_days')) return UNREADABLE
  // `ttl_days` は日で割り切れるときだけ入る。入らないときは秒で見せる
  if (detail.ttl_days !== null) return text(`${formatCount(detail.ttl_days)} 日`)
  if (detail.ttl_seconds !== null) return text(`${formatCount(detail.ttl_seconds)} 秒`)
  return UNREADABLE
}

function readNumber(
  detail: SourceDetailResponse,
  field: 'ratio_threshold_percent' | 'min_delete_count',
  format: (value: number) => string,
): SettingValue {
  const value = detail[field]
  return value === null || isMalformed(detail, field) ? UNREADABLE : text(format(value))
}

type ConfigReader = (read: (config: Record<string, unknown>) => SettingValue) => SettingValue

function fileSystemRows(fromConfig: ConfigReader): SettingRow[] {
  return [
    { key: 'root', label: '取得元のパス', value: fromConfig((c) => readConfigString(c, 'root')) },
    {
      key: 'includePatterns',
      label: '追加で対象にするパターン',
      // 既定の集合を置き換えるのではなく追加(FS 2.1)
      value: fromConfig((c) =>
        readConfigPatterns(c, 'include_patterns', {
          emptyText: 'なし(既定の拡張子だけが対象)',
          emptyNote: `既定の拡張子: ${DEFAULT_EXTENSIONS_TEXT}(固定)`,
          filledNote: `既定の拡張子(${DEFAULT_EXTENSIONS_TEXT})に追加で対象にします。`,
        }),
      ),
    },
    {
      key: 'excludePatterns',
      label: '除外するパターン',
      value: fromConfig((c) =>
        readConfigPatterns(c, 'exclude_patterns', {
          emptyText: 'なし',
          emptyNote: null,
          filledNote: null,
        }),
      ),
    },
    {
      key: 'followSymlinks',
      label: 'シンボリックリンクをたどる',
      value: fromConfig((c) => readConfigBoolean(c, 'follow_symlinks', null)),
    },
    {
      key: 'includeHidden',
      label: '隠しファイルを対象にする',
      value: fromConfig((c) =>
        readConfigBoolean(c, 'include_hidden', '名前が「.」で始まるファイル・ディレクトリ'),
      ),
    },
  ]
}

function readStartUrlsValue(config: Record<string, unknown>): SettingValue {
  const urls = readStartUrls(config)
  return urls === null ? UNREADABLE : list(urls, 'なし', null)
}

/** 空の「巡回する範囲」は、値がないのではなく、起点の URL から自動で決まる。 */
function readIncludePrefixesValue(config: Record<string, unknown>): SettingValue {
  const prefixes = readPrefixes(config, 'include_prefixes')
  if (prefixes === null) return UNREADABLE
  return prefixes.length === 0
    ? text('自動', { notes: ['各起点の URL の場所から決まります。'] })
    : list(prefixes, '', null)
}

function readOptionalPrefixesValue(
  config: Record<string, unknown>,
  key: 'exclude_prefixes' | 'login_url_prefixes',
): SettingValue {
  const prefixes = readPrefixes(config, key)
  return prefixes === null ? UNREADABLE : list(prefixes, 'なし', null)
}

function readWebNumber(value: number | null, defaultValue: number, unit: string): SettingValue {
  if (value === null) return UNREADABLE
  // 小数の間隔(1.5 秒)を丸めないように、整数のときだけ 3 桁区切りにする
  const formatted = Number.isInteger(value) ? formatCount(value) : String(value)
  return text(`${formatted} ${unit}`, {
    suffix: value === defaultValue ? '(既定)' : undefined,
  })
}

/** `web` は既定がオンなので、オフを目立たせる(FS のスイッチはオンが注意の側)。 */
function readObeyRobotsValue(config: Record<string, unknown>): SettingValue {
  const obeyRobots = readObeyRobots(config)
  if (obeyRobots === null) return UNREADABLE
  return obeyRobots
    ? text('はい', { suffix: '(既定)' })
    : text('いいえ', {
        warning: true,
        notes: ['サイトが robots.txt で禁止している URL も取得します。'],
      })
}

function webRows(fromConfig: ConfigReader): SettingRow[] {
  return [
    {
      key: 'startUrls',
      label: WEB_FIELDS.startUrls.label,
      value: fromConfig(readStartUrlsValue),
    },
    { key: 'includePrefixes', label: '巡回する範囲', value: fromConfig(readIncludePrefixesValue) },
    {
      key: 'excludePrefixes',
      label: '除外する URL',
      value: fromConfig((c) => readOptionalPrefixesValue(c, 'exclude_prefixes')),
    },
    {
      key: 'loginUrlPrefixes',
      label: 'ログイン画面の URL',
      value: fromConfig((c) => readOptionalPrefixesValue(c, 'login_url_prefixes')),
    },
    {
      key: 'requestIntervalSeconds',
      label: WEB_FIELDS.requestIntervalSeconds.label,
      value: fromConfig((c) =>
        readWebNumber(readRequestIntervalSeconds(c), DEFAULT_REQUEST_INTERVAL_SECONDS, '秒'),
      ),
    },
    {
      key: 'maxPages',
      label: WEB_FIELDS.maxPages.label,
      value: fromConfig((c) => readWebNumber(readMaxPages(c), DEFAULT_MAX_PAGES, 'ページ')),
    },
    {
      key: 'obeyRobots',
      label: WEB_FIELDS.obeyRobots.label,
      value: fromConfig(readObeyRobotsValue),
    },
  ]
}

const CONFIG_ROWS: Readonly<Record<ConnectorType, (fromConfig: ConfigReader) => SettingRow[]>> = {
  file_system: fileSystemRows,
  web: webRows,
}

/**
 * @param timezone EP-14 の `cron_timezone`(UC-19)。取得できないときは null、応答待ちは 'loading'(補足を出さない)
 */
export function buildSourceSettingsRows(
  detail: SourceDetailResponse,
  timezone: string | null | 'loading',
): SettingRow[] {
  const config =
    detail.connector_config === null || isMalformed(detail, 'connector_config')
      ? null
      : detail.connector_config
  // `connector_config` が読めなければ、その中の項目はすべて読めない。
  const fromConfig: ConfigReader = (read) => (config === null ? UNREADABLE : read(config))

  const connectorType =
    detail.connector_type === null || isMalformed(detail, 'connector_type')
      ? UNREADABLE
      : text(connectorTypeLabel(detail.connector_type))
  // 未知の種別・読めない種別は、`file_system` の行で出す
  const configRows =
    CONFIG_ROWS[isConnectorType(detail.connector_type) ? detail.connector_type : 'file_system']

  return [
    { key: 'sourceId', label: '識別子', value: text(detail.source_id, { mono: true }) },
    { key: 'connectorType', label: '種別', value: connectorType },
    { key: 'description', label: '説明', value: readDescription(detail) },
    ...configRows(fromConfig),
    { key: 'schedule', label: '実行周期', value: readSchedule(detail, timezone) },
    { key: 'ttl', label: 'TTL', value: readTtl(detail) },
    {
      key: 'ratioThreshold',
      label: '削除の割合しきい値',
      value: readNumber(detail, 'ratio_threshold_percent', (value) => `${value} %`),
    },
    {
      key: 'minDeleteCount',
      label: '最小件数',
      value: readNumber(detail, 'min_delete_count', (value) => `${formatCount(value)} 件`),
    },
  ]
}

/** 種別の表示名。未知の種別は値のまま見せる。 */
function connectorTypeLabel(connectorType: string): string {
  return isConnectorType(connectorType) ? CONNECTORS[connectorType].typeLabel : connectorType
}
