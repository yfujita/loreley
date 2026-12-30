import { DOMWrapper, flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { setupVuetify } from '@/account/app/setupVuetify'
import { leavePage } from '@/shared/lib/pageNavigation'

import {
  authError,
  GUEST_ME,
  jsonResponder,
  ME,
  networkFailure,
  noContent,
  useAuthFetchStub,
} from '../../../tests/support/shared/authFetchStub'
import TokensPage from './TokensPage.vue'

const stub = useAuthFetchStub()

const token = (index: number) => ({
  token_id: `id-${index}`,
  name: `token-${index}`,
  created_at: '2026-12-29T00:00:00Z',
  expires_at: '2027-03-29T00:00:00Z',
})
const list = (count: number) =>
  jsonResponder({ items: Array.from({ length: count }, (_, index) => token(index)) })

async function settle(): Promise<void> {
  await flushPromises()
  await new Promise((resolve) => window.setTimeout(resolve, 0))
  await flushPromises()
}

async function openPage(): Promise<VueWrapper> {
  const page = mount(TokensPage, {
    attachTo: document.body,
    global: { plugins: [setupVuetify()] },
  })
  await settle()
  return page
}

/** account の App と同じく guest を使わない画面にして、開いた直後のタブ(読み込み直したモジュール)で開く。 */
async function openInNewTabWithoutGuest() {
  vi.resetModules()
  const { disallowGuestInTab } = await import('@/shared/api/tabUser')
  const { discardPage } = await import('@/shared/lib/pageNavigation')
  const { setupVuetify } = await import('@/account/app/setupVuetify')
  const { default: NewTokensPage } = await import('./TokensPage.vue')
  disallowGuestInTab()
  const page = mount(NewTokensPage, {
    attachTo: document.body,
    global: { plugins: [setupVuetify()] },
  })
  await settle()
  return { page, discardPage: vi.mocked(discardPage) }
}

const body = () => new DOMWrapper(document.body)
const issueButton = (page: VueWrapper) => page.get('button[type="submit"]')
const dialogButton = (testid: string, text: string) =>
  body()
    .get(`[data-testid="${testid}"]`)
    .findAll('button')
    .find((button) => button.text() === text)!

/** 実際のブラウザと同じく、押したボタンにフォーカスを置いてから開く。 */
async function openDeleteDialog(page: VueWrapper): Promise<void> {
  const button = page.get<HTMLButtonElement>('button[aria-label="削除(token-0)"]')
  button.element.focus()
  await button.trigger('click')
  await settle()
}

async function issue(page: VueWrapper, name: string, days = '90'): Promise<void> {
  await page.get('#a3-name').setValue(name)
  await page.get('#a3-days').setValue(days)
  await page.get('form').trigger('submit')
  await settle()
}

describe('TokensPage', () => {
  beforeEach(() => {
    stub.routes({ 'GET /me': jsonResponder(ME), 'GET /tokens': list(1) })
  })

  it('一覧と件数を出す。0 件は空の案内', async () => {
    const page = await openPage()
    expect(page.get('[data-testid="a3-list"]').text()).toContain('token-0')
    expect(page.text()).toContain('1 / 20 個')

    stub.routes({ 'GET /tokens': list(0) })
    const empty = await openPage()
    expect(empty.text()).toContain('API トークンはまだありません')
  })

  it('未ログインなら、フォームと一覧を出さずにログイン画面へ移る', async () => {
    window.history.replaceState(null, '', '/account/tokens')
    stub.routes({ 'GET /me': jsonResponder(GUEST_ME) })

    const { page, discardPage } = await openInNewTabWithoutGuest()

    expect(discardPage).toHaveBeenCalledExactlyOnceWith('/account/login?next=/account/tokens')
    expect(page.find('form').exists()).toBe(false)
    expect(page.text()).not.toContain('発行済みのトークン')
    expect(stub.requests.filter((request) => request.path === '/tokens')).toEqual([])
  })

  it('利用者を読めなくても、フォームと一覧を出す', async () => {
    stub.routes({ 'GET /me': authError(503, 'unavailable') })

    const page = await openPage()

    expect(page.find('form').exists()).toBe(true)
    expect(page.get('[data-testid="a3-list"]').text()).toContain('token-0')
    expect(leavePage).not.toHaveBeenCalled()
  })

  it('一覧の取得の失敗は「再試行」で読み直せる', async () => {
    stub.routes({ 'GET /tokens': authError(503, 'unavailable') })
    const page = await openPage()
    expect(page.text()).toContain('API トークンの一覧を取得できません')

    stub.routes({ 'GET /tokens': list(1) })
    await page
      .findAll('button')
      .find((button) => button.text() === '再試行')!
      .trigger('click')
    await settle()

    expect(page.text()).toContain('token-0')
    expect(document.activeElement?.textContent).toBe('発行済みのトークン')
  })

  it.each([
    ['拒否', authError(503, 'unavailable'), 'サーバーに接続できません'],
    ['応答なし', networkFailure, '発行できたか確認できません'],
  ])('発行の失敗(%s)は、アラートへフォーカスを移す', async (_name, responder, text) => {
    stub.routes({ 'POST /tokens': responder })
    const page = await openPage()

    await issue(page, 'x')

    expect(document.activeElement?.textContent).toContain(text)
    expect(document.activeElement?.getAttribute('tabindex')).toBe('-1')
  })

  it('入力の違反は送らない', async () => {
    const page = await openPage()

    await issue(page, '', '0')

    expect(page.text()).toContain('1〜100 文字で入力してください')
    expect(page.text()).toContain('1〜365 の整数で入力してください')
    expect(stub.requests.filter((request) => request.method === 'POST')).toHaveLength(0)
  })

  it('発行したトークンはダイアログにだけ出し、閉じたら DOM から消す', async () => {
    stub.routes({ 'POST /tokens': jsonResponder({ ...token(9), token: 'lrly_secret' }, 201) })
    const page = await openPage()

    await issue(page, 'Claude Code', '30')

    const values = () =>
      [...document.querySelectorAll<HTMLInputElement>('input, textarea')].map(
        (element) => element.value,
      )
    expect(stub.requests.find((request) => request.method === 'POST')?.body).toEqual({
      name: 'Claude Code',
      expires_in_days: 30,
    })
    expect(values()).toContain('lrly_secret')
    expect(values().join('\n')).toContain('"Authorization: Bearer lrly_secret"')

    await dialogButton('dlg-token-issued', '閉じる').trigger('click')
    await settle()

    expect(values().join('\n')).not.toContain('lrly_secret')
    expect(document.activeElement).toBe(issueButton(page).element)
  })

  it('コピーの失敗は、読み上げられるように alert で示す', async () => {
    stub.routes({ 'POST /tokens': jsonResponder({ ...token(9), token: 'lrly_secret' }, 201) })
    // jsdom には `navigator.clipboard` がない(HTTP の別ホストと同じ)。
    const page = await openPage()
    await issue(page, 'x')

    await body().get('[aria-label="トークンをコピー"]').trigger('click')
    await settle()

    expect(body().get('[data-testid="dlg-token-issued"]').text()).toContain(
      'コピーできませんでした',
    )
    expect(
      body()
        .findAll('[data-testid="dlg-token-issued"] [role="alert"]')
        .some((alert) => alert.text().startsWith('コピーできませんでした')),
    ).toBe(true)
  })

  it('20 個あると「発行」を無効にして理由を結ぶ', async () => {
    stub.routes({ 'GET /tokens': list(20) })

    const page = await openPage()

    const button = issueButton(page)
    expect(button.attributes('disabled')).toBeDefined()
    expect(page.get(`[id="${button.attributes('aria-describedby')}"]`).text()).toContain(
      '発行できるのは 20 個までです。',
    )
  })

  it('409 は一覧を読み直して「発行」を無効にする', async () => {
    stub.routes({ 'POST /tokens': authError(409, 'token_limit_reached') })
    const page = await openPage()

    await issue(page, 'x')

    expect(issueButton(page).attributes('disabled')).toBeDefined()
    expect(stub.requests.filter((request) => request.path === '/tokens')).toHaveLength(3)
    // 「発行」は押せないままなので、見出しへ移る。
    expect(document.activeElement?.textContent).toBe('トークンを発行')
  })

  it('発行の応答が届かなければ、確認できない旨を出して一覧を読み直す', async () => {
    stub.routes({ 'POST /tokens': networkFailure })
    const page = await openPage()

    await issue(page, 'x')

    expect(page.text()).toContain('発行できたか確認できません')
    expect(stub.requests.filter((request) => request.path === '/tokens')).toHaveLength(3)
  })

  it.each([
    ['成功', noContent],
    ['すでにない(404)', authError(404, 'token_not_found')],
  ])('削除の%sは、閉じて一覧を読み直し、見出しへ移る', async (_name, responder) => {
    stub.routes({ 'DELETE /tokens/id-0': responder })
    const page = await openPage()

    await openDeleteDialog(page)
    stub.routes({ 'GET /tokens': list(0) })
    await dialogButton('dlg-token-delete', '削除').trigger('click')
    await settle()

    expect(page.text()).toContain('API トークンはまだありません')
    expect(document.activeElement?.textContent).toBe('発行済みのトークン')
  })

  it('削除の失敗は、ダイアログの中に出す', async () => {
    stub.routes({ 'DELETE /tokens/id-0': authError(503, 'unavailable') })
    const page = await openPage()

    await openDeleteDialog(page)
    await dialogButton('dlg-token-delete', '削除').trigger('click')
    await settle()

    expect(body().get('[data-testid="dlg-token-delete"]').text()).toContain(
      'サーバーに接続できません',
    )
  })
})
