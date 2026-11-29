# 0019 PR #31 のレビュー対応

作成日: 2026-11-30 / 工程: 実施(フェーズ 8 の PR レビュー対応)
ブランチ: `feature/implement-admin-view-documents`(基準 `65093fd`)

## 1. 概要

ユーザーのレビュー(Request Changes 相当。Critical 0・Important 2・Suggestion 1)を、コードで事実確認した。Important 2 件は事実で本 PR で対応、Suggestion は妥当だがフェーズ 9 以降へ。

| # | 指摘 | 事実確認 | 対応 |
| --- | --- | --- | --- |
| Important-1 | 0 件(empty)の状態で手動更新できない | **事実**。「更新」ボタンと最終更新が `ViewStateBody` のデフォルトスロット内(ready・stale のときだけ描画)にあり、empty では出ない。J1・S1 は `ListPage` の `#toolbar` スロットなので 0 件でも出る。X1 は仕様上「更新は手動のみ」なので、0 件のままになる | 2 章 |
| Important-2 | 想定外の応答で行アダプタが例外を投げる | **事実**。判別キーだけを確かめるため、`title` キー欠落の行は `titleOf(undefined)` の `.trim()` で TypeError になり、`computed` 内の例外なので `unexpected_documents_response` の縮退に乗らない。実 API はキーを必ず返すので契約違反時の話だが、修正は軽微 | 3 章 |
| Suggestion-1 | 404 の破棄がデータソース単位でない(別タブ・別ページのキャッシュが残る) | 妥当。現タブの `notfound` は正しく、別タブのキャッシュは再取得完了まで古い情報が出うる。ブラウザでの再現は未確認 | **フェーズ 9 以降**(5 章) |

## 2. Important-1: empty でも手動更新できるようにする

- `DocumentsPage.vue` の `ViewStateBody` の既存 `#empty-actions` スロットに、最終更新(`viewState.updatedAt` が非 null のとき)と「更新」ボタンを出す。共通部品の変更なし。`error`・`notfound` には出さない(error は再試行、notfound はセレクトで選び直す)。
- testid: ツールバーの更新ボタンに `x1-refresh`、empty の更新ボタンに `x1-refresh-empty`。既存の testid・見た目は変えていない。
- 設計・モックの考慮漏れ: documents 仕様 9 章は「更新は手動のみ」と書くが、空状態の更新手段を定めていない。モックにも更新ボタンがない(レビューの指摘どおり。実装ミスではなく設計の考慮漏れ)。Q2 に従い設計書・モックは改訂せず、フェーズ 11 の申し送りに入れる。

## 3. Important-2: 想定外の応答でアダプタが例外を投げない

- `makeAdapter` で `toRow` の例外を捕捉して `null`(想定外の応答)を返す。OpenAPI 全体のランタイム検証は入れていない(レビューの推奨どおり)。
- `titleOf` は、`title` キーの欠落(`undefined`)・文字列でない値を、「(タイトルなし)」にせず `TypeError` にする(アダプタが捕捉して想定外の応答にする)。`title: null`(キーあり)は従来どおり「タイトルなし」。**判断**: 欠落は契約違反なので、読めない値を「タイトルなし」と偽らず診断つきのエラーにする方を選んだ。
- 実際に例外を投げる行変換は `titleOf` だけ。skipped・oversize はキー欠落・型違いでも例外にならず、セルが「—」になる。
- 結果は `unexpected_documents_response`・HTTP 200 の診断つきエラー(再試行可)。

## 4. 変更ファイル(`apps/web/` 配下)

`src/admin/features/documents/{pages/DocumentsPage.vue,documentTabs.ts,models/documentRows.ts}`、テスト: `documentTabs.test.ts`・`composables/useDocumentsPage.test.ts`・`pages/DocumentsPage.test.ts`・`tests/e2e/documents.spec.ts`

テスト: Vitest(empty で最終更新と更新ボタンが出て押すと再取得・表へ遷移、error・notfound では出ない / 4 タブでキー欠落・型違いの行でも `adapt` が例外を投げず、`title` 欠落・数値は null、`title: null` は 1 行 / `title` 欠落の応答が再試行可能な診断つきエラー)、E2E(0 件のスキップタブで「更新」→ タブ件数 0 → 2・行 2 件 / 抽出失敗タブでキー欠落の行 → エラーブロックと「再試行」→ 復旧)。

## 5. 検証(メインエージェントが再実行。`apps/web`)

`gen:api:check`・`typecheck`・`lint`・`format:check`・`build` 成功(JS 826.43KB・CSS 411.01KB 未圧縮。FMOD-U-11。0018 の 825.88KB から +0.55KB)。`npm run test` 179 ファイル・**2811 件**(0018: 2806 件)。`npm run test:e2e` **430 件**成功(0018: 428 件)。

変異(実装担当): try/catch を外す → Vitest・E2E で検出 / `titleOf` を寛容にする → 検出 / empty の更新ボタンを消す → Vitest・E2E で検出。いずれも復元を確認。

再レビューは省略した。理由: ユーザーの指摘どおりの小さな修正で、重要な分岐を変異で守っており、全検証を再実行したため。

## 6. 未対応・申し送り

- **Suggestion-1(404 のデータソース単位のキャッシュ破棄)**: フェーズ 9 以降の横断対応。データソースの不存在が判明したら、そのソース ID の `documents`(別タブ・別ページ)と関連 query を破棄する案。S2・J2 の `notfound` の既存方針(0013 4 章)・`queries/invalidation.ts` と合わせて検討する。実ブラウザでの再現(タブ A→B→B で 404→戻るで A)は未確認なので、フェーズ 9 の E2E で再現を試みる。
- **設計書・モック追従の申し送り(フェーズ 11)**: documents 仕様に、空状態(0 件)でも「更新」と最終更新を出すこと。モック `admin-documents-v0.1.html` の空状態に更新ボタンを足す(`web-ui-designer`)。S1・J1 は `#toolbar` スロットで常時出るため、X1 だけが空状態で消える点を明記する。
- 0018 7 章の未対応・申し送りは引き続き有効。

## 7. 次のアクション

- ユーザー: PR #31 の再レビュー・マージ。
- フェーズ 9(横断 E2E・網羅表・品質ゲート通し)。
