import { describe, expect, it } from 'vitest'

import {
  withFileSystemConfig,
  withWebConfig,
} from '../../../../../tests/support/admin/sourceFormValues'

import { describeError, type ErrorDescription } from '@/admin/api'
import type { ApiError } from '@/shared/api/apiError'

import {
  describeSaveFailure,
  PATTERN_LIST_DETAIL_MESSAGES,
  PATTERN_ROW_DETAIL_MESSAGES,
  ROOT_DETAIL_MESSAGES,
  visibleServerErrors,
  type FormFailure,
} from './serverErrors'
import { emptySourceFormValues, type SourceFormValues } from './sourceFormModel'

function apiError(
  code: string,
  options: { status?: number; retryable?: boolean; details?: Record<string, unknown> } = {},
): ApiError {
  return {
    kind: 'api',
    status: options.status ?? 400,
    code,
    retryable: options.retryable ?? false,
    outcomeUnknown: code === 'crawler_response_lost',
    ...(options.details !== undefined && { details: options.details }),
  }
}

function failureOf(
  error: ApiError,
  mode: 'create' | 'edit' = 'create',
): { failure: FormFailure; description: ErrorDescription } {
  const description = describeError(error, {
    operation: mode === 'create' ? 'registerSource' : 'updateSource',
  })
  return {
    failure: describeSaveFailure(description, { mode, connectorType: 'file_system' }),
    description,
  }
}

const configInvalid = (
  errors: { field: string; detail: string }[],
  crawlerMessage = 'crawler fixed message',
) =>
  apiError('config_invalid', {
    details: {
      errors: errors.map((error) => ({ ...error, reason: 'config_invalid' })),
      crawler_message: crawlerMessage,
    },
  })

