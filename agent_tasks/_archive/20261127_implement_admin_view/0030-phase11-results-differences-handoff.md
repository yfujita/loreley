# 0030 フェーズ 11: 実装時確認事項の結果・設計との差異・設計書追従の申し送り

作成: 2026-12-01 / 工程: 実施(フェーズ 11)。ブランチ `feature/admin-view-phase11`(基準 `a8631a5`)。作業の概要・検証は 0029。
作成方法: 全作業記録(0001〜0028)を読んだ調査エージェントの下書きを、メインエージェントが整理して保存した。出典は作業記録の番号と章(例: 0026 2章)。記録のないことは推測で補わず「記録なし」とした。

**最新の数値**: Vitest 183 ファイル・2875 件(0028)→ 本フェーズの追加後は 0029 参照。E2E 708 件(0028)。JS 829.31 kB(gzip 267.10 kB)・CSS 411.01 kB(gzip 58.66 kB。0020 で測定)。ビルドサイズの推移(JS kB): 0006 約 386 → 0007 475.6 → 0011 658.08 → 0014 718.92 → 0016 775.70 → 0018 825.88 → 0020 826.43 → 0025 828.39 → 0026 829.31。

---

## A. 実装時確認事項の結果一覧

凡例: **確認済み** / **確認済み(条件つき)**(一部が未確認・前提つき)/ **未確認** / 参照のみ(設計上すでに解消済みで、本タスクでは独立した確認がなかった。0003 8章)。

### FARC-U(architecture v0.2 の 12.4)

