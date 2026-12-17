# 作業プラン(2026-12-13)

- 担当: `planner`(保存はメインエージェント)
- 入力: `0000`・`STATUS.md`・`0001`、SFE v0.1+v0.2、UI v0.1+v0.2、SF v0.2、A v0.9 の HO-99〜101、前タスクのプラン、現在のコード
- 承認: **ユーザーの承認待ち**(13 章のコミット・push・PR の扱いも承認の対象)

## 1. 目的と受け入れ基準

Search View の Q1(検索・結果)と Q2(本文プレビュー)を、確定済みの設計どおりに `apps/web/src/search/` に実装し、SFE 9 章のテストを揃える。本番の配信はタスク 4。

1. `npm run dev:search` で Q1・Q2 が UI v0.2 のとおりに動く。全状態(未入力・読み込み中・結果・0 件・未登録・各エラーと再試行・範囲外の補正・50 件超の案内・プレビューの続き・最後・404・失敗)を含む。タイトルのリンクはフィクスチャで確かめる
2. `typecheck`・`lint`・`format:check`・`test`・`gen:api:check`・`build` が成功する
3. ローカルの E2E `tests/e2e/search/` が通る(共有部分を変えた場合は `admin/`・`infrastructure/` も)。テストが SFE 9.1・9.2(v0.1+v0.2)と SF v0.2 9 章の観点を満たす
4. Admin の振る舞いを変えない。Admin の既存テストが期待値を変えずに通る
5. 確認・実測の結果を作業記録と A v0.9 の状態欄に記録する(HO-99、HO-101 の (4)(6)、SFE-U-12・15、SF-U-9 の (a)(b)、UI v0.2 11.3 の 6〜11、`header` の banner、見出しの改行、WebKit・Firefox)
6. code-reviewer・test-reviewer・web-ui-reviewer(途中レビューを含む)と task-reviewer の Critical・Important が解消している
7. PR の `ci-result` が成功している

## 2. 確定事項・前提

- Q1(0001): `src/shared` のテストへの R1 は別タスク。Q2(0001): 他ブラウザはローカルの Playwright の WebKit・Firefox で一時的に確認し、常設の E2E は足さない(WebKit は Safari そのものではないと明記する)
- 食い違ったとき(UI v0.2 14 章の 10): 機能・構造・実装方法は SFE、値と見た目は UI
- `fetchDocument` は公開口 `@/search/api` に足す。`signal` は必ず渡す(テストでは `request.signal` を見る)
- SR-8 は本文に従う(URL の同期は composables・pages。components に `vue-router` を入れない)
- `form` は作り直さない。`--q-title` は `:root`(SFE-P-35)。SEP-02 の画面の分岐は `isFetchNextPageError` を `isError` より先に判定する。E2E の外部遷移は `context.route` で横取りする
- PR はタスク全体で 1 本。依存パッケージは追加しない
- 比較基準は作業ブランチを作った時点の `main`(現在 `0174c2e`)
- ローカルの Node v25.2.1 は `npm ci` が失敗するので、既存の `node_modules` を使う
- 部品の分け方は SFE 11 章の例に従う。細部は code-implementer が決めてよいが、層(SFE 13 章)は守り、理由を作業記録に残す
- SFE 8 章の表の「期待と違ったとき」の対処の範囲内なら、ユーザー確認は不要(作業記録に残す)。設計書の本文を直す必要が出た場合は 11 章のゲート
- 対象範囲の外に出る変更は申し送りのものに限る: 契約テストの共通ヘルパーの `tests/support/shared/` への切り出し、`eslint.config.js` の `sourceZones`、`tests/support/search/` の新設と `e2e-testing.md` との整合、`src/search/assets/mascot/` への画像の複製、A v0.9 の状態欄の更新

## 3. 影響範囲