describe('config_invalid の項目別表示(E 6.3・sources 2.3.2)', () => {
  it('添字つきの field は該当の行の下に、固定文を画面の文言にして出す。入力は残す(アラートは出さない)', () => {
    const { failure } = failureOf(
      configInvalid([
        { field: 'connector_config.include_patterns[2]', detail: '`\\` を含む(エスケープはない)' },
        {
          field: 'connector_config.exclude_patterns[0]',
          detail: '`**` が単独のセグメントでない',
        },
      ]),
    )

    expect(failure.fieldErrors.includePatterns).toEqual({
      rows: { 2: '「\\」は使えません(エスケープはありません)' },
    })
    expect(failure.fieldErrors.excludePatterns).toEqual({
      rows: { 0: '「**」は単独のセグメントで使います(例: **/*.md)' },
    })
    expect(failure.alert).toBeNull()
    expect(failure.deleting).toBe(false)
  })

  it('connector_config.root は取得元のパスの欄に出す', () => {
    const { failure } = failureOf(
      configInvalid([{ field: 'connector_config.root', detail: '連続する `/` を含む' }]),
    )

    expect(failure.fieldErrors.root).toBe('連続する「/」は使えません')
    expect(failure.alert).toBeNull()
  })

  it('添字なしの配列エラー(100 件超)は、行ではなく一覧の下(list)に出す', () => {
    const { failure } = failureOf(
      configInvalid([{ field: 'connector_config.include_patterns', detail: '100 件を超えている' }]),
    )

    expect(failure.fieldErrors.includePatterns).toEqual({
      list: 'パターンは 100 件までです',
      rows: {},
    })
    expect(failure.alert).toBeNull()
  })

  it('同じ行に複数あるときは最初の 1 件、複数の行は行ごとに出す', () => {
    const { failure } = failureOf(
      configInvalid([
        {
          field: 'connector_config.include_patterns[1]',
          detail: '`.` または `..` のセグメントがある',
        },
        { field: 'connector_config.include_patterns[1]', detail: 'NUL を含む' },
        { field: 'connector_config.include_patterns[3]', detail: 'NUL を含む' },
      ]),
    )

    expect(failure.fieldErrors.includePatterns?.rows).toEqual({
      1: '「.」「..」のセグメントは使えません',
      3: '使えない文字(NUL)が含まれています',
    })
  })

  describe('上部アラート(Crawler の固定文をそのまま出す)', () => {
    it('connector_config 自身(プレフィックスなし)の違反', () => {
      const { failure } = failureOf(
        configInvalid(
          [{ field: 'connector_config', detail: '未知の項目がある' }],
          'connector_config: 未知の項目がある',
        ),
      )

      expect(failure.alert).toMatchObject({
        kind: 'config-message',
        variant: 'error',
        paragraphs: ['connector_config: 未知の項目がある', '入力内容はそのままです。'],
        diagnostic: null,
      })
      expect(failure.fieldErrors).toEqual({})
    })

    it('errors が空(分解不能・切り詰め)', () => {
      const { failure } = failureOf(
        apiError('config_invalid', { details: { errors: [], crawler_message: 'broken message' } }),
      )

      expect(failure.alert?.kind).toBe('config-message')
      expect(failure.alert?.paragraphs[0]).toBe('broken message')
    })

    it('detail が完全一致の対応表にない(固定文の変更・上限の設定違い)', () => {
      const { failure } = failureOf(
        configInvalid(
          [
            {
              field: 'connector_config.include_patterns[0]',
              detail: '長さが 1〜2048 バイトの範囲外',
            },
          ],
          'include_patterns[0]: 長さが 1〜2048 バイトの範囲外',
        ),
      )

      expect(failure.alert?.kind).toBe('config-message')
      expect(failure.alert?.paragraphs[0]).toBe(
        'include_patterns[0]: 長さが 1〜2048 バイトの範囲外',
      )
      expect(failure.fieldErrors).toEqual({})
    })

    it('項目別に出せるものと、出せないものが混ざるときは、両方出す', () => {
      const { failure } = failureOf(
        configInvalid([
          { field: 'connector_config.root', detail: 'NUL を含む' },
          { field: 'connector_config', detail: 'オブジェクトでない' },
        ]),
      )

      expect(failure.fieldErrors.root).toBe('使えない文字(NUL)が含まれています')
      expect(failure.alert?.kind).toBe('config-message')
    })

    it('crawler_message がないときは、想定外の応答(診断つき)', () => {
      const { failure } = failureOf(apiError('config_invalid', { details: { errors: [] } }))

      expect(failure.alert).toMatchObject({
        kind: 'unexpected-response',
        title: '想定外の応答です',
        diagnostic: 'code: config_invalid / HTTP 400',
      })
    })
  })
})

describe('Crawler の固定文の対応表(connectors/filesystem の config.py・patterns.py の文言と同じ)', () => {
  // Crawler の実装の固定文を、そのまま写して固定する(固定文が変わると、完全一致で照合できず上部アラートに落ちる)。
  it('root', () => {
    expect(Object.keys(ROOT_DETAIL_MESSAGES).sort()).toEqual(
      [
        '文字列でない',
        '必須の項目がない',
        '`/` で始まる絶対パスでない',
        'NUL を含む',
        '孤立サロゲートを含む',
        '連続する `/` を含む',
        '`.` または `..` のセグメントを含む',
      ].sort(),
    )
  })

  it('パターンの行', () => {
    expect(Object.keys(PATTERN_ROW_DETAIL_MESSAGES).sort()).toEqual(
      [
        '文字列でない',
        '孤立サロゲートを含む',
        '長さが 1〜1024 バイトの範囲外',
        'NUL を含む',
        '`\\` を含む(エスケープはない)',
        '空のセグメントがある(先頭・末尾・連続する `/`)',
        '`.` または `..` のセグメントがある',
        '`**` が単独のセグメントでない',
        '`**` のセグメントが隣り合っている',
      ].sort(),
    )
  })

  it('添字のない配列', () => {
    expect(Object.keys(PATTERN_LIST_DETAIL_MESSAGES).sort()).toEqual(
      ['文字列の配列でない', '100 件を超えている'].sort(),
    )
  })

  it('すべての固定文に、画面の文言がある(空でない)', () => {
    for (const table of [
      ROOT_DETAIL_MESSAGES,
      PATTERN_ROW_DETAIL_MESSAGES,
      PATTERN_LIST_DETAIL_MESSAGES,
    ]) {
      for (const message of Object.values(table)) expect(message.length).toBeGreaterThan(0)
    }
  })
})