| ID | 内容 | 結果 | 要点 | 出典 | 未確認の理由・方針 |
| --- | --- | --- | --- | --- | --- |
| U-1 | vite-plugin-vuetify と Vite 8 | 確認済み(参照のみ) | Vite 8.3.8・Vuetify 4.3.4 で build・dev とも通る。後継は U-20 | 0003 8章、0004、0020 3章 | — |
| U-2 | `VDataTableServer`(options の初期発火・単一ソート・hover・aria-sort)と jsdom | 確認済み(条件つき) | `@update:options` は初期に 1 回発火するため `update:page`・`update:itemsPerPage`・`update:sort-by` で受ける。`mobile` の既定は `false` なので `:mobile="null"` を明示。`aria-sort="none"` は自前。見出しのキー操作は Enter のみ(Space 不可) | 0004 5章、0006 5章、0018 4章、0020 3章 | Space 対応は「再検討」とされたまま検討の記録なし(未対応) |
| U-3 | `@mdi/js` のライセンス | 確認済み(ユーザー回答 Q3) | 使ってよい | 0001 | — |
| U-4 | Hey API の設定 | 確認済み(参照のみ) | 実行時エラーの正規化層は U-22 で確認 | 0003 8章、0005 5章 | — |
| U-5 | 生成コードのコミット方針 | 確認済み | 生成は決定的。17 ファイル・約 111KB。`gen:api:check` | 0004 5章 | — |
| U-6 | Nginx の数値・ヘルスチェックなど | 確認済み(条件つき) | 実機: `/admin`→301、`/`→302、`/foo`→404、`assets/` 欠落は 404、gzip・immutable、`/admin/` は no-cache、413(2m)。6 サービス healthy | 0003 8章、0025 2章 | CSP・`Host`・404 の `Cache-Control` は記録なし |
| U-7 | サブアプリのマウント(`baseUrl`・`root_path`) | 確認済み(条件つき) | `baseUrl=/api/admin/v1` は生成時に確認。web 経由の通し操作が成功。この ID 名での結論は記録なし | 0004 4章、0025 2章、0026 1章 | 入れ子マウント・`root_path` の未検証部分は記録なし |
| U-8 | Playwright の `baseURL=/admin/` など | 確認済み | 相対 `goto('sources')` は `/admin/sources`。`/sources` は不可。時計は `clock.install()`+`fastForward`(`pauseAt` は不可) | 0006 5章、0007 6章、0020 | — |
| U-9 | jsdom か Browser Mode | 確認済み(条件つき) | jsdom 31・Vitest 5.1.2 で動く。必須の対処は `visualViewport` スタブ・`ResizeObserver` スタブ・`test.fsModuleCache:false`。相対 `baseUrl` の `Request` は jsdom で解決されず、setup で絶対値に上書き | 0004 5章、0005 5章 | — |
| U-10 | Node 要件・`build.target` | 確認済み(参照のみ) | Node 24.22.3 で全ゲートが通る | 0003 8章、0004 4章 | — |
| U-11 | Docker のビルドコンテキストとベースイメージ | 確認済み | `docker build` 成功(1 分 39 秒) | 0025 2章 | — |
| U-12 | B の案の変更への追従 | 確認済み(参照のみ) | — | 0003 8章 | — |
| U-13 | 9 桁超の既存値の編集 | 確認済み(ユーザー決定) | 9 桁制限は維持。超える既存値は専用エラーで保存させない。丸め・切り詰めなし | 0014 4章 | 2^53 超は JSON 時点で精度落ち(対象外) |
| U-14 | Vuetify 4.3.4 の挙動(DS が実機確認とした項目) | 確認済み(条件つき) | `mobileBreakpoint:'md'`(839/840px)。ドロワーは Esc を自前処理。`VDialog` のフォーカス・Esc・復帰は設計どおり。`hover`・`VAlert` 左帯・`VExpansionPanels` 遅延描画は満たす。`VBreadcrumbs`・`PageAlert` は自前。S2 の ⋮ を除き density・高さは DS どおり | 0006 5章、0011 7章、0020 3章、0026 2章 | `VBtn` の `aria-disabled` は一部(表のページ送りは native `disabled`=S-6)。J1 の最小幅の実機再測定は記録なし |
| U-15 | Firefox 128・Safari 16.4 | **未確認(指定版)** | 代替の Firefox 159.0・WebKit 27.2 で D1・S1・J1・O1・S2・DLG-1 を確認(`:has()`・`color-mix()`・コンテナクエリ・`dvh`、コンソールエラー 0、横スクロールなし、再読込で SPA が返る)。WebKit はクリックで開くとフォーカスが `main` へ戻る | 0025 2章 | 指定版を入手できず。方針: 指定版が使える環境で再確認。IME の Enter・旧ブラウザの `VExpansionPanels`(0014 10章)は記録なし |
| U-16 | タイムアウト仮値(読 45 秒・書 90 秒)の実測 | 確認済み(条件つき) | crawler を pause → 書き込みは **60.0 秒で JSON 504 `crawler_response_lost`**(ジョブは実際に作られた)。opensearch を pause → 読み取りは約 10 秒で 503 `unavailable`。DLG-5 でも pause 中は 60 秒で結果不明。**仮値のままで整合** | 0025 2章、0026 1章 | 複数の読み取りを順に行う EP の最悪値は未測定 |
| U-17 | Search View と同じビルドか | 未確認(対象外) | — | 0003 8章 | Search View の設計時 |
| U-18 | パス値エンコードと Crawler までの挙動 | 確認済み(条件つき) | `encodeURIComponent`。`.`・`..`・空は送信前に拒否。実機で `%2E` は `job_not_found` に届く。`%25 %3F %23` の `source_id` は 400 | 0005 5章、0025 2章 | `%`・`?`・`#` の `job_id` が Crawler まで届く挙動は記録なし |
| U-19 | 日時の表示(ブラウザと Crawler の TZ 差) | 確認済み(条件つき) | **記録は「cron の TZ 表示(UC-19)」として扱っている**(設計の定義と異なる。末尾「食い違い」参照)。S1 説明・S2「実行周期」に EP-14 の `cron_timezone`。日時はブラウザのローカル時刻(FARC-P-33) | 0003 8章、0011 7章、0025 2章 | ブラウザと Crawler の TZ 差の表示は記録なし |
| U-20 | vite-plugin-vuetify の Vite 8 対応 | 確認済み | build 警告なし(チャンクサイズのみ)、dev 200、`styles.configFile` は E2E の実描画で確認 | 0020 3章 | 依存更新のたびに再確認 |
| U-21 | Nginx 越しの `%2F`・`%2E` | 確認済み(条件つき) | `%2E` は保持され `job_not_found`。`%2F` は **API(Starlette のルーター)が `/` に復号**し 404 `not_found`(Nginx 越し・直接とも) | 0001、0025 2章 | 実在の `job_id` に `/` はなく実害なし。所見(D-4) |
| U-22 | API クライアント (1)〜(6) | 確認済み(条件つき) | interceptor が受ける値は jsdom で全行、実 Chromium で主要 8 行。`AbortError` と `TimeoutError` は区別でき、時計で 45 秒進めて確認。`AbortSignal.any` は不使用。`withKey` は動く→**維持** | 0005 5章 | (3)(5) は実ブラウザで再現できず(jsdom 単体のみ) |
| U-23 | EP-01 の反映遅れ | 確認済み(条件つき) | 登録→一覧 0.23〜1.28 秒。削除受付→EP-02 が 404 まで 0.73 秒、EP-01 から消えるまで 0.99 秒。約 1 秒以内 | 0026 1章 | 単一ホストの測定で最大値の保証ではない |
| U-24 | `stalled=true` の経路 | 確認済み(条件つき) | crawler を `docker kill` して約 5 分(リース)待つと作れた。S1・S2・J1・J2 に「失敗(リース切れ)」と「ロックを解放…」。crawler 停止中の解放は「Crawler に接続できません」。再起動では作れない(孤児ジョブが「再起動により中断」で失敗化) | 0025 2章、0026 1章 A6 | **解放の成功経路と EP-08 `released=false` は未確認**。`lease_expires_at=null` の実機表示は記録なし(E2E のみ)。方針: 止まったロックを人為的に作れる手段が得られたとき確認 |
| U-25 | `npm ci`・`npm audit`・peer 警告 | 確認済み(条件つき) | `npm ci` の警告 0(`vue-demi` の postinstall は `allowScripts`)。`npm audit` は 9 件(推移的 devDependencies)→ ユーザー回答 B で `overrides`(js-yaml 4.3.2・minimatch ^11.0.9・glob ^14.0.6)を追加し 0 件 | 0004 5章 | `overrides` は上流修正後に撤去 |
| U-26 | (1) Docker ビルド (2) EP-09 の複数ページ・10,000 件の窓 (3) S1 の `status=null` (4) `isLoading` | 確認済み(条件つき) | (1) 成功。(2) 実データ 27 件で複数ページ動作。(4) `enabled:false` で `isLoading` は false・`isPending` は true・`fetchStatus` は idle | (1) 0025、(2)(3) 0026 1章、(4) 0005 5章 | (2) 10,000 件の窓は未確認(E2E のモックのみ)。(3) 実データで出ず(モックのみ) |

### FMOD-U(module-structure v0.2 の 8.4)

