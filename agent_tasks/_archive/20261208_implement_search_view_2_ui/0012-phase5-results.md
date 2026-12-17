# フェーズ 5: 結果の表示・状態・ページング(2026-12-13)

## 変更したファイル

- `apps/web/src/search/`: `components/{SearchResults,ResultHeader,ResultList,ResultRow,ResultSummary,ResultPagination,ResultSkeleton,EmptyResult,NoSourcesState,SearchErrorState,StateIllustration}.vue`、`composables/useResultFocus.ts`、`lib/{resultState,text}.ts`、`lib/pagination.ts`(`resultRange`)、`pages/SearchPage.vue`、`components/{SearchForm,SourceMenu,SourceFilter}.vue`(`isKeywordRejected`、`open()`・`openMenu()`)
- テスト: 部品・lib・`SearchPage.results.test.ts`、E2E `tests/e2e/search/results.spec.ts`、フィクスチャと `mockApi.ts`
- `docs/v0.x/ui-design/search-view-v0.2.md`: 600px 未満は `total-visible=3`(同一版内の更新。冒頭と 5.7)

## フェーズ 6 が使う公開の形

`SearchResults` の emit は `preview: [item: DocumentSearchItem, trigger: HTMLElement]`(`SearchPage` はまだ受けていない)。閉じるときは `trigger.isConnected` を確かめてから `focus()`。

## 判断

- 範囲外の応答(`total > 0` かつ `offset >= total`)は読み込み中として扱う(置き換え中の「31–25 件目」を避ける)
- ページの移動先が失敗したときも件数行の `h2` にフォーカスする。移動の取得中に別の検索をしたときは移さない
- 要約は取得が終わるたびに閉じた状態に戻す
- `VPagination` は `tag="div"`・`role` なし・`aria-label=""` にして、ランドマークは外側の `nav` 1 つ
- 見出しに `word-break: auto-phrase`(UI v0.1 7 章の「実装時の調整」)

## 実機の確認(Chromium)

SFE-U-6 の 2(名前は日本語、現在のページは `aria-current="page"`)・5(要約の 4 行と開閉)、UI 11.3 の 10(青いリンク、下線はホバーだけ)、375px の `auto-phrase`、ページ番号(375px は 1 行、320px は中間で 2 行、600px 以上は 36px で 1 行)は問題なし。414 の「データソースを選ぶ」でメニューが開く。

## モックとの小さな違い(このままにする)

移動中も補足の行を残す。進行バーの読み上げ名は共有の「更新中」。小ボタンの文字は 12px。

## 未解決: 範囲外の案内の置き場

UI v0.1 5.8 は「結果の上」(モックも件数行と補足の下)、v0.2 の 417 行は「v0.1 のまま(アラートの置き場は件数行の上のまま)」で文言が合わない。実装は v0.1 とモックに合わせ、範囲外は補足の下、51 件以上は件数行の上にした。**ユーザーに確認する。**

## ユーザー判断(2026-12-13。0011 の 2 件)

| 論点 | 決定 |
| --- | --- |
| SEP-03 の「再試行」成功後のフォーカス | 「データソースを選ぶ」ボタンに移す |
| メニューを開いたままブラウザの「戻る」 | 下書きを反映せずに閉じる |

どちらもフェーズ 6 で実装する。UI 仕様に規定がないので、フェーズ 9 で UI 仕様 v0.2 に追記する。

## 検証

メインエージェントが再実行: `typecheck`・`lint`・`format:check`・`build` 成功、`npm test` 229 ファイル・4008 件成功(+74)、E2E `search/` 35 件成功。

## 次にやること

フェーズ 6(本文プレビュー、HO-99、上の 2 件の決定)