describe('invalid_request(Admin API の検証。reason → 画面の文言)', () => {
  function reasonFailure(field: string, reason: string) {
    return failureOf(apiError('invalid_request', { details: { errors: [{ field, reason }] } }))
      .failure
  }

  it.each([
    ['source_id', 'required', 'sourceId', '識別子を入力してください'],
    [
      'source_id',
      'format',
      'sourceId',
      '半角英数字で始まり、半角英数字と . _ - だけで入力してください',
    ],
    ['source_id', 'type', 'sourceId', '識別子の形式が正しくありません'],
    ['connector_type', 'unsupported', 'connectorType', 'この種別は選択できません'],
    ['description', 'range', 'description', '1,000 文字以内で入力してください'],
    ['description', 'type', 'description', '説明の形式が正しくありません'],
    ['description', 'format', 'description', '使えない文字が含まれています'],
    ['ttl_days', 'required', 'ttl', 'TTL を入力してください'],
    ['ttl_days', 'range', 'ttl', '1 以上の整数で入力してください'],
    ['ttl_seconds', 'format', 'ttl', '1 以上の整数で入力してください'],
    ['ttl_seconds', 'type', 'ttl', 'TTL の指定が正しくありません'],
    [
      'ratio_threshold_percent',
      'range',
      'ratioThresholdPercent',
      '0 以上 100 未満で入力してください',
    ],
    [
      'ratio_threshold_percent',
      'format',
      'ratioThresholdPercent',
      '小数は第 2 位までで入力してください',
    ],
    [
      'ratio_threshold_percent',
      'required',
      'ratioThresholdPercent',
      '削除の割合しきい値を入力してください',
    ],
    ['min_delete_count', 'range', 'minDeleteCount', '0 以上の整数で入力してください'],
    ['min_delete_count', 'type', 'minDeleteCount', '最小件数の形式が正しくありません'],
    [
      'schedule_cron',
      'format',
      'scheduleCron',
      '5 項目の cron 式で入力してください(例: 0 3 * * *)',
    ],
    ['schedule_cron', 'type', 'scheduleCron', 'cron 式の形式が正しくありません'],
  ] as const)('%s・%s → %s の欄', (field, reason, key, message) => {
    const failure = reasonFailure(field, reason)

    expect(failure.fieldErrors[key]).toBe(message)
    expect(failure.alert).toBeNull()
  })

  it('TTL の exclusive・required は field が ttl_days 固定で返る。モードによらず TTL の欄に出す(S-D5)', () => {
    expect(reasonFailure('ttl_days', 'exclusive').fieldErrors.ttl).toBe(
      'TTL の指定が正しくありません',
    )
    expect(reasonFailure('ttl_days', 'required').fieldErrors.ttl).toBe('TTL を入力してください')
  })

  it('本文の違反は 2 段階で返る: 返ってきた分だけを出す(複数の項目)', () => {
    const { failure } = failureOf(
      apiError('invalid_request', {
        details: {
          errors: [
            { field: 'ttl_days', reason: 'range' },
            { field: 'min_delete_count', reason: 'range' },
          ],
        },
      }),
    )

    expect(failure.fieldErrors).toEqual({
      ttl: '1 以上の整数で入力してください',
      minDeleteCount: '0 以上の整数で入力してください',
    })
  })

  describe('想定外の応答(上部アラート。「想定外の応答です」+診断。値は出さない)', () => {
    it.each([
      ['unknown_field', 'schedule_cron'],
      ['unsupported', 'ttl_days'],
      ['range', 'connector_type'],
    ])('対応できない reason(%s・%s)', (reason, field) => {
      const failure = reasonFailure(field, reason)

      expect(failure.alert).toMatchObject({
        kind: 'unexpected-response',
        title: '想定外の応答です',
        diagnostic: `code: invalid_request / HTTP 400 / 項目: ${field}`,
      })
    })

    it('表にない field(スイッチの項目を含む)', () => {
      const failure = reasonFailure('connector_config.follow_symlinks', 'type')

      expect(failure.alert?.kind).toBe('unexpected-response')
      expect(failure.alert?.diagnostic).toBe(
        'code: invalid_request / HTTP 400 / 項目: connector_config.follow_symlinks',
      )
    })

    it('項目名が安全な形でなければ、診断に出さない(サーバーの文字列をそのまま画面に出さない)', () => {
      const failure = reasonFailure('<script>alert(1)</script>', 'unknown_field')

      expect(failure.alert?.diagnostic).toBe('code: invalid_request / HTTP 400')
    })

    it('connector_config.root の config_invalid 以外の reason', () => {
      const failure = reasonFailure('connector_config.root', 'required')

      expect(failure.alert?.kind).toBe('unexpected-response')
    })

    it.each([
      ['details がない(本文が JSON として読めない・Content-Type 違い・1 MiB 超。S-E4)', undefined],
      ['errors がない', { other: 1 }],
      ['errors が空', { errors: [] }],
    ])('invalid_request で %s', (_name, details) => {
      const { failure } = failureOf(
        apiError('invalid_request', details === undefined ? {} : { details }),
      )

      expect(failure.alert).toMatchObject({
        kind: 'unexpected-response',
        diagnostic: 'code: invalid_request / HTTP 400',
      })
      expect(failure.fieldErrors).toEqual({})
    })
  })
})

