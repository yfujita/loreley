// S4 データソース編集(AF-1): 取得できなければフォームを出さない・取得結果で 1 度だけ初期化・ID が変わったら作り直す・
// 全置換の本文・保存の失敗で入力を失わない(編集用クエリを取り直さない)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import { keys } from '@/admin/queries/keys'
import { useSnackbar } from '@/shared/ui/useSnackbar'

import {
  apiErrorResponse,
  fieldErrorsResponse,
  jsonResponse,
  networkErrorResponse,
} from '../../../../../tests/support/admin/apiErrors'
import { useFetchStub } from '../../../../../tests/support/admin/fetchStub'
import { meta } from '../../../../../tests/support/admin/fixtures/meta'
import {
  FILE_SYSTEM_CONFIG,
  savedSettings,
  sourceDetail,
  sourceDetails,
  WEB_CONFIG,
} from '../../../../../tests/support/admin/fixtures/sources'
import { fill, mountSourceFormPage } from '../../../../../tests/support/admin/sourceFormPages'

const stub = useFetchStub()
const GET_A = 'GET /sources/source-a'
const PUT_A = 'PUT /sources/source-a'

const detailA = () => sourceDetail({ source_id: 'source-a' })
const detailB = () =>
  sourceDetail({
    source_id: 'source-b',
    description: 'b の説明',
    schedule_cron: null,
    ttl_days: 7,
    ttl_seconds: 604_800,
    ratio_threshold_percent: 5,
    min_delete_count: 2,
    connector_config: { ...FILE_SYSTEM_CONFIG, root: '/data/b' },
  })

async function openEdit(
  detail: ReturnType<typeof detailA> | ReturnType<typeof apiErrorResponse> = detailA(),
  extra: Parameters<typeof stub.routes>[0] = {},
) {
  stub.routes({
    'GET /meta': jsonResponse(meta.normal()),
    [GET_A]: 'kind' in detail ? detail : jsonResponse(detail),
    ...extra,
  })
  const mounted = await mountSourceFormPage('/sources/source-a/edit')
  await flushPromises()
  return mounted
}

type Mounted = Awaited<ReturnType<typeof openEdit>>
const value = (mounted: Mounted, id: string) =>
  (mounted.wrapper.get(`#${id}`).element as HTMLInputElement).value
const save = (mounted: Mounted) =>
  mounted.wrapper.get('[data-testid="source-form-submit"]').trigger('click')
const puts = () => stub.requests.filter((request) => request.method === 'PUT')
const gets = (path: string) =>
  stub.requests.filter((request) => request.method === 'GET' && request.pathname.endsWith(path))

describe('S4 編集: 現在の設定の取得', () => {
  it('取得した設定でフォームを初期化する(見出し・識別子と種別は読み取り専用・反映の注意)', async () => {
    const mounted = await openEdit()

    expect(mounted.wrapper.get('h1').text()).toBe('データソースを編集source-a')
    expect(value(mounted, 'source-form-source-id')).toBe('source-a')
    expect(mounted.wrapper.get('#source-form-source-id').attributes('readonly')).toBeDefined()
    expect(mounted.wrapper.get('#source-form-connector-type').attributes('readonly')).toBeDefined()
    expect(value(mounted, 'source-form-root')).toBe('/data/handbook')
    expect(value(mounted, 'source-form-schedule-cron')).toBe('0 3 * * *')
    expect(value(mounted, 'source-form-ttl')).toBe('30')
    expect(value(mounted, 'source-form-ratio-threshold')).toBe('20')
    expect(value(mounted, 'source-form-min-delete-count')).toBe('10')
    expect(mounted.wrapper.get('[data-testid="s4-state-reflection-note"]').text()).toContain(
      '保存した設定は、次に開始するジョブから使われます',
    )
  })

  it.each([
    ['503 unavailable', apiErrorResponse(503, 'unavailable', { retryable: true })],
    ['通信断', networkErrorResponse()],
  ])(
    '取得に失敗(%s): フォームを出さず、エラーブロック+再試行。再試行で成功したらフォームを出す',
    async (_name, response) => {
      const mounted = await openEdit(response as never)

      expect(mounted.wrapper.find('form').exists()).toBe(false)
      expect(mounted.wrapper.find('input').exists()).toBe(false)
      const block = mounted.wrapper.get('[data-testid="s4-state-error"]')
      expect(block.text()).toContain('現在の設定を取得できません')

      stub.routes({ 'GET /meta': jsonResponse(meta.normal()), [GET_A]: jsonResponse(detailA()) })
      await mounted.wrapper.get('[data-testid="s4-state-error"] button').trigger('click')
      await flushPromises()

      expect(mounted.wrapper.find('form').exists()).toBe(true)
      expect(value(mounted, 'source-form-root')).toBe('/data/handbook')
    },
  )

  it('404: 「見つかりません」でフォームを出さない', async () => {
    const mounted = await openEdit(apiErrorResponse(404, 'source_config_not_found') as never)

    expect(mounted.wrapper.find('form').exists()).toBe(false)
    expect(mounted.wrapper.get('[data-testid="s4-state-notfound"]').text()).toContain(
      'データソースが見つかりません',
    )
  })

  it('読み込み中: フォームを出さない(スケルトン)', async () => {
    stub.routes({ 'GET /meta': jsonResponse(meta.normal()), [GET_A]: { kind: 'hang' } })
    const mounted = await mountSourceFormPage('/sources/source-a/edit')
    await flushPromises()

    expect(mounted.wrapper.find('form').exists()).toBe(false)
    expect(mounted.wrapper.find('[data-testid="s4-state-loading"]').exists()).toBe(true)
  })

  it('取得設定が読めない: フォームを出さず、再試行も出さない(Crawler の API で直す旨)', async () => {
    const mounted = await openEdit(sourceDetails.malformedConnectorConfig())

    expect(mounted.wrapper.find('form').exists()).toBe(false)
    const block = mounted.wrapper.get('[data-testid="s4-state-error"]')
    expect(block.text()).toContain('画面から編集できません')
    expect(block.text()).toContain('Crawler の API')
    expect(block.find('button').exists()).toBe(false)
  })

  it('パス ID が不正(`.` だけ): 取得せず「見つかりません」', async () => {
    stub.routes({ 'GET /meta': jsonResponse(meta.normal()) })
    const mounted = await mountSourceFormPage('/sources/%2E/edit')
    await flushPromises()

    expect(mounted.wrapper.find('form').exists()).toBe(false)
    expect(mounted.wrapper.find('[data-testid="s4-state-notfound"]').exists()).toBe(true)
    expect(gets('/sources/%2E')).toHaveLength(0)
  })
})

