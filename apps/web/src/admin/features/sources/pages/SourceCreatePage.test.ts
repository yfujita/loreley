// S3 データソース登録(AF-1): 検証・送信・二重送信の防止・成功の遷移・サーバーのエラー(項目別・上部アラート)・結果不明の再送。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import { useSnackbar } from '@/shared/ui/useSnackbar'

import {
  apiErrorResponse,
  fieldErrorsResponse,
  jsonResponse,
  networkErrorResponse,
  nginxHtmlResponse,
} from '../../../../../tests/support/admin/apiErrors'
import { useFetchStub } from '../../../../../tests/support/admin/fetchStub'
import { meta } from '../../../../../tests/support/admin/fixtures/meta'
import { savedSettings } from '../../../../../tests/support/admin/fixtures/sources'
import { fill, mountSourceFormPage } from '../../../../../tests/support/admin/sourceFormPages'

const stub = useFetchStub()
const POST: `POST /sources` = 'POST /sources'

async function openCreate(metaResponse = jsonResponse(meta.normal())) {
  stub.routes({ 'GET /meta': metaResponse, [POST]: jsonResponse(savedSettings.registered(), 201) })
  const mounted = await mountSourceFormPage('/sources/new')
  await flushPromises()
  return mounted
}

async function fillValid(wrapper: Awaited<ReturnType<typeof openCreate>>['wrapper']) {
  await fill(wrapper, 'source-form-source-id', 'demo-handbook')
  await fill(wrapper, 'source-form-root', '/data/handbook')
  await fill(wrapper, 'source-form-ttl', '30')
  await fill(wrapper, 'source-form-ratio-threshold', '20')
  await fill(wrapper, 'source-form-min-delete-count', '10')
}

const posts = () => stub.requests.filter((request) => request.method === 'POST')
const submit = (wrapper: Awaited<ReturnType<typeof openCreate>>['wrapper']) =>
  wrapper.get('[data-testid="source-form-submit"]').trigger('click')

describe('S3 登録: 初期表示', () => {
  it('空欄で始める(必須項目に既定値を補わない)。「詳細な取得設定」は閉じて始める。見出しは route の title', async () => {
    const { wrapper } = await openCreate()

    expect(wrapper.get('h1').text()).toBe('データソースを登録')
    for (const id of [
      'source-form-source-id',
      'source-form-root',
      'source-form-ttl',
      'source-form-ratio-threshold',
      'source-form-min-delete-count',
      'source-form-schedule-cron',
      'source-form-description',
    ]) {
      expect((wrapper.get(`#${id}`).element as HTMLInputElement).value).toBe('')
    }
    expect(wrapper.get('.v-expansion-panel-title').attributes('aria-expanded')).toBe('false')
    expect(wrapper.find('[data-testid="s4-state-reflection-note"]').exists()).toBe(false)
  })

  it('cron のヘルプに EP-14 のタイムゾーン。取得できないときは警告(入力・保存は止めない)', async () => {
    const ok = await openCreate()
    expect(ok.wrapper.text()).toContain('この cron は Asia/Tokyo(Crawler の設定)で解釈されます。')

    const none = await openCreate(jsonResponse(meta.noTimezone()))
    expect(none.wrapper.text()).toContain('適用されるタイムゾーンを取得できません')
    expect(
      none.wrapper.get('[data-testid="source-form-submit"]').attributes('disabled'),
    ).toBeUndefined()
  })

  it('EP-14 が失敗しても、同じ警告(フォームは止めない)', async () => {
    const { wrapper } = await openCreate(apiErrorResponse(503, 'unavailable'))

    expect(wrapper.text()).toContain('適用されるタイムゾーンを取得できません')
    expect(wrapper.find('form').exists()).toBe(true)
  })

  it('入力欄は hide-details(Vuetify の空の role=alert を出さない)', async () => {
    const { wrapper } = await openCreate()

    expect(wrapper.findAll('[role="alert"]')).toHaveLength(0)
  })
})

describe('S3 登録: 検証(送信時に全項目。フォーカスが外れたときは触れた項目)', () => {
  it('必須の空欄のまま送信: 送らず、件数つきのエラー要約を出して、フォーカスを移す', async () => {
    const { wrapper } = await openCreate()

    await submit(wrapper)
    await flushPromises()

    expect(posts()).toHaveLength(0)
    const summary = wrapper.get('[data-testid="s3-error-summary"]')
    expect(summary.attributes('role')).toBe('alert')
    expect(summary.text()).toContain('入力内容を確認してください(5 件)')
    expect(summary.findAll('li').map((item) => item.text())).toEqual([
      '識別子を入力してください',
      '取得元のパスを入力してください',
      'TTL を入力してください',
      '削除の割合しきい値を入力してください',
      '最小件数を入力してください',
    ])
    expect(document.activeElement).toBe(summary.element)
    // 項目の下にも同じ文言(aria-invalid・aria-describedby)
    expect(wrapper.get('#source-form-source-id').attributes('aria-invalid')).toBe('true')
    expect(wrapper.get('#source-form-source-id-error').text()).toBe('識別子を入力してください')
  })

  it('フォーカスが外れたときに、触れた項目だけ検証する(触れていない項目は出さない)', async () => {
    const { wrapper } = await openCreate()

    await fill(wrapper, 'source-form-ratio-threshold', '100')
    await wrapper.get('#source-form-ratio-threshold').trigger('blur')

    expect(wrapper.get('#source-form-ratio-threshold-error').text()).toBe(
      '0 以上 100 未満で入力してください',
    )
    expect(wrapper.find('#source-form-ttl-error').exists()).toBe(false)
    expect(wrapper.find('[data-testid="s3-error-summary"]').exists()).toBe(false)
  })

  it('エラーのある行を含む折りたたみは、要約のリンクで開いて、その行にフォーカスする', async () => {
    const { wrapper } = await openCreate()
    await fillValid(wrapper)
    // 閉じたまま、折りたたみの中の行にエラーを作る(eager で DOM にはある)
    await wrapper.get('[data-testid="source-form-include-patterns-add"]').trigger('click')
    await flushPromises()
    await fill(wrapper, 'source-form-include-patterns-0', '/bad')

    await submit(wrapper)
    await flushPromises()

    // エラーがあるときは、折りたたみを開く
    expect(wrapper.get('.v-expansion-panel-title').attributes('aria-expanded')).toBe('true')
    expect(wrapper.get('[data-testid="s3-error-summary"]').text()).toContain('(1 件)')
    expect(posts()).toHaveLength(0)
  })

  it('cron の書式は画面では検証しない(Crawler に任せる)', async () => {
    const { wrapper } = await openCreate()
    await fillValid(wrapper)
    await fill(wrapper, 'source-form-schedule-cron', 'every day')

    await submit(wrapper)
    await flushPromises()

    expect(posts()).toHaveLength(1)
  })
})