describe('409 source_already_exists(S3)', () => {
  it('識別子の項目の下に出す', () => {
    const { failure } = failureOf(
      apiError('source_already_exists', { status: 409, details: { status: 'active' } }),
    )

    expect(failure.fieldErrors.sourceId).toBe(
      'この識別子は既に登録されています。別の識別子を入力してください',
    )
    expect(failure.alert).toBeNull()
  })

  it('details.status=deleting なら、削除中のデータソースと同じ識別子である補足を添える', () => {
    const { failure } = failureOf(
      apiError('source_already_exists', { status: 409, details: { status: 'deleting' } }),
    )

    expect(failure.fieldErrors.sourceId).toContain('削除中のデータソースと同じ識別子です')
  })

  it('status が分からない(null・なし)ときは、同じ文言のまま', () => {
    for (const details of [{ status: null }, undefined]) {
      const { failure } = failureOf(
        apiError('source_already_exists', { status: 409, ...(details && { details }) }),
      )

      expect(failure.fieldErrors.sourceId).not.toContain('削除中')
    }
  })
})

describe('S4 の保存の失敗', () => {
  it('409 source_deleting: 編集不可(削除中)に切り替える。入力は残す(アラートも項目別も出さない)', () => {
    const { failure } = failureOf(apiError('source_deleting', { status: 409 }), 'edit')

    expect(failure).toEqual({ fieldErrors: {}, alert: null, deleting: true })
  })

  it('404 source_config_not_found: 上部アラート(一覧へ戻る導線)。入力は残す', () => {
    const { failure } = failureOf(apiError('source_config_not_found', { status: 404 }), 'edit')

    expect(failure.alert).toMatchObject({
      kind: 'not-found',
      variant: 'error',
      title: 'データソースが見つかりません',
      actions: ['back-to-list'],
    })
    expect(failure.deleting).toBe(false)
  })

  it('S3 では 404 source_config_not_found は想定外のエラー', () => {
    const { failure } = failureOf(apiError('source_config_not_found', { status: 404 }), 'create')

    expect(failure.alert?.kind).toBe('unexpected-error')
  })
})