describe('S4 編集: 読めない値・丸め・TTL のモード・初期の開閉', () => {
  it('読めない項目は空欄・必須にして、上部に警告を出す。読めた項目はそのまま', async () => {
    const mounted = await openEdit(sourceDetails.malformedSettings())

    const warning = mounted.wrapper.get('[data-testid="source-form-unreadable"]')
    expect(warning.text()).toContain('保存されている値を読めない項目があります')
    expect(warning.text()).toContain('TTL・最小件数')
    expect(value(mounted, 'source-form-ttl')).toBe('')
    expect(value(mounted, 'source-form-min-delete-count')).toBe('')
    expect(value(mounted, 'source-form-ratio-threshold')).toBe('20')

    // 空欄のままでは保存できない(既定値を補わない)
    await save(mounted)
    await flushPromises()
    expect(puts()).toHaveLength(0)
    expect(mounted.wrapper.get('[data-testid="s4-error-summary"]').text()).toContain('(2 件)')
  })

  it('小数第 3 位以下のしきい値: 丸めた値を入れ、元の値・丸めた値の注意を出す', async () => {
    const mounted = await openEdit(sourceDetails.thresholdWithManyDecimals())

    expect(value(mounted, 'source-form-ratio-threshold')).toBe('12.35')
    const notice = mounted.wrapper.get('[data-testid="source-form-rounded-notice"]')
    expect(notice.text()).toContain('12.345 %')
    expect(notice.text()).toContain('12.35 % に丸めて保存されます')
  })

  describe('読めない cron(E 7.6): cron 式の入力か「手動実行のみにする」の選択まで保存できない', () => {
    const malformedCron = () =>
      sourceDetail({
        source_id: 'source-a',
        schedule_cron: null,
        unavailable: { schedule_cron: 'malformed' },
      })
    const MESSAGE =
      '保存されている cron 式を読めません。cron 式を入力するか、「手動実行のみにする」を選んでください'
    const cronBody = () => (puts()[0]?.bodyJson as { schedule_cron: unknown }).schedule_cron

    it('(1) 選ばないまま他の項目(TTL)だけ直して保存しても、送らない。cron 欄にエラー(要約にも同じ文)', async () => {
      const mounted = await openEdit(malformedCron(), {
        [PUT_A]: jsonResponse(savedSettings.updated()),
      })
      expect(mounted.wrapper.get('[data-testid="source-form-unreadable"]').text()).toContain(
        'cron 式',
      )
      // 初期表示ではエラーを出さない(警告と「手動実行のみにする」で知らせる)
      expect(mounted.wrapper.find('#source-form-schedule-cron-error').exists()).toBe(false)
      await fill(mounted.wrapper, 'source-form-ttl', '31')

      await save(mounted)
      await flushPromises()

      expect(puts()).toHaveLength(0)
      expect(mounted.wrapper.get('#source-form-schedule-cron-error').text()).toBe(MESSAGE)
      expect(
        mounted.wrapper.findAll('[data-testid="s4-error-summary"] li').map((item) => item.text()),
      ).toEqual([MESSAGE])
    })

    it('(2)「手動実行のみにする」を選ぶと、cron は空のまま schedule_cron: null で保存できる。cron 欄にフォーカスが戻る', async () => {
      const mounted = await openEdit(malformedCron(), {
        [PUT_A]: jsonResponse(savedSettings.updated()),
      })

      await mounted.wrapper.get('[data-testid="source-form-cron-manual"]').trigger('click')
      await flushPromises()

      expect(mounted.wrapper.find('[data-testid="source-form-cron-manual"]').exists()).toBe(false)
      expect(
        mounted.wrapper.get('[data-testid="source-form-cron-manual-chosen"]').text(),
      ).toContain('手動実行のみで保存します')
      expect(document.activeElement).toBe(mounted.wrapper.get('#source-form-schedule-cron').element)
      await save(mounted)
      await vi.waitFor(() => expect(puts()).toHaveLength(1))
      expect(cronBody()).toBeNull()
    })

    it('(3) cron 式を入力すれば(選ばなくても)、その値で保存できる', async () => {
      const mounted = await openEdit(malformedCron(), {
        [PUT_A]: jsonResponse(savedSettings.updated()),
      })

      await fill(mounted.wrapper, 'source-form-schedule-cron', '0 5 * * *')
      // 入力があれば「手動実行のみにする」は出さない
      expect(mounted.wrapper.find('[data-testid="source-form-cron-manual"]').exists()).toBe(false)
      await save(mounted)
      await vi.waitFor(() => expect(puts()).toHaveLength(1))

      expect(cronBody()).toBe('0 5 * * *')
    })

    it('入力した cron 式を消して空に戻すと、また選択が必要になる(選んでいなければ)', async () => {
      const mounted = await openEdit(malformedCron(), {
        [PUT_A]: jsonResponse(savedSettings.updated()),
      })
      await fill(mounted.wrapper, 'source-form-schedule-cron', '0 5 * * *')
      await fill(mounted.wrapper, 'source-form-schedule-cron', '')

      await save(mounted)
      await flushPromises()

      expect(puts()).toHaveLength(0)
      expect(mounted.wrapper.find('[data-testid="source-form-cron-manual"]').exists()).toBe(true)
    })

    it('(4) 通常の null の cron(手動のみ)は、従来どおり空欄で保存できる。「手動実行のみにする」は出さない', async () => {
      const mounted = await openEdit(sourceDetail({ source_id: 'source-a', schedule_cron: null }), {
        [PUT_A]: jsonResponse(savedSettings.updated()),
      })

      expect(mounted.wrapper.find('[data-testid="source-form-cron-choice"]').exists()).toBe(false)
      await save(mounted)
      await vi.waitFor(() => expect(puts()).toHaveLength(1))

      expect(cronBody()).toBeNull()
    })
  })

  describe('しきい値の丸めの注意は、入力が丸めた初期値のままのときだけ出す(E 7.7)', () => {
    const notice = (mounted: Mounted) =>
      mounted.wrapper.find('[data-testid="source-form-rounded-notice"]')

    it('12.345 %: 直すと消え、元に戻すと再び出る', async () => {
      const mounted = await openEdit(
        sourceDetail({ source_id: 'source-a', ratio_threshold_percent: 12.345 }),
      )
      expect(notice(mounted).text()).toContain('12.35 % に丸めて保存されます')

      await fill(mounted.wrapper, 'source-form-ratio-threshold', '20')
      expect(notice(mounted).exists()).toBe(false)

      await fill(mounted.wrapper, 'source-form-ratio-threshold', '12.35')
      expect(notice(mounted).exists()).toBe(true)
    })

    it('99.999 %: 丸めると 100 % になり保存できない旨の文。送信は範囲のエラーでブロックされる', async () => {
      const mounted = await openEdit(
        sourceDetail({ source_id: 'source-a', ratio_threshold_percent: 99.999 }),
        {
          [PUT_A]: jsonResponse(savedSettings.updated()),
        },
      )

      expect(value(mounted, 'source-form-ratio-threshold')).toBe('100')
      expect(notice(mounted).text()).toContain('丸めると 100 % になり、保存できません')
      expect(notice(mounted).text()).not.toContain('丸めて保存されます')
      await save(mounted)
      await flushPromises()
      expect(puts()).toHaveLength(0)
      expect(mounted.wrapper.get('#source-form-ratio-threshold-error').text()).toBe(
        '0 以上 100 未満で入力してください',
      )
    })
  })

  it('日で割り切れない TTL は、秒で表示・編集する(注記つき)。送るのは ttl_seconds だけ(ttl_days のキーは省く)', async () => {
    const mounted = await openEdit(
      sourceDetail({ source_id: 'source-a', ttl_seconds: 90_061, ttl_days: null }),
      { [PUT_A]: jsonResponse(savedSettings.updated()) },
    )

    expect(value(mounted, 'source-form-ttl')).toBe('90061')
    expect(mounted.wrapper.get('[data-testid="source-form-ttl-seconds-note"]').text()).toContain(
      '日で割り切れないため、秒で表示しています',
    )
    expect(
      mounted.wrapper.get('#source-form-ttl').element.closest('.source-form__affix')?.textContent,
    ).toContain('秒')

    await save(mounted)
    await vi.waitFor(() => expect(puts()).toHaveLength(1))

    const body = puts()[0]?.bodyJson as Record<string, unknown>
    expect(body.ttl_seconds).toBe(90061)
    expect('ttl_days' in body).toBe(false)
  })

  it('9 桁を超える既存値(FARC-U-13): 丸めず入力欄に入れ、初期表示から専用のエラーを出し、保存できない(要約に出る)', async () => {
    const mounted = await openEdit(
      sourceDetail({
        source_id: 'source-a',
        ttl_days: null,
        ttl_seconds: 12_345_678_901,
        min_delete_count: 1_234_567_890,
      }),
      { [PUT_A]: jsonResponse(savedSettings.updated()) },
    )

    expect(value(mounted, 'source-form-ttl')).toBe('12345678901')
    expect(value(mounted, 'source-form-min-delete-count')).toBe('1234567890')
    const message = '999,999,999 以下の整数で入力してください'
    expect(mounted.wrapper.get('#source-form-ttl-error').text()).toBe(message)
    expect(mounted.wrapper.get('#source-form-min-delete-count-error').text()).toBe(message)
    // 読めた項目には、初期表示でエラーを出さない
    expect(mounted.wrapper.find('#source-form-ratio-threshold-error').exists()).toBe(false)

    await save(mounted)
    await flushPromises()

    expect(puts()).toHaveLength(0)
    expect(
      mounted.wrapper.findAll('[data-testid="s4-error-summary"] li').map((item) => item.text()),
    ).toEqual([message, message])

    // 9 桁以内に直せば保存できる
    await fill(mounted.wrapper, 'source-form-ttl', '999999999')
    await fill(mounted.wrapper, 'source-form-min-delete-count', '10')
    await save(mounted)
    await vi.waitFor(() => expect(puts()).toHaveLength(1))
    expect(puts()[0]?.bodyJson).toMatchObject({ ttl_seconds: 999_999_999, min_delete_count: 10 })
  })

  it('「詳細な取得設定」は、既定と違う値があれば開いて始め、すべて既定なら閉じて始める', async () => {
    const withPatterns = await openEdit(
      sourceDetail({
        source_id: 'source-a',
        connector_config: { ...FILE_SYSTEM_CONFIG, include_patterns: ['docs/**'] },
      }),
    )
    expect(withPatterns.wrapper.get('.v-expansion-panel-title').attributes('aria-expanded')).toBe(
      'true',
    )
    expect(withPatterns.wrapper.get('.v-expansion-panel-title').text()).toContain(
      '追加パターン 1 件',
    )

    const defaults = await openEdit()
    expect(defaults.wrapper.get('.v-expansion-panel-title').attributes('aria-expanded')).toBe(
      'false',
    )
  })
})

