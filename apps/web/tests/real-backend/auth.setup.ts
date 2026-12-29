// 全テストの前に 1 回、初期管理者でログインして初回のパスワード変更を済ませ、セッションを保存する。
// 要変更の間は Admin・Search API が 403 になるので、これがないとどのテストも始められない。
import { expect, test as setup, type APIResponse } from '@playwright/test'

import { POLL_INTERVALS_MS } from './support/adminApi'
import { readRealBackendEnvironment } from './support/environment'
import {
  ADMIN_PASSWORD,
  ADMIN_STORAGE_STATE,
  ADMIN_USERNAME,
  INITIAL_ADMIN_PASSWORD,
} from './support/session'

/** api は healthy になった後、背景で初期管理者を作る。それまでは 503 `setup_incomplete`。 */
const INITIAL_ADMIN_TIMEOUT_MS = 30_000

setup('初期管理者の初回パスワード変更を済ませ、セッションを保存する', async ({ playwright }) => {
  const { origin } = readRealBackendEnvironment()
  const request = await playwright.request.newContext({
    baseURL: `${origin}/api/auth/v1/`,
    extraHTTPHeaders: { Origin: origin },
  })
  const logIn = (password: string): Promise<APIResponse> =>
    request.post('login', { data: { username: ADMIN_USERNAME, password } })

  // CI のやり直しでは変更が済んでいるので、先に変更後のパスワードを試す。
  let response!: APIResponse
  await expect
    .poll(
      async () => {
        response = await logIn(ADMIN_PASSWORD)
        return response.status()
      },
      { timeout: INITIAL_ADMIN_TIMEOUT_MS, intervals: POLL_INTERVALS_MS },
    )
    .not.toBe(503)

  if (response.status() === 401) {
    const initialLogin = await logIn(INITIAL_ADMIN_PASSWORD)
    expect(initialLogin.status(), await initialLogin.text()).toBe(200)
    response = await request.put('password', {
      data: { current_password: INITIAL_ADMIN_PASSWORD, new_password: ADMIN_PASSWORD },
    })
  }
  expect(response.status(), await response.text()).toBe(200)

  await request.storageState({ path: ADMIN_STORAGE_STATE })
  await request.dispose()
})