describe('接続エラー・結果不明(E 6.3・6.5)', () => {
  it('503 crawler_unreachable: 入力内容は残り、時間をおいてもう一度保存する旨。「もう一度保存」ボタンは出さない', () => {
    const { failure } = failureOf(
      apiError('crawler_unreachable', { status: 503, retryable: true }),
      'edit',
    )

    expect(failure.alert).toMatchObject({
      kind: 'unreachable',
      variant: 'error',
      title: '設定を保存できませんでした',
      actions: [],
    })
    expect(failure.alert?.paragraphs[0]).toContain('Crawler に接続できません')
    expect(failure.alert?.paragraphs[0]).toContain('入力内容はそのままです')
  })

  it('503 crawler_unavailable: Store 層の一時的な障害', () => {
    const { failure } = failureOf(apiError('crawler_unavailable', { status: 503, retryable: true }))

    expect(failure.alert).toMatchObject({
      kind: 'store-unavailable',
      variant: 'error',
      actions: [],
    })
    expect(failure.alert?.paragraphs[0]).toContain('一時的な障害')
  })

  it.each([
    ['504 crawler_response_lost', apiError('crawler_response_lost', { status: 504 })],
    ['Nginx の HTML の 502', { kind: 'invalid_response', status: 502 } as const],
    ['Nginx の HTML の 504', { kind: 'invalid_response', status: 504 } as const],
    ['status のない invalid_response', { kind: 'invalid_response' } as const],
    ['タイムアウト', { kind: 'timeout' } as const],
    ['通信断', { kind: 'network' } as const],
  ])('結果不明(%s): 確認ともう一度保存の両方を出す(保存系は再送が安全)', (_name, error) => {
    const { failure } = failureOf(error, 'edit')

    expect(failure.alert).toMatchObject({
      kind: 'outcome-unknown',
      variant: 'warning',
      title: '操作が実行されたか確認できません',
      actions: ['check-detail', 'resend'],
    })
    expect(failure.fieldErrors).toEqual({})
    expect(failure.deleting).toBe(false)
  })

  it('結果不明は、項目別のエラー・削除中の判定より優先する(実行されたか分からない)', () => {
    const { failure } = failureOf({ kind: 'network' }, 'create')

    expect(failure.alert?.kind).toBe('outcome-unknown')
  })

  it.each([
    ['502 crawler_error', apiError('crawler_error', { status: 502 })],
    ['500 internal_error', apiError('internal_error', { status: 500 })],
    ['404 not_found', apiError('not_found', { status: 404 })],
    ['未知の code', apiError('something_new', { status: 418 })],
  ])(
    '想定外のエラー(%s): 一般的な文言+診断(code と HTTP ステータス)。再試行は出さない',
    (_name, error) => {
      const { failure } = failureOf(error)

      expect(failure.alert).toMatchObject({
        kind: 'unexpected-error',
        variant: 'error',
        actions: [],
      })
      expect(failure.alert?.diagnostic).toMatch(/^code: .+ \/ HTTP \d+$/)
    },
  )
})

