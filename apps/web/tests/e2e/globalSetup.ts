// E2E の前に、dev サーバー(Admin・Search・Chat・account の 4 つ)を温める(最初のページ読み込みで、アプリのモジュールの変換を済ませる)。
// 冷えた dev サーバーに、複数のワーカーが同時にページを読み込むと、最初のテストが時間切れになることがあるため
// (負荷の高い環境。テストの時間の外で 1 回だけ済ませる)。
// Vite の依存の最適化は、アプリ(main.ts)が使う依存(Vue Query を含む)を起動時に見つけるので、待つ処理は要らない。
// `--project` で絞っても webServer は全部起動するので、プロジェクトの設定ではなく定数の 4 つを温める。
import { chromium, type Browser, type Locator, type Page } from '@playwright/test'

import {
  E2E_ACCOUNT_BASE_URL,
  E2E_BASE_URL,
  E2E_CHAT_BASE_URL,
  E2E_SEARCH_BASE_URL,
} from '../support/shared/e2eServer'

const WARM_UP_TIMEOUT_MS = 120_000

async function warmUp(
  browser: Browser,
  baseURL: string,
  findRenderedElement: (page: Page) => Locator,
): Promise<void> {
  const page = await browser.newPage({ baseURL })
  try {
    // ここは API をモックしない(Admin はシェルのために GET /meta を取るが、失敗してよい。転送先は届かない)。
    await page.goto('./', { timeout: WARM_UP_TIMEOUT_MS, waitUntil: 'load' })
    await findRenderedElement(page).waitFor({ timeout: WARM_UP_TIMEOUT_MS })
  } finally {
    await page.close()
  }
}

export default async function globalSetup(): Promise<void> {
  const browser = await chromium.launch()
  try {
    await Promise.all([
      warmUp(browser, E2E_BASE_URL, (page) => page.getByRole('heading', { level: 1 })),
      // Search の h1 は視覚的に隠してある(.sr-only)が、Playwright は 1px の大きさを持つ要素を「表示」と見なす(SFE-U-11)。
      warmUp(browser, E2E_SEARCH_BASE_URL, (page) =>
        page.getByRole('heading', { level: 1, name: '文書を検索' }),
      ),
      // 状態の読み込みは失敗するので、「利用不可」の見出し(`h1`)が出る。
      warmUp(browser, E2E_CHAT_BASE_URL, (page) => page.getByRole('heading', { level: 1 })),
      // `me` は失敗するので、ログインのフォームが出る。
      warmUp(browser, E2E_ACCOUNT_BASE_URL, (page) =>
        page.getByRole('button', { name: 'ログイン' }),
      ),
    ])
  } finally {
    await browser.close()
  }
}