describe('S4 編集: 取得した時点で削除中(編集不可)', () => {
  it('入力欄をすべて無効にし、保存ボタンを無効(理由つき)に、削除中のアラートと「詳細へ戻る」を出す。form の submit でも送らない', async () => {
    const mounted = await openEdit(
      sourceDetail({ ...sourceDetails.deleting(), source_id: 'source-a' }),
    )

    expect(mounted.wrapper.get('[data-testid="s4-state-deleting"]').text()).toContain(
      'このデータソースは削除中のため、編集できません',
    )
    for (const id of [
      'source-form-root',
      'source-form-schedule-cron',
      'source-form-ttl',
      'source-form-ratio-threshold',
      'source-form-min-delete-count',
    ]) {
      expect(mounted.wrapper.get(`#${id}`).attributes('disabled')).toBeDefined()
    }
    expect(
      mounted.wrapper.get('[data-testid="source-form-submit"]').attributes('disabled'),
    ).toBeDefined()
    expect(mounted.wrapper.get('#source-form-submit-reason').text()).toContain(
      '削除中のため保存できません',
    )
    expect(mounted.wrapper.get('[data-testid="source-form-cancel"]').text()).toBe('詳細へ戻る')
    // 取得しただけの状態では、フォーカスを奪わない
    expect(document.activeElement).not.toBe(
      mounted.wrapper.get('[data-testid="s4-state-deleting"]').element.parentElement,
    )

    await mounted.wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(puts()).toHaveLength(0)
  })
})

