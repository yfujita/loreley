# 0023 PR #32 レビュー対応(I-1・S-1・S-2・N-1)

作成日: 2026-11-30 / 工程: 実施(フェーズ 9 の PR レビュー対応)
ブランチ: `feature/admin-view-phase9`(PR #32。レビュー対象コミット `33514f3`)

## 1. レビューの内容と判断

レビュー判定は「条件付き承認」(Critical 0 / Important 1 / Suggestion 3 / Nitpick 1)。I-1 を直せばマージしてフェーズ 10 へ進める、とのこと。

| 指摘 | 判断 |
| --- | --- |
| **I-1**: 404 の後、同じタブ内のページ・並べ替えの移動で、`placeholderData` により古い表・件数が再表示される | **対応**(2 章)。静的に読んで妥当と確認し、再現 E2E を先に書いた |
| S-1: 同一オリジン判定は `host` でなく `origin` で比べる | **対応**(3 章) |
| S-2: 横スクロール検査が描画の安定前に通りうる | **対応**(軽く。3 章) |
| S-3: S2 の 404 でも inactive キャッシュを破棄する | **見送り**(レビューも許容。フェーズ 10 へ申し送り。0022 5 章と同じ件) |
| N-1: 網羅表 H 章の「自動テストでは確かめられない」 | **対応**(0021 を更新) |

## 2. I-1

原因: 404 を受けた P2(表示中のクエリ)は破棄しない設計(0022)のため、再取得の失敗後も `state.data` に古い成功データを持つ。戻るで P1 へ移ると、`keepPreviousWithinScope` が「同じスコープ」として P2 のデータを仮表示に引き継いでいた。

修正(`src/admin/queries/placeholder.ts`): 前回のクエリの `state.status === 'error'` のときは、同じスコープでも前回データを引き継がない(`previousQuery` の型を `{ queryKey; state?: { status: string } }` に拡張)。この関数を使うのは J1(`jobs.ts`)と X1(`documents.ts`)だけで、X1 に限定せず全画面に効かせた(J1 は、失敗後のページ移動で古い行でなくスケルトンになるだけ。許容)。「404 を受けた表示中のクエリは破棄しない」は維持。

テスト:
- `tests/e2e/documentsFetching.spec.ts`: 再現 E2E 2 本(ページ版: P1 → P2 → 更新で 404 → 戻る → P1 の応答を保留 → 古い表・数字入りタブ・`x1-card` の旧文書数 `1,284` が出ない → 解放後に `notfound`。並べ替え版)。**修正前は 2 本とも失敗**(保留中に古い `x1-table-skipped` が 1 件出る。保留した要求が出たあとの失敗なので仮表示が原因)。
- `queries/placeholder.test.ts` +4 件(前回が error なら undefined / success・pending は従来どおり / J1 の関数でも同じ)。
- 変異(実装担当。復元済み): error 判定の行を外す → Vitest 2 件・再現 E2E 2 本が失敗。

## 3. S-1・S-2・N-1

- S-1: `tests/support/e2eServer.ts` に `E2E_ORIGIN` を追加し、`crossCutting.spec.ts`(2 か所)・`shell.spec.ts`(5 パスの外部要求テスト 1 か所)の `host` 比較を `origin` 比較へ。変異(`index.html` に外部 `https://` の `<link>` を一時追加)で 33 件が失敗し、復元。
- S-2: `tests/support/layout.ts` の `expectNoHorizontalOverflow` は、`expect.poll` で一度 0 以下になった後、描画フレームを 10 回進めて測り直す。
- N-1: 0021 の H 章を「フェーズ 9 のモックベースの自動テストでは確認対象としない(実機・結合テストで確認する)」に直し、G 章に今回の追加を追記、行番号を更新(0021 は表の更新として上書き)。

## 4. 追加の変更: E2E のテスト全体のタイムアウト

`playwright.config.ts` に `timeout: 60_000`(既定 30 秒)を追加。実装担当の全件実行中、マシンの負荷(load average 249〜382、8 CPU。VS Code・Chrome が占有)で、`page.goto` や幅テストが 30 秒に達して計 5 件失敗した(失敗した 4 件を単独で再実行すると 10〜22 秒で成功)。**待ち時間だけを伸ばし、`expect` の 5 秒は変えない**。0022 6 章の `expectFetchCountSettled` の不安定さとは別の件(そちらは未解決のまま)。

## 5. 検証(メインエージェントが再実行。Node 24.22.3)

`gen:api:check`・`typecheck`・`lint`・`format:check` 成功。`npm run test` 179 ファイル・**2820 件**成功(+4)。`build` 成功(JS 826.72 kB・gzip 266.32 kB。CSS 411.01 kB 不変)。`npm run test:e2e`: **678 件成功**・失敗 0・skipped 0(16.7 分。+2 は I-1 の再現 E2E)。終了後に playwright・vite のプロセスは残っていない。本番コードの変更は `placeholder.ts` のみ。

## 6. 未対応・申し送り

- S-3 および 0022 5 章(S2・J2 の 404 経路のキャッシュ)はフェーズ 10 で要否を判断。
- 0020 7 章の申し送りは引き続き有効。
