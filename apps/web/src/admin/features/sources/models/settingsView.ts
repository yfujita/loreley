// S2「設定値」カードの表示モデル(AF-2・UC-19。sources 1.4): `SourceDetailResponse`(各項目が null 許容)を、カードが並べる行にする。
//
// - 保存値が読めない項目(`unavailable.<項目名>=malformed`、または値が null・型違い)は `unreadable`(「—」+保存されている値を読めません。E 6.7)
// - 説明は改行を保って見せる(`multiline`)。保存値がない・null・空白だけのときは補助色の「未設定」(読めないのではない)
// - `connector_config` は `file_system` の 5 項目。キーがないときは既定(FS 2.1: パターンなし・スイッチはオフ)として読み、型が違えば読めない値にする
// - しきい値は保存値のまま表示する(丸めない。E 7.7。丸めるのは S4 の入力)
import type { SourceDetailResponse } from '@/admin/api'
import { formatCount } from '@/shared/lib/number'
import { topUnavailableReason } from '@/admin/lib/unavailable'

/** パターンの一覧は最初の 5 件を見せ、残りは「ほか n 件を表示」(開閉式)にする。 */
export const PATTERN_PREVIEW_COUNT = 5

export const DEFAULT_EXTENSIONS = '.txt .md .markdown .html .htm .pdf'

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
  options: { mono?: boolean; muted?: boolean; suffix?: string; notes?: readonly string[] } = {},
): SettingValue {
  return {
    kind: 'text',
    text: value,
    mono: options.mono ?? false,
    muted: options.muted ?? false,
    suffix: options.suffix ?? null,
    notes: options.notes ?? [],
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
  return {
    kind: 'patterns',
    count: value.length,
    preview: value.slice(0, PATTERN_PREVIEW_COUNT),
    rest: value.slice(PATTERN_PREVIEW_COUNT),
    emptyText: options.emptyText,
    note: value.length === 0 ? options.emptyNote : options.filledNote,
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
  // 設定の 5 項目は、`connector_config` が読めなければすべて読めない。
  const fromConfig = (read: (config: Record<string, unknown>) => SettingValue): SettingValue =>
    config === null ? UNREADABLE : read(config)

  const connectorType =
    detail.connector_type === null || isMalformed(detail, 'connector_type')
      ? UNREADABLE
      : text(connectorTypeLabel(detail.connector_type))

  return [
    { key: 'sourceId', label: '識別子', value: text(detail.source_id, { mono: true }) },
    { key: 'connectorType', label: '種別', value: connectorType },
    { key: 'description', label: '説明', value: readDescription(detail) },
    { key: 'root', label: '取得元のパス', value: fromConfig((c) => readConfigString(c, 'root')) },
    {
      key: 'includePatterns',
      label: '追加で対象にするパターン',
      // 既定の集合を置き換えるのではなく追加(FS 2.1)
      value: fromConfig((c) =>
        readConfigPatterns(c, 'include_patterns', {
          emptyText: 'なし(既定の拡張子だけが対象)',
          emptyNote: `既定の拡張子: ${DEFAULT_EXTENSIONS}(固定)`,
          filledNote: `既定の拡張子(${DEFAULT_EXTENSIONS})に追加で対象にします。`,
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

/** 種別の表示名(MVP は `file_system` だけ)。未知の種別は値のまま見せる。 */
function connectorTypeLabel(connectorType: string): string {
  return connectorType === 'file_system' ? 'ローカルディレクトリ / ファイル共有' : connectorType
}
