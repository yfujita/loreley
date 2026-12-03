// リクエスト送信フォームのモデル(opensearch 2.2・2.3・E 7.8): パスの確認・送信値の組み立て・400 の写像。
import { describe, expect, it } from 'vitest'

import {
  INITIAL_REQUEST_FORM,
  keepUnchangedFieldErrors,
  mapServerErrors,
  REQUEST_ERROR_MESSAGES,
  REQUEST_METHODS,
  toRequestBody,
  toSummaryItems,
  validateRequestForm,
  type RequestFormValues,
} from './requestForm'

function form(overrides: Partial<RequestFormValues> = {}): RequestFormValues {
  return { ...INITIAL_REQUEST_FORM, path: '/_cluster/health', ...overrides }
}

describe('メソッドの選択肢', () => {
  it('GET・HEAD の 2 つだけ(それ以外は画面で選べない)', () => {
    expect(REQUEST_METHODS).toEqual(['GET', 'HEAD'])
    expect(INITIAL_REQUEST_FORM).toEqual({ method: 'GET', path: '', body: '' })
  })
})

describe('validateRequestForm: パスの確認(サーバーの規則と同じ)', () => {
  it.each(['/', '/_cluster/health', '/_cat/indices?v', '/_search?q=a:b', '/a b', '/日本語'])(
    '%s は通る',
    (path) => {
      expect(validateRequestForm(form({ path }))).toEqual({})
    },
  )

  it('空・空白だけは「パスを入力してください」', () => {
    for (const path of ['', '   ', '\n\t ']) {
      expect(validateRequestForm(form({ path }))).toEqual({
        path: REQUEST_ERROR_MESSAGES.pathRequired,
      })
    }
  })

  it.each([
    ['/ で始まらない', '_cluster/health'],
    ['// で始まる(ホストの差し替えに使えてしまう形)', '//example.com/x'],
    ['スキームつき', 'http://example.com/'],
    ['途中に改行', '/a\nb'],
    ['途中に CR', '/a\rb'],
    ['途中にタブ', '/a\tb'],
    ['NUL', '/a\u0000b'],
    ['DEL(U+007F)', '/a\u007fb'],
    ['U+001F', '/a\u001fb'],
  ])('%s は「「/」から始めて入力してください」', (_title, path) => {
    expect(validateRequestForm(form({ path }))).toEqual({
      path: REQUEST_ERROR_MESSAGES.pathFormat,
    })
  })

  it('前後の空白は除いてから確認する(前後の改行・空白だけなら通る)', () => {
    expect(validateRequestForm(form({ path: '  /_cat/health \n' }))).toEqual({})
    expect(validateRequestForm(form({ path: ' //x' }))).toEqual({
      path: REQUEST_ERROR_MESSAGES.pathFormat,
    })
  })

  it('本文・メソッドは確認しない(本文が JSON でなくても、大きくても通す。サーバーを正とする)', () => {
    expect(validateRequestForm(form({ body: '{ not json' }))).toEqual({})
    expect(validateRequestForm(form({ method: 'HEAD', body: 'x'.repeat(2_000_000) }))).toEqual({})
  })
})

describe('toRequestBody: 送信値', () => {
  it('GET で本文あり: 入力した文字列をそのまま送る(整形・前後の空白の除去をしない。NDJSON も同じ)', () => {
    const body = '  {"query":{"match_all":{}}}\n{"x":1}\n  '

    expect(toRequestBody(form({ body }))).toEqual({
      method: 'GET',
      path: '/_cluster/health',
      body,
    })
  })

  it('HEAD は本文を送らない(欄の入力済みの値は残っていても null)', () => {
    expect(toRequestBody(form({ method: 'HEAD', body: '{"a":1}' }))).toEqual({
      method: 'HEAD',
      path: '/_cluster/health',
      body: null,
    })
  })

  it('空・空白だけ・改行だけの本文は null(本文なし)', () => {
    for (const body of ['', '   ', '\n\n', ' \t\r\n']) {
      expect(toRequestBody(form({ body })).body, JSON.stringify(body)).toBeNull()
    }
  })

  it('パスの前後の空白は除く。中の空白は変えない', () => {
    expect(toRequestBody(form({ path: '  /_cat/indices?v \n' })).path).toBe('/_cat/indices?v')
    expect(toRequestBody(form({ path: '/a b' })).path).toBe('/a b')
  })

  it('3 項目を常に明示する(body は省略せず null)', () => {
    expect(Object.keys(toRequestBody(form()))).toEqual(['method', 'path', 'body'])
  })
})

