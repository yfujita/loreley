# 0024 PR #32 再レビュー対応(I-2・Suggestion)

作成日: 2026-12-01 / 工程: 実施(フェーズ 9 の PR レビュー対応 2 回目)
ブランチ: `feature/admin-view-phase9`(PR #32。レビュー対象コミット `f7cc395`)

## 1. レビューの内容と判断

判定は「条件付き承認」(Critical 0 / Important 1 / Suggestion 1)。0023 の対応(I-1・S-1・S-2・N-1)は「妥当・解消」、S-3 の延期は許容。E2E の実行時間は現段階で最適化不要、flaky の原因未特定をタイムアウト延長だけで解決扱いにしない現方針でよい、との評価。

| 指摘 | 判断 |
| --- | --- |
| **I-2**: 404 の後に X1 を再マウントすると、古い件数が復活する | **対応**(2 章)。静的に読んで妥当と確認(`useViewState` はキャッシュに残った `error` から、再マウント直後から `notfound` を返す。`kept` は `query.data` で初期化され、`isNotFound` の watch は初期値では発火しない) |
| Suggestion: `previousQuery.state` の型を必須に | **対応**(3 章) |

## 2. I-2

再現: X1 のページ 1・2 を取得 → ページ 2 の「更新」で 404(P1 は破棄、P2 は active で残り、`state.data` は古い成功データ・`status` は error)→ S1 へ移動 → X1 のページ 2 へ戻る(最初から `notfound`。`kept` が古い件数で初期化)→ ページ 1 へ移動 → 取得が終わるまで古い件数が出る。

テスト(**修正前に失敗**を確認):
- Vitest(`useDocumentsPage.test.ts` +1): mount → 404 → unmount → 同じ QueryClient で再 mount → ページ 1 へ(応答は保留)。修正前は `documentCount` が `1284` のまま(期待は `loading`)。`mountPage` の options に `queryClient` を渡せるよう拡張(型のみ)。
- E2E(`documentsFetching.spec.ts` の 404 の describe に +1。実ブラウザでも再現): 上の手順で S1 を経由し、ページ 1 の応答を保留。修正前は、表は 0 件だが数字入りのタブが 4 件出て失敗。修正後はタブの数字・`x1-card` の旧登録文書数 `1,284` が出ず、解放後に `x1-state-notfound`。
- 変異(`kept` の保存元を `query.data` に戻す): Vitest・E2E の両方が失敗。復元済み。

修正(`useDocumentsPage.ts`): `kept` の保存元を `watch(() => query.data.value, …)` から `watch(shownData, …, { immediate: true })` に変えた。`shownData` は `notfound` のとき `undefined`(既存)なので、404 のキャッシュが残ったまま再マウントしても古い件数を保存しない。

**`watch(isNotFound, …)` は immediate にしない**(レビューの推奨のうち、この部分は採らない): セットアップ中は、自分のクエリがまだ active と数えられないおそれがあり、`discardSourceQueries`(inactive のみ破棄)が、表示するクエリ自身を消す危険がある。`shownData` の修正で足りる: 初期から `notfound` なら `kept` は保存されず、他ページの inactive なキャッシュは、そのデータソースが最初に `notfound` になった時点で破棄済み。`sourceId` の変更は、`keptCounts` の `sourceId` 照合(既存テストあり)で別データソースの件数を見せず、`notfound` のまま別のソースへ移る場合も、移った先が読み込み中などで `isNotFound` が一度 false になるので watch が再び発火する(キャッシュから直接 `notfound` になる場合も、そのソースは最初の `notfound` で破棄済み)。コード内にコメントで理由を残した。

## 3. Suggestion

`placeholder.ts` の `previousQuery` を `{ queryKey; state: { status: QueryStatus } }`(必須。`QueryStatus` は `@tanstack/vue-query` から)にした。省略した呼び出し元がガードを無効にしないため。`placeholder.test.ts` の既存呼び出しには `state: { status: 'success' }` を足した。`documents.ts`・`jobs.ts` は、TanStack の `placeholderData` に渡して `vue-tsc`(app・test)で型が合うことを確認。

## 4. 検証(メインエージェントが再実行。Node 24.22.3)

`gen:api:check`・`typecheck`・`lint`・`format:check` 成功。`npm run test` 179 ファイル・**2821 件**(+1)。`build` 成功(JS 826.70 kB・gzip 266.32 kB。CSS 不変)。`npm run test:e2e`: **679 件成功**・失敗 0・skipped 0(16.4 分。+1 は I-2 の E2E)。終了後に playwright・vite のプロセスは残っていない。本番コードの変更は `useDocumentsPage.ts`・`placeholder.ts`。0021 は網羅表の更新として再度上書きした(G 章に I-2 を追記、行番号を更新)。

## 5. 未対応・申し送り

- S-3 および 0022 5 章(S2・J2 の 404 経路のキャッシュ)はフェーズ 10 で要否を判断(変更なし)。
- 0022 6 章の `expectFetchCountSettled` の不安定さは原因未特定のまま(タイムアウト延長で解決扱いにしない)。
- 0020 7 章の申し送りは引き続き有効。
