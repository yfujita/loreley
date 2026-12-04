// O1 のリクエスト送信タブとタブ化(opensearch v0.2 1・2・3 章。E 5.5・6.8・7.8・8)。
// 実際の Query・mutation・生成クライアント・Router を通し、`fetch` だけを差し替える(E 10.1)。
// クラスタ状態タブの中身(v0.1 から変わらない)は OpenSearchPage.test.ts が検証する。
import { flushPromises, type DOMWrapper, type VueWrapper } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { RouteRecordRaw } from 'vue-router'
import { VSelect } from 'vuetify/components'

import OpenSearchPage from '@/admin/features/opensearch/pages/OpenSearchPage.vue'

import {
  apiErrorResponse,
  fieldErrorsResponse,
  hangResponse,
  jsonResponse,
  networkErrorResponse,
  nginxHtmlResponse,
  type MockResponse,
} from '../../../../../tests/support/admin/apiErrors'
import { useFetchStub, type Responder } from '../../../../../tests/support/admin/fetchStub'
import {
  opensearch,
  opensearchRequest,
} from '../../../../../tests/support/admin/fixtures/opensearch'
import { mountInLayout } from '../../../../../tests/support/admin/mount'
import { useResizeObserverStub } from '../../../../../tests/support/shared/resizeObserverStub'

const stub = useFetchStub()
useResizeObserverStub()

const STUB_PAGE = { render: () => null }
const ROUTES: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'dashboard',
    component: STUB_PAGE,
    meta: { title: 'ダッシュボード', template: 'dashboard' },
  },
  {
    path: '/opensearch',
    name: 'opensearch',
    component: OpenSearchPage,
    meta: { title: 'OpenSearch', template: 'dashboard' },
  },
]

const SEND = 'POST /opensearch/request'
const CLUSTER = 'GET /opensearch/cluster'

type Routes = Partial<Record<typeof SEND, Responder>>

async function mountPage(path = '/opensearch?tab=request', routes: Routes = {}) {
  stub.routes({
    [CLUSTER]: jsonResponse(opensearch.many()),
    [SEND]: jsonResponse(opensearchRequest.health()),
    ...routes,
  })
  const mounted = await mountInLayout(OpenSearchPage, {
    routes: ROUTES,
    initialPath: path,
    previousPath: '/',
  })
  await flushPromises()
  const { wrapper, router } = mounted

  const byLabel = (label: string): DOMWrapper<HTMLInputElement> => {
    const element = wrapper.findAll('label').find((candidate) => candidate.text().startsWith(label))
    return wrapper.find<HTMLInputElement>(`[id="${element?.attributes('for')}"]`)
  }
  return {
    ...mounted,
    path: () => byLabel('パス'),
    body: () => byLabel('リクエスト本文'),
    method: () => wrapper.findComponent(VSelect),
    form: () => wrapper.find('form[aria-label="リクエストの送信"]'),
    submitButton: () => wrapper.find('form button[type="submit"]'),
    result: () => wrapper.find('[data-testid="o1-request-result"]'),
    output: () => wrapper.find('[data-testid="o1-request-output"]'),
    live: () => wrapper.findAll('[data-testid="o1-request-live"]'),
    tabs: () => wrapper.findAll('[role="tab"]'),
    query: () => router.currentRoute.value.query,
    sent: () => stub.requests.filter((request) => request.pathname.endsWith('/opensearch/request')),
    clusterFetches: () =>
      stub.requests.filter((request) => request.pathname.endsWith('/opensearch/cluster')).length,
  }
}

type View = Awaited<ReturnType<typeof mountPage>>

/** パス(と任意で本文)を入れて「実行」する。 */
async function send(view: View, path: string, body?: string): Promise<void> {
  await view.path().setValue(path)
  if (body !== undefined) await view.body().setValue(body)
  await view.form().trigger('submit')
  await flushPromises()
}

/**
 * タブを押して、切り替わる(選択・URL の反映)まで待つ。
 * Vuetify のタブ群の選択が、2 回目以降の切替で `flushPromises` より遅れて反映されるため。
 */
async function openTab(view: View, index: number): Promise<void> {
  await view.tabs()[index]!.trigger('click')
  await vi.waitFor(() => {
    expect(view.tabs()[index]!.attributes('aria-selected')).toBe('true')
  })
  await flushPromises()
}

/** 手動で解決できる応答。送信中の状態で、入力を変えたり別の操作をしてから完了させたいときに使う。 */
function deferredResponse() {
  let resolve!: (response: MockResponse) => void
  const promise = new Promise<MockResponse>((resolvePromise) => {
    resolve = resolvePromise
  })
  return { responder: () => promise, resolve }
}

afterEach(() => {
  vi.useRealTimers()
})

function text(wrapper: Pick<VueWrapper, 'text'> | Pick<DOMWrapper<Element>, 'text'>): string {
  return wrapper.text().replace(/\s+/g, ' ')
}

