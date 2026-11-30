# 0021 フェーズ 9 テスト網羅表

作成日: 2026-11-30 / 工程: 実施(フェーズ 9)。`code-implementer` が作成し、`test-reviewer` が引用 295 件の実在を機械確認(不一致 0)・約 35 行の内容を確認。本文は 0020 から参照する。
**更新(2026-11-30。PR #32 レビュー対応。0023)**: N-1 の文言(H 章)・G 章の追記・行番号の更新を反映した(表はこの 1 回だけ上書き)。PR #32 の 2 回目のレビュー対応(0024)で I-2 の追記と行番号を更新(同じく上書き)。

作成: 2026-11-30。基準コミット `e80006f`(main)+フェーズ 9 の変更(作業ツリー)。パスは `apps/web/` からの相対。行番号はフェーズ 9 終了時点。
各行の「所在」は、ファイルの実在と、テスト名(または `describe` 名)の文字列が**そのファイルに実在すること**を、スクリプトで機械的に確認した(推測で書いていない)。

凡例: **追加(フェーズ 9)** = この表の点検で不足を見つけ、フェーズ 9 で足したテスト。**フェーズ 10** = フェーズ 9 のモックベースの自動テストでは確認対象としない項目。実機・結合テスト(compose の `web`・実 API・Firefox/WebKit・スクリーンリーダー)で確認する。

項目の出典: E = `ui-admin-frontend-architecture-v0.2.md`(10.1・10.2)、F = `ui-admin-frontend-module-structure-v0.2.md`(6・7.2・7.3)、AF = `ui-admin-functions-v0.1.md`。

### A. E 10.1 Vitest(承認済みの案(ゲート3・4))

| ID | 項目 | 所在(ファイル › テスト名 (行)) | 備考 |
| --- | --- | --- | --- |
| E101-1 | エラー変換表(B 2.3 の全 20 code を表から網羅) | `src/admin/api/errors/errorTable.test.ts` › 表のキーは 20 種の code と過不足なく一致する (L71)<br>`src/admin/api/errors/describeError.test.ts` › 全 20 code × 読み取り・書き込み (L503) |  |
| E101-2 | 実行時エラーの正規化(E 5.3 の表の全行: JSON・HTML の 502/504・空本文・2xx で JSON でない・通信断) | `src/admin/api/errors/toApiError.test.ts` › Nginx の HTML(string)%i → invalid_response(status) (L111)<br>`src/admin/api/client.test.ts` › 2xx の本文の検査 (L183)<br>`tests/e2e/apiClient.spec.ts` › 2xx で本文が JSON でない(HTML)は invalid_response(status 200)になる (L85)<br>`tests/e2e/apiClient.spec.ts` › 通信断(接続できない・切断。fetch が TypeError)は network になる (L98) |  |
| E101-3 | パス値の検証(`.`・`..`・空・制御文字・非文字列を拒否 / `a.b` は通す) | `src/admin/api/pathParams.test.ts` › describe('isValidPathId' (L5)<br>`src/admin/api/pathParams.contract.test.ts` › 不正なパス値は送信せずに拒否する (L84)<br>`tests/e2e/apiClient.spec.ts` › パス値の検証: `..` のジョブ ID は送信せずに (L122)<br>`tests/e2e/jobs.spec.ts` › FARC-U-2・FMOD-U-9 (L1349) |  |
| E101-4 | URL ↔ params の変換・正規化(不正値を既定値に直して replace) | `src/admin/composables/useListParams.test.ts` › 不正値の正規化(既定値にして replace) (L99)<br>`src/admin/features/jobs/jobsParams.test.ts` › parse → serialize → parse で変わらない (L95)<br>`src/admin/features/documents/documentsParams.test.ts` › documentsParams.parse(URL → 条件。documents 1 章・E 5.6) (L15)<br>`src/admin/features/opensearch/opensearchParams.test.ts` › opensearchParams(q・state。opensearch 3.5) (L5)<br>`tests/e2e/jobs.spec.ts` › 不正な条件は既定値に直して URL を正規化する (L224)<br>`tests/e2e/documents.spec.ts` › 不正な条件は既定値に直して URL を正規化する (L400) |  |
| E101-5 | `refetchInterval` の関数(D1・J2) | `src/admin/queries/polling.test.ts` › dashboardRefetchInterval(D1。30 秒+スイッチ) (L16)<br>`src/admin/queries/polling.test.ts` › jobDetailRefetchInterval(J2。実行待ち・実行中のときだけ 10 秒) (L27)<br>`src/admin/queries/documents.test.ts` › 自動更新しない(X1 は手動の更新のみ。documents 9 章) (L64)<br>`tests/e2e/dashboard.spec.ts` › 30 秒ごとに取り直す (L358)<br>`tests/e2e/jobs.spec.ts` › 実行中は 10 秒ごとに取り直し、終端(成功)で止まる (L1209) |  |
| E101-6 | 検証規則の純関数 | `src/admin/lib/validation/rules.test.ts` › parseSourceId(S3 の識別子) (L13)<br>`src/admin/lib/validation/patterns.test.ts` › validateRoot(取得元のパス。sources 2.3.2 の表) (L15)<br>`src/admin/features/sources/form/rules.test.ts` › validateSourceForm(送信時に全項目を検証する。sources 2.3・2.4) (L24) |  |
| E101-7 | 単位・モード(日・秒) | `src/admin/lib/units.test.ts` › describe('日 ↔ 秒' (L5)<br>`src/admin/features/sources/form/fromSettings.test.ts` › TTL のモード(応答の ttl_days の有無で決める) (L71)<br>`src/admin/features/sources/form/toRequest.test.ts` › TTL: 使う方だけをキーに持たせ (L80) |  |
| E101-8 | `StatusTag` の対応表 | `src/shared/ui/statusMaps.test.ts` › statusMaps(DS 4.1) (L7)<br>`src/shared/ui/StatusTag.test.ts` › StatusTag (L8) |  |
| E101-9 | key factory(`withKey` を含む) | `src/admin/queries/keys.test.ts` › key factory(E 5.4 の表) (L6)<br>`src/admin/queries/withKey.test.ts` › key は QueryCache にドメインの key のまま入り (L63)<br>`tests/e2e/apiClient.spec.ts` › withKey の key の差し替え (L215) |  |
| E101-10 | ナビの抽出・並び(`meta`) | `src/admin/shell/navItems.test.ts` › buildNavGroups(DS 5.3: meta.nav から抽出し、グループの順 → nav.order に並べる) (L29)<br>`tests/e2e/shell.spec.ts` › route の meta から、5 項目を 3 グループ (L54) |  |
| E101-11 | `toRequest`(`ttl_*` の片方がキーごと無い・S4 は `source_id`/`connector_type` を含めない・`connector_config` は 5 項目) | `src/admin/features/sources/form/toRequest.test.ts` › S4 の識別子の欄(読み取り専用)が不正でも (L75)<br>`src/admin/features/sources/form/toRequest.test.ts` › 日モード: ttl_days だけ。ttl_seconds のキーがない (L81)<br>`src/admin/features/sources/form/toRequest.test.ts` › source_id・connector_type を含めない (L60)<br>`tests/e2e/sourceForm.spec.ts` › 成功すると S2 へ移動し、スナックバーで知らせる。本文は型どおり (L112) |  |
| E101-12 | `cellState`・`expectedFields` | `src/admin/lib/unavailable.test.ts` › cellState(E 5.9 の 4 状態) (L20)<br>`src/admin/lib/expectedFields.test.ts` › 値があるはずの項目の表(FMOD-U-13) (L15) |  |
| E101-13 | コンポーネント: props と状態の出し分け(ダイアログの有効・無効、状態ブロック) | `src/admin/components/confirm-dialog/ConfirmDialog.test.ts` › ConfirmDialog(DS 4.8) (L68)<br>`src/admin/templates/ViewStateBody.test.ts` › ViewStateBody(E 6.2・DS 4.5) (L45)<br>`src/shared/ui/StateBlock.test.ts` › StateBlock(DS 4.5) (L6) | レイアウト・フォーカスの実挙動は E2E(下の E102 表・F72-16) |
| E101-14 | 環境: jsdom 31 で Vuetify 部品・相対 baseUrl・ResizeObserver(FARC-U-9) | `tests/support/environment.test.ts` › 相対 baseUrl (L64)<br>`tests/support/environment.test.ts` › TZ は Asia/Tokyo (L93)<br>`tests/e2e/apiClient.spec.ts` › 相対 baseUrl(/api/admin/v1)の Request が、実ブラウザでは解決される (L43) |  |
| E101-15 | API の扱い: `fetch` を差し替え生成クライアントを通す。`QueryClient` はテストごと新規・`retry:false`。MSW を足さない | `tests/support/fetchStub.ts` › fetch (L20)<br>`tests/support/queryTesting.ts` › retry (L7)<br>`tests/support/unmockedApi.test.ts` › isApiRequestUrl (L5) |  |
| E101-16 | 時刻: TZ=Asia/Tokyo 固定・ポーリングは偽タイマー | `tests/support/environment.test.ts` › TZ は Asia/Tokyo (L93)<br>`src/admin/queries/dashboard.test.ts` › 自動更新が入の間は 30 秒ごとに取り直し (L37)<br>`src/admin/api/client.test.ts` › 読み取り(GET)は 45 秒で時間切れになり、timeout として投げられる (L435) |  |
| E101-17 | 契約テスト: `errorTable` ↔ OpenAPI の description | `src/admin/api/errors/errorTable.contract.test.ts` › (2) errorTable の Admin 固有 14 種は、OpenAPI のどれかの説明文に出る (L67) |  |
| E101-18 | 契約テスト: パス値(実際に送られる URL) | `src/admin/api/pathParams.contract.test.ts` › 実際に送られる URL(エンコード) (L35)<br>`src/admin/api/pathParams.contract.test.ts` › a.b (L51) |  |
| E101-19 | PR #21 対応 (a): S4 の `sourceId` 切替でフォーム・エラー・送信状態を作り直す | `src/admin/features/sources/pages/SourceEditPage.test.ts` › S4 編集: ID が変わったら作り直す(E 5.8。別の ID の設定を、前の ID の入力で全置換して送らない) (L630) |  |
| E101-20 | PR #21 対応 (b): 本文の受信が止まったとき `timeout` | `src/admin/api/client.test.ts` › ヘッダー受信後に本文の受信が止まったときも、時間切れになる (L469)<br>`src/admin/api/client.test.ts` › ヘッダー受信後、本文が一部だけ届いて止まったときも時間切れになる (L490) |  |
| E101-21 | PR #21 対応 (c): `isPlaceholderData` の間 J1 の行の取消が無効 | `src/admin/features/jobs/pages/JobsListPage.test.ts` › 次のページを取得している間(前回の行を表示中)は取消が無効 (L87)<br>`src/admin/queries/placeholder.test.ts` › isPlaceholderData が true の間は無効、取得が終われば有効 (L143) |  |
| E101-22 | `configureApiClient()` の冪等 | `src/admin/api/client.test.ts` › 2 回呼んでも interceptor が二重に登録されない (L70) |  |
| E101-23 | `baseUrl` が `/api/admin/v1`・EP-12・13・14 のリクエスト URL に query が付かない | `src/admin/api/client.test.ts` › EP-12・13・14 は query を付けない (L100)<br>`src/admin/queries/meta.test.ts` › クエリを付けずに /meta を取得 (L15)<br>`src/admin/queries/dashboard.test.ts` › クエリを付けずに取得する (L27)<br>`src/admin/queries/opensearch.test.ts` › クエリを付けずに取得し (L15) |  |
| E101-24 | 数値の丸め・桁判定(`12.35`・`99.99`・`12` が偽、`12.345`・`1e-7`・`0.12345` が真・`2.675`・`1.005`) | `src/admin/lib/units.test.ts` › hasMoreThanTwoDecimals(しきい値の小数第 3 位以下の判定。E 7.7) (L24)<br>`src/admin/lib/units.test.ts` › roundToTwoDecimals(十進での四捨五入。toFixed(2) をそのまま使わない) (L42) |  |

### B. E 10.2 Playwright(E2E)

| ID | 項目 | 所在(ファイル › テスト名 (行)) | 備考 |
| --- | --- | --- | --- |
| E102-1 | 主たる方法: `page.route` の API モック(compose の `web`・`api` を要しない) | `tests/support/mockApi.ts` › page.route (L74)<br>`tests/e2e/mockApi.spec.ts` › 固定の応答を返し、生成型で型付けしたフィクスチャの JSON が届く (L55) |  |
| E102-2 | モック応答: 生成した型で `satisfies`・エラー応答は A 5.2 の型・Nginx 由来の失敗(HTML 502/503/504/413・通信断)を作れる | `tests/support/fixtures/dashboard.ts` › satisfies (L18)<br>`tests/support/apiErrors.ts` › nginxHtmlResponse (L61)<br>`tests/e2e/mockApi.spec.ts` › JSON のエラー・Nginx の HTML・通信断を作れる (L128)<br>`tests/support/fixtures/fixtures.test.ts` › dashboard (L21) | 413 は fetch 層の単体(queryClient.test.ts・toApiError.test.ts)で検証。E2E の画面では未使用(Nginx の 413 は書き込み本文が大きいときだけで、MVP の画面に大きな本文はない) |
| E102-3 | 未モックの `/api/` 要求はテストを失敗させる | `tests/e2e/smoke.spec.ts` › 未モックの /api/ の検出 (L37)<br>`tests/e2e/mockApi.spec.ts` › 未モックの /api/ の扱い (L156)<br>`tests/support/unmockedApi.test.ts` › isApiRequestUrl (L5) |  |
| E102-4 | `baseURL`(末尾スラッシュ)・相対パスの goto・`request` フィクスチャ(FARC-U-8) | `tests/e2e/shell.spec.ts` › FARC-U-8: 先頭にスラッシュのない相対パスの goto は、baseURL(/admin/)の下に解決される (L614)<br>`tests/e2e/shell.spec.ts` › FARC-U-8: スラッシュで始まるパスは、/admin を落として origin 直下に解決される (L624)<br>`tests/e2e/shell.spec.ts` › FARC-U-8: request フィクスチャの相対パスも (L636) |  |
| E102-5 | サーバー: dev サーバーを起動し `/admin/` が返る | `playwright.config.ts` › webServer (L25)<br>`tests/e2e/smoke.spec.ts` › dev サーバーが /admin/ を配信し (L13) | 設計 E 10.2 は 5173・`reuseExistingServer: !CI`。実装は専用ポート 15173・再利用なし(転送先 `127.0.0.1:1` で漏れを実 API に届かせない多重防御。0004 の判断)。`vite preview`(CI 案)は未導入 |
| E102-6 | ロケーター: ロール・ラベル第一、`data-testid` は DS 9 章の命名 | (なし) | 規約(個別テストではない)。コードレビュー(test-reviewer)で確認 |
| E102-7 | `timezoneId: Asia/Tokyo` 固定 | `playwright.config.ts` › timezoneId: 'Asia/Tokyo' (L21)<br>`tests/e2e/smoke.spec.ts` › ブラウザのタイムゾーンは Asia/Tokyo (L29) |  |
| E102-8 | ポーリング(30 秒・10 秒)は Playwright の時計で進める | `tests/e2e/dashboard.spec.ts` › 更新(Playwright の時計。FARC-U-8) (L357)<br>`tests/e2e/jobs.spec.ts` › J2 のポーリング(Playwright の時計。FARC-U-8) (L1204)<br>`tests/e2e/documentsFetching.spec.ts` › 自動更新はしない(テスト S-3 (L216) |  |
| E102-9 | ブラウザ: 自動 E2E は Chromium 1 つ | `playwright.config.ts` › name: 'chromium' (L24) | Firefox 128・Safari 16.4(FARC-U-15)は **フェーズ 10(実機)** |
| E102-10 | 外部通信: 全画面で同一オリジン以外への要求が 0 件 | `tests/e2e/crossCutting.spec.ts` › 同一オリジン以外への要求は 0 件(DS 3.1・E 9.1)。全画面・全状態 (L50)<br>`tests/e2e/crossCutting.spec.ts` › アプリ内のリンク・戻る操作で全画面へ移ると (L199)<br>`tests/e2e/shell.spec.ts` › 同一オリジン以外への要求は 0 件(外部フォント・CDN を使わない。DS 3.1) (L596) | 追加(フェーズ 9)。全 9 画面+SPA 内の 404 の 27 状態(D1×2・S1×3・S2×3・S3×1・S4×3・J1×3・J2×3・X1×5・O1×3・404×1) |
| E102-11 | 幅 375/768/840/1024/1280px: ページ全体の横スクロールなし | `tests/e2e/crossCutting.spec.ts` › 幅ごとのページ全体の横スクロールとサイドバーの出し分け(admin-view 8.4)。全画面・全状態 (L73)<br>`tests/e2e/crossCutting.spec.ts` › ダイアログの幅ごとの見え方(DLG-1〜5 (L389) | 追加(フェーズ 9)。各画面の既存(dashboard/opensearch/sources/jobs/documents/sourceForm/shell)は残す |
| E102-12 | サイドバーの出し分け(840px の境) | `tests/e2e/crossCutting.spec.ts` › 840px の境(839 ↔ 840)でサイドバーが切り替わる (L91)<br>`tests/e2e/shell.spec.ts` › 幅を変えると、サイドバーの表示が切り替わる(839 ↔ 840) (L321)<br>`tests/e2e/shell.spec.ts` › 840px の境(DS 5.1・7。FARC-U-14) (L114) |  |
| E102-13 | 実 API(`web` 経由)の接続確認(読み取りのみ) | (なし) | **フェーズ 10(実機)**。`tests/integration/web/` は未作成(前提タスク B+C 後。FMOD-U-8)。Nginx のフォールバック・301/302・`assets/` の 404・413・タイムアウト・`%2F`/`%2E`(FARC-U-21)は実機のみ |
| E102-R1 | 代表フロー: D1(正常・異常・stale 降格) | `tests/e2e/dashboard.spec.ts` › 異常あり: 概況は error (L130)<br>`tests/e2e/dashboard.spec.ts` › 取得失敗(前回データあり)。タイルを判定不能に降格する (L252) |  |
| E102-R2 | 代表フロー: S1 → DLG-1(受付・`lock_held` の拒否) | `tests/e2e/sources.spec.ts` › 受付(202): 両方 false を明示して送り (L240)<br>`tests/e2e/sources.spec.ts` › 409 lock_held: 開いたまま、error のアラート (L325) |  |
| E102-R3 | 代表フロー: S3 の項目別エラー(`config_invalid`) | `tests/e2e/sourceForm.spec.ts` › config_invalid の項目別エラーは該当の行の下に出し (L141) |  |
| E102-R4 | 代表フロー: S4 の取得失敗でフォームを出さない | `tests/e2e/sourceForm.spec.ts` › 現在の設定を取得できないときは、フォームを出さない (L340) |  |
| E102-R5 | 代表フロー: J1 のページング・絞り込みの URL 同期 | `tests/e2e/jobs.spec.ts` › ページング: 次のページで page=2 (L131)<br>`tests/e2e/jobs.spec.ts` › 絞り込み: データソースと状態は URL(source・status)と同期し (L168) |  |
| E102-R6 | 代表フロー: J2 のポーリング停止 | `tests/e2e/jobs.spec.ts` › 実行中は 10 秒ごとに取り直し、終端(成功)で止まる (L1209) |  |
| E102-R7 | 代表フロー: DLG-3 の `job_already_finished` を成功扱い | `tests/e2e/jobs.spec.ts` › 409 job_already_finished は成功扱い (L544) |  |
| E102-R8 | 代表フロー: X1 のタブ・`existence` | `tests/e2e/documents.spec.ts` › タブの切替: URL の tab(kebab)と API の tab(snake)に反映し (L291)<br>`tests/e2e/documents.spec.ts` › 既存・新規・確認できません: 一括検索の失敗 (L136) |  |
| E102-R9 | 代表フロー: O1 の絞り込み・stale | `tests/e2e/opensearch.spec.ts` › 前回データあり(stale) (L739)<br>`tests/e2e/opensearch.spec.ts` › 通常の表示(1 カード「クラスタ状態」) (L43) |  |
| E102-R10 | 代表フロー: 書き込みの結果不明(HTML の 502・504・通信断で再試行を出さない。保存系は「もう一度保存」) | `tests/e2e/sources.spec.ts` › 結果不明(${name}): 再試行を出さず (L478)<br>`tests/e2e/sourceForm.spec.ts` › 保存の結果不明(通信断・Nginx の HTML の 502)は、入力を残し、確認と「もう一度保存」を出す (L398)<br>`tests/e2e/jobs.spec.ts` › 結果不明( (L589) |  |
| E102-R11 | 代表フロー: EP-05 の 202 の後に S2 のロック状態カードが `held_delete` | `tests/e2e/sources.spec.ts` › S2 から削除を受け付けると、S2 を再取得し、ロック状態が「削除ジョブがロックを保持」になる(held_delete) (L706) |  |
| E102-A1 | a11y(E 9.1・10.2): `aria-sort` | `tests/e2e/crossCutting.spec.ts` › 並べ替えできる表の aria-sort とキーボード操作 (L112)<br>`tests/e2e/sources.spec.ts` › 登録文書数の並べ替え(見出しのボタン)。aria-sort が切り替わる (L114)<br>`tests/e2e/jobs.spec.ts` › 並べ替え: 「開始」の見出しで昇順 (L150)<br>`tests/e2e/documents.spec.ts` › ページング・件数・並べ替え (L365) | 追加(フェーズ 9): 全 6 表(S1・J1・X1×4)でキーボード(Enter)と単一ソートを確認 |
| E102-A2 | a11y: ダイアログのフォーカスの閉じ込め・復帰・Esc(DLG-1〜5。FARC-U-14) | `tests/e2e/crossCutting.spec.ts` › ダイアログのフォーカスの閉じ込めと復帰(DS 4.8・8。FARC-U-14。DLG-1〜5) (L357)<br>`tests/e2e/sources.spec.ts` › ダイアログのフォーカスと閉じ方(実ブラウザ。FMOD-U-5・DS 4.8) (L496)<br>`tests/e2e/jobs.spec.ts` › フォーカス: 初期フォーカスは見出し。Tab はダイアログ内を巡回する (L661)<br>`tests/e2e/jobs.spec.ts` › 警告つき(強制削除・再書き込み)は、Esc・背面クリックでは閉じない (L1714) | 追加(フェーズ 9): DLG-2・DLG-5 の閉じ込め・復帰が既存になかった。Vuetify `VDialog` の実挙動(FARC-U-14)は Chromium で確認。他ブラウザ・スクリーンリーダーは実機 |
| E102-A3 | a11y: 遷移後の h1 へのフォーカス・`document.title`(E 4.5・9.1) | `tests/e2e/crossCutting.spec.ts` › アプリ内のリンク・戻る操作で全画面へ移ると (L199)<br>`tests/e2e/shell.spec.ts` › ナビで画面が変わると、フォーカスが h1 に移り、タイトルが更新される (L393)<br>`tests/e2e/shell.spec.ts` › クエリだけの変化(ページ・並べ替え)では、フォーカスを動かさず (L429) | 追加(フェーズ 9): 全 9 画面+404 へ SPA 遷移・戻る操作 |
| E102-A4 | a11y: 状態ブロック(`aria-busy`・`role=status/alert`)・スキップリンク・ランドマーク | `tests/e2e/documents.spec.ts` › 読み込み中: データソースの選択とタブは先に出し (L646)<br>`tests/e2e/dashboard.spec.ts` › 読み込み中: 見出しと操作行は先に出し (L213)<br>`tests/e2e/shell.spec.ts` › スキップリンクとランドマーク(DS 8) (L470) | スクリーンリーダーの読み上げは実機(E 10.3。フェーズ 10) |

### C. F 7.2 モジュール別のテストの種類(表の全 20 行)

| ID | 項目 | 所在(ファイル › テスト名 (行)) | 備考 |
| --- | --- | --- | --- |
| F72-1 | `admin/api/errors/errorTable`・`describeError`(Vitest 単体): 20 code 網羅・`lock_state` ごとの variant・書き込みの結果不明で `outcomeUnknown` | `src/admin/api/errors/errorTable.test.ts` › lock_state ごとの拒否の variant (L107)<br>`src/admin/api/errors/describeError.test.ts` › 書き込み: 結果不明(E 6.5) (L134)<br>`src/admin/api/errors/describeError.test.ts` › 20 code × 文脈の期待値(E 6.2・6.3・6.5) (L545) |  |
| F72-2 | `errorTable` ↔ OpenAPI の `description`(契約) | `src/admin/api/errors/errorTable.contract.test.ts` › (2) errorTable の Admin 固有 14 種は、OpenAPI のどれかの説明文に出る (L67)<br>`src/admin/api/errors/errorTable.contract.test.ts` › OpenAPI の説明文に出る code は、Admin 固有 14 種 + invalid_request・unavailable の計 16 種 (L52) |  |
| F72-3 | `toApiError`(`interceptor` が受け取る値の表の全行・`isApiError` でないものは `invalid_response`) | `src/admin/api/errors/toApiError.test.ts` › toApiError(E 5.3 の表の各行) (L24)<br>`src/admin/api/errors/toApiError.test.ts` › 生成 SDK を通した実際の失敗(error interceptor 経由で ApiError として投げられる) (L196) |  |
| F72-4 | `admin/api/pathParams`・`client`(契約): 送信 URL・拒否・`baseUrl`・タイムアウト 45/90 秒・`AbortError` との区別・`ApiError` 正規化・冪等 | `src/admin/api/pathParams.contract.test.ts` › 実際に送られる URL(エンコード) (L35)<br>`src/admin/api/pathParams.test.ts` › describe('isValidPathId' (L5)<br>`src/admin/api/client.test.ts` › configureApiClient: baseUrl と冪等性 (L42)<br>`src/admin/api/client.test.ts` › タイムアウトの値(設計 E 5.3 (L413)<br>`src/admin/api/client.test.ts` › 利用者側の中断(AbortError)とタイムアウトの区別 (L529) |  |
| F72-5 | `admin/queries/*`: key factory・`polling`・`placeholder`・`invalidation` の表・`enabled:false`・EP-12〜14 の query なし | `src/admin/queries/keys.test.ts` › key factory(E 5.4 の表) (L6)<br>`src/admin/queries/polling.test.ts` › dashboardRefetchInterval (L16)<br>`src/admin/queries/placeholder.test.ts` › keepPreviousWithinScope(J1。実際の scopeOf) (L56)<br>`src/admin/queries/invalidation.test.ts` › invalidate の表(E 5.8) (L34)<br>`src/admin/queries/sources.test.ts` › enabled: false なら、有効な ID でも取得しない (L65)<br>`src/admin/queries/meta.test.ts` › クエリを付けずに /meta を取得 (L15) |  |
| F72-6 | `admin/lib/*`(純粋): `unavailable`・`expectedFields`・`leaseExpiry`・`existingJob`・`clusterValues`・`lockStateView`・`viewState`・`units`・`validation` | `src/admin/lib/unavailable.test.ts` › cellState(E 5.9 の 4 状態) (L20)<br>`src/admin/lib/unavailable.test.ts` › source-a (L85)<br>`src/admin/lib/expectedFields.test.ts` › EP-11 の行型(B 6.1 の項目表から導く) (L61)<br>`src/admin/lib/leaseExpiry.test.ts` › 番兵(0001-01-01T00:00:00.000Z)は日時として整形せず「期限切れ」 (L15)<br>`src/admin/lib/existingJob.test.ts` › canLinkToJob (L6)<br>`src/admin/lib/clusterValues.test.ts` › 未知の値・null は null(中立表示) (L29)<br>`src/admin/lib/lockStateView.test.ts` › 7 値すべてに、解放を出す状態は lease_expired と orphan だけ (L143)<br>`src/admin/lib/viewState.test.ts` › resolveViewState(E 6.2 の写像) (L38)<br>`src/admin/lib/units.test.ts` › describe('日 ↔ 秒' (L5)<br>`src/admin/lib/validation/rules.test.ts` › parseSourceId(S3 の識別子) (L13) |  |
| F72-7 | `useListParams`・`useBreadcrumbs`・`useViewState` | `src/admin/composables/useListParams.test.ts` › 不正値の正規化(既定値にして replace) (L99)<br>`src/admin/composables/useBreadcrumbs.test.ts` › 編集(S4): 親の S2 に、現在の params(sourceId)を引き継いだ URL を作る (L44)<br>`src/admin/composables/useViewState.test.ts` › 404 は前回データがあっても、stale ではなく notfound (L121) |  |
| F72-8 | `features/*/models`・`*Actions`・`*Params` | `src/admin/features/dashboard/models/dashboardViewModel.test.ts` › dashboardViewModel: 通常(取得できている) (L30)<br>`src/admin/features/opensearch/models/indexFilter.test.ts` › toCondition(正規化) (L25)<br>`src/admin/features/opensearch/models/matrixModel.test.ts` › 列は、渡したインデックスの順(API の並びのまま。並べ替え・補完しない) (L15)<br>`src/admin/features/jobs/jobActions.test.ts` › jobActions: クロール (L47)<br>`src/admin/features/sources/sourceActions.test.ts` › sourceActions(状態 → 操作。DS 4.13・sources 1.8) (L18)<br>`src/admin/features/documents/documentTabs.test.ts` › URL の id(kebab-case)↔ API の tab(snake_case) (L28)<br>`src/admin/features/documents/documentTabs.test.ts` › アダプタ(応答の items を、そのタブの行型にする) (L104)<br>`src/admin/features/sources/models/sourceRow.test.ts` › 登録文書数が取得できない行は unavailable。他の行には影響しない (L24)<br>`src/admin/features/sources/form/fromSettings.test.ts` › fromSettings(EP-02 → S4 のフォームの値。E 7.3・7.6・7.7) (L15) |  |
| F72-9 | `features/sources/form/toRequest` | `src/admin/features/sources/form/toRequest.test.ts` › TTL: 使う方だけをキーに持たせ、もう一方はキーごと省く(null を送らない) (L80)<br>`src/admin/features/sources/form/toRequest.test.ts` › toUpdateRequest(S4。EP-04 の本文) (L59) |  |
| F72-10 | S4 の編集対象 ID の切り替え(`SourceEditPage`。コンポーネント) | `src/admin/features/sources/pages/SourceEditPage.test.ts` › S4 編集: ID が変わったら作り直す(E 5.8。別の ID の設定を、前の ID の入力で全置換して送らない) (L630) |  |
| F72-11 | タイムアウトが本文の取得完了までを対象にすること | `src/admin/api/client.test.ts` › ヘッダー受信後に本文の受信が止まったときも、時間切れになる (L469) |  |
| F72-12 | J1 の行操作の無効化(`JobsListPage`・`JobsTable`) | `src/admin/features/jobs/pages/JobsListPage.test.ts` › 前回データの表示中は取消を無効にする(E 5.6) (L79)<br>`src/admin/features/jobs/components/JobsTable.test.ts` › 取消できない行には操作を出さず (L99) |  |
| F72-13 | `features/sources/form/fieldMap`・`serverErrors` | `src/admin/features/sources/form/fieldMap.test.ts` › resolveFieldTarget(API の field → 入力欄・行・上部アラート。E 6.4) (L5)<br>`src/admin/features/sources/form/serverErrors.test.ts` › config_invalid の項目別表示(E 6.3・sources 2.3.2) (L51) |  |
| F72-14 | `features/jobs/catalogs`・`dialogs` の純関数(`warningCatalog` の型ガード・`refusal.ts`・DLG-4 の null → false・`released=false` の文言) | `src/admin/features/jobs/catalogs/warningCatalog.test.ts` › warningCodeOf( (L5)<br>`src/admin/dialogs/crawl-start/refusal.test.ts` › crawlStartFailure(DLG-1 の拒否。admin-view 7.7・E 6.3) (L31)<br>`src/admin/dialogs/job-rerun/rerunOptions.test.ts` › toStartOptions(EP-06 に送る指定。null は false。FARC-P-46) (L5)<br>`src/admin/dialogs/lock-release/refusal.test.ts` › lockReleaseFailure(DLG-5 の解放できない理由。sources 1.5) (L23) |  |
| F72-15 | `shared/ui`・`admin/components`(コンポーネント) | `src/shared/ui/StatusTag.test.ts` › StatusTag (L8)<br>`src/admin/components/confirm-dialog/ConfirmDialog.test.ts` › ConfirmDialog(DS 4.8) (L68)<br>`src/admin/components/form-parts/PatternListInput.test.ts` › PatternListInput(DS 4.18) (L35)<br>`src/admin/components/shard-matrix/ShardMatrix.test.ts` › ShardMatrix: 1 ページの列数(ResizeObserver の幅から決める) (L72) |  |
| F72-16 | `admin/dialogs`(状態機械・拒否の組み立て。フォーカスの閉じ込め・復帰は E2E) | `src/admin/dialogs/useOperationDialog.test.ts` › useOperationDialog(E 7.4・6.3。F 3.8) (L38)<br>`tests/e2e/crossCutting.spec.ts` › ダイアログのフォーカスの閉じ込めと復帰(DS 4.8・8。FARC-U-14。DLG-1〜5) (L357)<br>`tests/e2e/sources.spec.ts` › ダイアログのフォーカスと閉じ方(実ブラウザ。FMOD-U-5・DS 4.8) (L496) | 追加(フェーズ 9): 5 ダイアログすべてで閉じ込め(Tab・Shift+Tab 各 15 回)・復帰・role/aria-modal/名前 |
| F72-17 | `features/*` のページ(E2E): フロー・状態(読み込み中・空・エラー・stale・見つかりません)・URL 同期・ポーリング・書き込みの結果不明 | `tests/e2e/dashboard.spec.ts` › 読み込み中・初回の取得失敗 (L212)<br>`tests/e2e/sources.spec.ts` › S1 データソース一覧 (L70)<br>`tests/e2e/sourceForm.spec.ts` › S3 データソース登録 (L66)<br>`tests/e2e/jobs.spec.ts` › J2 ジョブ詳細: 状態ごとの見え方 (L726)<br>`tests/e2e/documents.spec.ts` › X1: 見つかりません(0013 4 章・FMOD-U-9) (L853)<br>`tests/e2e/opensearch.spec.ts` › 通常の表示(1 カード「クラスタ状態」) (L43)<br>`tests/e2e/crossCutting.spec.ts` › 全画面・全状態 (L50) |  |
| F72-18 | `admin/router`・`shell`(E2E): ガード・遷移後のフォーカス・タイトル・SPA 内の 404・サイドバーの出し分け(840px の境) | `tests/e2e/shell.spec.ts` › 遷移後の h1 へのフォーカスとタイトル(E 4.5・DS 8。FMOD-U-10) (L392)<br>`tests/e2e/shell.spec.ts` › SPA 内の 404(admin-view 4.2) (L337)<br>`tests/e2e/shell.spec.ts` › 840px の境(DS 5.1・7。FARC-U-14) (L114)<br>`src/admin/router/guards.test.ts` › 遷移後の処理(E 4.5・DS 8。FMOD-U-10) (L48) |  |
| F72-19 | 実 API の接続確認(`web` 経由。結合) | (なし) | **フェーズ 10(実機)**。`tests/integration/web/` は未作成。前提タスク B+C(compose の `web`)が整った後に、フェーズ 10 で読み取り確認(D1・S1・O1・SPA フォールバック・`assets/` の 404・`%2F`/`%2E`) |
| F72-20 | 依存ルール(lint) | `tests/support/dependencyRules.test.ts` › 依存ルール(R1〜R17)の違反サンプル (L893)<br>`tests/support/dependencyMatrix.test.ts` › ゾーン × モジュール (L424)<br>`eslint.config.js` › no-restricted-imports (L200) | R1〜R17 の対応は別表(下)。フェーズ 9 に違反サンプル 18 件を実ファイルで書いて lint 失敗を確認(元に戻した) |

### D. F 7.3 フィクスチャの状態

| ID | 項目 | 所在(ファイル › テスト名 (行)) | 備考 |
| --- | --- | --- | --- |
| F73-1 | 正常・空 | `tests/e2e/crossCutting.spec.ts` › 全画面・全状態 (L50)<br>`tests/e2e/sources.spec.ts` › 空: 空状態のブロックと、tonal の「データソースを登録」 (L196)<br>`tests/e2e/jobs.spec.ts` › ジョブが 1 件もない: 空状態のブロックと「データソースへ移動」 (L264)<br>`tests/e2e/documents.spec.ts` › 各タブの 0 件は、肯定的な文言の空状態 (L264)<br>`tests/e2e/opensearch.spec.ts` › インデックスがありません (L173) |  |
| F73-2 | 部分失敗(行単位): 全行失敗 | `tests/e2e/sources.spec.ts` › 登録文書数の取得失敗: 全行が失敗(一括の読み取りの失敗)なら全行が「—」 (L178)<br>`src/admin/lib/unavailable.test.ts` › allRowsUnavailable (L100) | 追加(フェーズ 9)。E2E は S1 の登録文書数 |
| F73-3 | 部分失敗(行単位): 1 行だけの失敗(他の行に影響しない) | `tests/e2e/sources.spec.ts` › 1 行だけの失敗は、他の行に影響しない (L178)<br>`tests/e2e/jobs.spec.ts` › その行だけ stalled を取得できない: 取消を出さず補足を出す。他の行の取消は残る (L341)<br>`src/admin/features/sources/models/sourceRow.test.ts` › 登録文書数が取得できない行は unavailable。他の行には影響しない(1 行だけの失敗) (L24) |  |
| F73-4 | 部分失敗: 未実行の行(キーなし)と失敗の行(キーあり)の混在 | `tests/e2e/sources.spec.ts` › 行の状態: 未実行・取得できない・削除中 (L127)<br>`src/admin/features/sources/models/sourceRow.test.ts` › 未実行(キーなし)と読み取り失敗(キーあり)を区別する (L31) |  |
| F73-5 | 部分失敗(S2・X1): ロック状態・登録文書数・タブの件数 | `tests/e2e/sources.spec.ts` › ロック状態を取得できない(部分失敗) (L822)<br>`tests/e2e/sources.spec.ts` › 登録文書数を取得できない(部分失敗) (L835)<br>`tests/e2e/documents.spec.ts` › 登録文書数・タブの件数を取得できない (L166) | 追加(フェーズ 9): S2 |
| F73-6 | `null` のフラグ(`force_delete`・`rewrite_mode` が null のジョブ) | `tests/e2e/jobs.spec.ts` › 指定が記録にない(null): 「記録なし(なしとして実行)」と表示し、false で送る (L1641)<br>`tests/e2e/jobs.spec.ts` › 起動時の指定が null(記録にない)の行 (L374)<br>`src/admin/features/jobs/models/jobRow.test.ts` › nullFlags (L83) | 追加(フェーズ 9): J1 の行 |
| F73-7 | 値の読めない `null`(`status=null` のジョブ・S1 の `status=null` の行) | `tests/e2e/jobs.spec.ts` › status=null の行: タグを出さず「—」(読み取れません) (L319)<br>`tests/e2e/jobs.spec.ts` › status=null: タグ・操作を出さない。 (L1134)<br>`tests/e2e/sources.spec.ts` › status=null(保存値が読めない): 「削除中」と判定せず (L863) |  |
| F73-8 | `source_missing` | `tests/e2e/jobs.spec.ts` › 失敗(データソースの設定がない=削除済み): 「再実行」を出さず、補足を出す (L841)<br>`tests/e2e/jobs.spec.ts` › データソースがない(source_missing) (L2283) |  |
| F73-9 | 番兵日時(`0001-01-01T00:00:00.000Z`) | `tests/e2e/sources.spec.ts` › lease_expired・リース期限が読めない(番兵) (L392)<br>`src/admin/lib/leaseExpiry.test.ts` › 番兵(0001-01-01T00:00:00.000Z)は日時として整形せず「期限切れ」 (L15)<br>`src/admin/dialogs/crawl-start/refusal.test.ts` › リース期限が番兵(読めない)なら「期限切れ」 (L97) | 追加(フェーズ 9): DLG-1 の画面 |
| F73-10 | `stalled=true` かつ `lease_expires_at=null` | `tests/e2e/jobs.spec.ts` › stalled=true かつ lease_expires_at=null: 「期限を確認できません(期限切れ)」 (L881)<br>`tests/e2e/sources.spec.ts` › リース切れで、ジョブの期限が読めない(lease_expires_at=null) (L957) | 追加(フェーズ 9): S2 |
| F73-11 | `existing_job` の `status` が null または未知の値 | `tests/e2e/sources.spec.ts` › existing_job の status が未知の値 (L420)<br>`src/admin/lib/existingJob.test.ts` › canLinkToJob (L6)<br>`src/admin/dialogs/crawl-start/refusal.test.ts` › status が未知の値 (L115) | 追加(フェーズ 9): DLG-1 の画面。`status=null` は単体(`canLinkToJob`・`refusal`) |
| F73-12 | ロックの拒否 `lock_state` の組み合わせ(held_crawl 実行待ち・held_delete・lease_expired・orphan・just_acquired・unknown) | `tests/e2e/sources.spec.ts` › 409 lock_held(${name}): 開いたまま、理由に合う次の行動 (L427)<br>`tests/e2e/sources.spec.ts` › 'orphan(孤児ロック)' (L413)<br>`tests/e2e/sources.spec.ts` › 409 lock_held(別のジョブ=削除ジョブが保持) (L668)<br>`tests/e2e/sources.spec.ts` › 409 lock_in_use(${name}): 開いたまま、理由を断定しすぎず、解放はされない (L1026) | 追加(フェーズ 9): DLG-1・DLG-2・DLG-5 |
| F73-13 | `released=false` | `tests/e2e/jobs.spec.ts` › released=false: 成功の文言にしない (L1913)<br>`tests/e2e/sources.spec.ts` › released=false: 成功の文言にしない (L968) |  |
| F73-14 | 読めない設定項目(`malformedSettings`・`malformedConnectorConfig`・cron が読めない) | `tests/e2e/sourceForm.spec.ts` › 保存されている値を読めない項目(TTL・最小件数) (L461)<br>`tests/e2e/sourceForm.spec.ts` › 保存されている cron 式が読めないときは (L432)<br>`src/admin/features/sources/pages/SourceEditPage.test.ts` › 読めない項目は空欄・必須にして、上部に警告を出す (L144) | 追加(フェーズ 9): S4 の E2E。`malformedConnectorConfig` は単体(`SourceEditPage.test.ts`・`fromSettings.test.ts`)のみ |
| F73-15 | 保存値のしきい値が小数第 3 位以下・TTL が日で割り切れない | `tests/e2e/sourceForm.spec.ts` › 小数第 3 位以下のしきい値: 丸めた値を入れ (L480)<br>`tests/e2e/sourceForm.spec.ts` › TTL が日で割り切れない: 秒のまま編集できる (L492)<br>`src/admin/features/sources/pages/SourceEditPage.test.ts` › 小数第 3 位以下のしきい値: 丸めた値を入れ (L161) | 追加(フェーズ 9): E2E |
| F73-16 | EP-11 の 4 つの行型 | `tests/e2e/documents.spec.ts` › X1: 抽出失敗(AF-12)・原本サイズ超過(AF-13)・要約未生成(AF-14) (L188)<br>`tests/e2e/documents.spec.ts` › X1 文書の確認: スキップ(AF-11)・登録文書数(AF-15) (L71)<br>`tests/e2e/documents.spec.ts` › 文書 ID が読めない行(document_id=null) (L153)<br>`src/admin/features/documents/documentTabs.test.ts` › 4 つのタブすべてで、自分の応答を受け入れる (L119) | 追加(フェーズ 9): `document_id=null` の行 |
| F73-17 | EP-02 の応答(`SourceDetailResponse`)と EP-03・04 の応答(`SourceSettings`)は別の型 | `tests/support/fixtures/fixtures.test.ts` › EP-03・04 の応答(SourceSettings)は active で、EP-02 とは別の型 (L192) | 型検査(`vue-tsc -p tsconfig.test.json`)でも担保 |
| F73-18 | 直近のクロールがリース切れ(`last_crawl.stalled=true`)・取得失敗(`stalled=null`) | `tests/e2e/sources.spec.ts` › 直近のクロールがリース切れ(stalled=true) (L156)<br>`src/admin/features/sources/models/lastCrawl.test.ts` › stalled=true の実行中は「失敗(リース切れ)」 (L45) | 追加(フェーズ 9): S1 の行 |
| F73-19 | 件数が窓(`window_limit`)を超える(J1・X1) | `tests/e2e/jobs.spec.ts` › 件数が窓(10,000)を超える: 件数は実件数(12,345)のまま (L387)<br>`tests/e2e/documents.spec.ts` › 件数が窓(10,000)を超える (L180) | 追加(フェーズ 9): J1 |
| F73-20 | OpenSearch(yellow・複数ノード・未割り当て・red・多数・未知値・null 値・打切り・空) | `tests/e2e/opensearch.spec.ts` › 通常の表示(1 カード「クラスタ状態」) (L43)<br>`src/admin/features/opensearch/pages/OpenSearchPage.test.ts` › O1: 通常の表示(1 カード「クラスタ状態」) (L91) | `redMultiple`・`redMany` は単体のみ(`OpenSearchPage.test.ts`・`clusterNotices.test.ts`) |

### E. 依存ルール R1〜R17(F 6 章)

| 規則 | 内容 | 既存の違反サンプル(`tests/support/dependencyRules.test.ts` の `it.each`。テスト名は `Rn: <title>`) | 行列テスト | フェーズ 9 の実ファイルでの違反サンプル |
| --- | --- | --- | --- | --- |
| R1 | shared/ は admin/・vue-router・vue-query・生成コードを import しない | `R1: shared/ui が admin/lib を import` (L50) ほか 3 件 | `tests/support/dependencyMatrix.test.ts` | `shared->admin` の違反サンプルで lint 失敗を確認 |
| R2 | `admin/api/generated/` を import してよいのは `admin/api/` の中だけ(テストにも適用) | `R2: components が生成コードを import` (L76) ほか 7 件 | `tests/support/dependencyMatrix.test.ts` | `features->generated`・`tests→generated` の違反サンプルで失敗を確認 |
| R3 | `fetch`・`XMLHttpRequest`・`@hey-api/*`・`/api/admin/v1` は `admin/api/`・`shared/api/` の中だけ | `R3: lib が fetch を呼ぶ` (L139) ほか 8 件 | `tests/support/dependencyMatrix.test.ts` | `/api/admin/v1` 文字列・`fetch` 呼び出し・`@hey-api` の違反サンプルで失敗を確認(テストの `fetch` 呼び出しも) |
| R4 | `@tanstack/vue-query` は `queries/`・`setupQuery.ts` だけ | `R4: features が vue-query を import` (L210) ほか 6 件 | `tests/support/dependencyMatrix.test.ts` | `features` からの import の違反サンプルで失敗を確認 |
| R5 | `admin/lib/` は vue・router・vuetify・.vue・queries を import しない | `R5: lib が vue の値を import` (L257) ほか 6 件 | `tests/support/dependencyMatrix.test.ts` | `lib` からの `vue` の違反サンプルで失敗を確認 |
| R6 | `queries/` は UI 層を import しない | `R6: queries が vue-router を import` (L305) ほか 3 件 | `tests/support/dependencyMatrix.test.ts` | `queries->components` の違反サンプルで失敗を確認 |
| R7 | `components`・`templates` は queries・api(値)・router・features・dialogs・shell を import しない | `R7: components が queries を import` (L331) ほか 5 件 | `tests/support/dependencyMatrix.test.ts` | `components->queries` の違反サンプルで失敗を確認 |
| R8 | `features/<A>/` は他の `features/<B>/` を import しない | `R8: features が他の feature を import` (L373) ほか 2 件 | `tests/support/dependencyMatrix.test.ts` | `sources->jobs` の違反サンプルで失敗を確認 |
| R9 | `dialogs/` は features・shell・router・app を import しない | `R9: dialogs が features を import` (L407) ほか 1 件 | `tests/support/dependencyMatrix.test.ts` | (実ファイルの違反サンプルは未実施。既存のサンプルとゾーン × モジュールの行列で検査) |
| R10 | `shell/` は features・dialogs・app を import しない | `R10: shell が dialogs を import` (L426) ほか 1 件 | `tests/support/dependencyMatrix.test.ts` | (実ファイルの違反サンプルは未実施。既存のサンプルとゾーン × モジュールの行列で検査) |
| R11 | `router/` は queries・shell・app を import しない | `R11: router が queries を import` (L451) ほか 2 件 | `tests/support/dependencyMatrix.test.ts` | (実ファイルの違反サンプルは未実施。既存のサンプルとゾーン × モジュールの行列で検査) |
| R12 | `@mdi/js` は `shared/theme/icons.ts` だけ。`@mdi/font` は禁止 | `R12: icons.ts 以外が @mdi/js を import` (L482) ほか 1 件 | `tests/support/dependencyMatrix.test.ts` | `@mdi/js`・`@mdi/font` の違反サンプルで失敗を確認 |
| R13 | vuetify の部品は UI 層の `.vue` だけ | `R13: admin/api が vuetify を import` (L501) ほか 9 件 | `tests/support/dependencyMatrix.test.ts` | `queries->vuetify` の違反サンプルで失敗を確認 |
| R14 | `localStorage`・`sessionStorage` を使わない | `R14: localStorage を使う` (L572) ほか 1 件 | `tests/support/dependencyMatrix.test.ts` | `localStorage` の違反サンプルで失敗を確認 |
| R15 | `admin/app/` を import するのは `main.ts` だけ | `R15: features が admin/app を import` (L586) ほか 2 件 | `tests/support/dependencyMatrix.test.ts` | `features->app` の違反サンプルで失敗を確認 |
| R16 | `composables/` は queries・UI 層・router・app を import しない | `R16: composables が queries を import` (L606) | `tests/support/dependencyMatrix.test.ts` | (実ファイルの違反サンプルは未実施。既存のサンプルとゾーン × モジュールの行列で検査) |
| R17 | `admin/api/` は `admin/` 内の他のモジュールを import しない | `R17: admin/api が lib を import` (L614) ほか 1 件 | `tests/support/dependencyMatrix.test.ts` | `api->lib` の違反サンプルで失敗を確認 |

### F. AF 列(機能 AF-1〜AF-20 → E2E)

| AF | 機能 | 確認する E2E | 備考 |
| --- | --- | --- | --- |
| AF-1 | データソース設定の登録・更新 | `tests/e2e/sourceForm.spec.ts` › 成功すると S2 へ移動し、スナックバーで知らせる。本文は型どおり (L112)<br>`tests/e2e/sourceForm.spec.ts` › 保存は全置換の本文(source_id・connector_type を含めない) (L373)<br>`tests/e2e/sourceForm.spec.ts` › config_invalid の項目別エラーは該当の行の下に出し (L141) |  |
| AF-2 | データソース設定の参照 | `tests/e2e/sources.spec.ts` › 4 つのカード(設定値・ロック状態・直近のジョブ・インデックス) (L784)<br>`tests/e2e/sourceForm.spec.ts` › S2 の「編集」から開く。現在の設定でフォームを初期化し (L302) |  |
| AF-3 | クロールの手動起動(強制削除・再書き込みモード) | `tests/e2e/sources.spec.ts` › 受付(202): 両方 false を明示して送り (L240)<br>`tests/e2e/sources.spec.ts` › 強制削除モード: 確認するまで実行できない (L274)<br>`tests/e2e/sources.spec.ts` › 再書き込みモード(AF-3): 確認するまで実行できない (L301) | 追加(フェーズ 9): 再書き込みモード単独の E2E |
| AF-4 | 実行待ち・実行中ジョブの取消 | `tests/e2e/jobs.spec.ts` › 実行中のジョブ: 説明(次の確認点で止まる) (L500)<br>`tests/e2e/jobs.spec.ts` › 409 job_already_finished は成功扱い: 閉じて (L544) |  |
| AF-5 | 失敗ジョブの再実行(強制削除・再書き込みの引き継ぎ) | `tests/e2e/jobs.spec.ts` › 強制削除・再書き込みを引き継ぐ: 読み取り専用で提示 (L1600)<br>`tests/e2e/jobs.spec.ts` › 指定が記録にない(null) (L1641) |  |
| AF-6 | 起動拒否の理由の表示(ロック保持・メンテナンス・ソース削除中) | `tests/e2e/sources.spec.ts` › 409 lock_held: 開いたまま、error のアラート (L325)<br>`tests/e2e/sources.spec.ts` › メンテナンス中: error。次の行動なし (L369)<br>`tests/e2e/sources.spec.ts` › 削除中(409 source_deleting。AF-6 の 3 つ目の拒否理由) (L445) | 追加(フェーズ 9): `source_deleting`・`lock_state` の組み合わせ |
| AF-7 | 止まったジョブの復旧(リース切れの表示・ロック解放) | `tests/e2e/jobs.spec.ts` › リース切れ(ロック未解放): 「失敗(リース切れ)」+補足 (L852)<br>`tests/e2e/jobs.spec.ts` › 「ロックを解放…」: 警告つき。ジョブ ID・リース期限と (L1880)<br>`tests/e2e/sources.spec.ts` › 孤児ロック: warning の案内+「ロックを解放…」 (L912) |  |
| AF-8 | ジョブ状態・エラー・警告・起動時の指定・最終クロール完了日時 | `tests/e2e/jobs.spec.ts` › h1・説明・表(caption・列・行の testid)。開始の降順(aria-sort) (L87)<br>`tests/e2e/jobs.spec.ts` › 警告(AF-8): 概要の上に「警告(N 件)」 (L916)<br>`tests/e2e/jobs.spec.ts` › 起動時の指定が「あり」の行: 枠線の小さなタグ (L353)<br>`tests/e2e/sources.spec.ts` › 行の状態: 未実行・取得できない・削除中 (L127)<br>`tests/e2e/sources.spec.ts` › h1・説明(タイムゾーン)・表(caption・列・行の testid)。識別子の昇順で並ぶ (L71) | 追加(レビュー対応): 上の S1 のテストに、最終クロールの完了日時(`2026-11-22 10:05`。JST 整形)の assertion を足した |
| AF-9 | 登録結果の参照 | `tests/e2e/jobs.spec.ts` › 登録結果: スキップ・原本サイズ超過・エラーの値は文書の確認(X1)へのリンク (L958) |  |
| AF-10 | 削除結果の参照(結果未確認・結果不明を含む) | `tests/e2e/jobs.spec.ts` › 削除結果: 割合ルールで削除なし (L994)<br>`tests/e2e/jobs.spec.ts` › 取消(終了通知の後)+削除結果が結果未確認 (L1060) |  |
| AF-11 | スキップされた文書の確認 | `tests/e2e/documents.spec.ts` › X1 文書の確認: スキップ(AF-11)・登録文書数(AF-15) (L71) |  |
| AF-12 | 抽出失敗の文書の確認 | `tests/e2e/documents.spec.ts` › 抽出失敗: 注記・列 (L189) |  |
| AF-13 | 原本サイズ超過の確認 | `tests/e2e/documents.spec.ts` › 原本サイズ超過: 注記・拒否した側 (L221) |  |
| AF-14 | 要約未生成の文書の確認 | `tests/e2e/documents.spec.ts` › 要約未生成(モック。実データでは要約機能の実装後) (L249) | 実データでの確認はフェーズ 10(モックのみ) |
| AF-15 | インデックス件数の確認(データソースごと) | `tests/e2e/documents.spec.ts` › h1・説明・データソース選択・登録文書数 (L72)<br>`tests/e2e/sources.spec.ts` › 登録文書数の並べ替え(見出しのボタン) (L114) |  |
| AF-16 | データソースの削除(確認操作つき) | `tests/e2e/sources.spec.ts` › 一致するまで削除できない。一致すると danger のボタンが有効になり (L618)<br>`tests/e2e/sources.spec.ts` › 削除の再実行(S1): 削除ジョブが失敗した行から (L759) |  |
| AF-17 | OpenSearch 最小ビュー(読み取り専用) | `tests/e2e/opensearch.spec.ts` › 通常の表示(1 カード「クラスタ状態」) (L43)<br>`tests/e2e/opensearch.spec.ts` › 前回データあり(stale) (L739) |  |
| AF-18 | Loreley ダッシュボード(死活表示) | `tests/e2e/dashboard.spec.ts` › 通常の表示 (L51)<br>`tests/e2e/dashboard.spec.ts` › 異常・判定不能・未設定 (L129) |  |
| AF-19 | メンテナンス中の表示 | `tests/e2e/sources.spec.ts` › メンテナンス中: error。次の行動なし (L369)<br>`tests/e2e/jobs.spec.ts` › メンテナンス中(409 maintenance_enabled): 開いたまま。「閉じる」だけ (L1821)<br>`tests/e2e/sources.spec.ts` › メンテナンス中は、削除を受け付けられない旨を内側のアラートに出す (L731) | 画面の独立したバナーはなく、起動・削除・再実行の拒否理由として表示(AF-P-3) |
| AF-20 | OpenSearch Dashboards への導線(任意) | `tests/e2e/shell.spec.ts` › Dashboards が設定されていれば、下端に表示する (L540)<br>`tests/e2e/shell.spec.ts` › 未設定(null)なら、領域ごと出さない (L561)<br>`tests/e2e/dashboard.spec.ts` › 外部リンク(AF-20) (L519) | 実 compose の `LORELEY_API_DASHBOARDS_URL` での表示確認は**フェーズ 10**(0002 の 10.5) |

### G. フェーズ 9 で追加したテスト(点検で見つけた不足)

| ファイル | 追加したテスト | 理由(どの項目の不足か) |
| --- | --- | --- |
| `tests/e2e/crossCutting.spec.ts`(新規) | 同一オリジン以外への要求 0 件(27 状態: 全 9 画面+SPA 内の 404 × データあり・空・エラー・見つかりません・未選択) | E 10.2「外部通信」。既存は shell.spec.ts の 5 パスだけだった |
| 同上 | 幅 375・768・840・1024・1280px のページ全体の横スクロールなし+サイドバーの出し分け(27 状態 × 5 幅=135)・840px の境(839 ↔ 840)(10 画面) | E 10.2「幅」。S3・S4・J2 の見つかりません・X1 の空・O1 の空・エラーなどの状態が幅のテスト対象外だった |
| 同上 | ダイアログ DLG-1〜5 の幅(5 幅 × 5=25)・フォーカスの閉じ込め(Tab・Shift+Tab 各 15 回)・復帰・`role=dialog`/`aria-modal`/名前(5) | DLG-2・DLG-5 の閉じ込め・復帰・幅が既存になかった |
| 同上 | 並べ替えできる表の `aria-sort`(並べ替えできる列だけが持つ・単一ソート)とキーボード(Enter)操作(S1・J1・X1 の 4 タブ=6 表) | E 10.2 a11y「`aria-sort`」。既存はマウス操作のみ |
| 同上 | 全 9 画面+404 へのアプリ内遷移・履歴の戻るで、そのたびに h1 へフォーカス+タイトルが追従(外部要求 0 件を兼ねる) | E 9.1「画面遷移」。既存は D1 → J1 と 404 → D1 だけ |
| `tests/support/layout.ts`・`documentsByTab.ts`(新規) | 横スクロール判定・X1 のタブ別モック応答の共有(レビュー対応) | 重複の整理 |
| `src/admin/queries/documents.test.ts` | 自動更新しない(10 分進めても取得は最初の 1 回だけ) | X1 は手動のみ(documents 9 章)。`refetchInterval` を足す変異で失敗 |
| `src/admin/queries/placeholder.test.ts`・`invalidation.test.ts`・`useDocumentsPage.test.ts` | 前回の取得が error のときは仮表示に引き継がない・`discardSourceQueries` の単体・notfound で別タブのキャッシュ破棄 | 0019 Suggestion-1 と PR #32 I-1 の修正の単体 |
| `src/admin/features/documents/composables/useDocumentsPage.test.ts` | 404 のキャッシュが残ったまま再マウントしても前回の件数を引き継がない(mount → 404 → unmount → 再 mount → ページ 1 へ) | PR #32 I-2。`kept` の保存元を `shownData` にして修正 |
| `tests/support/layout.ts`(レビュー対応) | 横スクロールの判定を、10 フレーム後に測り直して安定を確かめる形に | PR #32 S-2。一度だけ 0 以下の測定で通らないように |
| `tests/support/e2eServer.ts`(`E2E_ORIGIN`) | 外部要求の判定を host でなく origin で比較(shell.spec.ts・crossCutting.spec.ts) | PR #32 S-1。別スキーム(`https://`)の要求も検出 |
| `tests/support/screenCases.ts`(新規) | 全画面 × 状態の一覧(`ready` 要素つき) | 横断テストが画面を増やしても漏れないようにするため |
| `tests/e2e/documentsFetching.spec.ts`(新規) | S-2: 初期表示・URL 条件つきの初期表示・ソート・ページ・件数・タブ切替・戻る・データソース変更で取得が 1 回ずつ(8) | 0018 6 章 テスト S-2(FARC-U-2) |
| 同上 | S-3: `page.clock` で 31 秒・2 分・10 分進め、focus/online/visibilitychange を送っても再取得しない。「更新」だけが再取得 | 0018 6 章 テスト S-3 |
| 同上 | N-3: 768px で 4 つのタブが同じ行(通常の件数・各 25,000 件)(2) | 0018 6 章 N-3 |
| 同上 | 0019 Suggestion-1(404 後に戻ったとき古い表・件数が出る)・S2 の古い詳細・PR #32 I-1(同じタブ内のページ・並べ替えの移動後の古い仮表示)・PR #32 I-2(404 のキャッシュが残ったままの再マウント → ページ 1 へ移動で古い件数)の 5 本。いずれも**修正済み**で通常のテスト | 0019 6 章 |
| `tests/e2e/sources.spec.ts` | S1 の最終クロール完了日時(AF-8)・DLG-1 再書き込みモード単独(AF-3)・`source_deleting`(AF-6)・`lock_held` の 6 組み合わせ・DLG-2 の `lock_held`(held_delete)・DLG-5 の `lock_in_use` 3 種・S1 の登録文書数の全行失敗/1 行だけの失敗・S1 のリース切れ行・S2 の未実行・S2 の部分失敗・S2 のリース期限が読めない(null) | AF-3・AF-6、F 7.3(部分失敗・番兵・`existing_job` の status 未知)の E2E 不足 |
| `tests/e2e/sourceForm.spec.ts` | S4 の読めない設定項目・小数第 3 位以下のしきい値・日で割り切れない TTL(3) | F 7.3「読めない設定項目」「保存値のしきい値が小数第 3 位以下」の E2E 不足(単体のみだった) |
| `tests/e2e/jobs.spec.ts` | J1 の起動時の指定が null の行・件数が窓を超える | F 7.3「null のフラグ」「窓」の E2E 不足 |
| `tests/e2e/documents.spec.ts` | X1 の `document_id=null` の行 | F 7.3「EP-11 の行型」の `document_id` が読めない行の E2E 不足 |

### H. 空き・実機確認の項目(フェーズ 10 に回すものを区別)

**フェーズ 10(実機・compose・実ブラウザ・結合テスト)で確認する(フェーズ 9 のモックベースの自動テストでは確認対象としない)**

| 項目 | 内容 | ID |
| --- | --- | --- |
| 実 API の接続確認(`web` 経由。読み取りのみ) | `tests/integration/web/` は未作成。D1・S1・O1 が開く・SPA フォールバック・`assets/` の 404・`/api/admin/v1/…` の未知パス・`%2F`/`%2E` の素通し | E 10.2・F 7.2・FARC-U-21 |
| Nginx の挙動 | フォールバック・301/302・`assets/` の 404・413・タイムアウト・ヘルスチェック・CSP。dev サーバーと `vite preview` は Nginx と別の実装のため、確認対象にならない(compose の `web` で確認する) | FARC-U-6 |
| タイムアウトの実測 | クライアント仮値(読 45 秒・書 90 秒)と Nginx `proxy_read_timeout` | FARC-U-16 |
| Firefox 128・Safari 16.4(WebKit) | 自動 E2E は Chromium のみ | FARC-U-15 |
| 実データの EP-11 / EP-01 の反映遅れ | `existence`・`tab_counts` の実形、要約未生成タブ(モックのみ)、`window_limit` 超過 | AF-14・FARC-U-23・24 |
| AF-20 | `LORELEY_API_DASHBOARDS_URL` を実 compose で与えた外部リンクの表示 | AF-20 |
| スクリーンリーダー | O1 の列見出しの読み上げなど | E 10.3 |
| `VDialog` のフォーカス・Vuetify 4.3.4 の見た目 | 閉じ込め・復帰は Chromium の E2E で確認済み。DS が「実機で要確認」とする見た目・高さ・`hover`・`aria-disabled` は `web-ui-reviewer` | FARC-U-14 |

**モックベースの自動テストを書かない(理由つき)**

| 項目 | 理由 |
| --- | --- |
| `data-testid` の命名・ロケーターの規約 | 規約。個別のテストにならない(`test-reviewer` が確認) |
| E 10.2 の `vite preview` を CI で使う案 | 設計は「案」。実装は `npm run dev` の専用ポート(15173)。CI の定義は infra の作業(E 11.2)。ポートの差異は 0004 で判断済み |
| 413 の HTML を画面の E2E で出す | 413 は本文が大きい書き込みでのみ起き、MVP の画面に大きな本文はない。fetch 層の単体(`queryClient.test.ts`・`toApiError.test.ts`)で検証 |
| `opensearch.redMultiple`・`redMany`・`sourceDetails.malformedConnectorConfig` の E2E | 見た目の差が小さい状態変種。単体(コンポーネントテスト)で確認 |

### I. フェーズ 9 の測定・確認(網羅表の外の申し送り)

| 項目 | 結果 |
| --- | --- |
| FMOD-U-11 ビルドサイズ(`npm run build`) | JS `index-*.js` 826.43 kB(gzip 266.25 kB。`gzip -9` で 262.5 kB)・CSS `index-*.css` 411.01 kB(gzip 58.66 kB)。単一チャンク。Rolldown が「500 kB 超のチャンク」の警告を出す。0018 時点(JS 825.87・CSS 411.01)から JS +0.56 kB |
| 遅延読み込みの試算(`routes.ts` を一時的に `() => import()` にして別ディレクトリへビルド。復元済み) | 初回(D1)の読み込みは JS 約 491 kB(gzip 約 173 kB)・CSS 約 290 kB(gzip 約 43 kB)。単一チャンクより JS で約 40% 減。全チャンクの合計は JS 853.5 kB(+3%)に増える |
| FARC-U-20 `vite-plugin-vuetify` × Vite 8 | `vite@8.3.8`・`vite-plugin-vuetify@2.1.3`・`vuetify@4.3.4`・`@vitejs/plugin-vue@6.0.11`・`sass@1.108.2`(`npm ls`)。`build` は警告なしで成功(出るのはチャンクサイズの警告と plugin のタイミング表示のみ)。dev サーバーは起動し `/admin/` が 200(`text/html`)、`styles.configFile` の `settings.scss` も 200。`styles.configFile` の反映は E2E(shell.spec.ts「スタイル」・`tokens.test.ts`)が実描画で確認。`/admin`(スラッシュなし)は dev サーバーでは 404(設計どおり) |
| N-3 768px のタブ | 4 つのタブは同じ行(上端が同じ)。タブの列は `scrollWidth = clientWidth`(734px)で、4 つの右端は約 553px。各 25,000 件の長い件数でも 1 行。**収まる**(テスト化済み) |
| 0019 Suggestion-1・PR #32 I-1 | 再現し、**修正済み**(`discardSourceQueries`・`keepPreviousWithinScope` が失敗したクエリを引き継がない)。再現 E2E は通常のテスト |
| 依存ルールの違反サンプル | 18 サンプル(R1・R2・R3×3・R4・R5・R6・R7・R8・R12×2・R13・R14・R15・R17・テストの R2 と R3)を一時ファイルで書き、すべて ESLint が失敗した(R6 とテストの R2 は 2 件)。全削除済み |
| 変異テスト | 二重取得(取得関数を 2 回呼ぶ)→ S-2 の 8 件がすべて失敗 / `refetchInterval: 30_000` を足す → S-3 が失敗 / ダイアログの復帰処理を無効化 → 5 ダイアログすべて失敗 / `retain-focus=false` → 5 ダイアログすべて失敗 / h1 のフォーカスを無効化 → 遷移テストが失敗 / 外部 `<link>` を `index.html` に足す → 同一オリジン 0 件が失敗 / `.form-page__body--sectioned` に `min-width: 1300px` → S3・S4 の幅が失敗 / `mobileBreakpoint: 'lg'` → サイドバーの出し分けが失敗。すべて復元済み(`git diff --stat src` が空) |
