import type { Page } from '@playwright/test'

/**
 * 「戻る」でメモリごと復元(bfcache)された画面が、読み直されることを確かめる。
 * Playwright の Chromium は bfcache を無効にして起動するので、復元のときと同じ `pageshow` を画面に送る。
 * 読み直されなければ、`load` を待って時間切れになる。
 */
export async function expectReloadWhenRestored(page: Page): Promise<void> {
  const reloaded = page.waitForEvent('load')
  await page.evaluate(() => {
    window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))
  })
  await reloaded
}