describe('タブ(opensearch 1.2・1.5)', () => {
  it('2 つのタブ「クラスタ状態」「リクエスト送信」(名前つきの tablist)。既定はクラスタ状態。パネルは 1 つ', async () => {
    const view = await mountPage('/opensearch')

    expect(view.wrapper.find('[role="tablist"]').attributes('aria-label')).toBe('OpenSearch の表示')
    expect(view.tabs().map((tab) => tab.text())).toEqual(['クラスタ状態', 'リクエスト送信'])
    expect(view.tabs().map((tab) => tab.attributes('aria-selected'))).toEqual(['true', 'false'])
    expect(view.tabs().map((tab) => tab.attributes('tabindex'))).toEqual(['0', '-1'])
    const panels = view.wrapper.findAll('[role="tabpanel"]')
    expect(panels).toHaveLength(1)
    expect(panels[0]!.attributes('aria-labelledby')).toBe(view.tabs()[0]!.attributes('id'))
    expect(view.tabs()[1]!.attributes('aria-controls')).toBe(panels[0]!.attributes('id'))
    // タブは数字ボックス(件数)を持たない
    expect(view.wrapper.find('.count-tabs__count').exists()).toBe(false)
  })

  it('タブはページ見出しの下・カードの外(パネルの外)。見出し・説明文は 2 つのタブに共通', async () => {
    const view = await mountPage('/opensearch')

    const html = view.wrapper.html()
    expect(html.indexOf('page-header__description')).toBeLessThan(html.indexOf('role="tablist"'))
    expect(view.wrapper.find('[role="tabpanel"]').find('[role="tablist"]').exists()).toBe(false)
  })

  it('?tab=request で開くと、リクエスト送信タブが選択され、パネルが「リクエスト」「結果」の 2 カード', async () => {
    const view = await mountPage('/opensearch?tab=request')

    expect(view.tabs().map((tab) => tab.attributes('aria-selected'))).toEqual(['false', 'true'])
    expect(view.wrapper.find('[role="tabpanel"]').attributes('aria-labelledby')).toBe(
      view.tabs()[1]!.attributes('id'),
    )
    expect(view.wrapper.findAll('h2').map((h2) => h2.text())).toEqual(['リクエスト', '結果'])
    expect(view.wrapper.find('[data-testid="o1-cluster"]').exists()).toBe(false)
  })

  it('クラスタ状態のカードは、リクエスト送信タブの表示中は描画から外れる(v-if)', async () => {
    const view = await mountPage('/opensearch')
    expect(view.wrapper.find('[data-testid="o1-cluster"]').exists()).toBe(true)

    await openTab(view, 1)

    expect(view.wrapper.find('[data-testid="o1-cluster"]').exists()).toBe(false)
    expect(view.wrapper.find('form').exists()).toBe(true)
  })

  it('未知の tab・tab=cluster は、クラスタ状態として扱い、URL から tab を除く(replace。履歴を積まない)', async () => {
    for (const value of ['cluster', 'unknown', 'REQUEST']) {
      const view = await mountPage(`/opensearch?tab=${value}`)

      expect(view.query()).toEqual({})
      expect(view.wrapper.find('[data-testid="o1-cluster"]').exists()).toBe(true)
      expect(view.tabs()[0]!.attributes('aria-selected')).toBe('true')
      // 履歴を積んでいない: 戻ると、最初に積んだ `/`
      await view.router.back()
      await flushPromises()
      expect(view.router.currentRoute.value.path).toBe('/')
    }
  })

  it('タブの切替は push: 「戻る」で前のタブに戻る。リクエスト送信タブだけ ?tab=request を付ける', async () => {
    const view = await mountPage('/opensearch')

    await openTab(view, 1)
    expect(view.query()).toEqual({ tab: 'request' })

    await openTab(view, 0)
    expect(view.query()).toEqual({})

    await view.router.back()
    await flushPromises()
    expect(view.query()).toEqual({ tab: 'request' })
    expect(view.tabs()[1]!.attributes('aria-selected')).toBe('true')
  })

  it('q・state は両タブで URL に残る。タブを切り替えても落とさない(クラスタ状態に戻ると復元される)', async () => {
    const view = await mountPage('/opensearch?q=demo&state=red,yellow')

    await openTab(view, 1)
    expect(view.query()).toEqual({ tab: 'request', q: 'demo', state: 'red,yellow' })

    await openTab(view, 0)
    expect(view.query()).toEqual({ q: 'demo', state: 'red,yellow' })
    expect(view.wrapper.find<HTMLInputElement>('input[type="text"]').element.value).toBe('demo')
  })

  it('?tab=request&q=logs で開いても、q は URL に残る(正規化で消さない)', async () => {
    const view = await mountPage('/opensearch?tab=request&q=logs')

    expect(view.query()).toEqual({ tab: 'request', q: 'logs' })
  })

  it('q の変更は replace(タブの push と違い、履歴を積まない)。タブは落とさない', async () => {
    const view = await mountPage('/opensearch')
    await openTab(view, 1)
    await openTab(view, 0)

    // 名前の入力は 250ms の debounce の後に URL へ反映する(OpenSearchPage.test.ts と同じ流儀で、時間を進める)
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] })
    await view.wrapper.find('input[type="text"]').setValue('demo')
    await vi.advanceTimersByTimeAsync(250)
    await flushPromises()
    expect(view.query()).toEqual({ q: 'demo' })
    vi.useRealTimers()

    // 戻ると、q の変更の前の状態ではなく、1 つ前のタブ(リクエスト送信)
    await view.router.back()
    await flushPromises()
    expect(view.query().tab).toBe('request')
  })
})

describe('「最終更新」「更新」(opensearch 1.3)', () => {
  it('クラスタ状態タブだけに出す。リクエスト送信タブでは出さない', async () => {
    const view = await mountPage('/opensearch')
    expect(view.wrapper.find('.o1-page__acts').exists()).toBe(true)
    expect(view.wrapper.find('.o1-page__acts').text()).toMatch(/最終更新 .* 更新$/)

    await openTab(view, 1)

    expect(view.wrapper.find('.o1-page__acts').exists()).toBe(false)
    expect(text(view.wrapper)).not.toContain('最終更新')
    expect(view.wrapper.findAll('button').map((button) => button.text())).not.toContain('更新')

    await openTab(view, 0)
    expect(view.wrapper.find('.o1-page__acts').exists()).toBe(true)
  })

  it('?tab=request で開いたときも出さない', async () => {
    const view = await mountPage('/opensearch?tab=request')

    expect(view.wrapper.find('.o1-page__acts').exists()).toBe(false)
  })
})

