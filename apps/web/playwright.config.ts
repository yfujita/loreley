import { defineConfig, devices } from '@playwright/test'

import {
  E2E_ACCOUNT_BASE_URL,
  E2E_ACCOUNT_PORT,
  E2E_BASE_URL,
  E2E_CHAT_BASE_URL,
  E2E_CHAT_PORT,
  E2E_PORT,
  E2E_SEARCH_BASE_URL,
  E2E_SEARCH_PORT,
} from './tests/support/shared/e2eServer'

// E2E 専用のポート(tests/support/shared/e2eServer.ts)。(設計 E 10.2 は 5173・reuseExistingServer: !CI。
// 起動中の dev サーバーを使うと、転送先が実環境のまま モックの漏れが実 API に届くため、専用ポート・再利用なしに変えた。)

// 実環境に届かない転送先。モックの漏れた /api/ 要求が、実際の API に届かず失敗する(多重防御)。
// Chat API の転送先は別の指定なので、4 つの dev サーバーの全部に両方を渡す。
const UNREACHABLE_API_ENV = {
  LORELEY_DEV_API_TARGET: 'http://127.0.0.1:1',
  LORELEY_DEV_CHAT_API_TARGET: 'http://127.0.0.1:1',
}

export default defineConfig({
  testDir: 'tests/e2e',
  // dev サーバーを、テストの前に温める(冷えた状態で複数のワーカーが同時に読み込むと、最初のテストが時間切れになることがある)。
  // webServer の起動後に実行される。
  globalSetup: './tests/e2e/globalSetup.ts',
  // dev サーバーは、画面ごとに多数のモジュールを読み込む。マシンの負荷が高いと 30 秒(既定)の近くまでかかるテストがある
  // (`page.goto` の時間切れ)。待ち時間だけを伸ばし、`expect` の時間切れ(5 秒)は変えない。
  timeout: 60_000,
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  // CI のときだけ、失敗を 2 回までやり直す。やり直して成功したテストは flaky として集計される(.github/workflows/ci.yml の e2e-report)。
  // ローカルでは、失敗を隠さないよう、やり直さない。
  retries: process.env.CI ? 2 : 0,
  // CI はシャードごとに blob を出し、e2e-report ジョブが結合して HTML・JSON にする。ローカルは従来の既定(list)のまま。
  reporter: process.env.CI ? [['blob'], ['list']] : 'list',
  use: {
    // Admin の base URL(プロジェクト `chromium` が使う)。末尾のスラッシュが要る。遷移は先頭にスラッシュのない相対パス(`goto('sources')`)で書く。
    baseURL: E2E_BASE_URL,
    timezoneId: 'Asia/Tokyo',
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      // testDir(tests/e2e)の下の Search・Chat・account の spec を除く。Playwright は文字列の testIgnore を絶対パスと照合するので、
      // 'search/**' だとチェックアウト先のパスに search という名前のディレクトリがあるとき Admin の spec がすべて外れる(SFE 9.2)。
      testIgnore: ['**/tests/e2e/search/**', '**/tests/e2e/chat/**', '**/tests/e2e/account/**'],
      use: { ...devices['Desktop Chrome'] },
    },
    {
      name: 'search-chromium',
      testDir: 'tests/e2e/search',
      // webServer が配列のときは baseURL を明示する(トップレベルの値は Admin のもの)。
      use: { ...devices['Desktop Chrome'], baseURL: E2E_SEARCH_BASE_URL },
    },
    {
      name: 'chat-chromium',
      testDir: 'tests/e2e/chat',
      use: { ...devices['Desktop Chrome'], baseURL: E2E_CHAT_BASE_URL },
    },
    {
      name: 'account-chromium',
      testDir: 'tests/e2e/account',
      use: { ...devices['Desktop Chrome'], baseURL: E2E_ACCOUNT_BASE_URL },
    },
  ],
  // webServer はトップレベルだけの設定で、`--project` やパスで絞っても全部が起動する(Admin の E2E だけでもほかのサーバーが起動する)。
  webServer: [
    {
      command: `npm run dev -- --port ${E2E_PORT} --strictPort`,
      url: E2E_BASE_URL,
      reuseExistingServer: false,
      env: UNREACHABLE_API_ENV,
    },
    {
      command: `npm run dev:search -- --port ${E2E_SEARCH_PORT} --strictPort`,
      // `/` と `/search`(末尾スラッシュなし)は 302・404 になるので、起動の確認は `/search/` で行う。
      url: E2E_SEARCH_BASE_URL,
      reuseExistingServer: false,
      env: UNREACHABLE_API_ENV,
    },
    {
      command: `npm run dev:chat -- --port ${E2E_CHAT_PORT} --strictPort`,
      url: E2E_CHAT_BASE_URL,
      reuseExistingServer: false,
      env: UNREACHABLE_API_ENV,
    },
    {
      command: `npm run dev:account -- --port ${E2E_ACCOUNT_PORT} --strictPort`,
      url: E2E_ACCOUNT_BASE_URL,
      reuseExistingServer: false,
      env: UNREACHABLE_API_ENV,
    },
  ],
})