describe('S4 編集: 保存', () => {
  it('EP-04 に全置換の本文を送る: source_id・connector_type を含めず、ttl_days だけ、connector_config は 5 項目。成功で S2 へ移動+スナックバー', async () => {
    const mounted = await openEdit(detailA(), { [PUT_A]: jsonResponse(savedSettings.updated()) })
    await fill(mounted.wrapper, 'source-form-ratio-threshold', '25')

    await save(mounted)
    await vi.waitFor(() =>
      expect(mounted.router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
    )

    expect(puts()).toHaveLength(1)
    expect(puts()[0]).toMatchObject({ pathname: '/api/admin/v1/sources/source-a' })
    expect(puts()[0]?.bodyJson).toEqual({
      // 説明が未設定でも、全置換なので null を明示して送る
      description: null,
      connector_config: {
        root: '/data/handbook',
        include_patterns: [],
        exclude_patterns: [],
        follow_symlinks: false,
        include_hidden: false,
      },
      ttl_days: 30,
      ratio_threshold_percent: 25,
      min_delete_count: 10,
      schedule_cron: '0 3 * * *',
    })
    expect(useSnackbar().message.value?.text).toBe('設定を保存しました')
  })

  it('cron を空にして保存すると null(手動のみ)を送る', async () => {
    const mounted = await openEdit(detailA(), { [PUT_A]: jsonResponse(savedSettings.updated()) })
    await fill(mounted.wrapper, 'source-form-schedule-cron', '')

    await save(mounted)
    await vi.waitFor(() => expect(puts()).toHaveLength(1))

    expect((puts()[0]?.bodyJson as { schedule_cron: unknown }).schedule_cron).toBeNull()
  })

  it('二重送信を防ぐ: 押し直しても 1 回だけ', async () => {
    const mounted = await openEdit(detailA(), {
      [PUT_A]: async () => {
        await new Promise((resolve) => setTimeout(resolve, 30))
        return jsonResponse(savedSettings.updated())
      },
    })

    await save(mounted)
    await save(mounted)
    await mounted.wrapper.get('form').trigger('submit')
    await vi.waitFor(() =>
      expect(mounted.router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
    )

    expect(puts()).toHaveLength(1)
  })

  it('検証エラーがあれば送らない(要約・項目のエラー)。エラーを直せば送れる', async () => {
    const mounted = await openEdit(detailA(), { [PUT_A]: jsonResponse(savedSettings.updated()) })
    await fill(mounted.wrapper, 'source-form-min-delete-count', '-1')

    await save(mounted)
    await flushPromises()
    expect(puts()).toHaveLength(0)
    expect(mounted.wrapper.get('#source-form-min-delete-count-error').text()).toBe(
      '0 以上の整数で入力してください',
    )

    await fill(mounted.wrapper, 'source-form-min-delete-count', '0')
    await save(mounted)
    await vi.waitFor(() => expect(puts()).toHaveLength(1))
  })

  it('config_invalid の項目別エラー: 該当の行に出す。移動しない・入力は残る', async () => {
    const mounted = await openEdit(
      sourceDetail({
        source_id: 'source-a',
        connector_config: { ...FILE_SYSTEM_CONFIG, exclude_patterns: ['a', 'b'] },
      }),
      {
        [PUT_A]: fieldErrorsResponse(
          [
            {
              field: 'connector_config.exclude_patterns[1]',
              reason: 'config_invalid',
              detail: '空のセグメントがある(先頭・末尾・連続する `/`)',
            },
          ],
          'config_invalid',
        ),
      },
    )

    await save(mounted)
    await flushPromises()

    expect(mounted.wrapper.get('#source-form-exclude-patterns-1-error').text()).toBe(
      '先頭・末尾・連続する「/」は使えません',
    )
    expect(mounted.router.currentRoute.value.fullPath).toBe('/sources/source-a/edit')
  })
})

describe('S4 編集: 説明(任意・複数行・1,000 文字まで。sources v0.2 2 章)', () => {
  const counterText = (mounted: Mounted) =>
    mounted.wrapper.get('[data-testid="source-form-description-counter"]').text()
  const description = (mounted: Mounted) => value(mounted, 'source-form-description')

  it('保存されている説明(改行を含む)を入れ、文字数を数える。ヘルプは「空にして保存すると未設定になります」。警告は出さない', async () => {
    const mounted = await openEdit(
      sourceDetail({ source_id: 'source-a', description: '規程集\n\n人事' }),
    )

    expect(description(mounted)).toBe('規程集\n\n人事')
    expect(counterText(mounted)).toBe('7 / 1,000 文字')
    expect(mounted.wrapper.get('#source-form-description-help').text()).toContain(
      'どんな文書が入っているか、何に使うかを書けます。空にして保存すると未設定になります。改行できます。',
    )
    expect(mounted.wrapper.find('[data-testid="source-form-unreadable"]').exists()).toBe(false)
    expect(
      mounted.wrapper.find('[data-testid="source-form-description-unreadable"]').exists(),
    ).toBe(false)
  })

  it('未設定(null)は空の欄で始め、警告は出さない', async () => {
    const mounted = await openEdit(detailA())

    expect(description(mounted)).toBe('')
    expect(counterText(mounted)).toBe('0 / 1,000 文字')
    expect(mounted.wrapper.find('[data-testid="source-form-unreadable"]').exists()).toBe(false)
  })

  it('往復: 説明を変えて保存すると、前後の空白を除いた新しい説明を全置換の本文で送る', async () => {
    const mounted = await openEdit(sourceDetail({ source_id: 'source-a', description: '旧' }), {
      [PUT_A]: jsonResponse(savedSettings.updated()),
    })
    await fill(mounted.wrapper, 'source-form-description', '\n 新しい説明\n2 行目 \n')

    await save(mounted)
    await vi.waitFor(() => expect(puts()).toHaveLength(1))

    expect(puts()[0]?.bodyJson).toHaveProperty('description', '新しい説明\n2 行目')
  })

  it('空にして保存すると、null を明示して送る(未設定にする)', async () => {
    const mounted = await openEdit(sourceDetail({ source_id: 'source-a', description: '旧' }), {
      [PUT_A]: jsonResponse(savedSettings.updated()),
    })
    await fill(mounted.wrapper, 'source-form-description', '')

    await save(mounted)
    await vi.waitFor(() => expect(puts()).toHaveLength(1))

    expect(puts()[0]?.bodyJson).toHaveProperty('description', null)
  })

  it('1,001 文字は送らない(要約・欄の下に同じ文言)。1,000 文字なら送れる', async () => {
    const mounted = await openEdit(detailA(), { [PUT_A]: jsonResponse(savedSettings.updated()) })
    await fill(mounted.wrapper, 'source-form-description', 'あ'.repeat(1001))

    await save(mounted)
    await flushPromises()

    expect(puts()).toHaveLength(0)
    expect(mounted.wrapper.get('#source-form-description-error').text()).toBe(
      '1,000 文字以内で入力してください(現在 1,001 文字)',
    )
    expect(mounted.wrapper.get('[data-testid="s4-error-summary"]').text()).toContain(
      '1,000 文字以内で入力してください(現在 1,001 文字)',
    )

    await fill(mounted.wrapper, 'source-form-description', 'あ'.repeat(1000))
    await save(mounted)
    await vi.waitFor(() => expect(puts()).toHaveLength(1))
  })

  it('サーバーの 400(description・range): 欄の下に出す。入力は残り、移動しない', async () => {
    const mounted = await openEdit(detailA(), {
      [PUT_A]: fieldErrorsResponse([{ field: 'description', reason: 'range' }]),
    })
    await fill(mounted.wrapper, 'source-form-description', '社内規程集')

    await save(mounted)
    await flushPromises()

    expect(mounted.wrapper.get('#source-form-description-error').text()).toBe(
      '1,000 文字以内で入力してください',
    )
    expect(description(mounted)).toBe('社内規程集')
    expect(mounted.router.currentRoute.value.fullPath).toBe('/sources/source-a/edit')
  })

  describe('保存されている説明が読めないとき(2.5)', () => {
    it('説明だけ: 空の欄で始め、警告は説明の段落だけ(「値を入力するまで…変わりません」「(対象: …)」は出さない)。欄の下にも注意を出す', async () => {
      const mounted = await openEdit(sourceDetails.malformedDescription())

      expect(description(mounted)).toBe('')
      const warning = mounted.wrapper.get('[data-testid="source-form-unreadable"]')
      expect(warning.text()).toContain('保存されている値を読めない項目があります')
      // 先頭の `p` は警告の見出し
      expect(
        warning
          .findAll('p')
          .slice(1)
          .map((paragraph) => paragraph.text()),
      ).toEqual([
        '説明は、保存されている内容を読めないため、入力欄を空にしています。入力せずに保存すると、保存されている値が消え、説明は未設定になります。',
      ])
      expect(warning.text()).not.toContain('値を入力するまで')
      expect(warning.text()).not.toContain('対象')
      expect(mounted.wrapper.get('[data-testid="source-form-description-unreadable"]').text()).toBe(
        '保存されている説明を読めないため、空にしています。入力せずに保存すると未設定になります。',
      )
      // 通常のヘルプも残る
      expect(mounted.wrapper.get('#source-form-description-help').text()).toContain(
        '空にして保存すると未設定になります。',
      )
    })

    it('他の項目と同時: 1 段落目は他の項目だけを対象にし(説明を含めない)、2 段落目が説明', async () => {
      const mounted = await openEdit(
        sourceDetail({
          source_id: 'source-a',
          ttl_seconds: null,
          ttl_days: null,
          unavailable: { ttl_seconds: 'malformed', description: 'malformed' },
        }),
      )

      const paragraphs = mounted.wrapper
        .get('[data-testid="source-form-unreadable"]')
        .findAll('p')
        .slice(1) // 先頭の `p` は警告の見出し
        .map((paragraph) => paragraph.text().replace(/\s+/g, ' '))
      expect(paragraphs).toEqual([
        '入力し直して保存してください(対象: TTL)。値を入力するまで、保存されている設定は変わりません。',
        '説明は、保存されている内容を読めないため、入力欄を空にしています。入力せずに保存すると、保存されている値が消え、説明は未設定になります。',
      ])
    })

    it('他の項目が読めれば保存でき(必須にしない)、空のまま保存すると description: null を送る(保存されている値が消えて未設定になる)', async () => {
      const mounted = await openEdit(
        sourceDetail({
          source_id: 'source-a',
          description: null,
          unavailable: { description: 'malformed' },
        }),
        { [PUT_A]: jsonResponse(savedSettings.updated()) },
      )

      await save(mounted)
      await vi.waitFor(() => expect(puts()).toHaveLength(1))

      expect(mounted.wrapper.find('[data-testid="s4-error-summary"]').exists()).toBe(false)
      expect(puts()[0]?.bodyJson).toHaveProperty('description', null)
    })

    it('入力すれば、その説明で保存できる', async () => {
      const mounted = await openEdit(
        sourceDetail({
          source_id: 'source-a',
          description: null,
          unavailable: { description: 'malformed' },
        }),
        { [PUT_A]: jsonResponse(savedSettings.updated()) },
      )
      await fill(mounted.wrapper, 'source-form-description', '書き直した説明')

      await save(mounted)
      await vi.waitFor(() => expect(puts()).toHaveLength(1))

      expect(puts()[0]?.bodyJson).toHaveProperty('description', '書き直した説明')
    })
  })

  it('取得した時点で削除中なら、説明の欄も無効(カウンタは出したまま)', async () => {
    const mounted = await openEdit(
      sourceDetail({ ...sourceDetails.deleting(), source_id: 'source-a', description: '規程集' }),
    )

    expect(mounted.wrapper.get('#source-form-description').attributes('disabled')).toBeDefined()
    expect(counterText(mounted)).toBe('3 / 1,000 文字')
  })
})

describe('S4 編集: 保存の失敗で入力を失わない(編集用クエリを取り直さない)', () => {
  /** 入力を編集してから保存し、失敗させる。失敗後に EP-02 を取り直していないことと、入力が残ることを確かめる。 */
  async function failSave(response: Parameters<typeof stub.routes>[0][string]) {
    const mounted = await openEdit(detailA(), { [PUT_A]: response })
    await fill(mounted.wrapper, 'source-form-root', '/data/edited')
    const getsBefore = gets('/sources/source-a').length

    await save(mounted)
    await flushPromises()
    // 取り直しは非同期に始まる(完了を待たない)ので、少し待ってから数える
    await new Promise((resolve) => setTimeout(resolve, 30))
    await flushPromises()

    return { mounted, refetched: gets('/sources/source-a').length - getsBefore }
  }

  it('409 source_deleting: 編集不可(削除中)に切り替え、入力は残す。EP-02 は取り直さない', async () => {
    const { mounted, refetched } = await failSave(apiErrorResponse(409, 'source_deleting'))

    expect(refetched).toBe(0)
    expect(value(mounted, 'source-form-root')).toBe('/data/edited')
    expect(mounted.wrapper.get('#source-form-root').attributes('disabled')).toBeDefined()
    expect(mounted.wrapper.get('[data-testid="s4-state-deleting"]').text()).toContain(
      'このデータソースは削除中のため、編集できません',
    )
    const submitButton = mounted.wrapper.get('[data-testid="source-form-submit"]')
    expect(submitButton.attributes('disabled')).toBeDefined()
    expect(mounted.wrapper.get('#source-form-submit-reason').text()).toContain(
      '削除中のため保存できません',
    )
    expect(mounted.wrapper.get('[data-testid="source-form-cancel"]').text()).toBe('詳細へ戻る')
    expect(mounted.wrapper.find('[data-testid="s4-state-reflection-note"]').exists()).toBe(false)
    // 編集不可に切り替わったことを、削除中のアラートへのフォーカスで知らせる
    expect(document.activeElement).toBe(
      mounted.wrapper.get('[data-testid="s4-state-deleting"]').element.parentElement,
    )
    // 削除中は form の submit でも送らない(PUT は最初の 1 回だけ)
    await mounted.wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(puts()).toHaveLength(1)
  })

  it('404 source_config_not_found: 「見つかりません」に切り替えず、上部アラート。入力は残す。EP-02 は取り直さない', async () => {
    const { mounted, refetched } = await failSave(apiErrorResponse(404, 'source_config_not_found'))

    expect(refetched).toBe(0)
    expect(value(mounted, 'source-form-root')).toBe('/data/edited')
    expect(mounted.wrapper.find('[data-testid="s4-state-notfound"]').exists()).toBe(false)
    expect(mounted.wrapper.get('[data-testid="source-form-alert-not-found"]').text()).toContain(
      'データソースが見つかりません',
    )
  })

  it.each([
    ['504 crawler_response_lost', apiErrorResponse(504, 'crawler_response_lost')],
    ['通信断', networkErrorResponse()],
  ])(
    '結果不明(%s): 入力を残し、EP-02 は取り直さない。「もう一度保存」が出る',
    async (_name, response) => {
      const { mounted, refetched } = await failSave(response)

      expect(refetched).toBe(0)
      expect(value(mounted, 'source-form-root')).toBe('/data/edited')
      expect(mounted.wrapper.get('[data-testid="source-form-resend"]').text()).toBe('もう一度保存')
    },
  )

  it('結果不明のあとに入力(TTL)を変えると、「もう一度保存」は無効になり理由を案内する。戻すと再び有効。通常の「保存」で新しい内容が送られる', async () => {
    const { mounted } = await failSave(networkErrorResponse())
    const resend = () => mounted.wrapper.get('[data-testid="source-form-resend"]')
    expect(resend().attributes('disabled')).toBeUndefined()

    await fill(mounted.wrapper, 'source-form-ttl', '60')

    expect(resend().attributes('disabled')).toBeDefined()
    expect(mounted.wrapper.get('#source-form-resend-reason').text()).toBe(
      '入力内容を変更したため、通常の「保存」ボタンで送ってください。',
    )
    await resend().trigger('click')
    await flushPromises()
    expect(puts()).toHaveLength(1)

    await fill(mounted.wrapper, 'source-form-ttl', '30')
    expect(resend().attributes('disabled')).toBeUndefined()

    await fill(mounted.wrapper, 'source-form-ttl', '60')
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [GET_A]: jsonResponse(detailA()),
      [PUT_A]: jsonResponse(savedSettings.updated()),
    })
    await save(mounted)
    await vi.waitFor(() => expect(puts()).toHaveLength(2))
    expect((puts()[1]?.bodyJson as { ttl_days: number }).ttl_days).toBe(60)
  })

  it('「もう一度保存」は、編集した内容でもう一度 EP-04 を送り、成功したら S2 へ', async () => {
    const { mounted } = await failSave(networkErrorResponse())
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [GET_A]: jsonResponse(detailA()),
      [PUT_A]: jsonResponse(savedSettings.updated()),
    })

    await mounted.wrapper.get('[data-testid="source-form-resend"]').trigger('click')
    await vi.waitFor(() =>
      expect(mounted.router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
    )

    expect(puts()).toHaveLength(2)
    expect(
      (puts()[1]?.bodyJson as { connector_config: { root: string } }).connector_config.root,
    ).toBe('/data/edited')
  })
})