describe('クラスタ状態の取得タイミング(opensearch 1.6。FARC-P-49)', () => {
  it('クラスタ状態タブで開いたら取得する', async () => {
    const view = await mountPage('/opensearch')

    expect(view.clusterFetches()).toBe(1)
  })

  it('?tab=request で開いたときは取得しない', async () => {
    const view = await mountPage('/opensearch?tab=request')

    expect(view.clusterFetches()).toBe(0)
  })

  it('?tab=request から クラスタ状態タブを開くと取得する(取得中はスケルトン。空の状態を見せない)。往復しても再取得しない', async () => {
    const view = await mountPage('/opensearch?tab=request')

    await view.tabs()[0]!.trigger('click')
    expect(view.wrapper.find('[data-testid="o1-state-empty"]').exists()).toBe(false)
    await vi.waitFor(() => {
      expect(view.wrapper.find('[data-testid="o1-cluster"]').exists()).toBe(true)
    })
    await flushPromises()
    expect(view.clusterFetches()).toBe(1)
    expect(view.wrapper.find('[data-testid="o1-cluster"]').exists()).toBe(true)

    await openTab(view, 1)
    await openTab(view, 0)
    await openTab(view, 1)
    await openTab(view, 0)

    expect(view.clusterFetches()).toBe(1)
    // 直前の取得結果と最終更新をそのまま出す
    expect(view.wrapper.find('.o1-page__acts').text()).toMatch(/最終更新 \d{4}-/)
  })

  it('クラスタ状態タブで開いて往復しても、再取得しない。再取得は「更新」の手動だけ', async () => {
    const view = await mountPage('/opensearch')

    await openTab(view, 1)
    await openTab(view, 0)
    expect(view.clusterFetches()).toBe(1)

    const refresh = view.wrapper.findAll('button').find((button) => button.text() === '更新')!
    await refresh.trigger('click')
    await flushPromises()

    expect(view.clusterFetches()).toBe(2)
  })

  it('リクエスト送信タブでは、クラスタ状態を何も取得しない(送信しても取得しない)', async () => {
    const view = await mountPage('/opensearch?tab=request')

    await send(view, '/_cluster/health')

    expect(view.clusterFetches()).toBe(0)
  })
})

describe('リクエスト送信タブのフォーム(opensearch 2.1・2.2)', () => {
  it('メソッド・パス・リクエスト本文を、ラベルで特定できる(フォームに名前がある)。初期はメソッド GET・パス空・本文空', async () => {
    const view = await mountPage()

    expect(view.form().exists()).toBe(true)
    expect(view.method().props('modelValue')).toBe('GET')
    expect(view.path().element.value).toBe('')
    expect(view.body().element.value).toBe('')
    expect(view.path().attributes('placeholder')).toBe('/_cluster/health')
    expect(view.path().attributes('autocomplete')).toBe('off')
    expect(view.path().attributes('spellcheck')).toBe('false')
    expect(text(view.wrapper)).toContain('パス必須')
    expect(view.wrapper.find('.form-field__required').text()).toBe('必須')
    expect(text(view.wrapper)).toContain(
      'メソッドは GET と HEAD だけを選べます。リクエストは、Loreley が接続している OpenSearch に送られます。',
    )
  })

  it('メソッドの選択肢は GET・HEAD の 2 つだけ(それ以外は画面で選べない)', async () => {
    const view = await mountPage()

    expect(view.method().props('items')).toEqual(['GET', 'HEAD'])
  })

  it('ヘルプ: パス・本文(GET)の文言(リクエスト全体が 1 MiB まで)', async () => {
    const view = await mountPage()

    const help = view.wrapper.findAll('.form-field p').map((p) => p.text())
    expect(help).toContain(
      '「/」から始めます(「//」で始まるパスと改行は使えません)。クエリ文字列も指定できます。例: /_cat/indices?v',
    )
    expect(help).toContain(
      '入力した文字列をそのまま送ります。GET のときだけ指定できます。リクエスト全体(JSON に包んだ大きさ)が 1 MiB までです。',
    )
  })

  it('HEAD のとき、本文欄は無効になりヘルプが切り替わる。入力済みの値は消えず、GET に戻すと使える', async () => {
    const view = await mountPage()
    await view.body().setValue('{"query":{"match_all":{}}}')

    await view.method().setValue('HEAD')
    await flushPromises()

    expect(view.body().attributes('disabled')).toBeDefined()
    expect(view.body().element.value).toBe('{"query":{"match_all":{}}}')
    expect(text(view.wrapper)).toContain(
      'HEAD ではリクエスト本文を送れないため、入力できません。メソッドを GET にすると入力できます。',
    )
    // ヘルプと結ぶ(aria-describedby)
    const describedBy = view.body().attributes('aria-describedby')!
    expect(view.wrapper.find(`[id="${describedBy}"]`).text()).toContain('HEAD では')

    await view.method().setValue('GET')
    await flushPromises()

    expect(view.body().attributes('disabled')).toBeUndefined()
    expect(view.body().element.value).toBe('{"query":{"match_all":{}}}')
    expect(text(view.wrapper)).toContain('入力した文字列をそのまま送ります。')
  })

  it('実行ボタンは「実行」。入力が足りなくても押せる(無効にしない)', async () => {
    const view = await mountPage()

    expect(view.submitButton().text()).toBe('実行')
    expect(view.submitButton().attributes('disabled')).toBeUndefined()
    expect(view.submitButton().attributes('aria-disabled')).toBeUndefined()
  })

  it('未実行の結果カードは、位置を空けて「まだリクエストを送信していません」を出す', async () => {
    const view = await mountPage()

    const empty = view.wrapper.find('[data-testid="o1-request-state-empty"]')
    expect(empty.find('h3').text()).toBe('まだリクエストを送信していません')
    expect(empty.text()).toContain(
      'メソッドとパスを入力して「実行」を押すと、OpenSearch の応答(ステータスと本文)がここに表示されます。',
    )
    expect(view.result().find('h2').text()).toBe('結果')
  })

  it('通知用の role="status" は 1 要素だけで、最初から DOM にある(実行中・完了とも同じ要素の文を書き換える)', async () => {
    const view = await mountPage()

    expect(view.live()).toHaveLength(1)
    expect(view.live()[0]!.attributes('role')).toBe('status')
    expect(view.live()[0]!.attributes('aria-live')).toBe('polite')
    expect(view.live()[0]!.attributes('aria-atomic')).toBe('true')
    expect(view.live()[0]!.text()).toBe('')
  })
})