| 区分 | ファイル |
| --- | --- |
| lib | `src/search/lib/{searchParams,keyword,pagination,errorView,title,externalLink}.ts` と各テスト |
| api | `src/search/api/responseShapes.ts`(必要な項目・型の補強)、`index.ts`(`fetchDocument`)、`responseShapes.contract.test.ts`(新設) |
| テスト補助(共有) | `tests/support/shared/`(契約テストの共通ヘルパー)、`src/admin/api/responseShapes.contract.test.ts`(ヘルパーを使う形にする。期待値は不変) |
| app | `src/search/app/setupQuery.ts`(新設)、`App.vue`(`:root` の `--q-title`・地)、`main.ts` と起動順序のテスト |
| queries・composables | `src/search/queries/{queryClient,documents,document,sources,placeholder}.ts`、`src/search/composables/{useSearchConditions,useOutOfRangeRedirect}.ts` と各テスト |
| components・pages | SearchShell・SearchLogo・MascotImage・SearchForm・SourceFilter・SourceMenu・SourceTag・ResultHeader・ResultList・ResultRow・ResultPagination・PreviewDialog・PreviewBody、`pages/SearchPage.vue` |
| 資産 | `src/search/assets/mascot/`(jpg 5 点を `docs/v0.x/ui-design/mockups/assets/search-view/` から複製) |
| テスト | `tests/support/search/{mount.ts,mockApi.ts,fixtures/}`、`tests/e2e/search/*.spec.ts` |
| 設定・規約 | `eslint.config.js`(必要な場合だけ)、`.claude/rules/e2e-testing.md`・`apps/web/README.md`(食い違う場合だけ) |
| 設計書 | `api-base-design-v0.9.md`(HO-99・HO-101 の状態欄と改訂履歴) |

## 4. 調査フェーズ

置かない。外部仕様は前タスクまでに調査済み(`20261208_create_search_view_design/research/search-frontend-external-specs.md`、`20261209_improve_search_view_design/research/link-and-asset-specs.md`)。残る論点は実物で確かめるもので、各フェーズで確認する。想定外の挙動で外部仕様の確認が要るときは `web-researcher` に依頼する(出力先は `research/`)。

## 5. 実装フェーズ

共通の決まり:

- 実装は `code-implementer`。依頼文で「削除・複製は `/bin/rm -f`・`/bin/cp -f`」「開発サーバーを止めたら `ps` で確認」「作業記録・`STATUS.md` は書かない」を指示する
- 各フェーズの終わりに、メインエージェントが検証を再実行し、作業記録と `STATUS.md` を更新してコミットする
- 「基本の検証」= `apps/web` で `npm run typecheck && npm run lint && npm run format:check && npm test`
- E2E は実行前に `--list` で件数を確かめ、同時に 1 本だけ。ポート 15173・15174 の空きを確かめる

### フェーズ 0: 準備(メインエージェント)

- ブランチ `feature/search-view-ui` を作り、基準の SHA を記録する。本タスクの `0001`・`0002`・`STATUS.md` をコミットする(別タスクの `task_docs/` は含めない)
- 基準値: Vitest の件数、E2E の件数(`--list`)、`npm run build` の時間
- SFE-U-10(HO-101 の (6)): API の Python で全コードポイントの `str.isspace()` を判定し、SFE v0.1 5.9 の集合と照合する。食い違えば `keyword.ts` は実測に従う
- 完了条件: 上の 3 点を作業記録に書く

### フェーズ 0B: Vuetify の先行確認(SFE-U-6。試作はコミットしない)

- 確認項目: SFE v0.1 8 章の表の 1(`VMenu` 内のチェックボックスのフォーカス・Esc・Tab)、2(`VPagination` の属性と日本語の名前)、3(`VDialog` の `fullscreen`・`scrollable`・フォーカスの戻り)、SFE v0.2 8 章の表の 6(ピルの `VTextField` のフォーカス表示)
- 目的: フェーズ 4〜6 の部品の作り方を先に決める
- 完了条件: 項目ごとの結果と採る対処を作業記録に書く。試作が残っていないことを `git status` で確かめる

### フェーズ 1: `search/lib` の純粋関数と単体テスト

- 参照: SFE v0.1 4.3・5.6・5.9・6 章・9.1、v0.2 3.7・4.3・9.1、SF v0.2 3.4.2・9 章
- `searchParams.ts`(`readConditions`、SEP-01 の `query` の組み立て、`viewOf`)、`keyword.ts`、`pagination.ts`、`errorView.ts`、`title.ts`、`externalLink.ts`(`toLinkHref`)
- SF v0.2 9 章の表は全行を扱い、8・12b の行は実行結果で期待値を固定する
- 完了条件: SR-4 に違反しない。SF-U-9 の (a)(b) の結果を作業記録に書く。検証は基本の検証(E2E は不要)