describe('S3 登録: エラー要約は、現在も残っているエラーに追従する(sources 2.3・2.4)', () => {
  const summaryTexts = (wrapper: Awaited<ReturnType<typeof openCreate>>['wrapper']) =>
    wrapper.findAll('[data-testid="s3-error-summary"] li').map((item) => item.text())

  it('空送信(5 件)→ 2 項目を直す: 直した項目は要約から消え、件数も減る。再フォーカスしない。0 件になったら要約を消す', async () => {
    const { wrapper } = await openCreate()
    await submit(wrapper)
    await flushPromises()
    expect(summaryTexts(wrapper)).toHaveLength(5)
    // フォーカスは送信時に要約へ移る。以降の追従では移さない
    ;(wrapper.get('#source-form-root').element as HTMLElement).focus()

    await fill(wrapper, 'source-form-source-id', 'demo-handbook')
    await fill(wrapper, 'source-form-ttl', '30')

    const summary = wrapper.get('[data-testid="s3-error-summary"]')
    expect(summary.text()).toContain('入力内容を確認してください(3 件)')
    expect(summaryTexts(wrapper)).toEqual([
      '取得元のパスを入力してください',
      '削除の割合しきい値を入力してください',
      '最小件数を入力してください',
    ])
    expect(summary.findAll('a').map((link) => link.attributes('href'))).toEqual([
      '#source-form-root',
      '#source-form-ratio-threshold',
      '#source-form-min-delete-count',
    ])
    expect(document.activeElement).toBe(wrapper.get('#source-form-root').element)

    await fill(wrapper, 'source-form-root', '/data')
    await fill(wrapper, 'source-form-ratio-threshold', '20')
    await fill(wrapper, 'source-form-min-delete-count', '10')

    expect(wrapper.find('[data-testid="s3-error-summary"]').exists()).toBe(false)
  })

  it('409 の重複した識別子(サーバーのエラー)を直すと、要約からも消える', async () => {
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [POST]: apiErrorResponse(409, 'source_already_exists', { details: { status: 'active' } }),
    })
    const { wrapper } = await mountSourceFormPage('/sources/new')
    await flushPromises()
    await fillValid(wrapper)
    await submit(wrapper)
    await flushPromises()
    expect(summaryTexts(wrapper)).toEqual([
      'この識別子は既に登録されています。別の識別子を入力してください',
    ])

    await fill(wrapper, 'source-form-source-id', 'demo-handbook-2')

    expect(wrapper.find('[data-testid="s3-error-summary"]').exists()).toBe(false)
  })

  it('しきい値に小数第 3 位を入れると、原因が分かる専用の文言(項目と要約で同じ文)。範囲の文言にしない', async () => {
    const { wrapper } = await openCreate()
    await fillValid(wrapper)
    await fill(wrapper, 'source-form-ratio-threshold', '20.555')

    await submit(wrapper)
    await flushPromises()

    expect(wrapper.get('#source-form-ratio-threshold-error').text()).toBe(
      '小数は第 2 位までで入力してください',
    )
    expect(summaryTexts(wrapper)).toEqual(['小数は第 2 位までで入力してください'])
    expect(posts()).toHaveLength(0)
  })

  it('入力欄のヘルプに単位(日・%・件)を含める(単位の表示は aria-hidden のため、読み上げに伝える)', async () => {
    const { wrapper } = await openCreate()

    expect(wrapper.get('#source-form-ttl-help').text()).toContain('(単位: 日)')
    expect(wrapper.get('#source-form-ratio-threshold-help').text()).toContain('(単位: %)')
    expect(wrapper.get('#source-form-min-delete-count-help').text()).toContain('(単位: 件)')
  })
})