describe('送信と結果の表示(opensearch 2.5)', () => {
  it('GET: メソッド・パス・本文(null)を JSON で POST する。クエリなし。結果はステータスのタグ・リクエスト・整形した本文', async () => {
    const view = await mountPage()

    await send(view, '/_cluster/health')

    expect(view.sent()).toHaveLength(1)
    expect(view.sent()[0]).toMatchObject({
      method: 'POST',
      pathname: '/api/admin/v1/opensearch/request',
      search: '',
      bodyJson: { method: 'GET', path: '/_cluster/health', body: null },
    })
    expect(view.wrapper.find('[data-testid="o1-request-status"]').text()).toBe('200 成功')
    const meta = view.result().find('dl')
    expect(meta.findAll('dt').map((dt) => dt.text())).toEqual(['ステータス', 'リクエスト'])
    expect(meta.findAll('dd').map((dd) => dd.text())).toEqual(['200 成功', 'GET /_cluster/health'])
    expect(view.output().element.querySelector('pre')!.textContent).toBe(
      [
        '{',
        '  "cluster_name": "demo-cluster",',
        '  "status": "green",',
        '  "timed_out": false,',
        '  "number_of_nodes": 2,',
        '  "active_shards_percent_as_number": 100.0',
        '}',
      ].join('\n'),
    )
    // 本文の領域: スクロールできるのでフォーカスでき、名前を持つ
    expect(view.output().attributes()).toMatchObject({
      role: 'region',
      'aria-label': '応答の本文',
      tabindex: '0',
    })
    // OpenSearch が返した応答でない(200)ので、補足は出さない
    expect(text(view.result())).not.toContain('OpenSearch が返した応答です')
  })

  it('本文つきの GET: 入力した文字列をそのまま送る(NDJSON など。前後の空白・末尾の改行も保つ)', async () => {
    const view = await mountPage()
    const body = '{"index":"a"}\n{"query":{"match_all":{}}}\n'

    await send(view, '/_msearch', body)

    expect(view.sent()[0]!.bodyJson).toEqual({ method: 'GET', path: '/_msearch', body })
  })

  it('HEAD は本文欄に入力があっても body: null で送る。結果の本文は「HEAD の応答には本文がありません。」', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: jsonResponse(opensearchRequest.head()),
    })
    await view.body().setValue('{"a":1}')
    await view.method().setValue('HEAD')

    await send(view, '/demo-docs-000001')

    expect(view.sent()[0]!.bodyJson).toEqual({
      method: 'HEAD',
      path: '/demo-docs-000001',
      body: null,
    })
    expect(view.output().text()).toBe('HEAD の応答には本文がありません。')
    expect(view.output().find('pre').exists()).toBe(false)
    expect(view.result().find('dl').text()).toContain('HEAD /demo-docs-000001')
  })

  it('空白だけの本文・パスの前後の空白: 本文は null、パスは空白を除いて送る', async () => {
    const view = await mountPage()

    await send(view, '  /_cat/indices?v \n', '   \n  ')

    expect(view.sent()[0]!.bodyJson).toEqual({ method: 'GET', path: '/_cat/indices?v', body: null })
    expect(view.result().find('dl').text()).toContain('GET /_cat/indices?v')
  })

  it('JSON でない本文(_cat のテキスト)は、整形せずそのまま出す', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: jsonResponse(opensearchRequest.catIndices()),
    })

    await send(view, '/_cat/indices?v')

    expect(view.output().find('pre').element.textContent).toBe(opensearchRequest.catIndices().body)
  })

  it('OpenSearch の 404 は失敗ではなく通常の結果: タグは warning・「404 クライアントエラー」、補足の文、本文まで出す', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: jsonResponse(opensearchRequest.notFound()),
    })

    await send(view, '/demo-missing-index/_search')

    const tag = view.wrapper.find('[data-testid="o1-request-status"]')
    expect(tag.text()).toBe('404 クライアントエラー')
    expect(tag.classes().join(' ')).toContain('warning-container')
    expect(text(view.result())).toContain(
      'OpenSearch が返した応答です。内容は下の本文で確認できます。',
    )
    expect(view.output().text()).toContain('index_not_found_exception')
    expect(view.wrapper.find('[data-testid="o1-request-state-error"]').exists()).toBe(false)
    expect(view.wrapper.find('[data-testid="o1-request-errors"]').exists()).toBe(false)
  })

  it('2xx は success の色・「200 成功」(タグ)', async () => {
    const view = await mountPage()

    await send(view, '/_cluster/health')

    const tag = view.wrapper.find('[data-testid="o1-request-status"]')
    expect(tag.text()).toBe('200 成功')
    expect(tag.classes().join(' ')).toContain('success-container')
  })

  it('OpenSearch の 500 は error の色・「500 サーバーエラー」で、同じく通常の結果', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: jsonResponse(opensearchRequest.serverError()),
    })

    await send(view, '/_cluster/health')

    const tag = view.wrapper.find('[data-testid="o1-request-status"]')
    expect(tag.text()).toBe('500 サーバーエラー')
    expect(tag.classes().join(' ')).toContain('error-container')
    expect(view.wrapper.find('[data-testid="o1-request-state-error"]').exists()).toBe(false)
  })

  it('切り詰め(truncated=true): 「先頭 1 MiB だけを表示しています」の注意を出し、本文は整形せずそのまま出す', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: jsonResponse(opensearchRequest.truncated()),
    })

    await send(view, '/demo-docs-000001/_search?size=10000')

    const notice = view.wrapper.find('[data-testid="o1-request-truncated"]')
    expect(notice.text()).toBe(
      '先頭 1 MiB だけを表示しています。切り詰めたため、整形せずそのまま表示しています。',
    )
    expect(view.output().find('pre').element.textContent).toBe(opensearchRequest.truncated().body)
    expect(view.live()[0]!.text()).toContain('先頭 1 MiB だけを表示しています。')
  })

  it('切り詰めでないときは注意を出さない。本文が空(HEAD 以外)は「応答の本文は空です。」', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: jsonResponse(opensearchRequest.emptyBody()),
    })

    await send(view, '/_cluster/health')

    expect(view.wrapper.find('[data-testid="o1-request-truncated"]').exists()).toBe(false)
    expect(view.output().text()).toBe('応答の本文は空です。')
  })

  it('応答の本文は文字列として描く(HTML・スクリプトも要素にしない。v-html を使わない)', async () => {
    const body =
      '<b id="injected">bold</b><img src=x onerror="alert(1)"><script>window.hacked=1</script>'
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: jsonResponse(opensearchRequest.custom({ body, content_type: 'text/html' })),
    })

    await send(view, '/x')

    expect(view.output().find('pre').element.textContent).toBe(body)
    expect(view.output().find('#injected').exists()).toBe(false)
    expect(view.output().find('img').exists()).toBe(false)
    expect(view.output().find('script').exists()).toBe(false)
  })

  it('結果の通知(role="status"): 完了時に「{メソッド} {パス} の結果。ステータス {n}。」。本文は含めない', async () => {
    const view = await mountPage()

    await send(view, '/_cluster/health')

    expect(view.live()).toHaveLength(1)
    expect(view.live()[0]!.text()).toBe('GET /_cluster/health の結果。ステータス 200。')
  })

  it('通知: 400 以上は「OpenSearch が返した応答です。」を続ける。長いパスは先頭 80 文字+「…」', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: jsonResponse(opensearchRequest.notFound()),
    })
    const longPath = `/${'a'.repeat(100)}`

    await send(view, longPath)

    expect(view.live()[0]!.text()).toBe(
      `GET ${longPath.slice(0, 80)}… の結果。ステータス 404。OpenSearch が返した応答です。`,
    )
  })

  it('結果の「リクエスト」の行は送信時の値。送信後に入力欄を書き換えても変わらない', async () => {
    const view = await mountPage()
    await send(view, '/_cluster/health')

    await view.path().setValue('/_cat/indices?v')

    expect(view.result().find('dl').text()).toContain('GET /_cluster/health')
    expect(view.result().find('dl').text()).not.toContain('/_cat/indices')
  })

  it('実行後も、フォーカスは「実行」ボタンに残す(結果の領域へ動かさない)', async () => {
    const view = await mountPage()
    const button = view.submitButton().element as HTMLButtonElement
    button.focus()

    await send(view, '/_cluster/health')

    expect(document.activeElement).toBe(button)
  })
})