### フェーズ 2: `search/api` の補強・契約テスト・QueryClient・起動の組み立て

- 参照: SFE v0.1 4.1・5.3・5.4・9.1、0000 の申し送り
- 契約テストの共通ヘルパーを `tests/support/shared/` に切り出し、Admin はそれを使う形にする。Search の契約テストを足す
- `responseShapes.ts` の補強、`fetchDocument` の公開、`queries/queryClient.ts`(再試行の判定)、`app/setupQuery.ts`、`main.ts` の `VueQueryPlugin` と起動順序のテスト
- `tests/support/search/fixtures/`(SEP-01〜03。リンクになる行・ならない行を含む)
- 完了条件: Admin の契約テストの件数と期待値が不変。SR-2・3・5・6・10 に違反しない
- 検証: 基本の検証、`npx playwright test tests/e2e/search/`。E2E が使う共有ファイルを変えた場合は `admin/`・`infrastructure/` も

### フェーズ 3: queries と composables

- 参照: SFE v0.1 5.5〜5.8・7 章・9.1・14 章
- `queries/{documents,placeholder,sources,document}.ts`(SEP-02 は手書きの `infiniteQueryOptions`、`gcTime: 0`、`signal`)
- `composables/useSearchConditions.ts`(URL ↔ 条件、`push`・`replace`、`refetch` の条件)、`useOutOfRangeRedirect.ts`(現在の key の最新の成功の `total` だけで補正)
- 完了条件: SFE 9.1 の queries の行を全部扱う。SR-7・9 に違反しない。`signal` が SDK に渡ることをテストで確かめる。検証は基本の検証

### フェーズ 3R: 途中レビュー(6 章)

### フェーズ 4: シェル・検索フォーム・データソースの絞り込み

- 参照: UI v0.1 4・5.3・5.4・8・9 章、UI v0.2 1.4・4 章・5.2〜5.4・7・8・10 章、SFE v0.2 3.8・4.3・4.4・8 章・12.4、モック v0.2
- 画像 5 点、`MascotImage`・`SearchLogo`・`SearchShell`・`SearchForm`・`SourceFilter`・`SourceMenu`・`SourceTag`、`App.vue` の `--q-title` と地、`SearchPage`(`h1`・`viewOf`・`document.title`・キャラクターの条件)
- `tests/support/search/{mount,mockApi}.ts`
- 部品のテスト: SFE v0.2 9.1 の該当行(`form` を作り直さない・`submit` が起きない・キャラクターの条件・`h1`)、メニューを閉じたときに 1 回だけ反映、未入力・長すぎで SEP-01 を呼ばない
- E2E: 未入力 → 検索(フォーカスが残る)、URL に条件があるときの形、メニューの反映、SEP-03 失敗でも検索できる、検索欄の位置と幅(1280・1024・768・375px)
- 実機: UI v0.2 11.3 の 6・7・8・9・11(キャラクターを消す境の幅を決める)、SFE-U-6 の 1・4、banner、SFE-U-12
- 検証: 基本の検証、`npm run build`、E2E の `search/`

### フェーズ 5: 結果の表示・状態・ページング

- 参照: UI v0.1 5.5〜5.9・8・9 章、UI v0.2 5.5〜5.9、SF v0.2 3.4・9 章、SFE v0.1 5.6・5.7・6・8 章、v0.2 3.7・8 章
- `ResultHeader`・`ResultList`・`ResultRow`(タイトルのリンク)・`ResultPagination`、状態ブロック(読み込み中・0 件・未登録・エラーの顔、再試行、範囲外・50 件超の案内、414)、フォーカスの移動
- 部品のテスト: UI 5.8・5.9 の各状態、SF v0.2 9 章の「表示」、リンクの名前に「(別タブで開く)」が混ざらないこと
- E2E: ページ移動、「戻る」、URL の直接指定、0 件・未登録、503・504(HTML)・通信断と再試行、リンクの有無と属性
- 実機: SFE-U-6 の 2・5、UI v0.2 11.3 の 10、見出しの改行
- 検証: 基本の検証、E2E の `search/`

