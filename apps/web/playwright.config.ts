import { defineConfig, devices } from '@playwright/test'

import { E2E_BASE_URL, E2E_PORT } from './tests/support/shared/e2eServer'

// E2E 専用のポート(tests/support/shared/e2eServer.ts)。(設計 E 10.2 は 5173・reuseExistingServer: !CI。
// 起動中の dev サーバーを使うと、転送先が実環境のまま モックの漏れが実 API に届くため、専用ポート・再利用なしに変えた。)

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
    // 末尾のスラッシュが要る。遷移は先頭にスラッシュのない相対パス(`goto('sources')`)で書く。
    baseURL: E2E_BASE_URL,
    timezoneId: 'Asia/Tokyo',
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    command: `npm run dev -- --port ${E2E_PORT} --strictPort`,
    url: E2E_BASE_URL,
    reuseExistingServer: false,
    // 実環境に届かない転送先。モックの漏れた /api/ 要求が、実際の API に届かず失敗する(多重防御)。
    env: { LORELEY_DEV_API_TARGET: 'http://127.0.0.1:1' },
  },
})