describe('実行中(opensearch 2.4)', () => {
  it('初回: ボタンは「実行中…」で aria-disabled(disabled にしない)、理由の文と結ぶ。結果カードは aria-busy・スケルトン。通知を出す', async () => {
    const view = await mountPage('/opensearch?tab=request', { [SEND]: hangResponse() })

    await send(view, '/_cluster/health')

    const button = view.submitButton()
    expect(button.text()).toBe('実行中…')
    expect(button.attributes('aria-disabled')).toBe('true')
    expect(button.attributes('disabled')).toBeUndefined()
    const hint = view.wrapper.find(`[id="${button.attributes('aria-describedby')}"]`)
    expect(hint.text()).toBe(
      'OpenSearch に送信しています。完了するまで、もう一度実行することはできません。',
    )
    expect(view.result().attributes('aria-busy')).toBe('true')
    expect(view.result().findAll('.skeleton-line')).toHaveLength(3)
    expect(view.wrapper.find('[data-testid="o1-request-state-empty"]').exists()).toBe(false)
    expect(view.live()[0]!.text()).toBe('OpenSearch にリクエストを送信しています')
    expect(view.live()).toHaveLength(1)
  })

  it('実行中は二重に送らない(ボタンの再押下・フォームの再送信)', async () => {
    // パスの Enter による送信は、ブラウザがフォームの submit に変える(jsdom は変えない)ので、E2E に任せ、ここでは submit で確認する
    const view = await mountPage('/opensearch?tab=request', { [SEND]: hangResponse() })
    await send(view, '/_cluster/health')

    await view.submitButton().trigger('click')
    await view.form().trigger('submit')
    await flushPromises()

    expect(view.sent()).toHaveLength(1)
  })

  it('前回の結果があるときは、消さずに残す(進行バー)。入力欄は実行中も変更できる', async () => {
    const view = await mountPage()
    await send(view, '/_cluster/health')
    stub.routes({ [CLUSTER]: jsonResponse(opensearch.many()), [SEND]: hangResponse() })

    await send(view, '/_cat/indices?v')

    expect(view.result().attributes('aria-busy')).toBe('true')
    expect(view.result().find('[role="progressbar"]').exists()).toBe(true)
    expect(view.result().findAll('.skeleton-line')).toHaveLength(0)
    expect(view.result().find('dl').text()).toContain('GET /_cluster/health')
    expect(view.output().exists()).toBe(true)
    expect(view.path().attributes('disabled')).toBeUndefined()
  })

  it('HEAD の送信中にメソッドを GET に変えても、結果は送信時の値(HEAD /x・本文なし)のまま', async () => {
    const pending = deferredResponse()
    const view = await mountPage('/opensearch?tab=request', { [SEND]: pending.responder })
    await view.method().setValue('HEAD')
    await send(view, '/x')
    expect(view.submitButton().text()).toBe('実行中…')

    await view.method().setValue('GET')
    pending.resolve(jsonResponse(opensearchRequest.head()))
    await flushPromises()

    expect(view.result().find('dl').text()).toContain('HEAD /x')
    expect(view.output().text()).toBe('HEAD の応答には本文がありません。')
    expect(view.live()[0]!.text()).toBe('HEAD /x の結果。ステータス 200。')
  })

  it('完了すると、ボタンは「実行」に戻り、aria-busy も外れる', async () => {
    const view = await mountPage()

    await send(view, '/_cluster/health')

    expect(view.submitButton().text()).toBe('実行')
    expect(view.submitButton().attributes('aria-disabled')).toBeUndefined()
    expect(view.result().attributes('aria-busy')).toBeUndefined()
  })

  it('実行中にタブを切り替えても実行は続き、戻ると結果が出ている', async () => {
    let respond: (() => void) | undefined
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: () =>
        new Promise((resolve) => {
          respond = () => resolve(jsonResponse(opensearchRequest.health()))
        }) as never,
    })
    await send(view, '/_cluster/health')

    await openTab(view, 0)
    respond!()
    await flushPromises()
    await openTab(view, 1)

    expect(view.wrapper.find('[data-testid="o1-request-status"]').text()).toBe('200 成功')
  })
})