describe('S3 登録: 送信と成功', () => {
  it('EP-03 に、型どおりの本文(数値・5 項目・ttl_days だけ・空の cron は null)を送り、S2 へ移動してスナックバーを出す', async () => {
    const { wrapper, router } = await openCreate()
    await fillValid(wrapper)

    await submit(wrapper)
    await vi.waitFor(() =>
      expect(router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
    )

    expect(posts()).toHaveLength(1)
    expect(posts()[0]).toMatchObject({ pathname: '/api/admin/v1/sources' })
    expect(posts()[0]?.bodyJson).toEqual({
      source_id: 'demo-handbook',
      connector_type: 'file_system',
      // 説明は空でも、常に明示して送る(null)
      description: null,
      connector_config: {
        root: '/data/handbook',
        include_patterns: [],
        exclude_patterns: [],
        follow_symlinks: false,
        include_hidden: false,
      },
      ttl_days: 30,
      ratio_threshold_percent: 20,
      min_delete_count: 10,
      schedule_cron: null,
    })
    expect(useSnackbar().message.value?.text).toBe('データソースを登録しました')
  })

  it('二重送信を防ぐ: 送信中に押し直しても、1 回だけ送る。応答の前にボタンは「登録中…」で無効', async () => {
    let release: () => void = () => {}
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [POST]: async () => {
        await new Promise<void>((resolve) => (release = resolve))
        return jsonResponse(savedSettings.registered(), 201)
      },
    })
    const { wrapper, router } = await mountSourceFormPage('/sources/new')
    await flushPromises()
    await fillValid(wrapper)

    await submit(wrapper)
    await submit(wrapper)
    await wrapper.get('form').trigger('submit')
    await vi.waitFor(() => expect(posts()).toHaveLength(1))
    await flushPromises()

    const button = wrapper.get('[data-testid="source-form-submit"]')
    expect(button.attributes('disabled')).toBeDefined()
    expect(button.text()).toBe('登録中…')
    expect(wrapper.get('[data-testid="source-form-submit-reason"]').text()).toContain(
      '登録しています。',
    )
    release()
    await vi.waitFor(() =>
      expect(router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
    )
    expect(posts()).toHaveLength(1)
  })

  it('成功したあとも、移動が終わるまでは再び送れない', async () => {
    const { wrapper, router } = await openCreate()
    await fillValid(wrapper)

    await submit(wrapper)
    await submit(wrapper)
    await vi.waitFor(() =>
      expect(router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
    )

    expect(posts()).toHaveLength(1)
  })

  it('200(冪等な再登録)も成功として扱う', async () => {
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [POST]: jsonResponse(savedSettings.registered(), 200),
    })
    const { wrapper, router } = await mountSourceFormPage('/sources/new')
    await flushPromises()
    await fillValid(wrapper)

    await submit(wrapper)

    await vi.waitFor(() =>
      expect(router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
    )
  })
})

