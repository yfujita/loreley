// `connector_type` と項目定義の対応(F 3.9)。種別ごとの違いはこの表から引き、画面に種別の分岐を散らさない。
// Connector の種別を足すときは、項目定義のファイルを足して、この表に 1 件足す。
import {
  emptyFileSystemConfig,
  FILE_SYSTEM_CONNECTOR_TYPE,
  FILE_SYSTEM_TYPE_LABEL,
  hasNonDefaultAdvancedConfig,
  readFileSystemConfig,
  toConnectorConfig,
  validateFileSystemConfig,
  type FileSystemFormConfig,
  type PatternListKey,
} from '@/admin/features/sources/form/connectors/fileSystem'
import {
  emptyWebConfig,
  hasNonDefaultWebAdvancedConfig,
  hasScopeChanged,
  isMaxPagesLowered,
  readWebConfig,
  toWebConnectorConfig,
  trimWebUrls,
  validateWebConfig,
  WEB_CONNECTOR_TYPE,
  WEB_FIELDS,
  WEB_TYPE_DESCRIPTION,
  WEB_TYPE_LABEL,
  type UrlListKey,
  type WebFormConfig,
} from '@/admin/features/sources/form/connectors/web'
import type { SourceFormErrors } from '@/admin/features/sources/form/sourceFormModel'

/** 種別ごとの入力。フォームは全種別の値を持ち、種別を切り替えても画面を離れるまで保つ(WU-P-1)。 */
export type ConnectorConfigs = {
  [FILE_SYSTEM_CONNECTOR_TYPE]: FileSystemFormConfig
  [WEB_CONNECTOR_TYPE]: WebFormConfig
}

export type ConnectorType = keyof ConnectorConfigs

/** 取得設定の一覧入力の項目。 */
export type ListKey = PatternListKey | UrlListKey
/** 取得設定の 1 つの値を持つ入力欄の項目。 */
export type ConfigFieldKey = 'root' | 'requestIntervalSeconds' | 'maxPages'
export type ConfigKey = ListKey | ConfigFieldKey

export type ConnectorDefinition = {
  typeLabel: string
  /** 種別のセレクトの下の説明。なければ null */
  typeDescription: string | null
  /** S3 で種別を切り替えたときの読み上げ */
  switchedAnnouncement: string
  /** 取得設定の入力欄(画面の上から下の順。エラー要約の順) */
  configKeys: readonly ConfigKey[]
  /** 「詳細な取得設定」の中の項目(エラーがあれば開く) */
  advancedKeys: readonly ConfigKey[]
  /** エラー要約で、文言の前に付ける項目名。ないものは文言だけを出す */
  summaryLabels: Partial<Record<ConfigKey, string>>
  hasNonDefaultAdvancedConfig: (configs: ConnectorConfigs) => boolean
  validate: (configs: ConnectorConfigs) => SourceFormErrors
  /** 検証に通らない値のときは null */
  toRequestConfig: (configs: ConnectorConfigs) => Record<string, unknown> | null
  /** EP-02 の保存値をフォームの値にする。読めなければ null */
  readConfig: (raw: unknown) => Partial<ConnectorConfigs> | null
  /** 送信の直前に、入力欄の値を整える */
  trimInput: (configs: ConnectorConfigs) => void
  /** 保存値との違いが、登録済みの文書に影響するか(S4 の注意) */
  affectsRegisteredDocuments: (saved: ConnectorConfigs, current: ConnectorConfigs) => boolean
}

export const CONNECTORS: Readonly<Record<ConnectorType, ConnectorDefinition>> = {
  [FILE_SYSTEM_CONNECTOR_TYPE]: {
    typeLabel: FILE_SYSTEM_TYPE_LABEL,
    typeDescription: null,
    switchedAnnouncement: `取得設定を${FILE_SYSTEM_TYPE_LABEL}用の項目に切り替えました`,
    configKeys: ['root', 'includePatterns', 'excludePatterns'],
    advancedKeys: ['includePatterns', 'excludePatterns'],
    summaryLabels: {},
    hasNonDefaultAdvancedConfig: (configs) => hasNonDefaultAdvancedConfig(configs.file_system),
    validate: (configs) => validateFileSystemConfig(configs.file_system),
    toRequestConfig: (configs) => toConnectorConfig(configs.file_system),
    readConfig: (raw) => {
      const config = readFileSystemConfig(raw)
      return config === null ? null : { file_system: config }
    },
    // パターンは空白も値の一部なので、整えない
    trimInput: () => {},
    affectsRegisteredDocuments: () => false,
  },
  [WEB_CONNECTOR_TYPE]: {
    typeLabel: WEB_TYPE_LABEL,
    typeDescription: WEB_TYPE_DESCRIPTION,
    switchedAnnouncement: `取得設定を ${WEB_TYPE_LABEL}用の項目に切り替えました`,
    configKeys: [
      'startUrls',
      'includePrefixes',
      'excludePrefixes',
      'loginUrlPrefixes',
      'requestIntervalSeconds',
      'maxPages',
    ],
    advancedKeys: [
      'includePrefixes',
      'excludePrefixes',
      'loginUrlPrefixes',
      'requestIntervalSeconds',
      'maxPages',
    ],
    summaryLabels: {
      startUrls: WEB_FIELDS.startUrls.label,
      includePrefixes: '巡回する範囲',
      excludePrefixes: '除外する URL',
      loginUrlPrefixes: 'ログイン画面の URL',
      requestIntervalSeconds: WEB_FIELDS.requestIntervalSeconds.label,
      maxPages: WEB_FIELDS.maxPages.label,
    },
    hasNonDefaultAdvancedConfig: (configs) => hasNonDefaultWebAdvancedConfig(configs.web),
    validate: (configs) => validateWebConfig(configs.web),
    toRequestConfig: (configs) => toWebConnectorConfig(configs.web),
    readConfig: (raw) => {
      const config = readWebConfig(raw)
      return config === null ? null : { web: config }
    },
    trimInput: (configs) => trimWebUrls(configs.web),
    affectsRegisteredDocuments: (saved, current) =>
      hasScopeChanged(saved.web, current.web) || isMaxPagesLowered(saved.web, current.web),
  },
}

export const CONNECTOR_TYPES = Object.keys(CONNECTORS) as ConnectorType[]

export function isConnectorType(value: string | null): value is ConnectorType {
  return value !== null && Object.hasOwn(CONNECTORS, value)
}

export function emptyConnectorConfigs(): ConnectorConfigs {
  return { file_system: emptyFileSystemConfig(), web: emptyWebConfig() }
}

/** 値の複製(リアクティブな値は `structuredClone` できないので手で写す)。 */
export function cloneConnectorConfigs({ file_system, web }: ConnectorConfigs): ConnectorConfigs {
  return {
    file_system: {
      ...file_system,
      includePatterns: [...file_system.includePatterns],
      excludePatterns: [...file_system.excludePatterns],
    },
    web: {
      ...web,
      startUrls: [...web.startUrls],
      includePrefixes: [...web.includePrefixes],
      excludePrefixes: [...web.excludePrefixes],
      loginUrlPrefixes: [...web.loginUrlPrefixes],
    },
  }
}