describe('入力の確認と 400(opensearch 2.3)', () => {
  it('パスが空: 送らず、エラー要約(role="alert")と欄の下のエラー。フォーカスは要約へ。aria-invalid・aria-describedby', async () => {
    const view = await mountPage()

    await view.form().trigger('submit')
    await flushPromises()

    expect(view.sent()).toHaveLength(0)
    const summary = view.wrapper.find('[data-testid="o1-request-errors"]')
    expect(summary.attributes('role')).toBe('alert')
    expect(summary.text()).toContain('入力内容を確認してください(1 件)')
    expect(summary.text()).toContain('パス: パスを入力してください')
    expect(document.activeElement).toBe(summary.element)
    expect(view.path().attributes('aria-invalid')).toBe('true')
    const describedBy = view.path().attributes('aria-describedby')!.split(' ')
    const errorText = describedBy.map((id) => view.wrapper.find(`[id="${id}"]`).text())
    expect(errorText.join(' ')).toContain('パスを入力してください')
    expect(view.wrapper.find('.form-field__error').text()).toBe('パスを入力してください')
  })

  it.each([
    ['「/」で始まらない', '_cluster/health'],
    ['「//」で始まる', '//example.com/x'],
    ['制御文字(タブ)を含む', '/a\tb'],
  ])(
    'パスが %s: 送らず「パスは「/」から始めて入力してください(例: /_cluster/health)」',
    async (_name, path) => {
      const view = await mountPage()

      await send(view, path)

      expect(view.sent()).toHaveLength(0)
      expect(view.wrapper.find('.form-field__error').text()).toBe(
        'パスは「/」から始めて入力してください(例: /_cluster/health)',
      )
      expect(view.live()[0]!.text()).toBe('')
    },
  )

  it('エラーの欄を編集し始めると、その欄のエラーと要約が消える', async () => {
    const view = await mountPage()
    await view.form().trigger('submit')
    await flushPromises()
    expect(view.wrapper.find('[data-testid="o1-request-errors"]').exists()).toBe(true)

    await view.path().setValue('/')
    await flushPromises()

    expect(view.wrapper.find('[data-testid="o1-request-errors"]').exists()).toBe(false)
    expect(view.path().attributes('aria-invalid')).toBeUndefined()
    expect(view.wrapper.find('.form-field__error').exists()).toBe(false)
  })

  it('要約のリンクを押すと、その欄にフォーカスが移る', async () => {
    const view = await mountPage()
    await view.form().trigger('submit')
    await flushPromises()

    await view.wrapper.find('[data-testid="o1-request-errors"] a').trigger('click')
    await flushPromises()

    expect(document.activeElement).toBe(view.path().element)
  })

  it('入力エラーでは結果のカードを変えない(前回の結果が残る)', async () => {
    const view = await mountPage()
    await send(view, '/_cluster/health')

    await send(view, 'bad')

    expect(view.wrapper.find('[data-testid="o1-request-status"]').text()).toBe('200 成功')
    expect(view.result().find('dl').text()).toContain('GET /_cluster/health')
    expect(view.sent()).toHaveLength(1)
  })

  it('サーバーの 400(path / format)も同じ文言・同じ見せ方で入力欄に写す。結果は変えない', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: fieldErrorsResponse([{ field: 'path', reason: 'format' }]),
    })

    // 画面側の確認をすり抜ける形(サーバーを正とする)で送る
    await send(view, '/ok')

    expect(view.sent()).toHaveLength(1)
    expect(view.wrapper.find('.form-field__error').text()).toBe(
      'パスは「/」から始めて入力してください(例: /_cluster/health)',
    )
    expect(view.wrapper.find('[data-testid="o1-request-errors"]').text()).toContain(
      'パス: パスは「/」から始めて入力してください',
    )
    expect(view.wrapper.find('[data-testid="o1-request-state-empty"]').exists()).toBe(true)
    expect(view.wrapper.find('[data-testid="o1-request-state-error"]').exists()).toBe(false)
    // 画面側の確認のエラーと同じく、フォーカスはエラー要約に移る
    expect(document.activeElement).toBe(
      view.wrapper.find('[data-testid="o1-request-errors"]').element,
    )
  })

  it('サーバーの 400(body / exclusive)は本文欄のエラー', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: fieldErrorsResponse([{ field: 'body', reason: 'exclusive' }]),
    })

    await send(view, '/ok', '{"a":1}')

    expect(view.wrapper.find('.form-field__error').text()).toBe(
      'HEAD ではリクエスト本文を送れません。本文を空にするか、メソッドを GET にしてください',
    )
    expect(view.body().attributes('aria-invalid')).toBe('true')
  })

  it('サーバーの 400(method / unsupported)は、メソッド欄のエラー', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: fieldErrorsResponse([{ field: 'method', reason: 'unsupported' }]),
    })

    await send(view, '/ok')

    expect(view.wrapper.find('.form-field__error').text()).toBe(
      'メソッドは GET か HEAD を選んでください',
    )
  })

  it('details のない 400(リクエスト全体が 1 MiB 超など)は、想定外にせず、要約だけに出す', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: apiErrorResponse(400, 'invalid_request'),
    })

    await send(view, '/ok', 'x')

    const summary = view.wrapper.find('[data-testid="o1-request-errors"]')
    expect(summary.text()).toContain(
      'リクエストの内容が正しくありません。リクエスト全体(JSON に包んだ大きさ)が 1 MiB 以内か確認してください',
    )
    expect(view.wrapper.find('.form-field__error').exists()).toBe(false)
    expect(view.wrapper.find('[data-testid="o1-request-state-error"]').exists()).toBe(false)
    // 診断(想定外の表示)を出さない
    expect(text(view.wrapper)).not.toContain('code:')
  })

  it('details のない 400 の要約は、パスを編集し始めると消える(どの欄を編集しても、項目に紐づかないエラーは消す)', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: apiErrorResponse(400, 'invalid_request'),
    })
    await send(view, '/ok', 'x')
    expect(view.wrapper.find('[data-testid="o1-request-errors"]').exists()).toBe(true)

    await view.path().setValue('/ok2')
    await flushPromises()

    expect(view.wrapper.find('[data-testid="o1-request-errors"]').exists()).toBe(false)
  })

  it('HEAD+本文の 400(body / exclusive)は、メソッドを GET に切り替えると本文欄のエラーが消える', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: fieldErrorsResponse([{ field: 'body', reason: 'exclusive' }]),
    })
    await view.body().setValue('{"a":1}')
    await view.method().setValue('HEAD')
    await send(view, '/ok')
    expect(view.wrapper.find('.form-field__error').exists()).toBe(true)

    await view.method().setValue('GET')
    await flushPromises()

    expect(view.wrapper.find('.form-field__error').exists()).toBe(false)
    expect(view.wrapper.find('[data-testid="o1-request-errors"]').exists()).toBe(false)
    expect(view.body().attributes('aria-invalid')).toBeUndefined()
  })

  describe('実行中に入力を書き換えたとき(サーバーの 400 は、送信時から変わっていない項目だけに出す)', () => {
    const SUMMARY = '[data-testid="o1-request-errors"]'

    it('(a) 本文を書き換えたら、本文のエラーは出ない。要約も出ず、フォーカスも動かさない', async () => {
      const pending = deferredResponse()
      const view = await mountPage('/opensearch?tab=request', { [SEND]: pending.responder })
      await send(view, '/ok', 'x')
      await view.body().setValue('y')
      view.path().element.focus()

      pending.resolve(fieldErrorsResponse([{ field: 'body', reason: 'range' }]))
      await flushPromises()

      expect(view.wrapper.find('.form-field__error').exists()).toBe(false)
      expect(view.body().attributes('aria-invalid')).toBeUndefined()
      expect(view.wrapper.find(SUMMARY).exists()).toBe(false)
      expect(document.activeElement).toBe(view.path().element)
      // 完了した状態に戻る(結果は変えない)
      expect(view.submitButton().text()).toBe('実行')
      expect(view.live()[0]!.text()).toBe('')
    })

    it('(b) 別の項目(パス)だけ書き換えたら、変えていない本文のエラーは出る', async () => {
      const pending = deferredResponse()
      const view = await mountPage('/opensearch?tab=request', { [SEND]: pending.responder })
      await send(view, '/ok', 'x')
      await view.path().setValue('/other')

      pending.resolve(fieldErrorsResponse([{ field: 'body', reason: 'range' }]))
      await flushPromises()

      expect(view.wrapper.find('.form-field__error').text()).toBe(
        'この項目の内容を確認してください',
      )
      expect(view.body().attributes('aria-invalid')).toBe('true')
      expect(view.path().attributes('aria-invalid')).toBeUndefined()
      expect(document.activeElement).toBe(view.wrapper.find(SUMMARY).element)
    })

    it('(c) 項目に紐づかない 400 は、入力を書き換えていても要約に出る', async () => {
      const pending = deferredResponse()
      const view = await mountPage('/opensearch?tab=request', { [SEND]: pending.responder })
      await send(view, '/ok', 'x')
      await view.path().setValue('/other')
      await view.body().setValue('y')

      pending.resolve(apiErrorResponse(400, 'invalid_request'))
      await flushPromises()

      expect(view.wrapper.find(SUMMARY).text()).toContain('1 MiB 以内か確認')
      expect(view.wrapper.find('.form-field__error').exists()).toBe(false)
      expect(document.activeElement).toBe(view.wrapper.find(SUMMARY).element)
    })

    it('(d) HEAD+本文の exclusive は、実行中にメソッドを GET に変えたら出ない', async () => {
      const pending = deferredResponse()
      const view = await mountPage('/opensearch?tab=request', { [SEND]: pending.responder })
      await view.body().setValue('{"a":1}')
      await view.method().setValue('HEAD')
      await send(view, '/ok')
      await view.method().setValue('GET')

      pending.resolve(fieldErrorsResponse([{ field: 'body', reason: 'exclusive' }]))
      await flushPromises()

      expect(view.wrapper.find('.form-field__error').exists()).toBe(false)
      expect(view.wrapper.find(SUMMARY).exists()).toBe(false)
    })
  })

  it('表にない reason は、該当の欄に「この項目の内容を確認してください」', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: fieldErrorsResponse([{ field: 'path', reason: 'range' }]),
    })

    await send(view, '/ok')

    expect(view.wrapper.find('.form-field__error').text()).toBe('この項目の内容を確認してください')
  })
})