### フェーズ 6: 本文プレビューと HO-99 の実測

- 参照: UI v0.1 6 章、UI v0.2 6.5・6.7、SFE v0.1 5.8・8 章の表の 3、v0.2 4.3・4.4
- `PreviewDialog`・`PreviewBody`、`SearchPage` の開閉とフォーカスの戻り
- 部品のテスト: `isFetchNextPageError` の優先、見出しに `a` がない、閉じると捨てる
- E2E: 開く・続き・最後・404・フォーカスの戻り、375px の全画面
- HO-99: モックから 1 万コードポイントずつ返し、50 回・175 回追記して 1 回の描画時間とスクロールを計る(スクリプトはコミットしない)。**50 回で 200 ms 超、または目に見える引っかかりがあれば実装を止め、上限の案(SFE 5.8)をユーザーに確認する**
- 検証: 基本の検証、E2E の `search/`

### フェーズ 7: 横断の確認と総合検証

- E2E の残り(SFE v0.2 9.2 の (4) タイトルとプレビュー見出しの色、375・1280px の網羅)
- SFE 9.1・9.2 と SF v0.2 9 章の観点とテストの対応表を作り、漏れを埋める
- WebKit・Firefox: 未入力・検索後の 1 段と 2 段・メニュー・結果・プレビューのスクリーンショットとフォーカス表示(`:has()`・メディアクエリ・line-clamp)。一時的な実行で、設定とスクリーンショットはコミットしない
- 総合検証: `gen:api:check`・基本の検証・`build`・E2E の `search/`(共有部分を変えていれば `admin/`・`infrastructure/` も)
- 完了条件: 受け入れ基準の 1〜4 と、5 のうちここまでの記録

## 6. レビューフェーズ

### フェーズ 3R: 途中レビュー

- 理由: フェーズ 1〜3 は規則が細かい土台で、後の画面がすべて依存する。最終レビューの対象を分けられる。E2E を使う作業がないので変異確認を安全にできる
- 対象: 基準の SHA からフェーズ 3 のコミットまで
- 順序: code-reviewer → 対応 → test-reviewer(変異確認あり)。その間は E2E・結合テスト・次の実装をしない
- 観点: SFE 5.4・5.6・5.7・5.9・6 章の規則、`signal`、依存ルール、Admin の契約テストの等価性、SFE 9.1 と SF v0.2 9 章の網羅・境界値

### フェーズ 8: 最終レビュー

- 対象: 基準の SHA から HEAD の `apps/web/**`(生成物を除く。途中レビュー後の差分を重点的に)
- 順序: (1) code-reviewer と web-ui-reviewer を並列 → (2) 対応と再検証 → (3) test-reviewer(変異確認中は E2E・画面操作・開発サーバーを使う作業をしない)
- code-reviewer: SFE の層・SR-1〜10・SFE-P-27〜36、`form`、`v-html` を使わない、リンクの属性、Admin の `StateBlock`、フォーカス
- web-ui-reviewer: メインエージェントがアプリを起動してから依頼する。実データはローカルのバックエンド(OpenSearch・api)にテスト文書を登録して確認する。9200 を別プロジェクトが使っていたら止めずにユーザーに確認する。実データで作れない状態(リンク・エラー・未登録)はフィクスチャ(通信の横取りか E2E のスクリーンショット)。依頼文に URL・画面とフロー(UI 11.4 の v0.1+v0.2)・変更操作の可否(登録・クロールは不可、検索・プレビューは可)を明記する
- document-reviewer: 文書の変更が HO の状態欄と事実の整合だけなら省略(新しい設計判断がなく、task-reviewer が照合できる)。設計書の本文や E2E の範囲の表を変えた場合は実施する

## 7. レビュー指摘への対応

Critical・Important は code-implementer が直し(文書はメイン)、同じレビュアーで再レビューする。Suggestion・Nitpick は判断と理由を作業記録に残す。設計の変更を伴うものはユーザーに確認する。

## 8. フェーズ 9: 記録・PR と CI(メインエージェント)