describe('web の config_invalid(sources v0.4 2.3.4。固定文は Web Connector 設計 3.2)', () => {
  const webFailureOf = (field: string, detail: string) => {
    const description = describeError(configInvalid([{ field, detail }]), {
      operation: 'registerSource',
    })
    return describeSaveFailure(description, { mode: 'create', connectorType: 'web' })
  }

  const LONG = 'URL が長すぎます(2,048 バイト以内。日本語などは符号化されると長くなります)'
  const NOT_HTTP = 'http:// または https:// で始まる URL で入力してください'
  const FORM =
    'URL の形式が正しくありません。例: https://wiki.example/docs/(ホストは半角英数字で入力してください。日本語ドメインは使えません)'
  const USERINFO = 'ユーザー名・パスワード(user:pass@)は使えません。認証が必要なサイトは対象外です'
  const FRAGMENT = '「#」以降(フラグメント)は使えません'
  const QUERY = '「?」以降(クエリ)は指定できません。URL の先頭部分(パスまで)を入力してください'
  const SECRET =
    'URL に認証値(token・password・signature・api_key など)が含まれています。認証値を除いた URL を指定してください。認証が必要なサイトは対象外です'
  const SESSION =
    'URL にセッション ID(jsessionid・phpsessid・sid など)が含まれています。セッション ID を除いた URL を指定してください'
  const UNCONNECTABLE =
    '接続できないアドレスです。localhost・ループバック・リンクローカルなど、固定で拒否しているアドレスは指定できません'
  const DUPLICATE =
    '他の行と同じ URL です(スキーム・ホストの大文字小文字・既定のポートなどをそろえたあとで一致します)'
  const OUT_OF_SCOPE =
    'この起点は、巡回する範囲の外にあります。「巡回する範囲」・「除外する URL」の設定と、対象外の拡張子(画像・動画・圧縮ファイルなど)を確認してください'

  const URL_COMMON: [string, string][] = [
    ['2048 バイトを超えている', LONG],
    ['URL の形式でない', FORM],
    ['http または https でない', NOT_HTTP],
    ['ユーザー情報を含む', USERINFO],
    ['フラグメントを含む', FRAGMENT],
    ['秘密情報を含みうるパラメータを含む', SECRET],
    ['セッション ID を含む', SESSION],
  ]
  const ROW_CASES = {
    startUrls: [
      ...URL_COMMON,
      ['接続できないホスト', UNCONNECTABLE],
      ['重複している', DUPLICATE],
      ['範囲の外にある', OUT_OF_SCOPE],
    ],
    includePrefixes: [
      ...URL_COMMON,
      ['クエリを含む', QUERY],
      ['接続できないホスト', UNCONNECTABLE],
    ],
    excludePrefixes: [...URL_COMMON, ['クエリを含む', QUERY]],
    loginUrlPrefixes: [...URL_COMMON, ['クエリを含む', QUERY]],
  } as const
  const API_NAMES = {
    startUrls: 'start_urls',
    includePrefixes: 'include_prefixes',
    excludePrefixes: 'exclude_prefixes',
    loginUrlPrefixes: 'login_url_prefixes',
  } as const

  for (const [list, cases] of Object.entries(ROW_CASES)) {
    const key = list as keyof typeof API_NAMES
    it.each(cases.map(([detail, message]) => [detail, message]))(
      `${API_NAMES[key]} の行: %s`,
      (detail, message) => {
        const failure = webFailureOf(`connector_config.${API_NAMES[key]}[2]`, detail as string)

        expect(failure.fieldErrors).toEqual({ [key]: { rows: { 2: message } } })
        expect(failure.alert).toBeNull()
      },
    )
  }

  it.each([
    ['start_urls', '空の配列', 'startUrls', '起点の URL を 1 件以上入力してください'],
    ['start_urls', '20 件を超えている', 'startUrls', '起点の URL は 20 件までです'],
    ['include_prefixes', '50 件を超えている', 'includePrefixes', '巡回する範囲は 50 件までです'],
    ['exclude_prefixes', '100 件を超えている', 'excludePrefixes', '除外する URL は 100 件までです'],
    [
      'login_url_prefixes',
      '20 件を超えている',
      'loginUrlPrefixes',
      'ログイン画面の URL は 20 件までです',
    ],
  ])('%s の一覧: %s', (name, detail, key, message) => {
    const failure = webFailureOf(`connector_config.${name}`, detail)

    expect(failure.fieldErrors).toEqual({ [key]: { rows: {}, list: message } })
    expect(failure.alert).toBeNull()
  })

  it.each([
    ['request_interval_seconds', '数値でない', 'requestIntervalSeconds', '数値で入力してください'],
    [
      'request_interval_seconds',
      '範囲外',
      'requestIntervalSeconds',
      '0.5 以上 60 以下で入力してください',
    ],
    ['max_pages', '整数でない', 'maxPages', '整数で入力してください'],
    ['max_pages', '範囲外', 'maxPages', '1 以上 100,000 以下で入力してください'],
  ])('%s: %s', (name, detail, key, message) => {
    const failure = webFailureOf(`connector_config.${name}`, detail)

    expect(failure.fieldErrors).toEqual({ [key]: message })
    expect(failure.alert).toBeNull()
  })

  // 画面の操作では起きない型の違反は、項目に出さず「想定外の応答です」
  it.each([
    ['connector_config.obey_robots', '真偽値でない'],
    ['connector_config.start_urls[0]', '文字列でない'],
    ['connector_config.include_prefixes', '文字列の配列でない'],
    ['connector_config', 'オブジェクトでない'],
    ['connector_config', '未知の項目がある'],
    ['connector_config.start_urls', '必須の項目がない'],
  ])('%s の「%s」は想定外の応答', (field, detail) => {
    const failure = webFailureOf(field, detail)

    expect(failure.fieldErrors).toEqual({})
    expect(failure.alert?.kind).toBe('unexpected-response')
  })

  it.each([
    ['connector_config.start_urls[0]', '新しい固定文'],
    ['connector_config', '新しい固定文'],
  ])('%s の照合できない固定文は、上部に Crawler の固定文を出す', (field, detail) => {
    const failure = webFailureOf(field, detail)

    expect(failure.fieldErrors).toEqual({})
    expect(failure.alert?.kind).toBe('config-message')
    expect(failure.alert?.paragraphs).toContain('crawler fixed message')
  })
})