describe('503 等(opensearch 2.6。E 6.8)', () => {
  const FAILURES = [
    ['503 unavailable', apiErrorResponse(503, 'unavailable', { retryable: true })],
    ['通信断(network)', networkErrorResponse()],
    ['Nginx の HTML(502)', nginxHtmlResponse(502)],
  ] as const

  it.each(FAILURES)(
    '%s: 結果カードの中にエラーブロック(role="alert")。再試行ボタンなし。入力は残る',
    async (_name, failure) => {
      const view = await mountPage('/opensearch?tab=request', { [SEND]: failure })

      await send(view, '/_cluster/health', '{"a":1}')

      const block = view.wrapper.find('[data-testid="o1-request-state-error"]')
      expect(view.result().find('[data-testid="o1-request-state-error"]').exists()).toBe(true)
      expect(block.attributes('role')).toBe('alert')
      expect(block.find('h3').text()).toBe('リクエストを送信できません')
      expect(block.text()).toContain(
        'OpenSearch に接続できなかったか、応答が返りませんでした。入力内容は残っています。しばらくしてから、もう一度「実行」を押してください。解消しない場合は、ダッシュボードで opensearch と api の状態を確認してください。',
      )
      expect(block.text()).toMatch(/試行時刻 \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}/)
      // 「再試行」は置かない。ダッシュボードへの導線は置く
      expect(block.findAll('button, a').map((el) => el.text())).toEqual(['ダッシュボードを開く'])
      expect(text(view.wrapper)).not.toContain('再試行')
      // 入力は残る
      expect(view.path().element.value).toBe('/_cluster/health')
      expect(view.body().element.value).toBe('{"a":1}')
      // エラーは role="alert" が読むので、通知用の要素は空
      expect(view.live()[0]!.text()).toBe('')
      // 書き込みの「結果不明」の文言を出さない(POST でも)
      expect(text(view.wrapper)).not.toContain('結果不明')
      expect(text(view.wrapper)).not.toContain('操作が実行されたか')
      // 自動で送り直さない
      expect(view.sent()).toHaveLength(1)
    },
  )

  it('想定外の code(internal_error)は、同じエラーブロックに診断(code と HTTP ステータス)を添える', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: apiErrorResponse(500, 'internal_error'),
    })

    await send(view, '/_cluster/health')

    const block = view.wrapper.find('[data-testid="o1-request-state-error"]')
    expect(block.text()).toContain('code: internal_error / HTTP 500')
  })

  it('unavailable は診断を添えない(想定内)', async () => {
    const view = await mountPage('/opensearch?tab=request', {
      [SEND]: apiErrorResponse(503, 'unavailable', { retryable: true }),
    })

    await send(view, '/_cluster/health')

    expect(view.wrapper.find('[data-testid="o1-request-state-error"]').text()).not.toContain(
      'code:',
    )
  })

  it('前回の結果があるとき、503 で結果はエラーブロックに置き換わる(前回の結果は消える)。次に成功するとまた結果が出る', async () => {
    const view = await mountPage()
    await send(view, '/_cluster/health')
    expect(view.output().exists()).toBe(true)
    stub.routes({ [CLUSTER]: jsonResponse(opensearch.many()), [SEND]: networkErrorResponse() })

    await send(view, '/_cat/indices?v')

    expect(view.output().exists()).toBe(false)
    expect(view.wrapper.find('[data-testid="o1-request-status"]').exists()).toBe(false)
    expect(view.wrapper.find('[data-testid="o1-request-state-error"]').exists()).toBe(true)

    stub.routes({
      [CLUSTER]: jsonResponse(opensearch.many()),
      [SEND]: jsonResponse(opensearchRequest.catIndices()),
    })
    await send(view, '/_cat/indices?v')

    expect(view.wrapper.find('[data-testid="o1-request-state-error"]').exists()).toBe(false)
    expect(view.wrapper.find('[data-testid="o1-request-status"]').text()).toBe('200 成功')
  })

  it('成功 → 503 のあとの再実行中は、前回(成功)の結果を出さず、スケルトンを出す', async () => {
    const view = await mountPage()
    await send(view, '/_cluster/health')
    stub.routes({ [CLUSTER]: jsonResponse(opensearch.many()), [SEND]: networkErrorResponse() })
    await send(view, '/_cat/indices?v')
    expect(view.wrapper.find('[data-testid="o1-request-state-error"]').exists()).toBe(true)
    stub.routes({ [CLUSTER]: jsonResponse(opensearch.many()), [SEND]: hangResponse() })

    await send(view, '/_cat/indices?v')

    expect(view.result().attributes('aria-busy')).toBe('true')
    expect(view.output().exists()).toBe(false)
    expect(view.wrapper.find('[data-testid="o1-request-status"]').exists()).toBe(false)
    expect(view.wrapper.find('[data-testid="o1-request-state-error"]').exists()).toBe(false)
    expect(view.result().findAll('.skeleton-line')).toHaveLength(3)
  })

  it('エラーブロックの「ダッシュボードを開く」は D1 へ', async () => {
    const view = await mountPage('/opensearch?tab=request', { [SEND]: networkErrorResponse() })
    await send(view, '/_cluster/health')
    const link = view.wrapper.find('[data-testid="o1-request-state-error"] a')

    expect(link.attributes('href')).toBe('/')
  })
})