describe('mapServerErrors: 400 の field・reason → 入力欄・文言(画面の確認と同じ文言)', () => {
  it.each([
    ['path', 'required', REQUEST_ERROR_MESSAGES.pathRequired],
    ['path', 'format', REQUEST_ERROR_MESSAGES.pathFormat],
    ['path', 'type', REQUEST_ERROR_MESSAGES.pathFormat],
    ['body', 'exclusive', REQUEST_ERROR_MESSAGES.bodyExclusive],
    ['method', 'unsupported', REQUEST_ERROR_MESSAGES.methodUnsupported],
    ['method', 'required', REQUEST_ERROR_MESSAGES.methodUnsupported],
    ['method', 'type', REQUEST_ERROR_MESSAGES.methodUnsupported],
  ] as const)('%s の %s', (field, reason, message) => {
    expect(mapServerErrors([{ field, reason, detail: null }])).toEqual({ [field]: message })
  })

  it('表にない reason は、その欄に「この項目の内容を確認してください」', () => {
    expect(mapServerErrors([{ field: 'path', reason: 'range', detail: null }])).toEqual({
      path: REQUEST_ERROR_MESSAGES.unknownReason,
    })
    // 本文の型違いも同じ(区別せず本文欄に写す)
    expect(mapServerErrors([{ field: 'body', reason: 'type', detail: null }])).toEqual({
      body: REQUEST_ERROR_MESSAGES.unknownReason,
    })
  })

  it('errors が空・未知の項目だけのときは、要約だけに出す文(リクエスト全体の 1 MiB 超など)', () => {
    expect(mapServerErrors([])).toEqual({ form: REQUEST_ERROR_MESSAGES.wholeRequest })
    expect(mapServerErrors([{ field: 'unknown', reason: 'unknown_field', detail: null }])).toEqual({
      form: REQUEST_ERROR_MESSAGES.wholeRequest,
    })
    expect(REQUEST_ERROR_MESSAGES.wholeRequest).toBe(
      'リクエストの内容が正しくありません。リクエスト全体(JSON に包んだ大きさ)が 1 MiB 以内か確認してください',
    )
  })

  it('複数の項目を同時に写す。同じ項目に複数あれば最初の 1 件', () => {
    expect(
      mapServerErrors([
        { field: 'path', reason: 'format', detail: null },
        { field: 'body', reason: 'exclusive', detail: null },
        { field: 'path', reason: 'required', detail: null },
      ]),
    ).toEqual({
      path: REQUEST_ERROR_MESSAGES.pathFormat,
      body: REQUEST_ERROR_MESSAGES.bodyExclusive,
    })
  })

  it('未知の項目が混ざっても、分かる項目があればその欄に出す', () => {
    expect(
      mapServerErrors([
        { field: 'foo', reason: 'unknown_field', detail: null },
        { field: 'path', reason: 'required', detail: null },
      ]),
    ).toEqual({ path: REQUEST_ERROR_MESSAGES.pathRequired })
  })
})

describe('toSummaryItems: エラー要約の並び', () => {
  it('フォームの順(メソッド → パス → 本文)。項目はラベルつき、項目に紐づかないエラーは最後でラベルなし', () => {
    const items = toSummaryItems({
      body: 'B',
      form: 'F',
      method: 'M',
      path: 'P',
    })

    expect(items).toEqual([
      { field: 'method', message: 'メソッド: M' },
      { field: 'path', message: 'パス: P' },
      { field: 'body', message: 'リクエスト本文: B' },
      { field: null, message: 'F' },
    ])
  })

  it('エラーなしは空', () => {
    expect(toSummaryItems({})).toEqual([])
  })
})

describe('keepUnchangedFieldErrors: 実行中に書き換えた項目のサーバーエラーは捨てる', () => {
  const sent = form({ method: 'GET', path: '/a', body: '{"x":1}' })
  const allErrors = { method: 'M', path: 'P', body: 'B', form: 'F' }

  it('何も変えていなければ、すべて残す', () => {
    expect(keepUnchangedFieldErrors(allErrors, sent, { ...sent })).toEqual(allErrors)
  })

  it('パスを変えたら、パスのエラーだけ捨てる(本文・メソッドは残る)', () => {
    expect(keepUnchangedFieldErrors(allErrors, sent, { ...sent, path: '/b' })).toEqual({
      method: 'M',
      body: 'B',
      form: 'F',
    })
  })

  it('本文を変えたら、本文のエラーだけ捨てる', () => {
    expect(keepUnchangedFieldErrors(allErrors, sent, { ...sent, body: '{}' })).toEqual({
      method: 'M',
      path: 'P',
      form: 'F',
    })
  })

  it('メソッドを変えたら、メソッドと本文のエラーを捨てる(HEAD+本文の exclusive は、メソッドを直せば解消する)', () => {
    expect(keepUnchangedFieldErrors(allErrors, sent, { ...sent, method: 'HEAD' })).toEqual({
      path: 'P',
      form: 'F',
    })
  })

  it('項目に紐づかないエラー(form)は、何を変えても残す', () => {
    const changedAll = { method: 'HEAD', path: '/z', body: 'z' } as const
    expect(keepUnchangedFieldErrors({ form: 'F' }, sent, changedAll)).toEqual({ form: 'F' })
    expect(keepUnchangedFieldErrors(allErrors, sent, changedAll)).toEqual({ form: 'F' })
  })

  it('比べるのは入力した値そのまま(前後の空白の違いも変更とみなす。送信時に正規化した値ではない)', () => {
    expect(
      keepUnchangedFieldErrors({ path: 'P' }, form({ path: '/a' }), form({ path: '/a ' })),
    ).toEqual({})
  })
})