describe('visibleServerErrors(web。取得設定のエラーは、送った種別を選んでいる間だけ)', () => {
  const snapshot: SourceFormValues = {
    ...emptySourceFormValues(),
    sourceId: 'demo',
    connectorType: 'web',
    connectorConfigs: withWebConfig({ startUrls: ['https://a.example/'], maxPages: '10' }),
  }
  const errors = {
    sourceId: 'dup',
    startUrls: { rows: { 0: 'row error' } },
    maxPages: 'max error',
  }

  it('値が変わっていなければ出し、編集した項目のエラーは消す', () => {
    expect(visibleServerErrors(errors, snapshot, snapshot)).toEqual(errors)
    expect(
      visibleServerErrors(errors, snapshot, {
        ...snapshot,
        connectorConfigs: withWebConfig({ startUrls: ['https://b.example/'], maxPages: '10' }),
      }),
    ).toEqual({ sourceId: 'dup', maxPages: 'max error' })
  })

  it('起点の「範囲の外にある」は、巡回する範囲・除外する URL を編集したら消す。ほかの起点のエラーは残す', () => {
    const failed = configInvalid([
      { field: 'connector_config.start_urls[0]', detail: '範囲の外にある' },
    ])
    const outOfScope = describeSaveFailure(describeError(failed, { operation: 'registerSource' }), {
      mode: 'create',
      connectorType: 'web',
    }).fieldErrors
    const current = (patch: Parameters<typeof withWebConfig>[0]): SourceFormValues => ({
      ...snapshot,
      connectorConfigs: withWebConfig({
        startUrls: ['https://a.example/'],
        maxPages: '10',
        ...patch,
      }),
    })

    expect(visibleServerErrors(outOfScope, snapshot, current({}))).toEqual(outOfScope)
    for (const patch of [
      { includePrefixes: ['https://a.example/'] },
      { excludePrefixes: ['https://a.example/private/'] },
    ]) {
      expect(visibleServerErrors(outOfScope, snapshot, current(patch))).toEqual({})
      expect(visibleServerErrors(errors, snapshot, current(patch))).toEqual(errors)
    }
  })

  it('種別を切り替えている間は、取得設定のエラーを出さない', () => {
    expect(
      visibleServerErrors(errors, snapshot, { ...snapshot, connectorType: 'file_system' }),
    ).toEqual({ sourceId: 'dup' })
  })
})