| ID | 内容 | 結果 | 要点 | 出典 | 未確認の理由・方針 |
| --- | --- | --- | --- | --- | --- |
| U-1 | R1〜R17 を `no-restricted-imports` で表せるか | 確認済み | **表せる**(追加ライブラリ不要)。1 ファイル 1 設定ブロックのゾーン表方式。R3・R14 は `no-restricted-globals`・`-properties`・`-syntax`。違反サンプル 18 件で lint 失敗を確認 | 0004 5章、0020 3章 | — |
| U-2 | 生成 SDK のパスエンコード | 確認済み(参照のみ) | 契約テストで再確認 | 0003 8章、0005 | — |
| U-3 | 生成物の構成と公開口 | 確認済み(参照のみ) | 17 ファイル。公開口は `client` を再 export しない | 0005 6章 | — |
| U-4 | DataTable ラッパーが差を吸収できるか | 確認済み | 吸収できる。変更時だけ発火するイベントで受ける。`aria-sort`・`scope="col"` は `headerProps`。0028 で範囲外 page の通知抑止を追加 | 0006 5章、0028 | — |
| U-5 | `ConfirmDialog` のフォーカス規則 | 確認済み(条件つき) | 初期フォーカス・trap(20 回 Tab)・Esc・背面クリック・復帰(メニュー項目から開いたら ⋮ へ)を 5 ダイアログとも E2E で確認(Chromium) | 0006 5章、0011 7章、0020 1章、0026 2章 | `RowActions`(S1 の行の ⋮)の `menu` role は未対応。Safari ではフォーカスが `main` へ戻る |
| U-6 | `ShardMatrix` の列数と読み上げ | 確認済み(条件つき) | 偽の `ResizeObserver` で検算表 7 組(1280→7、1145→6、1024→5、840→3、768→5、375→2、320→1)を単体と実ブラウザで確認。Chromium のアクセシビリティツリーで読み上げ名を確認 | 0007 5章 | **実機のスクリーンリーダーは未確認**。方針: 実機で確認 |
| U-7 | `shared/` の範囲 | 未確認(対象外) | — | 0003 8章 | Search View の設計時 |
| U-8 | 実 API の接続確認の置き場 | 確認済み(決定) | `tests/integration/<名前>/` は**作らない**。手動の実機確認で代替 | 0001、0021 H章 | web 経由の自動スモークは別タスク |
| U-9 | `.`・`..` だけの ID | 確認済み | `encodeURIComponent` 後も化ける(実測)。送信前検証で送らない(jsdom・実 Chromium)。ブラウザは `/jobs/.`→J1、`/jobs/..`→D1 に正規化。`my.job` は取得できる | 0005 5章、0016 7章 | — |
| U-10 | 動的 `meta.title` と `document.title` | 確認済み | 解決は `resolveRouteTitle` の 1 か所(見出し・パンくず・`afterEach` が共有) | 0006 5章 | — |
| U-11 | ルート遅延読み込みなしの再検討 | 確認済み(ユーザー決定) | JS 826.43 kB(gzip 266.25)の単一チャンクで 500kB 超警告。遅延読み込みの試算は初回約 491 kB(約 40% 減)・合計 +3%。**現状維持(FMOD-P-17 維持)**。最新は JS 829.31 kB | 0020 3章、0022 | gzip 合計が 400 kB を超える見込みなら再検討(`router.onError` が要る) |
| U-12 | `configureApiClient()` | 確認済み(条件つき) | U-22 に従う。`fetch` の差し替えは `vi.stubGlobal`+`unstubAllGlobals` | 0005 5・6章 | U-22 の (3)(5) に同じ |
| U-13 | EP-11 の行型ごとの `expectedFields` | 確認済み | B 6.1 が null と明記する項目以外を expected とした。X1 で変更不要と最終確認 | 0005 5章、0018 4章 | 実 API の行型ごとの確認は記録なし(要約未生成は 0 件) |

---

## B. 設計との差異一覧

決定者: **ユーザー**=ユーザーの明示決定・承認、**実装**=実装・メインエージェントの判断、**レビュー**=各レビュー・PR レビューの指摘、**設計不備**=設計書の不備・矛盾、**実環境**=ライブラリ・環境の都合。Q2 により設計書は未改訂。

### 基盤(フェーズ 1)
1. `overrides`(js-yaml・minimatch・glob)・`allowScripts` の `vue-demi:false` を追加(E 2.1)。`npm audit` 解消。ユーザー(回答 B)。0004 6章
2. Vitest に `test.fsModuleCache:false`・`visualViewport`・`ResizeObserver` スタブが必須(E 10.1)。実環境・設計不備。0004 5章
3. Playwright は専用ポート 15173・`--strictPort`・`reuseExistingServer:false`・転送先 `127.0.0.1:1`・`globalSetup`・テスト 60 秒(E 10.2 は 5173・`!CI`)。ユーザー承認(プランレビュー I-3)+実装。0003、0004 6章、0023
4. `gen:api:check` は Git 非依存の一時ディレクトリ比較・`uv run --locked`(E 5.2・11.2 は `git diff --exit-code`)。ユーザー承認プラン。0003、0004 6章
5. 設計にない lint 規則(層またぎの `../` 禁止・`process`/`Buffer` 禁止・動的 import 禁止・`@/admin/api/**` の深い import 禁止ほか)(F 6章)。実装。0004 6章
6. 依存の許可範囲を絞った(features→shell 不可など)。実装+code-reviewer。0004 6章
7. `tsconfig.test.json` を分離、`typecheck` は 3 本(F 2.4)。実装。0004 6章
8. `Dockerfile` の `COPY` に設定・`tests/` を追加(`vue-tsc` が検査するため)。実装。0004 6章

