// 画面の幅・はみ出しの E2E 共通の確認(Playwright 用)。
import { expect, type Page } from '@playwright/test'

/**
 * ページ全体の横スクロールがない。レイアウトが落ち着くまで待つ(はみ出しが残り続けるときだけ失敗する)。
 * 見るのは `document.documentElement` だけ。カードなど内側の要素が自分の中でクリップ・スクロールしているはみ出しは
 * 検出できない(その確認は、画面ごとの spec が個別に持つ)。
 */
export async function expectNoHorizontalOverflow(page: Page, message?: string): Promise<void> {
  await expect
    .poll(
      () =>
        page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        ),
      { message },
    )
    .toBeLessThanOrEqual(0)
}
