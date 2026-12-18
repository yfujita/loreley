// S3・S4 のフォームの値の型と初期値(E 7.5・F 3.9)。
// 生成型(`RegisterSourceBody`・`UpdateSourceBody`)はフォームのモデルに使わない: 入力欄の値は文字列で、TTL は「モード(日・秒)と値」を持つ。
// 送信用の型への変換は `toRequest`、EP-02 の応答からの変換は `fromSettings`。
import { FILE_SYSTEM_CONNECTOR_TYPE } from '@/admin/features/sources/form/connectors/fileSystem'
import {
  cloneConnectorConfigs,
  emptyConnectorConfigs,
  type ConfigFieldKey,
  type ConnectorConfigs,
  type ConnectorType,
  type ListKey,
} from '@/admin/features/sources/form/connectors/registry'

/** TTL の入力単位。S3 は日。S4 は、日で割り切れない既存値(`ttl_days=null`)を秒で編集する(E 7.3)。 */
export type TtlMode = 'days' | 'seconds'

export type SourceFormValues = {
  /** S3 は入力欄の値。S4 は編集対象の識別子(読み取り専用。リクエストには含めない) */
  sourceId: string
  /** S3 は選択中の種別。S4 は読み取り専用(リクエストの S4 には含めない) */
  connectorType: ConnectorType
  /** 種別ごとの取得設定。送るのは選択中の種別の値だけ */
  connectorConfigs: ConnectorConfigs
  /** 入力欄の値のまま(前後の空白・改行を含みうる)。送るときに `normalizeDescription` で整える。空は未設定(`null` として送る) */
  description: string
  /** 空は手動のみ(`null` として送る) */
  scheduleCron: string
  ttlMode: TtlMode
  /** 文字列のまま(形式を検証してから数値にする。E 7.2) */
  ttlValue: string
  ratioThresholdPercent: string
  minDeleteCount: string
}

/** S3 の初期値。必須は空欄で始め、既定値は補わない(AF-U-7)。 */
export function emptySourceFormValues(): SourceFormValues {
  return {
    sourceId: '',
    connectorType: FILE_SYSTEM_CONNECTOR_TYPE,
    connectorConfigs: emptyConnectorConfigs(),
    description: '',
    scheduleCron: '',
    ttlMode: 'days',
    ttlValue: '',
    ratioThresholdPercent: '',
    minDeleteCount: '',
  }
}

/** 一覧入力のエラー。値があるキーだけがエラー。 */
export type ListErrors = {
  /** 一覧の下に出すエラー(添字のない配列のエラー。件数の超過) */
  list?: string
  /** 行ごと(キーは 0 起点の添字) */
  rows: Record<number, string>
}

type CommonFormErrors = {
  sourceId?: string
  connectorType?: string
  description?: string
  scheduleCron?: string
  /** TTL の欄(日・秒のモードによらず 1 つ。`ttl_days`・`ttl_seconds` の排他・必須の違反もここ。S-D5) */
  ttl?: string
  ratioThresholdPercent?: string
  minDeleteCount?: string
}

/** 入力欄・行のエラー。取得設定の項目は、選択中の種別の分だけが入る。 */
export type SourceFormErrors = CommonFormErrors &
  Partial<Record<ConfigFieldKey, string>> &
  Partial<Record<ListKey, ListErrors>>

/** S3・S4 の区別。 */
export type SourceFormMode = 'create' | 'edit'

/** 値の複製(保存の失敗時に、その時点の値を控える。リアクティブな値は `structuredClone` できないので手で写す)。 */
export function cloneSourceFormValues(values: SourceFormValues): SourceFormValues {
  return { ...values, connectorConfigs: cloneConnectorConfigs(values.connectorConfigs) }
}