describe('S4 編集: ID が変わったら作り直す(E 5.8。別の ID の設定を、前の ID の入力で全置換して送らない)', () => {
  async function openWithBoth() {
    return openEdit(detailA(), {
      'GET /sources/source-b': jsonResponse(detailB()),
      [PUT_A]: apiErrorResponse(409, 'source_deleting'),
      'PUT /sources/source-b': jsonResponse(savedSettings.updated()),
    })
  }

  it('/sources/a/edit → /sources/b/edit(戻る・進む・URL の直接変更): フォームの値を b の取得結果で作り直す', async () => {
    const mounted = await openWithBoth()
    await fill(mounted.wrapper, 'source-form-root', '/data/edited-for-a')
    await fill(mounted.wrapper, 'source-form-ttl', '999')

    await mounted.router.push('/sources/source-b/edit')
    await flushPromises()
    await vi.waitFor(() => expect(value(mounted, 'source-form-source-id')).toBe('source-b'))

    expect(value(mounted, 'source-form-root')).toBe('/data/b')
    expect(value(mounted, 'source-form-ttl')).toBe('7')
    expect(value(mounted, 'source-form-schedule-cron')).toBe('')
    expect(mounted.wrapper.get('h1').text()).toBe('データソースを編集source-b')
  })

  it('b の編集用クエリがキャッシュ済みでも、a から b へ移ると、フォームは b の値で作り直される(:key。入力済みの a の値を持ち越さない)', async () => {
    const mounted = await openWithBoth()
    mounted.queryClient.setQueryData(keys.sources.edit('source-b'), detailB())
    await fill(mounted.wrapper, 'source-form-root', '/data/edited-for-a')
    await fill(mounted.wrapper, 'source-form-ttl', '999')

    await mounted.router.push('/sources/source-b/edit')
    await flushPromises()

    expect(value(mounted, 'source-form-source-id')).toBe('source-b')
    expect(value(mounted, 'source-form-root')).toBe('/data/b')
    expect(value(mounted, 'source-form-ttl')).toBe('7')
    expect(mounted.wrapper.get('h1').text()).toBe('データソースを編集source-b')
  })

  it('b を読み込んでいる間は、前の a のフォームを出さない', async () => {
    const mounted = await openEdit(detailA(), { 'GET /sources/source-b': { kind: 'hang' } })

    await mounted.router.push('/sources/source-b/edit')
    await flushPromises()

    expect(mounted.wrapper.find('form').exists()).toBe(false)
    expect(mounted.wrapper.find('[data-testid="s4-state-loading"]').exists()).toBe(true)
  })

  it('a の検証エラー・サーバーエラー・送信状態を、b に持ち越さない', async () => {
    const mounted = await openWithBoth()
    // a でエラー要約と、削除中(編集不可)の状態を作る
    await fill(mounted.wrapper, 'source-form-ttl', '')
    await save(mounted)
    await flushPromises()
    expect(mounted.wrapper.find('[data-testid="s4-error-summary"]').exists()).toBe(true)
    await fill(mounted.wrapper, 'source-form-ttl', '30')
    await save(mounted)
    await flushPromises()
    expect(mounted.wrapper.find('[data-testid="s4-state-deleting"]').exists()).toBe(true)

    await mounted.router.push('/sources/source-b/edit')
    await flushPromises()
    await vi.waitFor(() => expect(value(mounted, 'source-form-source-id')).toBe('source-b'))

    expect(mounted.wrapper.find('[data-testid="s4-error-summary"]').exists()).toBe(false)
    expect(mounted.wrapper.find('[data-testid="s4-state-deleting"]').exists()).toBe(false)
    expect(mounted.wrapper.find('[data-testid^="source-form-alert-"]').exists()).toBe(false)
    expect(mounted.wrapper.get('#source-form-root').attributes('disabled')).toBeUndefined()
    expect(
      mounted.wrapper.get('[data-testid="source-form-submit"]').attributes('disabled'),
    ).toBeUndefined()
  })

  it('b を保存すると、b の値だけが b の URL に送られる(a の編集中の入力は混ざらない)', async () => {
    const mounted = await openWithBoth()
    await fill(mounted.wrapper, 'source-form-root', '/data/edited-for-a')
    await fill(mounted.wrapper, 'source-form-min-delete-count', '777')

    await mounted.router.push('/sources/source-b/edit')
    await flushPromises()
    await vi.waitFor(() => expect(value(mounted, 'source-form-source-id')).toBe('source-b'))
    await save(mounted)
    await vi.waitFor(() => expect(puts()).toHaveLength(1))

    expect(puts()[0]).toMatchObject({ pathname: '/api/admin/v1/sources/source-b' })
    expect(puts()[0]?.bodyJson).toEqual({
      description: 'b の説明',
      connector_config: {
        root: '/data/b',
        include_patterns: [],
        exclude_patterns: [],
        follow_symlinks: false,
        include_hidden: false,
      },
      ttl_days: 7,
      ratio_threshold_percent: 5,
      min_delete_count: 2,
      schedule_cron: null,
    })
  })

  it('a に戻っても、前の入力は復元しない(開くたびに必ず取得し、取得結果で初期化する)', async () => {
    const mounted = await openWithBoth()
    await fill(mounted.wrapper, 'source-form-root', '/data/edited-for-a')

    await mounted.router.push('/sources/source-b/edit')
    await flushPromises()
    await vi.waitFor(() => expect(value(mounted, 'source-form-source-id')).toBe('source-b'))
    await mounted.router.push('/sources/source-a/edit')
    await flushPromises()
    await vi.waitFor(() => expect(value(mounted, 'source-form-source-id')).toBe('source-a'))

    expect(value(mounted, 'source-form-root')).toBe('/data/handbook')
    expect(gets('/sources/source-a').length).toBeGreaterThanOrEqual(2)
  })
})

