// `file_system` Connector の取得設定(`connector_config`)の項目定義(sources 2.3.1・F 3.9)。
// 項目そのものは Connector 設計(FS 2 章)の 5 項目で、本画面は追加・変更しない(画面にない項目を送ると、Crawler は `config_invalid` にする)。
// Connector の種別を足すときは、種別ごとにこの形のファイルを足す(admin-view 8.3.1)。
import { formatCount } from '@/shared/lib/number'
import { validatePatternList, validateRoot } from '@/admin/lib/validation/patterns'

import { toListErrors } from '@/admin/features/sources/form/connectors/listErrors'
import type { SourceFormErrors } from '@/admin/features/sources/form/sourceFormModel'

export const FILE_SYSTEM_CONNECTOR_TYPE = 'file_system'
export const FILE_SYSTEM_TYPE_LABEL = 'ローカルディレクトリ / ファイル共有'

/** 既定の拡張子(固定。FS 2.1)。設定項目ではないので、読み取り専用の注記として出す。 */
export const DEFAULT_EXTENSIONS = [
  '.txt',
  '.md',
  '.markdown',
  '.html',
  '.htm',
  '.pdf',
  '.docx',
  '.xlsx',
  '.pptx',
  '.csv',
  '.tsv',
] as const

/** フォームの値(入力欄の値そのもの。`connector_config` の 5 項目)。 */
export type FileSystemFormConfig = {
  root: string
  includePatterns: string[]
  excludePatterns: string[]
  followSymlinks: boolean
  includeHidden: boolean
}

export function emptyFileSystemConfig(): FileSystemFormConfig {
  return {
    root: '',
    includePatterns: [],
    excludePatterns: [],
    followSymlinks: false,
    includeHidden: false,
  }
}

/** パターンの一覧を 2 つ持つ項目のキー(`PatternListInput` を使う項目)。 */
export type PatternListKey = 'includePatterns' | 'excludePatterns'

/** 項目定義の表(ラベル・説明文・`data-testid`)。画面の検証は `admin/lib/validation`。 */
export const FILE_SYSTEM_FIELDS = {
  root: {
    label: '取得元のパス',
    placeholder: '例: /mnt/docs',
    help: 'Crawler のコンテナから見た、検索対象のディレクトリの絶対パスです(「/」で始まります)。末尾の「/」は無視されます。保存時に接続の確認はしません。',
    testid: 'source-form-root',
  },
  includePatterns: {
    label: '追加で対象にするパターン',
    help: '既定の拡張子に追加で対象にするパターンです。対象を絞る用途には使えません(絞るには下の「除外するパターン」を使います)。同じパターンを重ねて書いても構いません。',
    emphasis:
      '「docs/**」のような拡張子を問わないパターンは、対応していない形式のファイルも取り込み対象になり、抽出の失敗が大量に出ることがあります。',
    testid: 'source-form-include-patterns',
  },
  excludePatterns: {
    label: '除外するパターン',
    help: '一致したファイル・ディレクトリを対象から除きます。ディレクトリに一致すると、配下は調べません。同じパターンを重ねて書いても構いません。',
    emphasis: null,
    testid: 'source-form-exclude-patterns',
  },
  followSymlinks: {
    label: 'シンボリックリンクをたどる',
    help: 'オフ(既定)のときは、たどらず、対象にもしません。',
    warning:
      'オンにすると、リンクの先のファイル・ディレクトリも対象になります。取得元の外を指すリンク、壊れたリンク、循環するリンクは無視されます。同じファイルへのリンクが複数あると、パスごとに別の文書として登録されます。',
    testid: 'source-form-follow-symlinks',
  },
  includeHidden: {
    label: '隠しファイルを対象にする',
    help: '名前が「.」で始まるファイル・ディレクトリ(.git、.DS_Store など)です。オフ(既定)のときは、対象にしません。',
    warning:
      'オンにすると、名前が「.」で始まるファイル・ディレクトリも対象になります。「.git」の中のファイルや macOS の付属ファイルなどが対象になることがあります。',
    testid: 'source-form-include-hidden',
  },
} as const