- A v0.9 の HO-99(実測と上限の要否)・HO-101((4)(6) の結果。「対応済み」にする)と改訂履歴を更新する
- 条件に当たれば document-reviewer
- push して PR を作り、`ci-result` の成功を確かめる。失敗は README の「CI」の手順で調べて直す
- CI の所要時間を控える。最長のシャードが `timeout-minutes` の 7 割を超えたら、`ci.yml` を変えるかをユーザーに確認する

## 9. フェーズ 10: task-reviewer

含める理由: フェーズが多く複数セッションにまたがる見込みで、Admin と共有する部分にも変更が及ぶ。PR の CI 成功後に実施し、要件・プラン・作業記録・差分の整合、受け入れ基準、申し送りの漏れ(タスク 4、R1 の別タスク)を確認する。Critical・Important は差し戻して直し、CI を再確認する。

## 10. テスト方針と記録先

SFE 9.1・9.2(v0.1+v0.2)に従う。lib・queries は単体、components・pages は Vuetify を mount した部品テスト、`main.ts` は起動順序、E2E は `tests/e2e/search/`(Chromium)。全件の E2E は CI に任せる。

| 項目 | フェーズ | 記録先 |
| --- | --- | --- |
| SFE-U-10(HO-101 の (6)) | 0 | 作業記録 → A v0.9 |
| SFE-U-6(HO-101 の (4))、UI 11.3 の 6・9・10 | 0B・4・5・6 | 作業記録 → A v0.9 |
| SF-U-9 の (a)(b)・SFE-U-15 | 1 | 作業記録と `externalLink.test.ts` |
| SFE-U-12、UI 11.3 の 7・8・11、banner | 4 | 作業記録 |
| 見出しの改行 | 5 | 作業記録 |
| HO-99(SFE-U-7) | 6 | 作業記録 → A v0.9 |
| WebKit・Firefox | 7 | 作業記録 |

## 11. リスクとユーザーの承認が要る分岐

| リスク・分岐 | 対策 |
| --- | --- |
| HO-99 が基準超え | フェーズ 6 で止めて上限の案を確認。承認されたら UI・SFE を直し、document-reviewer |
| 実物が想定と違い、設計書の本文や見た目の値を変える必要が出る | 表の対処の範囲内なら進める。超える場合は止めて確認。設計書を直せば document-reviewer |
| CI の所要時間が延びる | 7 割超なら確認 |
| 全件の E2E が要りそうになる | 実行せず確認 |
| ポートの衝突(5174・15173・15174・9200・8000・8001) | `lsof` で確認し、使用中なら止めずに報告 |
| フェーズ 4・5 が大きくなりすぎる | 部品の単位に分け、プランを更新する作業記録を残す |
| 別タスクの未コミットのファイルが混ざる | パスを指定してコミットし、PR の差分を確かめる |
| Admin への影響 | Admin のテストの期待値を変えない。web-ui-reviewer に `StateBlock` も確認させる |
| ロールバック | フェーズ単位のコミットを `git revert`。配信は変えないので本番に影響しない |

## 12. 未解決事項・申し送り

- R1 の別タスクは未作成(要件定義はユーザが書く)
- HO-100(429 の再試行)は別タスクの結果待ちで扱わない
- SF-U-9 の (c)(ブラウザの HTTPS 既定化)は実装の対象外
- タスク 4 へ: 画像の配信(`/search/assets/` のハッシュ付き jpg が 200)、長い URL で 414

## 13. コミットと PR の扱い

- フェーズ 0 で `main` から `feature/search-view-ui` を切る。`main` には直接コミット・push しない
- 各工程の終わりに、成果物・作業記録・`STATUS.md` をコミットする(パス指定。0B の試作は除く)
- 各コミットの後に作業ブランチへ push してよい(退避のため)
- PR はフェーズ 9 で 1 本だけ作る。以後の修正は同じ PR に追加する
- **マージはユーザーが行う**

## 主要な判断

- 順序は lib → api・QueryClient → queries・composables →(途中レビュー)→ シェルとフォーム → 結果 → プレビュー → 横断確認。規則を先に固めて画面の手戻りを減らす
- E2E は各 UI フェーズで足し、フェーズ 7 で網羅を照合する
- Vuetify の実物確認(0B)は部品の実装より前に置く
- 最終レビューは code-reviewer と web-ui-reviewer を並列、test-reviewer を最後にする