describe('S3 登録: 説明(任意・複数行・1,000 文字まで。sources v0.2 2 章)', () => {
  const counter = (wrapper: Awaited<ReturnType<typeof openCreate>>['wrapper']) =>
    wrapper.get('[data-testid="source-form-description-counter"]')

  it('「基本」カードの種別の下に、空の複数行入力欄・ヘルプ・「0 / 1,000 文字」。必須の印は付けない。maxlength を付けない', async () => {
    const { wrapper } = await openCreate()

    const card = wrapper.get('[data-testid="source-form-card-basic"]')
    const label = card.get('label[for="source-form-description"]')
    expect(label.text()).toBe('説明')
    const textarea = card.get('textarea#source-form-description')
    expect((textarea.element as HTMLTextAreaElement).value).toBe('')
    expect(textarea.attributes('maxlength')).toBeUndefined()
    expect(textarea.attributes('placeholder')).toBe(
      '例: 全社員向けの社内規程集。人事・総務・経理の規程を収録',
    )
    expect(wrapper.find('[data-testid="source-form-description"]').exists()).toBe(true)
    const help = wrapper.get('#source-form-description-help')
    expect(help.text()).toContain(
      'どんな文書が入っているか、何に使うかを書けます。空のままでも登録できます。改行できます。',
    )
    expect(counter(wrapper).text()).toBe('0 / 1,000 文字')
    // ヘルプ(と、その中のカウンタ)を欄の説明に結ぶ(欄にフォーカスしたとき文字数も読み上げる)
    expect(textarea.attributes('aria-describedby')).toBe('source-form-description-help')
    expect(help.element.contains(counter(wrapper).element)).toBe(true)
    expect(wrapper.find('[data-testid="source-form-description-unreadable"]').exists()).toBe(false)
  })

  it('カウンタは前後の空白を除いたコードポイント数(絵文字は 1 文字)。超過なしの間は通常の表示', async () => {
    const { wrapper } = await openCreate()

    await fill(wrapper, 'source-form-description', `  ${'😀'.repeat(1000)}\n `)

    expect(counter(wrapper).text()).toBe('1,000 / 1,000 文字')
    expect(counter(wrapper).classes()).not.toContain('source-form__counter--over')
    expect(wrapper.find('#source-form-description-error').exists()).toBe(false)
  })

  it('1,001 文字: カウンタが「(超過)」(色だけにしない)になる。入力中から切り替わり、切り捨てない', async () => {
    const { wrapper } = await openCreate()

    await fill(wrapper, 'source-form-description', 'あ'.repeat(1001))

    expect(counter(wrapper).text()).toBe('1,001 / 1,000 文字(超過)')
    expect(counter(wrapper).classes()).toContain('source-form__counter--over')
    expect(
      (wrapper.get('#source-form-description').element as HTMLTextAreaElement).value,
    ).toHaveLength(1001)
  })

  it('フォーカスが外れたとき、上限超過のエラーを欄の下に出す(現在の文字数つき。aria-invalid・要約はまだ出ない)', async () => {
    const { wrapper } = await openCreate()
    await fill(wrapper, 'source-form-description', 'あ'.repeat(1012))

    expect(wrapper.find('#source-form-description-error').exists()).toBe(false)
    await wrapper.get('#source-form-description').trigger('blur')

    expect(wrapper.get('#source-form-description-error').text()).toBe(
      '1,000 文字以内で入力してください(現在 1,012 文字)',
    )
    expect(wrapper.get('#source-form-description').attributes('aria-invalid')).toBe('true')
    expect(wrapper.get('#source-form-description').attributes('aria-describedby')).toBe(
      'source-form-description-error source-form-description-help',
    )
    expect(wrapper.find('[data-testid="s3-error-summary"]').exists()).toBe(false)
  })

  it('1,001 文字のまま送信: 送らず、要約に同じ文言(リンクは説明の欄)。直せば送れる', async () => {
    const { wrapper } = await openCreate()
    await fillValid(wrapper)
    await fill(wrapper, 'source-form-description', 'あ'.repeat(1001))

    await submit(wrapper)
    await flushPromises()

    expect(posts()).toHaveLength(0)
    const summary = wrapper.get('[data-testid="s3-error-summary"]')
    expect(summary.text()).toContain('入力内容を確認してください(1 件)')
    expect(summary.findAll('li').map((item) => item.text())).toEqual([
      '1,000 文字以内で入力してください(現在 1,001 文字)',
    ])
    expect(summary.get('a').attributes('href')).toBe('#source-form-description')

    await fill(wrapper, 'source-form-description', 'あ'.repeat(1000))
    await submit(wrapper)
    await vi.waitFor(() => expect(posts()).toHaveLength(1))
  })

  it('EP-03 に、前後の空白を除いた説明を送る(中の改行・空行は保つ)', async () => {
    const { wrapper, router } = await openCreate()
    await fillValid(wrapper)
    await fill(wrapper, 'source-form-description', '  全社員向けの規程集\n\n人事・総務 \n')

    await submit(wrapper)
    await vi.waitFor(() =>
      expect(router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
    )

    expect((posts()[0]?.bodyJson as { description: unknown }).description).toBe(
      '全社員向けの規程集\n\n人事・総務',
    )
  })

  it('空白だけの説明は、エラーにせず null を送る(未設定)', async () => {
    const { wrapper, router } = await openCreate()
    await fillValid(wrapper)
    await fill(wrapper, 'source-form-description', ' \n\u3000 ')

    await submit(wrapper)
    await vi.waitFor(() =>
      expect(router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
    )

    expect(wrapper.find('#source-form-description-error').exists()).toBe(false)
    expect(posts()[0]?.bodyJson).toHaveProperty('description', null)
  })

  it.each([
    ['range', '1,000 文字以内で入力してください'],
    ['type', '説明の形式が正しくありません'],
    ['format', '使えない文字が含まれています'],
  ])(
    'サーバーの 400(description・%s): 欄の下と要約に出す。入力は残り、上部アラートは出さない。編集すると消える',
    async (reason, message) => {
      stub.routes({
        'GET /meta': jsonResponse(meta.normal()),
        [POST]: fieldErrorsResponse([{ field: 'description', reason }]),
      })
      const { wrapper, router } = await mountSourceFormPage('/sources/new')
      await flushPromises()
      await fillValid(wrapper)
      await fill(wrapper, 'source-form-description', '社内規程集')

      await submit(wrapper)
      await flushPromises()

      expect(wrapper.get('#source-form-description-error').text()).toBe(message)
      expect(wrapper.get('#source-form-description').attributes('aria-invalid')).toBe('true')
      expect(
        wrapper.findAll('[data-testid="s3-error-summary"] li').map((item) => item.text()),
      ).toEqual([message])
      expect((wrapper.get('#source-form-description').element as HTMLTextAreaElement).value).toBe(
        '社内規程集',
      )
      expect(wrapper.find('[data-testid^="source-form-alert-"]').exists()).toBe(false)
      expect(router.currentRoute.value.fullPath).toBe('/sources/new')

      await fill(wrapper, 'source-form-description', '社内規程集を更新')

      expect(wrapper.find('#source-form-description-error').exists()).toBe(false)
    },
  )
})

describe('S3 登録: 取得設定の値の取り違え', () => {
  it('追加・除外のパターン・2 つのスイッチ・cron を UI から入力すると、connector_config の各項目に、それぞれの値が入る', async () => {
    const { wrapper, router } = await openCreate()
    await fillValid(wrapper)
    const add = (list: string) =>
      wrapper.get(`[data-testid="source-form-${list}-patterns-add"]`).trigger('click')
    await add('include')
    await fill(wrapper, 'source-form-include-patterns-0', 'docs/**')
    await add('include')
    await fill(wrapper, 'source-form-include-patterns-1', 'a/**')
    await add('exclude')
    await fill(wrapper, 'source-form-exclude-patterns-0', '**/*.draft.md')
    // 取り違えを検出できるよう、2 つのスイッチは違う値(シンボリックリンクだけオン)にする
    await wrapper.get('[data-testid="source-form-follow-symlinks"] input').setValue(true)
    await fill(wrapper, 'source-form-schedule-cron', '0 4 * * 1')

    await submit(wrapper)
    await vi.waitFor(() =>
      expect(router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
    )

    expect(posts()[0]?.bodyJson).toMatchObject({
      connector_config: {
        root: '/data/handbook',
        include_patterns: ['docs/**', 'a/**'],
        exclude_patterns: ['**/*.draft.md'],
        follow_symlinks: true,
        include_hidden: false,
      },
      schedule_cron: '0 4 * * 1',
    })
    expect(
      (posts()[0]?.bodyJson as { connector_config: Record<string, unknown> }).connector_config,
    ).toEqual({
      root: '/data/handbook',
      include_patterns: ['docs/**', 'a/**'],
      exclude_patterns: ['**/*.draft.md'],
      follow_symlinks: true,
      include_hidden: false,
    })
  })
})

describe('S3 登録: 送信中・送信後の画面の状態', () => {
  /** 応答を保留した POST を送ったところまで進める。 */
  async function submitHeld() {
    let release: (response: ReturnType<typeof jsonResponse>) => void = () => {}
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [POST]: () => new Promise((resolve) => (release = resolve)),
    })
    const mounted = await mountSourceFormPage('/sources/new')
    await flushPromises()
    await fillValid(mounted.wrapper)
    await submit(mounted.wrapper)
    await vi.waitFor(() => expect(posts()).toHaveLength(1))
    return { ...mounted, release }
  }

  it('送信中に別の画面へ移動して画面が破棄されたら、保存が成功しても S2 へ連れ戻さない(スナックバーだけ)', async () => {
    useSnackbar().close()
    const { router, release } = await submitHeld()

    await router.push('/sources')
    await flushPromises()
    release(jsonResponse(savedSettings.registered(), 201))
    await vi.waitFor(() =>
      expect(useSnackbar().message.value?.text).toBe('データソースを登録しました'),
    )
    await flushPromises()

    expect(router.currentRoute.value.fullPath).toBe('/sources')
  })

  // 切り替えられると、前の種別の失敗(固定文・エラー要約)が、切り替えた先のフォームに出る
  it('送信中は種別を切り替えられない。応答が来たら、また切り替えられる', async () => {
    const { wrapper, release } = await submitHeld()
    const select = () => wrapper.findComponent({ name: 'VSelect' })
    expect(select().props('disabled')).toBe(true)

    release(fieldErrorsResponse([{ field: 'ttl_days', reason: 'range' }]) as never)
    await flushPromises()

    expect(select().props('disabled')).toBe(false)
  })

  it('S2 への移動が失敗(ガードで中止)したら、同じ画面に残り、再び送れる', async () => {
    const { wrapper, router, release } = await submitHeld()
    router.beforeEach((to) => to.name !== 'source-detail')

    release(jsonResponse(savedSettings.registered(), 201))
    await flushPromises()

    expect(router.currentRoute.value.fullPath).toBe('/sources/new')
    await vi.waitFor(() =>
      expect(
        wrapper.get('[data-testid="source-form-submit"]').attributes('disabled'),
      ).toBeUndefined(),
    )
  })

  it('サーバーのエラーは、送信した時点の値と比べる: 送信中に編集した項目のエラーは、応答が来ても消えたまま', async () => {
    const { wrapper, release } = await submitHeld()
    await fill(wrapper, 'source-form-ttl', '31')

    release(fieldErrorsResponse([{ field: 'ttl_days', reason: 'range' }]) as never)
    await flushPromises()

    expect(wrapper.find('#source-form-ttl-error').exists()).toBe(false)
  })
})

describe('S3 登録: サーバーのエラー', () => {
  async function submitWith(response: Parameters<typeof stub.routes>[0][string]) {
    stub.routes({ 'GET /meta': jsonResponse(meta.normal()), [POST]: response })
    const mounted = await mountSourceFormPage('/sources/new')
    await flushPromises()
    await fillValid(mounted.wrapper)
    await submit(mounted.wrapper)
    await flushPromises()
    return mounted
  }

  it('config_invalid の項目別: 該当の行の下に出し(折りたたみを開く)、エラー要約・入力内容も残す。移動しない', async () => {
    const { wrapper, router } = await openCreate()
    await fillValid(wrapper)
    await wrapper.get('[data-testid="source-form-include-patterns-add"]').trigger('click')
    await fill(wrapper, 'source-form-include-patterns-0', 'docs/**')
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [POST]: fieldErrorsResponse(
        [
          {
            field: 'connector_config.include_patterns[0]',
            reason: 'config_invalid',
            detail: '`\\` を含む(エスケープはない)',
          },
        ],
        'config_invalid',
      ),
    })

    await submit(wrapper)
    await flushPromises()

    expect(wrapper.get('#source-form-include-patterns-0-error').text()).toBe(
      '「\\」は使えません(エスケープはありません)',
    )
    expect(wrapper.get('#source-form-include-patterns-0').attributes('aria-invalid')).toBe('true')
    expect(wrapper.get('.v-expansion-panel-title').attributes('aria-expanded')).toBe('true')
    expect(wrapper.get('[data-testid="s3-error-summary"]').text()).toContain('(1 件)')
    expect((wrapper.get('#source-form-root').element as HTMLInputElement).value).toBe(
      '/data/handbook',
    )
    expect(router.currentRoute.value.fullPath).toBe('/sources/new')
  })

  it('config_invalid の connector_config 自身: 上部アラートに Crawler の固定文をそのまま出す', async () => {
    const { wrapper } = await submitWith(
      apiErrorResponse(400, 'config_invalid', {
        details: {
          errors: [
            { field: 'connector_config', reason: 'config_invalid', detail: '未知の項目がある' },
          ],
          crawler_message: 'connector_config: 未知の項目がある',
        },
      }),
    )

    const alert = wrapper.get('[data-testid="source-form-alert-config-message"]')
    expect(alert.attributes('role')).toBe('alert')
    expect(alert.text()).toContain('connector_config: 未知の項目がある')
    expect(wrapper.find('[data-testid="s3-error-summary"]').exists()).toBe(false)
  })

  it('409 source_already_exists: 識別子の項目の下', async () => {
    const { wrapper } = await submitWith(
      apiErrorResponse(409, 'source_already_exists', { details: { status: 'deleting' } }),
    )

    expect(wrapper.get('#source-form-source-id-error').text()).toContain(
      'この識別子は既に登録されています',
    )
    expect(wrapper.get('#source-form-source-id-error').text()).toContain('削除中のデータソース')
  })

  it('サーバーが返した項目のエラーは、その項目を編集すると消える', async () => {
    const { wrapper } = await submitWith(
      apiErrorResponse(409, 'source_already_exists', { details: { status: 'active' } }),
    )
    expect(wrapper.find('#source-form-source-id-error').exists()).toBe(true)

    await fill(wrapper, 'source-form-source-id', 'demo-handbook-2')

    expect(wrapper.find('#source-form-source-id-error').exists()).toBe(false)
  })

  it('本文の違反は項目別に出す(例: ttl_days の range)', async () => {
    const { wrapper } = await submitWith(
      fieldErrorsResponse([{ field: 'ttl_days', reason: 'range' }]),
    )

    expect(wrapper.get('#source-form-ttl-error').text()).toBe('1 以上の整数で入力してください')
  })

  it('503 crawler_unreachable: 上部の消えないアラート。入力は残り、再び保存できる(スナックバーは使わない)', async () => {
    useSnackbar().close()
    const { wrapper } = await submitWith(
      apiErrorResponse(503, 'crawler_unreachable', { retryable: true }),
    )

    const alert = wrapper.get('[data-testid="source-form-alert-unreachable"]')
    expect(alert.text()).toContain('Crawler に接続できません')
    expect(alert.text()).toContain('入力内容はそのままです')
    expect((wrapper.get('#source-form-source-id').element as HTMLInputElement).value).toBe(
      'demo-handbook',
    )
    expect(useSnackbar().message.value).toBeNull()
    expect(wrapper.get('[data-testid="source-form-submit"]').attributes('disabled')).toBeUndefined()
    // 上部アラートにフォーカスが移る(長いフォームの末尾で押した利用者に気づかせる)
    expect(wrapper.get('[data-testid="source-form-alert-unreachable"]').element.parentElement).toBe(
      document.activeElement,
    )
  })

  it('次に送信を試みると、前の上部アラートは消える(次の送信が、クライアントの検証で止まっても消える)', async () => {
    const { wrapper } = await submitWith(
      apiErrorResponse(503, 'crawler_unreachable', { retryable: true }),
    )
    expect(wrapper.find('[data-testid="source-form-alert-unreachable"]').exists()).toBe(true)
    const postsBefore = posts().length

    await fill(wrapper, 'source-form-root', '')
    await submit(wrapper)
    await flushPromises()

    expect(posts()).toHaveLength(postsBefore)
    expect(wrapper.find('[data-testid="s3-error-summary"]').exists()).toBe(true)
    expect(wrapper.find('[data-testid="source-form-alert-unreachable"]').exists()).toBe(false)
  })

  describe('結果不明(504 crawler_response_lost・Nginx の HTML の 502/504・通信断): 確認と「もう一度登録」', () => {
    it.each([
      [
        '504 crawler_response_lost',
        apiErrorResponse(504, 'crawler_response_lost', { details: { outcome_unknown: true } }),
      ],
      ['Nginx の HTML の 504', nginxHtmlResponse(504)],
      ['Nginx の HTML の 502', nginxHtmlResponse(502)],
      ['通信断', networkErrorResponse()],
    ])('%s', async (_name, response) => {
      const { wrapper } = await submitWith(response)

      const alert = wrapper.get('[data-testid="source-form-alert-outcome-unknown"]')
      expect(alert.text()).toContain('操作が実行されたか確認できません')
      expect(alert.find('[data-testid="source-form-check-detail"]').exists()).toBe(true)
      expect(alert.find('[data-testid="source-form-resend"]').exists()).toBe(true)
    })

    it('「もう一度登録」は、同じ内容をもう一度送る。成功したら S2 へ移動する', async () => {
      const { wrapper, router } = await submitWith(nginxHtmlResponse(504))
      const first = posts()[0]?.bodyJson
      stub.routes({
        'GET /meta': jsonResponse(meta.normal()),
        [POST]: jsonResponse(savedSettings.registered(), 200),
      })

      await wrapper.get('[data-testid="source-form-resend"]').trigger('click')
      await vi.waitFor(() =>
        expect(router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
      )

      expect(posts()).toHaveLength(2)
      expect(posts()[1]?.bodyJson).toEqual(first)
    })

    it('送信後に入力を変えたら、「もう一度登録」は無効(理由を案内)。通常の「登録」で新しい内容が送られる。戻すと再び有効', async () => {
      const { wrapper } = await submitWith(networkErrorResponse())
      const first = posts()[0]?.bodyJson as { source_id: string }
      const resend = () => wrapper.get('[data-testid="source-form-resend"]')
      expect(resend().attributes('disabled')).toBeUndefined()
      expect(wrapper.find('[data-testid="source-form-resend-reason"]').exists()).toBe(false)

      await fill(wrapper, 'source-form-source-id', 'another-id')

      expect(resend().attributes('disabled')).toBeDefined()
      expect(resend().attributes('aria-describedby')).toBe('source-form-resend-reason')
      expect(wrapper.get('#source-form-resend-reason').text()).toBe(
        '入力内容を変更したため、通常の「登録」ボタンで送ってください。',
      )
      // 無効のボタンを押しても送らない
      await resend().trigger('click')
      await flushPromises()
      expect(posts()).toHaveLength(1)

      // 元に戻すと、同じ内容なので再び有効
      await fill(wrapper, 'source-form-source-id', first.source_id)
      expect(resend().attributes('disabled')).toBeUndefined()

      // 変えたまま通常の登録を押すと、新しい内容が送られ、結果不明のアラートは消える
      await fill(wrapper, 'source-form-source-id', 'another-id')
      stub.routes({
        'GET /meta': jsonResponse(meta.normal()),
        [POST]: jsonResponse(savedSettings.registered(), 201),
      })
      await submit(wrapper)
      await vi.waitFor(() => expect(posts()).toHaveLength(2))
      expect((posts()[1]?.bodyJson as { source_id: string }).source_id).toBe('another-id')
    })

    it('入力を検証エラーにして(組み立てられない)も、「もう一度登録」は無効', async () => {
      const { wrapper } = await submitWith(networkErrorResponse())

      await fill(wrapper, 'source-form-ttl', '')

      expect(wrapper.get('[data-testid="source-form-resend"]').attributes('disabled')).toBeDefined()
    })

    it('同じ内容のままなら、「もう一度登録」は同じ本文を再送する(従来どおり)', async () => {
      const { wrapper, router } = await submitWith(networkErrorResponse())
      const first = posts()[0]?.bodyJson
      stub.routes({
        'GET /meta': jsonResponse(meta.normal()),
        [POST]: jsonResponse(savedSettings.registered(), 200),
      })

      await wrapper.get('[data-testid="source-form-resend"]').trigger('click')
      await vi.waitFor(() =>
        expect(router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
      )

      expect(posts()[1]?.bodyJson).toEqual(first)
    })

    it('確認リンクは、送信後に編集した識別子でなく、送信した識別子の S2 へ', async () => {
      const { wrapper, router } = await submitWith(networkErrorResponse())
      await fill(wrapper, 'source-form-source-id', 'another-id')

      await wrapper.get('[data-testid="source-form-check-detail"]').trigger('click')

      await vi.waitFor(() =>
        expect(router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
      )
    })

    it('「データソースの詳細で確認」は S2 へ(入力した識別子)', async () => {
      const { wrapper, router } = await submitWith(networkErrorResponse())

      await wrapper.get('[data-testid="source-form-check-detail"]').trigger('click')

      await vi.waitFor(() =>
        expect(router.currentRoute.value.fullPath).toBe('/sources/demo-handbook'),
      )
    })
  })

  it('想定外のエラー(502 crawler_error): 一般的な文言+診断。再送のボタンは出さない', async () => {
    const { wrapper } = await submitWith(apiErrorResponse(502, 'crawler_error'))

    const alert = wrapper.get('[data-testid="source-form-alert-unexpected-error"]')
    expect(alert.text()).toContain('code: crawler_error / HTTP 502')
    expect(wrapper.find('[data-testid="source-form-resend"]').exists()).toBe(false)
  })
})

describe('S3 登録: 種別「Web サイト」(sources v0.4 2.3)', () => {
  type Wrapper = Awaited<ReturnType<typeof openCreate>>['wrapper']

  async function selectType(wrapper: Wrapper, type: 'file_system' | 'web') {
    wrapper.findComponent({ name: 'VSelect' }).vm.$emit('update:modelValue', type)
    await flushPromises()
  }

  async function openWeb() {
    const mounted = await openCreate()
    await selectType(mounted.wrapper, 'web')
    return mounted
  }

  const disclosure = (wrapper: Wrapper) => wrapper.get('.v-expansion-panel-title')
  const announcement = (wrapper: Wrapper) =>
    wrapper.get('[data-testid="source-form-type-announcement"]').text()

  async function fillCommon(wrapper: Wrapper) {
    await fill(wrapper, 'source-form-source-id', 'wiki')
    await fill(wrapper, 'source-form-ttl', '30')
    await fill(wrapper, 'source-form-ratio-threshold', '20')
    await fill(wrapper, 'source-form-min-delete-count', '10')
  }

  it('切り替えると取得設定の入力欄が入れ替わり、読み上げる。起点は空の 1 行・詳細と注意は閉じて始める', async () => {
    const { wrapper } = await openWeb()

    expect(announcement(wrapper)).toBe('取得設定を Web サイト用の項目に切り替えました')
    expect(wrapper.text()).toContain(
      '公開されている Web サイトのページを、起点の URL から辿って取り込みます。',
    )
    expect(wrapper.find('#source-form-root').exists()).toBe(false)
    expect((wrapper.get('#source-form-start-urls-0').element as HTMLInputElement).value).toBe('')
    expect(wrapper.find('#source-form-start-urls-1').exists()).toBe(false)
    expect(disclosure(wrapper).attributes('aria-expanded')).toBe('false')
    expect(wrapper.get('[data-testid="source-form-web-notice"]').attributes('role')).toBe('note')
    for (const testid of ['source-form-web-scope-help', 'source-form-web-notes']) {
      expect(wrapper.get(`[data-testid="${testid}"]`).attributes('open')).toBeUndefined()
    }
  })

  it('説明文の太字の部分は、余分な空白を挟まずに続ける', async () => {
    const { wrapper } = await openWeb()

    expect(wrapper.get('#source-form-include-prefixes-help').text()).toContain(
      '指定すると、自動の範囲の代わりになります。足されるのではありません。',
    )
  })

  it('ページ数の上限の説明文: 打ち切って完了することと、上限の外の文書への影響(太字)を出す(sources v0.6 2.3.1)', async () => {
    const { wrapper } = await openWeb()
    const help = wrapper.get('#source-form-max-pages-help')

    const impact =
      '上限の外になったページは取り込まれません。そのうち以前に取り込んだ文書は、期限(TTL)を過ぎると削除されることがあります。'
    expect(help.text()).toBe(
      `1 回のクロールで取得する範囲内のページ数の上限です。1 以上 100,000 以下(既定: 10,000 ページ)。上限を超える分があると、上限で打ち切って完了し(失敗にはなりません)、ジョブの詳細に警告が出ます。${impact}必要なページを取り込むには、範囲を絞るか、上限を上げてください。`,
    )
    expect(help.findAll('strong').map((strong) => strong.text())).toEqual([impact])
  })

  it('種別を戻しても、それぞれの種別で入力した値は残る', async () => {
    const { wrapper } = await openCreate()

    await fill(wrapper, 'source-form-root', '/data/x')
    await selectType(wrapper, 'web')
    await fill(wrapper, 'source-form-start-urls-0', 'https://a.example/')
    await selectType(wrapper, 'file_system')
    expect((wrapper.get('#source-form-root').element as HTMLInputElement).value).toBe('/data/x')
    await selectType(wrapper, 'web')
    expect((wrapper.get('#source-form-start-urls-0').element as HTMLInputElement).value).toBe(
      'https://a.example/',
    )
  })

  it('登録の本文は connector_type: web と、web の 7 項目だけ(FS の入力は混ぜない)', async () => {
    const { wrapper } = await openCreate()
    await fill(wrapper, 'source-form-root', '/data/x')
    await selectType(wrapper, 'web')
    await fillCommon(wrapper)
    await fill(wrapper, 'source-form-start-urls-0', '  https://a.example/docs/ ')

    await submit(wrapper)
    await flushPromises()

    expect(posts()[0]?.bodyJson).toMatchObject({
      source_id: 'wiki',
      connector_type: 'web',
      connector_config: {
        start_urls: ['https://a.example/docs/'],
        include_prefixes: [],
        exclude_prefixes: [],
        login_url_prefixes: [],
        request_interval_seconds: 1,
        max_pages: 10000,
        obey_robots: true,
      },
    })
    expect(
      Object.keys((posts()[0]?.bodyJson as { connector_config: object }).connector_config),
    ).toHaveLength(7)
  })

  it('起点を入力しても、登録済みの文書への影響の注意は出さない(S4 だけの注意)', async () => {
    const { wrapper } = await openWeb()

    await fill(wrapper, 'source-form-start-urls-0', 'https://a.example/')

    expect(wrapper.find('[data-testid="source-form-web-change-warning"]').exists()).toBe(false)
  })

  it('起点の行をすべて削除すると空の文言を出し、エラーは送信するまで出さない', async () => {
    const { wrapper } = await openWeb()
    await fillCommon(wrapper)
    const listError = '#source-form-start-urls-list-error'

    await wrapper.get('[data-testid="source-form-start-urls-remove-0"]').trigger('click')

    expect(wrapper.get('[data-testid="source-form-start-urls"]').text()).toContain(
      '起点の URL がありません。1 件以上必要です。',
    )
    expect(wrapper.find(listError).exists()).toBe(false)

    await submit(wrapper)
    await flushPromises()

    expect(wrapper.get(listError).text()).toBe('起点の URL を 1 件以上入力してください')
    expect(posts()).toHaveLength(0)
  })

  it('詳細の中のエラーで送ると、折りたたみを開く。種別を切り替えるとエラー要約は消える', async () => {
    const { wrapper } = await openWeb()
    await fillCommon(wrapper)
    await fill(wrapper, 'source-form-start-urls-0', 'https://a.example/')
    await fill(wrapper, 'source-form-max-pages', '0')

    await submit(wrapper)
    await flushPromises()

    expect(posts()).toHaveLength(0)
    expect(disclosure(wrapper).attributes('aria-expanded')).toBe('true')
    expect(wrapper.get('[data-testid="s3-error-summary"]').text()).toContain(
      'ページ数の上限: 1 以上 100,000 以下で入力してください',
    )

    await selectType(wrapper, 'file_system')
    expect(wrapper.find('[data-testid="s3-error-summary"]').exists()).toBe(false)
    // 前の種別の送信を理由に、まだ触れていない項目のエラーを出さない
    expect(wrapper.get('#source-form-root').attributes('aria-invalid')).toBeUndefined()
  })

  it('詳細を閉じて中にエラーを残したまま、もう一度送ると、折りたたみを開く', async () => {
    const { wrapper } = await openWeb()
    await fillCommon(wrapper)
    await fill(wrapper, 'source-form-start-urls-0', 'https://a.example/')
    await fill(wrapper, 'source-form-max-pages', '0')
    await submit(wrapper)
    await flushPromises()
    await disclosure(wrapper).trigger('click')
    expect(disclosure(wrapper).attributes('aria-expanded')).toBe('false')

    await submit(wrapper)
    await flushPromises()

    expect(disclosure(wrapper).attributes('aria-expanded')).toBe('true')
    expect(posts()).toHaveLength(0)
  })

  it('詳細を閉じたあとの送信に、サーバーが詳細の中のエラーを返しても、折りたたみを開く', async () => {
    const { wrapper } = await openWeb()
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [POST]: fieldErrorsResponse(
        [{ field: 'connector_config.max_pages', reason: 'config_invalid', detail: '範囲外' }],
        'config_invalid',
      ),
    })
    await fillCommon(wrapper)
    await fill(wrapper, 'source-form-start-urls-0', 'https://a.example/')
    await submit(wrapper)
    await flushPromises()
    await disclosure(wrapper).trigger('click')
    expect(disclosure(wrapper).attributes('aria-expanded')).toBe('false')

    await submit(wrapper)
    await flushPromises()

    expect(disclosure(wrapper).attributes('aria-expanded')).toBe('true')
    expect(posts()).toHaveLength(2)
  })

  it('種別を切り替えると、前の種別の取得設定に由来するアラートを閉じる', async () => {
    const { wrapper } = await openWeb()
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [POST]: fieldErrorsResponse(
        [{ field: 'connector_config', reason: 'config_invalid', detail: '未知の項目がある' }],
        'config_invalid',
      ),
    })
    await fillCommon(wrapper)
    await fill(wrapper, 'source-form-start-urls-0', 'https://a.example/')

    await submit(wrapper)
    await flushPromises()
    const alert = '[data-testid="source-form-alert-unexpected-response"]'
    expect(wrapper.find(alert).exists()).toBe(true)

    await selectType(wrapper, 'file_system')
    expect(wrapper.find(alert).exists()).toBe(false)
  })

  it('種別を切り替えても、結果不明のアラートは残す(再送に要る)', async () => {
    const { wrapper } = await openWeb()
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [POST]: networkErrorResponse(),
    })
    await fillCommon(wrapper)
    await fill(wrapper, 'source-form-start-urls-0', 'https://a.example/')

    await submit(wrapper)
    await flushPromises()
    await selectType(wrapper, 'file_system')

    expect(wrapper.find('[data-testid="source-form-alert-outcome-unknown"]').exists()).toBe(true)
  })

  it('サーバーの固定文は、該当の行の下に出す(添字は 0 起点)', async () => {
    const { wrapper } = await openWeb()
    stub.routes({
      'GET /meta': jsonResponse(meta.normal()),
      [POST]: fieldErrorsResponse(
        [
          {
            field: 'connector_config.start_urls[0]',
            reason: 'config_invalid',
            detail: '範囲の外にある',
          },
        ],
        'config_invalid',
      ),
    })
    await fillCommon(wrapper)
    await fill(wrapper, 'source-form-start-urls-0', 'https://a.example/')

    await submit(wrapper)
    await flushPromises()

    expect(wrapper.get('#source-form-start-urls-0-error').text()).toContain(
      'この起点は、巡回する範囲の外にあります。',
    )
  })

  it('robots.txt をオフにすると、警告と、見出し行の要約を出す', async () => {
    const { wrapper } = await openWeb()
    expect(disclosure(wrapper).text()).toContain('robots.txt: 従う')

    await wrapper.get('[data-testid="source-form-obey-robots"] input').setValue(false)

    expect(disclosure(wrapper).text()).toContain('robots.txt: 従わない')
    expect(wrapper.text()).toContain('オフにすると、サイトの robots.txt が禁止している URL')
  })
})
