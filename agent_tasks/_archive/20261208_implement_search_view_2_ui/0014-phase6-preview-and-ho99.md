# フェーズ 6: 本文プレビューと HO-99 の実測(2026-12-13)

## 変更したファイル(`apps/web/`)

- 追加: `src/search/components/{PreviewDialog,PreviewBody,PreviewErrorState,DocumentOrigin}.vue`、`components/errorText.ts`、`composables/usePreviewDialog.ts`、`lib/previewState.ts`、各テスト、`pages/SearchPage.preview.test.ts`、`tests/e2e/search/preview.spec.ts`
- 変更: `pages/SearchPage.vue`、`components/{SourceMenu,ResultRow,SearchErrorState,StateIllustration}.vue`、`lib/text.ts`、テスト、`tests/support/search/mockApi.ts`

## 判断

- `VDialog` は `:close-on-back="false"` にし、条件(URL)が変わったら閉じる
- SEP-03 の再試行の成功後のフォーカスは、body に落ちたときだけ移す。一覧が 0 件で「選ぶ」がなければキーワードの入力欄へ
- メニューは `popstate` で下書きを捨てて閉じる(「進む」でも同じ)
- プレビューの最初の読み込みの「再試行」が成功したら見出しにフォーカスする(設計に指定がなく実装で決めた)
- 不具合の修正: 本文の後ろの `sr-only` が原因で、長い本文のときカード全体がスクロールし、375px で見出しごとずれた。本文の領域に `position: relative` を付け、E2E に確認を足した
- 「戻る」でダイアログが閉じ、開いたボタンがもうない場合は、フォーカスは body に落ちる(指定がないのでそのまま)

## HO-99(SFE-U-7)の実測

方法: ページ内の `fetch` を差し替えて 1 回 1 万コードポイントの日本語を返し、ボタンを押してから次の描画が終わるまでを計った(通信は含まない)。Core i5-8279U、Playwright の Chromium 159(ヘッドレス)。スクリプトは scratchpad(コミットしない)。

直前 10 回の中央値 / 最大(ms):

| 追記 | 本番 1280 | 本番 375 | dev 1280 | dev 375 |
| --- | --- | --- | --- | --- |
| 10 回 | 37 / 39 | 38 / 45 | 34 / 38 | 38 / 47 |
| 50 回 | 78 / 83 | 99 / 228 | 79 / 88 | 90 / 97 |
| 100 回 | 134 / 175 | 156 / 263 | 129 / 138 | 151 / 193 |
| 175 回 | 285 / 551 | 264 / 454 | 238 / 331 | 261 / 385 |

- 50 回の最大 228ms(本番 375)は単発で、55 回の追記を計 12 試行繰り返して再現しなかった(41〜55 回目の中央値 78〜96ms、最大 126ms)
- 繰り返しの中で 1 回だけ、1 回目の追記に 2500ms が出た(本文 1 万字の時点。大きさによるものではないとみられる。原因は未確認)
- スクロール: 10〜175 回の各時点でフレーム間隔は最大 17ms、long task は 0 件
- **判定: 基準(50 回で 200ms 超、または目に見える引っかかり)に当たらない。上限は設けない。** 175 回(175 万字)では 1 回の追記が 200ms を超える(基準の外。ユーザーへの報告に含める)
- 限界: ヘッドレスでの計測で、実画面の目視・低速な端末・Safari・Firefox・メモリは未確認

## 実機の確認

SFE-U-6 の 3 は 0004 と同じ(見出し固定・本文だけスクロール、背後のスクロール位置とフォーカスの戻り)。カードは 1280px で 880×648、375px で全画面。

## 検証

メインエージェントが再実行: `typecheck`・`lint`・`format:check`・`build` 成功、`npm test` 233 ファイル・4048 件成功(+40)、E2E `search/` 48 件成功(+13)。

## 次にやること

フェーズ 7(横断の確認、WebKit・Firefox、総合検証)
