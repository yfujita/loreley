# 0022 0019 Suggestion-1: 404 時のデータソース単位のキャッシュ破棄

作成日: 2026-11-30 / 工程: 実施(フェーズ 9 の追加。ユーザー決定「1 は修正する。2 は現状維持」)
ブランチ: `feature/admin-view-phase9`(基準 `e80006f`)

## 1. ユーザー決定

- 0020 5 章の 404 のキャッシュ残りは**修正する**。
- FMOD-U-11(ルート遅延読み込み)は**現状維持**(遅延読み込みしない。FMOD-P-17 を維持)。
- 本ブランチを push し PR を作成する。

## 2. 修正の内容(`apps/web/` 配下)

X1 の再取得が 404 `source_config_not_found`(`notfound`)になったとき、そのデータソース ID の、**いま表示していない(inactive な)キャッシュだけ**を破棄する。

- `src/admin/queries/keys.ts`: `keys.documents.ofSource(sourceId)`(`['documents', id]` の prefix。要素単位の一致なので `demo-1` と `demo-10` は別)
- `src/admin/queries/invalidation.ts`: `discardSourceQueries(queryClient, sourceId)`(`['documents', id, …]`・`['sources','detail', id]`・`['sources','edit', id]` を `removeQueries` の `predicate: !isActive()` で破棄)と、画面から呼ぶ `useDiscardSourceQueries()`(`@tanstack/vue-query` は `queries/` だけ。R4)
- `src/admin/features/documents/composables/useDocumentsPage.ts`: `isNotFound` の watch から呼ぶ(`kept` を消す処理と同じ位置)
- テスト: `invalidation.test.ts`(3 件)、`useDocumentsPage.test.ts`(`ready → notfound` で別タブのキャッシュが消え、表示中のタブと他のデータソースは残り、再取得を繰り返さない)、`tests/e2e/documentsFetching.spec.ts`(0020 の `test.fail()` を通常の `test` に戻し、X1 で 404 → S1 経由で S2 へ移っても古い詳細が出ない E2E を 1 本追加)

判断: 表示中(`notfound` を出している側を含む active)は破棄しない(破棄すると再取得の繰り返し・表示崩れの恐れ)。他のデータソース・`jobs`・`sources.list`・`meta` には触れない。グローバル `onError` は置かない(設計どおり)。

## 3. 検証(メインエージェントが再実行。Node 24.22.3)

`gen:api:check`・`typecheck`・`lint`・`format:check`・`build` 成功(JS 826.69 kB・gzip 266.31 kB。0020 から +0.26 kB。CSS 不変)。`npm run test` 179 ファイル・**2816 件**(0020: 2812 件)。`npm run test:e2e`: 実装担当の実行 676 件成功・skipped 0。メインエージェントの再実行結果は 6 章。

変異(実装担当。復元済み): 破棄の呼び出しを外す → Vitest 1 件・E2E 2 本が失敗 / inactive の条件を外して active まで破棄 → Vitest 2 件が失敗(E2E では表示崩れが出ず通る。active の保護は Vitest が守る)。

## 4. レビュー

`code-reviewer`: Critical・Important なし(判定「可」)。Suggestion 3・Nitpick 2。

| 指摘 | 判断 |
| --- | --- |
| S-1: S4 の編集用キャッシュは `gcTime: 0` で通常残らず、対象に含めるのは実質デッドコード | **コメントのみ対応**(「通常は該当しないが防御として含める」と明記)。コードは残す(害がなく、`gcTime` の変更に備える) |
| S-2: 逆方向(S2・J2 の 404 で X1 のキャッシュが残る)は同じ穴 | **見送り・申し送り**(5 章) |
| S-3: 表示中でないクエリ(タブ遷移中に飛んでいた再取得)の 404 は見逃す | 見送り(頻度が低く、元の症状と同程度) |
| N-1(`removeQueries` の 3 回ループ)・N-2(`useDiscardSourceQueries()` の呼び出し位置) | 見送り(現状の方が key factory を使うので読みやすい) |

## 5. 未対応・申し送り

- **S2・J2 の 404 経路**: S2 の `notfound` で X1 の inactive な `documents` が残る(S2 で 404 を受けた後に X1 へ移ると、再取得まで古い表が見える)。J2 の `notfound` では J1 の一覧に消えたジョブが再取得まで残る。対応するなら S2 の `useSourceDetailPage` から `discardSourceQueries` を呼ぶのが自然(J2 は `source_id` を持たず、ジョブ側の helper が別途要る)。実害は再取得が返るまでの間だけで、画面ごとに「notfound の watch + helper」が増える。要否は後続(フェーズ 10 の実機・UI レビューの結果を見て判断)。
- 0020 7 章の未対応・申し送りは引き続き有効。

## 6. E2E の不安定さ(1 件)

メインエージェントの 1 回目の再実行(`code-reviewer` が Vitest・typecheck を並行して実行していた間)で、`documentsFetching.spec.ts` の「データソースの変更: 1 回だけ取る(新しいデータソースへ)」が 1 件失敗した(`expectFetchCountSettled` が 5 秒待っても取得 1 回のまま)。同じテストを 4 並列で 8 回繰り返して 8 件成功し、それ以外の 3 回の全件実行(0020 の 2 回と実装担当の 1 回)でも失敗しなかった。並行実行による負荷の可能性が高いが、原因は未特定。2 回目の再実行の結果と、その後の扱いを下に追記する。

**追記(2 回目の再実行)**: コメント修正後、他の負荷なしで全件を再実行し、**676 件成功・失敗 0・skipped 0**(16.9 分)。上の不安定さは再現せず、原因は未特定のまま。**今後同じテストが単独の負荷なしで失敗した場合は、`expectFetchCountSettled` の待ち時間(5 秒)と、セレクトの操作の待ち方を見直す**(フェーズ 10 以降の申し送り)。
