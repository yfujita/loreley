// 実バックエンドに接続した Admin View・Chat View のスモークテストの設定。モック E2E(apps/web/playwright.config.ts・
// tests/e2e/)とは別で、dev サーバーも API のモックも使わず、compose で起動した web(Nginx)に接続する。
// 実行は scripts/run-admin-real-backend-test.sh から(スタックの起動・後始末と、誤接続の防止のため)。
import { defineConfig, devices } from '@playwright/test'

import { readRealBackendEnvironment } from './support/environment'
import { ADMIN_STORAGE_STATE } from './support/session'

// スクリプトの実行中でなければ、ここで止める(一覧の表示 `--list` を含め、何も実行しない)。
const environment = readRealBackendEnvironment()

export default defineConfig({
  // クロールを待つテストがあるので、モック E2E(60 秒)より長い。クロールを待つテストは個別に延ばす。
  timeout: 90_000,
  // Crawler の Job Runner は直列で、テストどうしが同じスタックを共有する。並列にすると互いのクロールを待たせる。
  fullyParallel: false,
  workers: 1,
  forbidOnly: Boolean(process.env.CI),
  // CI のときだけ、失敗を 2 回までやり直す。ローカルでは失敗を隠さないよう、やり直さない。
  retries: process.env.CI ? 2 : 0,
  // apps/web/.gitignore で除外済みの場所に出す(tests/ の下に出すと web の Docker ビルドのコンテキストに入る)。
  outputDir: '../../test-results/real-backend',
  reporter: [
    ['list'],
    ['html', { outputFolder: '../../playwright-report/real-backend', open: 'never' }],
  ],
  use: {
    timezoneId: 'Asia/Tokyo',
    trace: 'retain-on-failure',
  },
  projects: [
    // 管理者のログインと初回のパスワード変更。`dependencies` に指定した側のテストがあるときだけ、先に実行される。
    { name: 'setup', testDir: '.', testMatch: 'auth.setup.ts' },
    // 末尾のスラッシュが要る。遷移は先頭にスラッシュのない相対パス(`goto('sources')`)で書く。
    {
      name: 'chromium',
      testDir: './admin',
      dependencies: ['setup'],
      use: {
        ...devices['Desktop Chrome'],
        baseURL: `${environment.origin}/admin/`,
        storageState: ADMIN_STORAGE_STATE,
      },
    },
    {
      name: 'chat-chromium',
      testDir: './chat',
      dependencies: ['setup'],
      use: {
        ...devices['Desktop Chrome'],
        baseURL: `${environment.origin}/chat/`,
        storageState: ADMIN_STORAGE_STATE,
      },
    },
  ],
})