### データ取得層(フェーズ 2・PR #27)
9. `parseAs:'json'`・`responseValidator`(2xx の空・非オブジェクトを `invalid_response`)を追加(E 5.3)。実環境(既定 `auto` では HTML の 2xx が失敗にならない)。0005 6章
10. **response interceptor を追加し interceptor は 3 つ**(E 5.3・F 3.3 は 2 つ)。`responseShapes.ts`(EP ごとの最小の形)・契約テスト・204/205 も `invalid_response`・診断は status のみ。レビュー(PR #27 Important 2)。0009 2・3章
11. `networkMode:'always'`(E 5.3・5.4 にない)。オフライン中の mutation の paused 防止。実装+code-reviewer。0005 6章
12. 追加した抽象(`lib/pagination.ts`・`queries/params.ts`・`shared/api/unicode.ts`・`useInvalidatingMutation`)(F 3.3〜3.5)。層の規則上の置き場がなかった。実装。0005 6章
13. `describeError` の返り値を拡張(`notFound`・`resendSafe`・`lockState` など)(E 6.3)。画面が `error.code` を判定しないため。実装。0005、0011、0014、0016
14. 失敗時の invalidate を拡張(結果不明・409 各種・404 など)。S4 の編集クエリは除外(E 5.8)。E 6.5 の「S2 を再取得して確認」導線。code-reviewer+メイン。0011 6章、0014 4章
15. X1 の 404 でそのソースの inactive な `documents`・`sources.*` を破棄。前回 `error` のクエリは `placeholderData` に引き継がない(E 5.4・5.6・5.8 に規定なし)。ユーザー決定(0022)+PR #32 レビュー。0022〜0024
16. J2 のポーリングは 404・400 で停止、network・timeout・5xx では継続(E 5.5)。レビュー(PR #27 Minor)。0009 2章

### 共通 UI・シェル・D1・O1(フェーズ 3〜4)
17. `PageAlert`・`PageBreadcrumbs` は自前実装(DS 3.2)。`VAlert` は `role="alert"` 固定・`VBreadcrumbs` は末尾に `aria-current` なし。実環境・設計不備。0006 6章
18. 入力系 density を `compact`(40px)に、小型ボタン 32px・チップ 24px、600px 未満は 44px(DS 3.2 は `comfortable`=実測 48px。DS 2.3 は 40px と矛盾)。設計不備+実測。0006 5章
19. `navGroups` は `App.vue`→`AppShell` へ props で渡す(F 3.5 は `router/navGroups.ts`)。shell は router を import できない。実装。0006 6章
20. `ActionSpec` は 5 項目のまま(アイコンなし)・`PageActions` に任意の `primaryId`(F 3.5)。S2 の編集・クロール起動は文字のみにユーザー承認(0028)。0006 6章
21. F の一覧にない補助ファイル多数・`admin/app/index.ts` は作らない・`ja` ロケール。実装。0006 6章
22. `ConfirmDialog` は実行中(pending)に Esc・キャンセルも無効(DS 4.8)。失敗アラートの見逃し防止。実装。0006 6章
23. `VDataTable*`: `:mobile="null"`・見出しは Enter のみ・`aria-sort`・`scope="col"` を自前(DS 4.3・E 5.6)。実環境。0006 5章
24. `VNavigationDrawer`: Esc を自前処理・`retain-focus`/`capture-focus` は `mobile` 条件つき・`permanent` なし(DS 7・E 9.2)。実環境+UI レビュー。0006 5章、0007 6章
25. `useListParams` を反映前の条件に積み上げる実装に。反映待ちが `replace` のとき同じ条件への `push` は無視。`AdminDataTableServer` は範囲外 page の `update:page` を通知しない。Vuetify の競合・自動補正が履歴を積む問題。実装+ユーザー(PR #33 レビュー)。0006 6章、0027、0028
26. D1: 判定不能のタイルに「最後に確認できた状態」を出さない(API にコンポーネントごとの最終成功がない)・異常タイルは `reason` によらず固定 1 文・操作行は読み込み中・エラーでも出す(モックは出さない)。実装。0007 6章
27. D1 の自動更新をオフ→オンに戻したら即時 1 回再取得(AF-18 と整合)。code-reviewer・UI レビュー。0007 6章
28. O1: `ViewStateBody` の 2 重化・`PageHeader.aside`・stale 文言(PR #27 レビュー)・`matrixModel` の安全網・状態 null は「—」・red アラートは 10 インデックスまで。実装。0007 6章、0009
29. `VSwitch`・`VCheckbox` のフォーカスリングを `global.css` で共通に(Vuetify 既定では outline が出ない)。web-ui-reviewer。0007 6章
30. favicon はインライン SVG の data URI・404 の見出しは「URL を確認してください」。UI レビュー。0007 6章

### S1〜S4(フェーズ 5〜6)
31. ダイアログは `open()` を expose する形(F 3.8 は props・イベント)。1 画面 1 インスタンスで対象が行ごとに変わるため。実装。0011 6章
32. 失敗理由の日本語表記は `lib/failureReasons.ts`(F は `features/jobs/catalogs/`)。features 間 import 禁止(R8)。実装。0011 6章
33. `PageActions`: 要入力確認の操作は ⋮ メニュー。選択後にメニューを閉じ ⋮ にフォーカスしてから通知(`useActionMenu`)。実装。0011 6章
34. 結果不明の文言は「操作が実行されたか確認できません」・再試行は出さず導線は「ジョブ一覧で確認」「データソースの詳細で確認」。実行ボタンは再試行可の失敗で「再試行」。ユーザー(PR #28 レビュー)。0011、0013
35. **`status=null` の S2 でも「ロックを解放…」を出す**(F L476・sources 1.8 は出さない)。ユーザー決定(2026-11-29)。0011 6章、0012
36. 削除受付のスナックバーに「ジョブを表示」を追加(admin-view 7.8。I-122 の食い違いあり)。実装。0011
37. S1 の 840px 未満の並べ替えは Vuetify `mobile` 標準のセレクト(自前と二重になるため)。実装。0011
38. S2 の見出し操作・状態タグ・ロックカードは `ready`・`stale` のときだけ(`notfound` の再取得 404 では出さない)。ユーザー(PR #28 レビュー Important-1)。0013 1章
39. S3・S4 のカード構成は画面仕様に従い 4 カード・幅 720px(DS 6.3 は 640px・1 カード)。設計書間の矛盾。0014 5章
40. 丸めの注意はしきい値欄の `help`(F 3.9 は `SourceFormAlerts`)。ユーザー(PR #29 Minor)。0014、0015
41. **読み取れない cron は「必須」ではなく「cron 式の入力か『手動実行のみにする』の明示選択」**(E 7.6)。結果不明後の再送ボタンは入力が直前送信と異なる間は無効(E 6.5)。ユーザー(PR #29 Important 2)。0015
42. 小数第 3 位・9 桁超の文言(設計に文言なし。メイン決定。9 桁超は U-13 のユーザー決定)。エラー要約は現在のエラーに追従(UI レビュー)。0014 4章
43. **S2 に手動の「更新」ボタンと最終更新日時を置く(案 A)**(sources 1.2・1.10・E L507・L508・L534・L1040・F L476・L479・L550 は更新ボタンなし #33)。ユーザー決定(2026-11-29)→ 案 A 確定(2026-12-01)。UI 設計書・モックは 0025 で更新済み。0014、0025、0026 3章

### J1・J2・X1(フェーズ 7〜8)
44. J2 の警告カードは概要の上(jobs 2.2 の図が 2.7・モックと矛盾)。設計不備。0016 4章
45. J2 の「更新」・自動更新はリース切れでないときだけ表示。リース切れは保存上 `running` でポーリングは続くため**表示とポーリングが食い違う**。仕様どおり。**未解決**(D-2)。0016、0017
46. 再実行の無効理由に新しいジョブの ID を出さない(EP-10 に ID がない)。設計不備。0016
47. 取消の成功文言を応答で分ける(200「取消しました」・202「取消を要求しました…」)。409 `job_already_finished` は成功扱い。DLG-4 成功時はスナックバーなしで新ジョブの J2 へ。実装。0016
48. J1 の窓上限: `page×size>10,000` は page を 1 に正規化・`total` が `window_limit` を超えるときは件数を切り詰めて注記・絞り込み 0 件は専用ブロック・列省略の下限 920px。実装(E 5.6)。0016
49. **J2「削除を再実行」は EP-02 で `status=deleting` かつ `delete_job` がこのジョブかつ `failed` のときだけ出す**。実行直前に EP-10・EP-02 を取り直す再確認(`precheck`)を DLG-4・J2 から開く削除再実行に追加。ユーザー決定(選択肢 ①)+PR #30 レビュー。0017
50. 失敗アラートの次の行動を操作の有無に連動・リース切れアラートの「削除を再実行でやり直せます」を削除・`job_type=null` は中立文。ユーザー(PR #30 Minor)。0017
51. `useOperationDialog` に `precheck`・`blocked`・`holdOpen`・`heldResult`・`onAlreadyDone`・`onUpdateOpen`(4 ダイアログの共通化)。実装。0011、0016、0017
52. X1: `notfound` ではタブ・件数・行・リンクを出さず保持値も破棄。タブ既定は URL から省略・`sort` は昇順だけ URL。想定外の応答は診断つき再試行可能エラー。`title` のキー欠落は `TypeError`(エラー扱い)。ユーザー(PR #31 Important-2)。0018、0019
53. レイアウト 3 種(full・compact・stacked)。積み表示の値は右揃え(モックは左)・空状態のアイコンは info(モックはチェック)。実装。0018 3章
54. 1 件だけのデータソースは `replace` で自動選択(削除中は除く)。`VTabs` は矢印でフォーカスのみ移動するため `:focus-visible` で選択。実装+実環境。0018
55. **X1 は 0 件でも最終更新と「更新」ボタンを出す**(documents 9章・モックは空状態に更新手段なし)。ユーザー(PR #31 Important-1)。0019 2章

### フェーズ 9〜10
56. 網羅表で「実装しない」とした 4 項目(`data-testid` ロケーター規約・`vite preview`・413 の画面 E2E・`redMultiple` ほかの E2E)。ユーザー確認済みスコープ外+実装。0021 H章
57. 範囲外の `page` は取得結果が確定した後に最終ページへ `replace`(総数 0 は 1 ページ目)。判定は `isSuccess && !isFetching && !isPlaceholderData && data あり`(E 5.6 は既定値へ `replace`)。web-ui-reviewer I-2+ユーザー(PR #33 レビュー 2 回)。0026、0027、0028
58. S2 の ⋮ を 36×36(600px 未満は 44px)。`PageActions` の ⋮ メニューは `role="menu"`・`menuitem`・`aria-label`。`RowActions` は未対応。web-ui-reviewer S-1・S-5。0026
59. ロック状態カードは削除失敗時に「削除が終わるまで、クロールは起動できません。」。ユーザー決定(S-4)。0026
60. 読み取り失敗の文言は「Admin API に接続できませんでした」固定のまま(OpenSearch 障害でも api を疑わせる)。**ユーザー決定: 設計どおり**。見直しは C へ。0026 I-1
61. サイドバー外部リンクのアイコンは右側だけ(**実装を本フェーズで修正**。0029)。S2 の「編集」「クロール起動」は文字のみ。ユーザー承認(2026-12-01)。0028、0029

---

## C. 設計書追従改訂の申し送り(別タスク起票用)

行番号は目安。優先度: 高=実装と設計の矛盾、中=追記候補、低=任意。

**フェーズ 11 で反映済み**: (1) サイドバー外部リンクのアイコンを右だけに(DS・admin-view のワイヤー・画面モック 6 つ・DS モック)。(2) S2 の「編集」「クロール起動」のアイコンを除去(sources のワイヤー・S2 モック・DS モックの詳細ページ型の見本)。詳細は 0029。S2「最終更新+更新」は UI 設計・モックを 0025 で更新済み(残りは「案→確定」の表記と E・F の追従)。

### C-1 `ui-admin-frontend-architecture-v0.2.md`(E)
| 箇所 | 改訂内容 | 根拠 | 優先 |
| --- | --- | --- | --- |
| 5.4 L507・L508、5.5 L534、12.3 FARC-P-31 L1040 | S2 は「更新ボタンなし #33」→「最終更新と更新ボタンあり(案 A)。開いたとき・操作後の再取得は維持」 | 0025 4章、0026 3章 | 高 |
| 5.3 L442〜498 | interceptor は 3 つ。`parseAs:'json'`・`responseValidator`・`responseShapes.ts`・204/205・`content-length` 除去・二重パース | 0005 6章、0009 3章 | 高 |
| 5.6 L540〜563 | 範囲外 `page` は最終ページへ `replace`(確定後・総数 0 は 1)・`useListParams` の積み上げと `push` ガード・Vuetify の自動補正は通知しない・前回 `error` は `placeholderData` に引き継がない・J1 の窓上限 | 0026〜0028、0023 | 高 |
| 6.3 L670〜696、6.5 L706 | `describeError` の拡張・`precheck`。「同じ内容の再送は安全」は「画面の内容が前回送信と同じときだけ」 | 0015、0017 | 高 |
| 7.6 L802〜809 | 読めない cron は明示選択。U-13 の専用エラー | 0015、0014 | 高 |
| 10.1 L870〜893 | `fsModuleCache:false`・`visualViewport`/`ResizeObserver` スタブ・`unstubGlobals`・jsdom 31 確定 | 0004、0005 | 高 |
| 10.2 L894〜913 | 専用ポート 15173・`reuseExistingServer:false`・転送先 `127.0.0.1:1`・`timeout:60000`・`globalSetup`・`vite preview` 不採用・`tests/integration/` は作らない | 0003、0004、0023、0001 | 高 |
| 11.1・11.2 L934〜960 | `gen:api:check` は Git 非依存の一時ディレクトリ比較・追加 lint 規則 | 0004 | 高 |
| 5.4 L499〜527・5.5 L528〜539・5.7・5.8・6.4・7.7・9.1/9.2・2.1/2.2・10.3 | `networkMode:'always'`・J2 ポーリング停止条件・D1 即時再取得・`isLoading` の確認済み・invalidate 範囲と `discardSourceQueries`・`config_invalid` 完全一致・丸め注意の置き場・Vuetify 4.3.4 の実機結果・`overrides`・実機確認結果 | 0005〜0011、0014、0022、0025、0026 | 中 |
| 12.4 L1057〜1089 | FARC-U の状態更新(A 章の結果)。U-3 は回答済み、U-17 は Search View へ持ち越し | A 章 | 中 |
| 12.5 L1090〜1118 | I-n 追記候補(下記) | 各記録 | 中 |
| 6.2 L653〜669・各画面の読み取りエラー文言 | `unavailable` だけ出し分ける案(「データストアに接続できません。ダッシュボードで opensearch と api の状態を確認してください」。6 画面)。**ユーザー決定は現状維持**。設計見直しの材料 | 0026 I-1 | 低 |

### C-2 `ui-admin-frontend-module-structure-v0.2.md`(F)
| 箇所 | 改訂内容 | 根拠 | 優先 |
| --- | --- | --- | --- |
| 3.3 L143・L237 | interceptor 3 つ・`responseShapes.ts`・公開口は `client` を再 export しない | 0009、0005 | 高 |
| 3.9 L476・L479・L550 | S2 に `SourceRefreshControl`・`refresh` 系。`status=null` でも「ロックを解放…」は出す(L476 の「操作も出さない」は誤り) | 0025 4章、0012 | 高 |
| 7.1 L710〜732・7.3 | `tests/integration/<名前>/` は作らない決定に直す・`tests/support/` の追加ファイル・契約テスト | 0001、0004、0007、0020 | 高 |
| 3.8 L425〜444・3.5 L329〜376・3.9 L478/L654・2.4・6章・8.3(FMOD-P-17 の実測)・2.1(補助ファイル) | `open()` expose・`useOperationDialog` の新 API・`navGroups` は props・`failureReasons.ts` は `lib/`・`FormField` の `help`・`jobActions` の `deleteRerun`・`tsconfig.test.json`・追加 lint 規則・ビルドサイズ | 0006、0011、0014、0016、0017、0004 | 中〜低 |
| 3.5 L338(v0.1 の L234 も同文。外部リンクの定義表) | 項目から `icon` を除いた(右の別タブアイコンは `ExternalLinks.vue` に固定。本フェーズ)。「`id`・表示名・アイコン・URL の取得元・`featureFlag`」を実態(`id`・`label`・`source`。`featureFlag` は実装にない)に合わせる | 0029、document-reviewer | 中 |
| 8.4 L833〜852・8.5 L853〜875 | FMOD-U の状態更新(U-7 は Search View へ、U-8 は「作らない」と決定)・I-n 追記 | A 章 | 中 |

### C-3 UI 設計(`docs/v0.x/ui-design/`)
- **design-system-v0.1.md**: 3.2 L210/L217/4.7(`PageAlert`・`PageBreadcrumbs` は自前=高)、2.3/3.2(density `compact`=高)、6.3 L568(フォーム幅・カード構成を 720px・4 カードに=高)、4.3(Enter のみ・`:mobile="null"`=中)、4.8(pending 中は Esc 無効・本文のみスクロール=中)、4.6(エラー要約は現在のエラーに追従=中)、2.6(フォーカスリング=中)、10.3(FARC-U-14 の結果=中)、4.2/4.13(`ActionSpec` にアイコンなし=低)、4.15(ページ送りの native `disabled`=低)、2.1(直書き色 2 色=低)。
- **admin-view-v0.1.md**: 7.4(⋮ は `menu`/`menuitem`・36×36=中)、7.8(S1 の行は 202 直後に「削除中」にならない I-122・「ジョブを表示」=中)、7.9/7.7/4.1(=低)。
- **admin/sources-v0.1.md**: 1.8(`status=null` でも「ロックを解放…」・見出し操作は `ready`・`stale` のみ=高)、2.6(読めない cron の明示選択・再送ボタンの条件・S4 削除中の disabled=高)、1.5(ロックなし(削除中)の文言=中)、2.2(カード構成=中)、2.4(文言=中)、1.1〜1.3・1.9・1.10(案→確定=低)。
- **admin/jobs-v0.1.md**: 2.3(新ジョブ ID を出さない・「削除を再実行」の条件と再確認=高)、2.5/2.6/2.10/1.5/1.6(=中)、2.12(リース切れ時の自動更新の食い違いの方針=中)、2.2(図の警告位置=低)。
- **admin/documents-v0.1.md**: 9章(0 件でも更新を出す=高)、2/5/8章(自動選択・URL・空状態・範囲外 page=中)、10/11章(=低)。
- **admin/dashboard-v0.1.md・opensearch-v0.1.md**: 3.3/4.1/4.3(判定不能の扱い・即時再取得=中)、opensearch 4章(stale 文言ほか=中)、3.3(`matrixModel` の安全網=低)。
- **モック**: `admin-documents` の空状態に更新ボタン(高)。`admin-dashboard` の `d1-error`・`d1-loading`・`admin-opensearch` の `o1-error` に操作行(低)。`admin-sources-detail` の ⋮ 36px・ロックなし(削除中)(低)。`admin-jobs` ほかの警告カード位置(低)。X1 の空状態アイコン・積み表示の値(低)。

### C-4 Admin API 文書
- `admin-api-v0.1.md` L88・L93: S2 の「手動更新のみ」の行(低・任意)。
- `api-base-design-v0.1.md` 9章に HO-69〜を追加(現在の最大は HO-68)。候補: 削除再実行の可否を Admin API で導出する(0017 選択肢 ③。現行 EP-05 は ID だけで受け付け、`decide_rerun` が削除ジョブを常に `NOT_CRAWL` とするため、古い削除ジョブから再登録後のソースを削除できてしまう。UI は EP-02 の確認で対処)/ `job_id` の `%2F` を API が復号する件 / D1 の `opensearch-dashboards` タイルが `LORELEY_API_DASHBOARDS_URL` だけでは「未設定」(ヘルスチェックの設定が別)/ 応答検証の診断に項目パスが残らない / EP-09 の `window_limit` と `job_already_finished` の実形が実機未確認 / I-122 は既存の HO-66 に含まれる。
- `ui-admin-functions-v0.1.md`: 改訂不要。

### I-n 追記候補(E は I-120〜129、F は I-130〜138 まで使用済み。番号は別タスクで採番)
DS 3.2 の `VAlert`・`VBreadcrumbs` 指定と自前実装/DS 2.3 と 3.2 の density 矛盾/DS 6.3 と sources 2.2 の矛盾/jobs 2.2 の図と 2.7・モックの警告位置/documents 9章が空状態の更新手段を定めていない/E 7.6「読めない項目は必須」は cron に不適/E 6.5「同じ内容の再送は安全」は画面が編集可能だと食い違う/E 5.3・F 3.3「interceptor は 2 つ」/sources 1.8・F L476 の `status=null` の操作/jobs 2.3「新ジョブの ID」は EP-10 にない/jobs 2.3 に「削除を再実行」の出す条件がない。

---

## D. 未解決事項・未実施事項

### D-1 実機で未確認
- DLG-5 の解放の成功経路と EP-08 `released=false`(crawler 稼働中はリースが更新され孤児ロックを作れない)。リース切れの表示と入口は確認済み(0026 A6)
- `stalled=true` かつ `lease_expires_at=null` の実機表示(E2E のみ)
- 10,000 件の窓(EP-09)、S1 の `status=null`、要約未生成タブ・`document_id=null` の行(実データで 0 件)、S2 の読み込み中・エラー(データなし)(E2E のモックのみ)
- Firefox 128・Safari 16.4(指定版。159・27.2 で代替)、スクリーンリーダー、`prefers-reduced-motion` の実描画
- 完了の記録が見当たらないもの: 0007 8章(タブ非表示中の更新停止・IME 変換中の絞り込み・200% 拡大・Nginx 越しの favicon)、0011 8章(320px のダイアログ・幅変更直後に「データソースを登録」ボタンがはみ出す件)、0014 10章(1 MiB 超の 413=0025 は 3MB で確認・S1/S2 の `OperationFailureAlert` の 375px・S4 の `status=null` と「編集」の整合・`config_invalid` の固定文の実機照合)、0016 8章(実 API の `job_already_finished` の `details.status` と `warnings[]`・J1 全列表示の最小幅)、0015 5章(「手動実行のみにする」の見た目と再送ボタンの無効状態)。実施しなかったのか記録がないだけかは作業記録からは区別できない
- EP-11 の行型ごとの実データ検査(`responseShapes` は 14 EP・32 件の実応答で誤検出 0 だが、EP-11 の各行型は実データで通っていない)
- ブラウザと Crawler の TZ が異なるときの日時表示(U-19 の設計上の意味)

### D-2 見送り・申し送り(実装側)
- **J2 のリース切れ時の自動更新の表示とポーリングの食い違い**(0016 4章 2・0017 1章。「フェーズ 10 で S2 の更新ボタンとあわせて扱う」とされたが 0025・0026・STATUS に対応・見送りの記録がない)。方針の決定が必要
- `RowActions`(S1 の行の ⋮)の `role="menu"`・`menuitem`。無効 `menuitem` の `aria-disabled`(理由文が読めなくなるため未付与)
- 確認ダイアログの送信中(最長 60 秒)の進行表示(S-2)。表のページ送りの端のボタンの `aria-disabled`(S-6)。X1 の削除中選択肢に `aria-disabled` なし
- 見出しの Space キーでの並べ替え(Enter のみ。「再検討」の記録なし)
- S2「更新」の連続失敗は無通知(アラートが常時表示のため許容)。N-2〜N-5(cron ヘルプの空白・ダイアログの段落間隔・O1 のノード ID の折り返し・`prefers-reduced-motion`)
- `failureReasons.ts` と jobs の `jobStatus.ts`・sources の `lastCrawl.ts` のタグ導出の重複(R8 のため `lib/` へ寄せる案)。`useViewState` の `idle` kind は見送り
- 応答検証の二重パース(850KB で約 190ms=Node の実測。ブラウザ未測定)
- 0014 10章の UI レビューの見送り(Suggestion・Nitpick)は 0026 に取捨の記録がない(パターン貼り付けの空行・入力途中の「登録」の空振り・375px の要約の折り返し・スイッチ警告文が太字・DLG-5 `released=false` の本文・S4 削除中の取得元パス欄の枠 ほか)
- DLG-4 の `<dt>` に `<dd>` が 2 つ(a11y 上許容)。J1 の窓上限の E2E なし(単体のみ)。S1・S2 の「削除を再実行」に実行直前の再確認なし(同じ競合は残る。サーバー側でしか防げない)
- S2・J2 の 404 経路のキャッシュ(S2 の `notfound` で X1 の inactive な `documents`、J2 の `notfound` で J1 の一覧が再取得まで残る。0022 5章。実害の報告なし)
- 2^53 超の TTL・件数の JSON 精度落ち(対象外)。`overrides` は上流修正後に撤去。web 経由の自動結合スモークは未作成(スコープ外)

### D-3 テスト・E2E
- E2E は 17.6〜18.2 分台。`jobs.spec.ts`・`sources.spec.ts`(各 2400 行超)・`documents.spec.ts`(1000 行超)の分割は未実施
- 全件実行の高負荷時にだけ起きる不安定の原因は未特定(0022 6章・0027 の `documentsFetching.spec.ts:453`。0028 で成功。E2E の安定化は別タスクで管理)。タイムアウト延長だけで解決扱いにしない(0024)
- 見送ったテスト指摘(等価変異・`AppShell.test.ts` の実時間待ち・`fetchStub` の `unmatched` 自己検証・`queryClient.test.ts` の 20ms 実時間待ち)。大きいテストファイルの圧縮は `fixtures.test.ts` のみ実施(0010)。横スクロール判定は、カード内でクリップされるはみ出しを検出できない(`layout.ts`)

### D-4 API 側・環境の所見
- `job_id` の `%2F` を API が復号して `not_found`(実害なし)。D1 の `opensearch-dashboards` タイルは `LORELEY_API_DASHBOARDS_URL` だけでは「未設定」
- EP-01 の反映遅れは約 1 秒以内(単一ホストの測定)
- `.claude/agents/code-reviewer.md` の変更は本タスクのものではない(コミットに含めない。0028。現在の作業ツリーでは未変更)

### 作業記録同士の食い違い・注意点
1. U-19 の意味: 設計(architecture L1081)は「ブラウザと Crawler の TZ が異なるときの日時の表示」。0003 8章・0011 7章は「cron の TZ 表示」として扱った。日時の TZ 差の表示は未決
2. 0014 10章の「1 MiB 超(413)」と 0025 の `client_max_body_size 2m`(3MB で確認)の閾値が合わない。1 MiB 付近の境界確認の記録なし
3. 0018 のビルドサイズは 5章 825.88・7章 825.87(誤差)
4. 0001 の Q2(設計書は改訂しない)に対し、S2 の更新手段は 0014 4章 3 のユーザー決定で UI 設計書を更新済み(例外)。E・F の追従は未実施
5. 0026 の E2E「703 件成功+1 件修正後に成功」は計 704 件(0027・0028 の追加 +2 本ずつで 708 件。整合)
