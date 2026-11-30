// 画面の幅・はみ出しの E2E 共通の確認(Playwright 用)。
import { expect, type Page } from '@playwright/test'

/** 描画のフレームを進める回数(約 0.17 秒)。描画の途中で一度だけ 0 以下になった測定を、後の測定で確かめ直す。 */
const SETTLE_FRAMES = 10

/**
 * ページ全体の横スクロールがない。レイアウトが落ち着くまで待つ(はみ出しが残り続けるときだけ失敗する)。
 * 一度 0 以下になっても、描画の途中の測定かもしれないので、数フレーム進めてから測り直し、安定して 0 以下であることを確かめる。
 * 見るのは `document.documentElement` だけ。カードなど内側の要素が自分の中でクリップ・スクロールしているはみ出しは
 * 検出できない(その確認は、画面ごとの spec が個別に持つ)。
 */
export async function expectNoHorizontalOverflow(page: Page, message?: string): Promise<void> {
  const measure = () =>
    page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)

  await expect.poll(measure, { message }).toBeLessThanOrEqual(0)
  await page.evaluate(async (frames) => {
    for (let i = 0; i < frames; i++) {
      await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()))
    }
  }, SETTLE_FRAMES)
  expect(
    await measure(),
    message === undefined ? undefined : `${message}(安定後)`,
  ).toBeLessThanOrEqual(0)
}