describe('保持(opensearch 2.7。E 8)', () => {
  it('タブを往復しても、入力(メソッド・パス・本文)と最後の結果が残る', async () => {
    const view = await mountPage()
    await view.body().setValue('{"keep":"me"}')
    await view.method().setValue('HEAD')
    await send(view, '/demo-docs-000001')

    await openTab(view, 0)
    expect(view.form().exists()).toBe(false)
    await openTab(view, 1)

    expect(view.method().props('modelValue')).toBe('HEAD')
    expect(view.path().element.value).toBe('/demo-docs-000001')
    expect(view.body().element.value).toBe('{"keep":"me"}')
    expect(view.wrapper.find('[data-testid="o1-request-status"]').text()).toBe('200 成功')
    expect(view.result().find('dl').text()).toContain('HEAD /demo-docs-000001')
  })

  it('「戻る」「進む」でタブが切り替わっても、入力と結果は消えない', async () => {
    const view = await mountPage('/opensearch')
    await openTab(view, 1)
    await send(view, '/_cluster/health')

    await view.router.back()
    await flushPromises()
    await view.router.forward()
    await flushPromises()

    expect(view.path().element.value).toBe('/_cluster/health')
    expect(view.wrapper.find('[data-testid="o1-request-status"]').exists()).toBe(true)
  })

  it('入力と結果は、URL にも localStorage・sessionStorage にも入れない', async () => {
    const view = await mountPage()

    await send(view, '/_cluster/health', '{"secret":"value"}')

    expect(view.query()).toEqual({ tab: 'request' })
    expect(JSON.stringify({ ...localStorage })).not.toMatch(/health|secret/)
    expect(JSON.stringify({ ...sessionStorage })).not.toMatch(/health|secret/)
  })

  it('画面を離れて戻ると消える(ページの composable は画面の生存期間だけ)', async () => {
    const view = await mountPage()
    await send(view, '/_cluster/health')

    view.wrapper.unmount()
    const returned = await mountPage('/opensearch?tab=request')

    expect(returned.path().element.value).toBe('')
    expect(returned.wrapper.find('[data-testid="o1-request-state-empty"]').exists()).toBe(true)
  })
})