describe('S4 編集: web のデータソース(sources v0.4 2.3・2.5)', () => {
  const webDetail = (config: Record<string, unknown> = WEB_CONFIG) => ({
    ...sourceDetails.web(config),
    source_id: 'source-a',
  })
  const changeWarning = '[data-testid="source-form-web-change-warning"]'
  const expanded = (mounted: Mounted) =>
    mounted.wrapper.get('.v-expansion-panel-title').attributes('aria-expanded')

  it('現在の 7 項目で始める。種別は読み取り専用、既定と違う値があれば詳細を開く', async () => {
    const mounted = await openEdit(webDetail())

    expect(value(mounted, 'source-form-connector-type')).toBe('Web サイト')
    expect(value(mounted, 'source-form-start-urls-0')).toBe(WEB_CONFIG.start_urls[0])
    expect(value(mounted, 'source-form-start-urls-1')).toBe(WEB_CONFIG.start_urls[1])
    expect(value(mounted, 'source-form-exclude-prefixes-0')).toBe(
      'https://wiki.example/docs/archive/',
    )
    expect(value(mounted, 'source-form-request-interval-seconds')).toBe('2.5')
    expect(value(mounted, 'source-form-max-pages')).toBe('50000')
    expect(expanded(mounted)).toBe('true')
    expect(mounted.wrapper.find(changeWarning).exists()).toBe(false)
  })

  it('すべて既定なら、詳細は閉じて始める', async () => {
    const mounted = await openEdit(webDetail({ start_urls: ['https://a.example/'] }))

    expect(expanded(mounted)).toBe('false')
  })

  it('起点や範囲を変えると影響の注意を出し、元に戻すと消える。影響しない変更では出さない', async () => {
    const mounted = await openEdit(webDetail())

    await fill(mounted.wrapper, 'source-form-request-interval-seconds', '5')
    expect(mounted.wrapper.find(changeWarning).exists()).toBe(false)

    await fill(mounted.wrapper, 'source-form-start-urls-1', 'https://wiki.example/handbook/')
    expect(mounted.wrapper.get(changeWarning).attributes('role')).toBe('status')
    expect(mounted.wrapper.get(changeWarning).text()).toContain(
      '起点・範囲・上限の変更は、登録済みの文書に影響します',
    )

    await fill(mounted.wrapper, 'source-form-start-urls-1', WEB_CONFIG.start_urls[1] ?? '')
    expect(mounted.wrapper.find(changeWarning).exists()).toBe(false)
  })

  it('ページ数の上限は、保存値より下げたときだけ影響の注意を出す', async () => {
    const mounted = await openEdit(webDetail({ ...WEB_CONFIG, max_pages: 500 }))

    for (const unaffected of ['501', '500', '', 'abc']) {
      await fill(mounted.wrapper, 'source-form-max-pages', unaffected)
      expect(mounted.wrapper.find(changeWarning).exists()).toBe(false)
    }

    await fill(mounted.wrapper, 'source-form-max-pages', '499')
    expect(mounted.wrapper.get(changeWarning).text()).toContain(
      'ページ数の上限を下げると、上限の外になった文書は同様に期限後に削除されることがあります。',
    )

    await fill(mounted.wrapper, 'source-form-max-pages', '500')
    expect(mounted.wrapper.find(changeWarning).exists()).toBe(false)
  })

  it('削除中は、URL の行・追加ボタン・数値の欄・robots.txt のスイッチが無効で、変更の注意を出さない', async () => {
    const mounted = await openEdit({
      ...webDetail(),
      status: 'deleting',
    })

    for (const testid of [
      'source-form-start-urls-0',
      'source-form-start-urls-1',
      'source-form-include-prefixes-0',
      'source-form-exclude-prefixes-0',
      'source-form-login-url-prefixes-0',
      'source-form-request-interval-seconds',
      'source-form-max-pages',
    ]) {
      expect(mounted.wrapper.get(`#${testid}`).attributes('disabled')).toBeDefined()
    }
    for (const list of [
      'start-urls',
      'include-prefixes',
      'exclude-prefixes',
      'login-url-prefixes',
    ]) {
      for (const button of [`source-form-${list}-add`, `source-form-${list}-remove-0`]) {
        expect(
          mounted.wrapper.get(`[data-testid="${button}"]`).attributes('disabled'),
        ).toBeDefined()
      }
    }
    expect(
      mounted.wrapper.get('[data-testid="source-form-obey-robots"] input').attributes('disabled'),
    ).toBeDefined()
    expect(mounted.wrapper.find(changeWarning).exists()).toBe(false)
  })

  it('起点を変えて保存したら削除中だった場合は、出していた変更の注意を消す', async () => {
    const mounted = await openEdit(webDetail(), {
      [PUT_A]: apiErrorResponse(409, 'source_deleting'),
    })
    await fill(mounted.wrapper, 'source-form-start-urls-0', 'https://wiki.example/manual/')
    expect(mounted.wrapper.find(changeWarning).exists()).toBe(true)

    await save(mounted)
    await flushPromises()

    expect(mounted.wrapper.find('[data-testid="s4-state-deleting"]').exists()).toBe(true)
    expect(mounted.wrapper.find(changeWarning).exists()).toBe(false)
  })
})
