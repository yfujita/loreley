# 0020 フェーズ 9: 横断 E2E・テスト網羅点検・品質ゲート通し

作成日: 2026-11-30 / 工程: 実施(フェーズ 9)+コード・テストレビュー対応
ブランチ: `feature/admin-view-phase9`(基準 `e80006f`=main。PR #31 マージ後)。未コミット。

## 1. 実施した作業の概要

実装は `code-implementer`、レビューは `code-reviewer`・`test-reviewer`(並列)。**src の本番コードは無変更**(src の差分は `queries/documents.test.ts` の +18 行のみ)。

- **横断 E2E**: `crossCutting.spec.ts`(新規)。全 9 画面+SPA 内 404 の 27 状態(データあり・空・エラー・見つかりません・未選択)で、同一オリジン以外への要求 0 件(同一オリジンの要求を 1 件以上数えたことも確認)、5 幅(375・768・840・1024・1280px)× 27 状態=135 件の横スクロールなしとサイドバーの出し分け、840px の境(839↔840)、DLG-1〜5 の幅・フォーカスの閉じ込め・復帰・role/aria-modal/名前、並べ替えできる 6 表(S1・J1・X1×4)の `aria-sort` とキーボード(Enter)・単一ソート、全 9 画面+404 へのアプリ内遷移・戻る操作での h1 フォーカスとタイトル。
- **0018・0019 の申し送りのテスト**(`documentsFetching.spec.ts`、新規): S-2(取得が 1 回ずつ。初期表示・URL 条件つき・ソート・ページ・件数・タブ切替・戻る・データソース変更の 8 通り)、S-3(`page.clock` で 31 秒・2 分・10 分進め、focus・visibilitychange・実際のオフライン→オンラインでも再取得せず、「更新」だけが再取得)、N-3(768px でタブ 4 つが 1 行)、0019 Suggestion-1(5 章)。
- **不足テストの追加**(網羅表の点検で発見): `sources.spec.ts`(AF-3 再書き込み単独・AF-6 `source_deleting`・`lock_held` の組合せ・`lock_in_use`・S1 の部分失敗・番兵・S2 の未実行と部分失敗ほか)、`sourceForm.spec.ts`(S4 の読めない設定項目・小数第 3 位以下・日で割り切れない TTL)、`jobs.spec.ts`(起動時の指定が null の行・窓超過)、`documents.spec.ts`(`document_id=null` の行)。
- **網羅表**: **0021**(E 10.1・10.2、F 7.2 の全 20 行、F 7.3、R1〜R17、AF-1〜20。引用 295 件は実在を機械確認済み)。

## 2. 変更ファイル(`apps/web/` 配下)

- 新規: `tests/e2e/crossCutting.spec.ts`・`tests/e2e/documentsFetching.spec.ts`・`tests/support/{screenCases,documentsByTab,layout}.ts`
- 変更(追加・共有ヘルパーへの置換のみ。既存の移動・削除なし): `tests/e2e/{sources,sourceForm,jobs,documents}.spec.ts`、`src/admin/queries/documents.test.ts`(X1 は自動更新しない)

## 3. 実測・確認(実装時確認事項)

- **FMOD-U-11(ビルドサイズ)**: JS 826.43 kB(gzip 266.25 kB)・CSS 411.01 kB(gzip 58.66 kB)の単一チャンク。0018 から JS +0.56 kB。Rolldown が 500 kB 超の警告を出す。ルート遅延読み込みの試算(一時的に `() => import()`・復元済み): 初回(D1)が JS 約 491 kB(gzip 約 173 kB)・CSS 約 290 kB で、単一チャンクより JS 約 40% 減。全チャンク合計は JS 853.5 kB(+3%)。**判断: 社内 LAN 向けの小規模ツールで gzip 合計約 325 kB のため、今は切り替えない(FMOD-P-17 を維持)**。画面の追加で gzip 合計が 400 kB を超える見込みのときに再検討する(その場合は `router.onError` が要る)。※ユーザー確認点(0002 9 章)だが、「切替が必要」ではないため確認は不要と判断。異論があれば切替を検討する。
- **FARC-U-20**: `vite@8.3.8`・`vite-plugin-vuetify@2.1.3`・`vuetify@4.3.4`・`@vitejs/plugin-vue@6.0.11`・`sass@1.108.2`。build は警告なし(チャンクサイズの警告のみ)、dev サーバーは `/admin/` が 200、`styles.configFile` の反映は E2E の実描画で確認。**問題なし**(明示対応の記述がない点は設計どおり残る)。
- **依存ルール最終確認**: 違反サンプル 18 件(R1・R2・R3×3・R4・R5・R6・R7・R8・R12×2・R13・R14・R15・R17・テストの R2/R3)を一時ファイルで書き、すべて ESLint が失敗することを確認して削除。R9・R10・R11・R16 は `dependencyRules.test.ts` の自動サンプルで確認。
- **N-3**: 768px でタブ 4 つは 1 行(各 25,000 件でも)。設計・実装の変更なし。
- **FARC-U-2(X1)**: 上記 S-2 で、初期表示・ソート・ページ・件数・タブ・戻る・データソース変更のいずれも取得 1 回。

## 4. 検証(メインエージェントが再実行。`apps/web`、Node 24.22.3)

`gen:api:check`・`typecheck`・`lint`・`format:check`・`build` 成功。`npm run test` 179 ファイル・**2812 件**(0019: 2811 件)。`npm run test:e2e` **675 件成功・skipped 0**(0019: 430 件。レビュー対応の前後で 2 回、全件再実行。いずれもばらつきなし。所要 16.4〜16.9 分)。

変異(実装担当。すべて復元): 取得関数を 2 回呼ぶ(および応答の 250ms 後に遅れて 2 回目)→ S-2 の 8 件失敗 / `refetchInterval: 30_000` → S-3 失敗・Vitest 失敗 / ダイアログのフォーカス復帰・`retain-focus` 無効化 → 5 ダイアログ失敗 / h1 のフォーカス無効化 → 失敗 / 外部 `<link>` 追加 → 外部要求テスト失敗 / `min-width: 1300px` → S3・S4 の幅失敗 / `mobileBreakpoint: 'lg'` → サイドバー失敗 / `lastCrawl` の完了日時を null → AF-8 の assertion 失敗。`test-reviewer` も別コピーで 3 件(ダイアログ復帰・`refetchOnWindowFocus`・`refetchInterval`)を確認(`refetchInterval` は Vitest では未検出だったため、Vitest を 1 件追加)。

## 5. 0019 Suggestion-1(404 のキャッシュ破棄): **再現した**

- 再現(`documentsFetching.spec.ts`。**`test.fail()`** で残した): X1 のスキップタブ(A)→ 抽出失敗タブ(B)→ データソースを 404 `source_config_not_found` にして「更新」(B は「見つかりません」)→ 戻るで A → A の再取得を保留すると、再取得が返るまで A の古い表とタブの件数が表示され、その後 404 に切り替わる。
- 原因: key が `['documents', sourceId, 条件]` でタブ・ページごとに別キャッシュ。404 の判定は表示中の Query の状態だけで、`useDocumentsPage.ts` の `isNotFound`・`kept` は表示を隠すだけでキャッシュを破棄しない。`queries/invalidation.ts` に 404 での破棄経路がない。`staleTime: 0` で再取得はされるが、完了までは stale-while-revalidate でキャッシュが見える。
- 実害: 再取得が返るまで(通常は短い。通信が遅いと長い)の間だけ古い内容が見える。
- **修正案(未実施)**: 404 `source_config_not_found` を受けたら、そのソースの `['documents', sourceId]` を `removeQueries`(必要なら `['sources','detail'|'edit', sourceId]` も)。composable から `queries/` の helper を呼ぶ形。S2・J2 の 404 方針(0013 4 章)と合わせて決める。同種の影響が X1 → S2 でもありうる(未検証)。
- **扱い**: `test.fail()` は毎回実行され、修正すると「unexpectedly passed」で失敗して知らせる(`test-reviewer` の指摘で `test.fixme` から変更)。**skipped 0 を維持**。解除条件は「404 時にそのソースの documents キャッシュを破棄する実装」。修正の要否・時期はユーザー判断(6 章)。

## 6. レビュー結果と対応

`code-reviewer`: Critical なし(Important 2・Suggestion 6・Nitpick 4)。`test-reviewer`: Critical なし(Important 3・Suggestion 5・Nitpick 数件)。両者とも網羅表は高精度(引用 295 件の不一致 0、約 35 行の内容確認)と評価。

| 指摘 | 判断 |
| --- | --- |
| code I-1: S-2 の二重取得検出が約 80ms 以内の重複しか拾えない | **対応**。「取得数=期待値かつ取得中=0」まで待ち、さらに約 30 フレーム(約 0.5 秒)進めて再確認。表の描画を待ってから操作。遅れて 2 回目を呼ぶ変異で 8 件失敗を確認 |
| code I-2・test I-2: `test.fixme` は本体が実行されず腐る/過剰指定 | **対応**(5 章)。`test.fail()` に変更、タブ数の assertion を外し「`x1-table-skipped` が 0 件」「数字を含むタブが 0 件」に |
| test I-1: AF-8 の最終クロール完了日時を E2E で見ていない(過大申告) | **対応**。S1 の表のテストに完了日時(`2026-11-22 10:05`)の assertion を追加 |
| test I-3: N-3 が件数の描画前に測り得る | **対応**。`25,000` の描画を待ってから測定 |
| test S-1: 網羅表の「28 通り・140」は実数と違う | **対応**(27 状態・135 件) |
| test S-2: S-3 の `online` 疑似発火は無効 | **対応**。`context.setOffline` で実際の再接続を再現 |
| test S-4: aria-sort の対象列の判定が循環 | **対応**。表ごとに期待する列を明示し完全一致 |
| code S-1・S-3・S-4・S-5・S-6、Nitpick(重複・直書き・部分一致・型名・exact) | **対応**(`documentsByTab.ts`・`layout.ts` に集約、S2 部分失敗を 2 テストに分割、h1 は `toHaveText`、`E2E_BASE_URL` から導出、`exact: true` ほか) |
| test S-5: spec の分割(`jobs.spec.ts` 2400 行超ほか) | **見送り**。追記のみで差分が読みにくくなる。フェーズ 10 以降に `jobs.spec.ts` を一覧・詳細・ダイアログに分ける案 |
| code S-2: 画面×幅の本数(約 210 本)による flaky の懸念 | **見送り**。全件 2 回で失敗 0・16.4〜16.9 分。重いと分かれば状態を絞る |
| test S-3: 横スクロール判定はカード内でクリップされるはみ出しを検出できない | **見送り**(限界を `layout.ts` にコメント。変異で S3・S4 は検出済み) |
| test N: 既存流儀のセレクタ(`.page-actions` ほか)・`sameOriginCount > 0` の保証 | 見送り |

再レビューは省略した。理由: 指摘対応はテストの強化・整理が中心で、本番コードは無変更。変異で守りを確認し、メインエージェントが全ゲートを再実行したため。

## 7. 未対応・申し送り

- **ユーザー判断**: (1) 0019 Suggestion-1(404 のキャッシュ破棄)を実装するか、いつやるか(フェーズ 10 の前か後か)。(2) FMOD-U-11: 今は遅延読み込みしない判断でよいか(3 章)。
- **フェーズ 10(実機)**: 網羅表(0021)H 章。実 API の接続確認(`tests/integration/web/` は未作成)、Nginx の挙動(フォールバック・301/302・`assets/` の 404・413・タイムアウト・`%2F`/`%2E`)、FARC-U-15・16・23・24・26、実データの EP-11/EP-01、AF-14(要約未生成は実データなし)、AF-20 の実 compose 表示、スクリーンリーダー、`web-ui-reviewer`(全画面・DLG・X1 は未実施)。0018 7 章・0019 6 章の申し送り(S2 の更新ボタン・最終更新、X1 の注記ブロックの読み込み中・`tabpanel` の `tabindex`、`aria-disabled` なしの削除中選択肢)。
- **フェーズ 11(設計書追従の申し送り候補)**: 0018 7 章・0019 6 章に加え、E 10.2 の `vite preview`(CI 案)と実装(専用ポート 15173・再利用なし)の差(0004 で判断済み)、網羅表の「実装しない」4 項目(ロケーター規約・`vite preview`・413 の画面 E2E・`redMultiple`/`redMany`/`malformedConnectorConfig` の E2E)。
- E2E は 16 分台。分割・並列度の調整は必要になれば検討。

## 8. 次のアクション

- ユーザー: 上記 2 点の判断、本ブランチの push と PR 作成の指示(指示を受けるまで行わない)。
- フェーズ 10(Docker ビルド・実機確認・最終 UI レビュー。専用 compose 環境、`web-ui-reviewer`)。