describe('visibleServerErrors(サーバーのエラーは、その項目が編集されたら消す。E 7.1)', () => {
  const snapshot: SourceFormValues = {
    ...emptySourceFormValues(),
    sourceId: 'demo',
    ttlValue: '0',
    connectorConfigs: withFileSystemConfig({ root: '/a', includePatterns: ['a', 'b', 'c'] }),
  }
  const errors = {
    sourceId: 'dup',
    ttl: 'ttl error',
    root: 'root error',
    includePatterns: { list: 'list error', rows: { 1: 'row error' } },
  }

  it('値が変わっていなければ、すべて出す', () => {
    expect(visibleServerErrors(errors, snapshot, snapshot)).toEqual(errors)
  })

  it('編集した項目のエラーだけ消える', () => {
    const current = { ...snapshot, sourceId: 'demo2' }

    const visible = visibleServerErrors(errors, snapshot, current)

    expect(visible.sourceId).toBeUndefined()
    expect(visible.ttl).toBe('ttl error')
    expect(visible.root).toBe('root error')
  })

  it('説明のエラーは、説明を編集したら消える。元に戻せば再び出る', () => {
    const withDescription = { ...errors, description: 'description error' }

    expect(visibleServerErrors(withDescription, snapshot, snapshot).description).toBe(
      'description error',
    )
    expect(
      visibleServerErrors(withDescription, snapshot, { ...snapshot, description: 'あ' })
        .description,
    ).toBeUndefined()
  })

  it('TTL は値とモードのどちらを変えても消える', () => {
    expect(
      visibleServerErrors(errors, snapshot, { ...snapshot, ttlValue: '1' }).ttl,
    ).toBeUndefined()
    expect(
      visibleServerErrors(errors, snapshot, { ...snapshot, ttlMode: 'seconds' }).ttl,
    ).toBeUndefined()
  })

  it('パターンの行は、その行を編集したときだけ消える(ほかの行・一覧のエラーは残る)', () => {
    const current: SourceFormValues = {
      ...snapshot,
      connectorConfigs: withFileSystemConfig({ root: '/a', includePatterns: ['a', 'B', 'c'] }),
    }

    const visible = visibleServerErrors(errors, snapshot, current)

    expect(visible.includePatterns).toEqual({ list: 'list error', rows: {} })
  })

  it('行を足した・消した(件数が変わった)ら、添字がずれるので、その一覧のエラーはすべて消える', () => {
    const added: SourceFormValues = {
      ...snapshot,
      connectorConfigs: withFileSystemConfig({ root: '/a', includePatterns: ['a', 'b', 'c', ''] }),
    }
    const removed: SourceFormValues = {
      ...snapshot,
      connectorConfigs: withFileSystemConfig({ root: '/a', includePatterns: ['a', 'c'] }),
    }

    expect(visibleServerErrors(errors, snapshot, added).includePatterns).toBeUndefined()
    expect(visibleServerErrors(errors, snapshot, removed).includePatterns).toBeUndefined()
  })

  it('元の値に戻せば、再び出る(導出なので)', () => {
    const edited = { ...snapshot, sourceId: 'x' }

    expect(visibleServerErrors(errors, snapshot, edited).sourceId).toBeUndefined()
    expect(visibleServerErrors(errors, snapshot, { ...edited, sourceId: 'demo' }).sourceId).toBe(
      'dup',
    )
  })
})
