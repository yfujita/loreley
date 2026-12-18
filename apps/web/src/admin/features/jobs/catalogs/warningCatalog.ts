// J2 の警告(jobs 2.7。UC-10)の日本語表記。警告コードの名称・項目は Crawler 設計の案(CA-P-73)で、API はそのまま通す。
// `warnings[]` の要素は OpenAPI で `{ [key: string]: unknown }`(`code` が型に出ない)ため、`code` は型ガードで読む。
// 満たさない要素・未知のコードは一般的な文言にする(画面が壊れない。FARC-P-… ゲート 5)。
import type { WarningItem } from '@/admin/components/warning-list/WarningList.vue'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { formatCount } from '@/shared/lib/number'

type RawWarning = { [key: string]: unknown }

const MAX_EXAMPLES = 3

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

/** `code` が文字列の要素だけを、警告として読める。 */
export function warningCodeOf(raw: unknown): string | null {
  return isRecord(raw) && typeof raw.code === 'string' && raw.code !== '' ? raw.code : null
}

function countOf(raw: RawWarning, key: string): number | null {
  const value = raw[key]
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

function examplesOf(raw: RawWarning): string[] {
  const examples = raw.examples
  if (!Array.isArray(examples)) return []
  return examples
    .flatMap((example: unknown) =>
      isRecord(example) && typeof example.external_id === 'string' ? [example.external_id] : [],
    )
    .slice(0, MAX_EXAMPLES)
}

function invalidExternalId(raw: RawWarning): Omit<WarningItem, 'key' | 'code'> {
  const count = countOf(raw, 'count')
  const examples = examplesOf(raw)
  const exampleText = examples.length === 0 ? '' : `例: ${examples.join('、')}(切り詰めた表示)`
  return {
    title:
      count === null
        ? '識別子が不正な文書があります'
        : `識別子が不正な文書があります(${formatCount(count)} 件)`,
    detail: [
      'これらの文書は登録されません。TTL が経過する前に原因を確認してください。',
      exampleText,
    ]
      .filter((text) => text !== '')
      .join(' '),
  }
}

function enumeratedZeroAfterNonzero(raw: RawWarning): Omit<WarningItem, 'key' | 'code'> {
  const previousCount = countOf(raw, 'previous_enumerated_count')
  const previousJobId = raw.previous_job_id
  return {
    title:
      previousCount === null
        ? '列挙が 0 件でした'
        : `列挙が 0 件でした(前回は ${formatCount(previousCount)} 件)`,
    detail:
      '取得元の設定とアクセスを確認してください。削除対象が最小件数以下の小さなデータソースでは、割合ルールで守られません。',
    ...(typeof previousJobId === 'string' &&
      previousJobId !== '' && {
        link: {
          label: `前回のジョブ ${previousJobId}`,
          to: { name: ROUTE_NAMES.jobDetail, params: { jobId: previousJobId } },
        },
      }),
  }
}

function secretUrlsExcluded(raw: RawWarning): Omit<WarningItem, 'key' | 'code'> {
  const count = countOf(raw, 'count')
  const hasCount = count !== null && Number.isInteger(count) && count > 0
  return {
    title: hasCount
      ? `認証値を含みうる URL を範囲外にしました(${formatCount(count)} 件)`
      : '認証値を含みうる URL を範囲外にしました',
    detail:
      'token・password・signature などの名前のクエリを含む URL は、取得せず、索引にも登録していません。ジョブの状態や文書の削除には影響しません。必要なページが範囲外になっていないか、サイトの URL の形(クエリの名前)を確認してください。該当の URL は記録されません。',
  }
}

function finishIdListOverThreshold(raw: RawWarning): Omit<WarningItem, 'key' | 'code'> {
  const count = countOf(raw, 'count')
  const threshold = countOf(raw, 'threshold')
  return {
    title: '終了通知に載せる文書 ID の一覧が多すぎます',
    detail:
      count !== null && threshold !== null
        ? `${formatCount(count)} 件が、しきい値(${formatCount(threshold)} 件)を超えました。`
        : 'しきい値を超えました。',
  }
}

function pollingAborted(raw: RawWarning): Omit<WarningItem, 'key' | 'code'> {
  const detail =
    raw.confirmation === 'unconfirmed'
      ? '確認結果の区分: 結果未確認。削除結果で確認してください。'
      : raw.confirmation === 'unknown'
        ? '確認結果の区分: 結果不明。削除結果で確認してください。'
        : '削除結果で確認してください。'
  return { title: '削除の確認を打ち切りました', detail }
}

const KNOWN_WARNINGS: Readonly<
  Record<string, (raw: RawWarning) => Omit<WarningItem, 'key' | 'code'>>
> = {
  invalid_external_id: invalidExternalId,
  enumerated_zero_after_nonzero: enumeratedZeroAfterNonzero,
  finish_id_list_over_threshold: finishIdListOverThreshold,
  finish_not_acknowledged: () => ({
    title: '終了通知が受理されたか確認できませんでした',
    detail: '削除結果で確認してください。',
  }),
  polling_aborted: pollingAborted,
  secret_urls_excluded: secretUrlsExcluded,
}

/** 警告 1 件を `WarningList` の項目にする。未知のコードは見出しを「未知の警告」にして詳細は空(コードは補足に出す。見出しと重ねない)。 */
export function describeWarning(raw: unknown, index: number): WarningItem {
  const code = warningCodeOf(raw)
  if (code === null || !isRecord(raw)) {
    // `code` が文字列でない要素。内容は信用せず、一般的な文言だけを出す。
    return { key: `warning-${index}`, title: '警告があります' }
  }
  const key = `warning-${index}-${code}`
  const build = Object.hasOwn(KNOWN_WARNINGS, code) ? KNOWN_WARNINGS[code] : undefined
  if (build === undefined) return { key, title: '未知の警告', code }
  return { key, code, ...build(raw) }
}