/** 「パターンの書き方と例」(開閉式。FS 2.3)。 */
export const PATTERN_SYNTAX_HELP = {
  rules: [
    'パターンは、取得元のパスからの相対パス(区切りは「/」)の全体に一致させます。',
    '「*」は「/」以外の 0 文字以上、「?」は「/」以外の 1 文字です。',
    '「**」は 0 個以上のセグメントで、必ず単独のセグメントで書きます(「docs/**」は docs 自体と配下すべて。「**.md」は不可で「**/*.md」と書きます)。',
    '「*.md」は取得元の直下の .md だけです。どの深さでも対象にするなら「**/*.md」と書きます。',
    '大文字小文字は区別します。「[ ]」「{ }」は文字そのものです。「\\」は使えません。',
    '先頭・末尾に「/」を付けません。「.」「..」のセグメントと「**」の連続は使えません。',
  ],
  examples: ['docs/**', '**/*.draft.md', '**/node_modules/**'],
  note: '名前が「.」で始まるものは、「隠しファイルを対象にする」がオフの間は、パターンに一致しても対象になりません。除外のパターンは、追加のパターンより優先されます。',
} as const

/** 既定と違う値(パターンがある・スイッチがオン)があるか。S4 の「詳細な取得設定」を開いて始めるかの判定。 */
export function hasNonDefaultAdvancedConfig(config: FileSystemFormConfig): boolean {
  return (
    config.includePatterns.length > 0 ||
    config.excludePatterns.length > 0 ||
    config.followSymlinks ||
    config.includeHidden
  )
}

/** 「詳細な取得設定」の見出し行に出す現在の設定の要約(閉じていても何が設定されているか分かる)。 */
export function summarizeAdvancedConfig(config: FileSystemFormConfig): string {
  const count = (patterns: readonly string[]) =>
    patterns.length === 0 ? 'なし' : `${formatCount(patterns.length)} 件`
  return [
    `追加パターン ${count(config.includePatterns)}`,
    `除外パターン ${count(config.excludePatterns)}`,
    `シンボリックリンク: ${config.followSymlinks ? 'たどる' : 'たどらない'}`,
    `隠しファイル: ${config.includeHidden ? '対象にする' : '対象にしない'}`,
  ].join(' / ')
}

/** 画面の検証(sources 2.3.2)。 */
export function validateFileSystemConfig(config: FileSystemFormConfig): SourceFormErrors {
  const errors: SourceFormErrors = {}
  const root = validateRoot(config.root)
  if (root !== null) errors.root = root
  for (const list of ['includePatterns', 'excludePatterns'] as const) {
    const { listMessage, rowMessages } = validatePatternList(config[list])
    const listErrors = toListErrors(listMessage, rowMessages)
    if (listErrors !== undefined) errors[list] = listErrors
  }
  return errors
}

/** リクエストの `connector_config`。5 項目を常に全部送る(空配列・`false` も省略しない。admin-view 10.4)。 */
export function toConnectorConfig(config: FileSystemFormConfig): Record<string, unknown> {
  return {
    root: config.root,
    include_patterns: [...config.includePatterns],
    exclude_patterns: [...config.excludePatterns],
    follow_symlinks: config.followSymlinks,
    include_hidden: config.includeHidden,
  }
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === 'string')
}

/**
 * EP-02 の `connector_config`(保存値。信用しない)をフォームの値にする。
 * キーがないときは既定(FS 2.1: パターンなし・スイッチはオフ)として読む。型が違う・`root` がないなど、読めなければ null
 * (S4 はフォームを出さない。5 項目を再入力させると意図しない設定になりうるため。E 7.6)。
 */
export function readFileSystemConfig(raw: unknown): FileSystemFormConfig | null {
  if (typeof raw !== 'object' || raw === null || Array.isArray(raw)) return null
  const record = raw as Record<string, unknown>
  const { root } = record
  if (typeof root !== 'string') return null

  const includePatterns = 'include_patterns' in record ? record.include_patterns : []
  const excludePatterns = 'exclude_patterns' in record ? record.exclude_patterns : []
  const followSymlinks = 'follow_symlinks' in record ? record.follow_symlinks : false
  const includeHidden = 'include_hidden' in record ? record.include_hidden : false
  if (!isStringArray(includePatterns) || !isStringArray(excludePatterns)) return null
  if (typeof followSymlinks !== 'boolean' || typeof includeHidden !== 'boolean') return null

  return {
    root,
    includePatterns: [...includePatterns],
    excludePatterns: [...excludePatterns],
    followSymlinks,
    includeHidden,
  }
}
