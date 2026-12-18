# ui-admin フロントエンドモジュール構成設計書 v0.11

- 版: v0.11(v0.10 を、**Web Connector の Admin View の実装(PR #124。ブランチ `feat/web-connector-admin`、main `a8e556f` から)に追従させた差分改訂**。タスク `20261217_create_web_connector`。v0.10 で「実装はまだ」とした Web の変更点を、実装したファイルと突き合わせて、置き場・名前を実装に合わせた。変更は 2.1 の木(`lib/validation/webConfig.ts`)、3.5(`fieldMap`・`expectedFields`・`features/jobs/catalogs/` の行)、3.6(4.18・4.19・4.20)、3.9(sources の `components/`・`models/settingsView.ts`・`form/` の表、X1 の更新日の行)、7.2(v0.10 で足したテストの行)、8.4(FMOD-U-13)、関連文書だけ。**新しい FMOD-K・P・U、I-n は作っていない**。設計の決定は変えていない(v0.10 の「置き場は実装で決める」「ファイル名は実装で決める」を、実装の名前で埋めた)。内訳は改訂履歴(v0.11)。以下は v0.10 の版記述)
- 版(v0.10): v0.10(v0.9 に、**Web Connector(`connector_type: "web"`)の追加に伴う Admin View のモジュールの変更点**を反映した差分改訂。タスク `20261217_create_web_connector` の工程 D4b。根拠は Web Connector の詳細設計 `system-design/crawler/connector/connector-web-v0.4.md`(以下「Web Connector 設計書」)の 16章の Admin View の行・13.6 と、E v0.8(`ui-admin-frontend-architecture-v0.8.md`)。変更は 3.5(`fieldMap`・`expectedFields`・`features/jobs/catalogs/` の行と「`unavailable` の参照」の `expected` の表)、3.9(`features/sources/form/` の表。`connectors/web.ts` の追加、`fromSettings`・`toRequest`・`serverErrors` の種別ごとの扱い)、3.9 の `models/settingsView.ts` の行、7.2 のテストの表(`fieldMap`・`serverErrors` の行、`features/jobs/catalogs` の行、`expectedFields` を含む `admin/lib` の行、新しい `connectors/web`・`fromSettings`・`toRequest` の行)、8.4 の FMOD-U-13 の状態、冒頭・改訂履歴・関連文書(E・B の版、Web Connector 設計書の行)だけ。**新しい FMOD-K・P・U、I-n は作っていない**。同日に U3 のユーザー回答(作業記録 0019。Web の 7 項目を常に送る・種別の選択・UI 仕様の WU-P-1〜11・DOC-P-1・JOB-P-1・2 を確定)を反映し、3.6(DS 4.18・4.19 の拡張)と X1 の `documentRows.ts`・セルの行も足した。**実装はまだで、現行のコード(`apps/web/`)は変わっていない**。内訳は改訂履歴(v0.10)。以下は v0.9 の版記述)
- 版(v0.9): v0.9(v0.8 に、**Search View の設計(SFE。`ui-search-frontend-v0.1.md`)で決まった、Admin のモジュール構成への影響**を反映した差分改訂。タスク `20261208_create_search_view_design` のフェーズ P4-2。根拠はゲート 1 の VG1-5(置き場は `/search/`・同じ `apps/web` の中の別ビルド)と、ゲート 3 の VG3-1(`shared/` の範囲)・VG3-4(SFE-P-1〜26 と反映点 RF-1〜16 の一括承認)。変更は SFE 17 章の RF-9〜RF-11 に当たる節(1.2・2.1・2.3・2.4・3.1(`icons.ts` の注記。レビュー対応)・3.2・3.3・6 章の冒頭の段落・R1・R3・R13・R15 と注記・7.1・8.4 の FMOD-U-7)、それと食い違う古い記述(1.1・2.2・8.8)、冒頭・改訂履歴・関連文書の表(SFE の追加、E を v0.7・A を v0.9 に、DS に v0.3 を追加)だけ。**新しい設計判断はしていない**(SFE の確定内容を書き写した)。**実装は前提タスク(「土台」ST-3〜8。Search View の実装タスクの最初のフェーズ)で行い、現行のコード(`apps/web/`)はまだ変わっていない**。本書で「v0.9」「未作成」「未実施」と書いた箇所は予定である。R1〜R17 の番号、ほかの節・ID は v0.8 のまま。内訳は改訂履歴(v0.9)。以下は v0.8 の版記述)
- 同一 v0.9 内の更新(2026-12-12。Search View の土台タスク `20261208_implement_search_view_1_foundation`): 前提タスク ST-3〜ST-8 を実施した。(1) 3.2 の `StateBlock.vue` の行に、名前付きスロット `illustration` を書き足した(SFE v0.2 12.4。SFE 17 章の RF-19)。(2) 「実装との関係」に、2026-12-12 に実施済みであることを足した。本文中の「v0.9」「未作成」「未実施」「現行の `eslint.config.js` はまだ変わっていない」などの注記は、設計時点(2026-12-08)の記述で、原則として書き換えていない(読み方は「実装との関係」。実施済みの内容は A v0.9 の HO-96 と、実装を参照する)。ただし誤解を招く 2 か所(6 章の `eslint.config.js`、3.3 の `shared/api` への移動)は「実施済み」と直した。設計の木にない実装として、共通の Vite 設定 `vite.shared.ts` ができた(`mergeConfig` は plugins が二重になるので不採用。A の HO-96)。ESLint のゾーンとテストの規則の追加(SFE 13.3 にない `search-app-setup-query`・`tests-src-*`・テストへの SR-1・SR-2)も A の HO-96 を参照する。状態・記述の更新だけで、新しい設計判断・ID はない。
- 版(v0.8): v0.8(v0.7 に、**`apps/web/tests/support/shared/` が admin 固有のものに依存しないことを ESLint の専用ゾーンで検査する設計**を足した差分改訂。GitHub Issue #62(タスク `20261207_check_shared_support_dependency`)。変更は 6 章(テストへの適用範囲の段落と、新しい注記「`tests/support/shared/` の依存の制限」)と、それを指す記述(2.1・2.4・7.1・8.3 の FMOD-P-18・19)だけ。**R1〜R17 の番号と内容、ほかの節・ID は v0.7 のまま**。検査は同タスクで実装済み(`apps/web/eslint.config.js` の `loreley/zone/tests-support-shared` と `tests/support/dependencyRules.test.ts`。Issue #62 のタスクの 0004・0005)。内訳は改訂履歴(v0.8)。以下は v0.7 の版記述)
- 版(v0.7): v0.7(v0.6 を、**完了した Admin View の実装(`apps/web/src`・`apps/web/tests`・`playwright.config.ts`・`scripts/`)に追従させた差分改訂**。GitHub Issue #39(タスク `20261202_update_design_docs_for_admin_view`)のフェーズ 3。**実装を正とし、設計の内容・FMOD の既存の決定(値・方針)は変えていない**。直した範囲: 3.3(interceptor は 3 つ・応答の表の 2 行の追加・公開口・Admin 固有の code は 15 種)、3.4〜3.9(S2 の「最終更新+更新」、「ロックを解放…」は `status` に依存しない、外部リンクの定義表、ダイアログの開き方、削除の再実行 HO-70)、2.1・2.4・7章(ファイル構成・`tsconfig.test.json`・lint 規則・E2E の `baseURL` 15173・`tests/integration/<名前>/` は作らなかった)、8章(FMOD-U・I-n の状態、前提タスク A・B+C の完了)、関連文書の版。**対応表(Issue #39 のタスクの作業記録 0005)の行にない追記は 10 件**(3.4 の `queries/params.ts` の行・3.4 の `queries/invalidation.ts` の行(`useInvalidatingMutation`・404 のキャッシュ破棄)、3.6 の `DetailCard` の行、3.9 の sources の補助ファイルの追記と 3.9 冒頭の注記、3.9 の sources のフォーム関連の行(`SourceFormAlerts` の書き直し・`fromSettings.ts` の読めない cron)、2.1 冒頭・7 章冒頭の「案」「作らない」の注記、8.1 の読み方の注記、8.5 の I-138 の状態更新、8.8 の CI の記述の更新、事実の注記(3.3 の「14 EP」が v0.2 当時の数である注記、7.1 の `setup.ts` の ESLint 例外(R2)の注記、7.1 の `tests/integration/api/` が実物の `web` を起動する旨の補足)。内訳は改訂履歴(v0.7)の「対応表にない追記」)。**区分の読み方**: 「実装で確定」は実装・実機・実ブラウザで確認した事実で、ユーザーの確認ではない。「確定」はユーザーが決めたもので、出典を書いた(FMOD-U-8 の「作らない」、実装タスクの 0030 の B-15(X1 の 404 のキャッシュの破棄)・B-35(S2 の「ロックを解放…」)・B-41 のうち読めない cron の明示選択(ユーザーのレビューの推奨案)・B-43(S2 の「最終更新+更新」と案 A)・B-49 の前半(J2 の「削除を再実行」の出し分け))。B-41 の再送ボタンの無効化は「ユーザーのレビュー指摘(PR #29 Important-2)への対応」で、解決策の細部はユーザー決定ではない。B-40(丸め注意の置き場)は実装担当の判断で、ユーザー確認ではない。0030 が「ユーザー」と記録していても 0031 の個別確認の対象外のものは、その旨を書いた。記録がないものは「記録なし」「実機未確認」と書いた。**ビルド・テスト・E2E は本版では実行していない**(読んで確認した)。以下は v0.6 の版記述)
- 版(v0.6): v0.6(v0.5 に、**表の体裁の修正 1 件**(3.3 の `withKey.ts` の行。表の外にはみ出して描画されなかった「依存が重くなったときの代替…」の文を「内容」列に移した)だけを反映した差分改訂。**内容・設計は変えていない**(GitHub Issue #54。タスク `20261205_fix_stale_design_doc_descriptions`)。この版の変更は 1 行だけで、他の節・ID・状態・版の参照は v0.5 のまま。**#39(`20261202_update_design_docs_for_admin_view`)が F v0.7 で扱う項目(前提タスク B+C の将来形の記述、313 行・1000 行の古い記述、外部リンク定義表ほか)は本版では直していない**。以下は v0.5 の版記述)
- 版(v0.5): v0.5(v0.4 に、**E2E テストの再編(GitHub Issue #59。タスク `20261204_improve_e2e`)に伴うテストの配置の変更**を反映した差分改訂。変更は `apps/web/tests/` の配置(2.1・7.1)と、それを指す記述(7.2・7.3・8.3 の FMOD-P-19)だけ。**実装済み**(ファイル配置の実体は `find apps/web/tests -type f` と `npx playwright test --list` で確認)。**プロダクトのコード・依存規則(R1〜R17)・ID は変えていない**。以下は v0.4 の版記述)
- 版(v0.4): v0.4(v0.3 に、OpenSearch 画面(O1)の 2 タブ化と、リクエスト送信(EP-15)の追加に伴う `features/opensearch/`・`queries`・`api` の変更点を反映した差分改訂。**O1 のリクエスト送信タブは 2026-12-03 に実装済みで、ファイル名・名前は実装に合わせて確定した**(「実装で確定」は実装・実機・実ブラウザで確認した事項で、ユーザーの確認ではない)。O1 のクラスタ状態タブ・S2・S3・S4 も実装済み。O1 に関わらない部分は v0.3 のまま。以下は v0.3 の版記述)
- 版(v0.3): v0.3(v0.2 に、データソースの説明(`description`)の追加に伴う `features/sources/` の変更点を反映した差分改訂。実装済み。説明に関わらない部分は v0.2 のまま。以下は v0.2 の版記述)
- 版(v0.2): v0.2(ドラフト。E(`ui-admin-frontend-architecture-v0.3.md`)・B と、実装済みの Admin API の OpenAPI に基づく。ゲート4・5(2026-11-26)の承認を反映済み。実装はスコープ外で、実装時確認事項(FMOD-U)が残る)
- 更新日: 2026-12-19(v0.11 の作成)。v0.10 は 2026-12-18。v0.9 は 2026-12-12(同一 v0.9 内の更新。Search View の土台タスクによる RF-19 などの反映)。2026-12-08(v0.9 は 2026-12-08 作成。v0.8 は 2026-12-07 作成・2026-12-08 にユーザー回答と文書レビューの指摘を反映。v0.7 は 2026-12-05。v0.6 も 2026-12-05。v0.5 は 2026-12-04 作成・2026-12-05 に CI の実現を追記、v0.4 は 2026-12-03 作成・2026-12-04 追記、v0.3 は 2026-12-02、v0.2 は 2026-11-26)
- 前版: `ui-admin-frontend-module-structure-v0.10.md`(v0.10。変更しない)。v0.10 の前版は `ui-admin-frontend-module-structure-v0.9.md`(v0.9。変更しない)。v0.9 の前版は `ui-admin-frontend-module-structure-v0.8.md`(v0.8。変更しない)。v0.8 の前版は `ui-admin-frontend-module-structure-v0.7.md`(v0.7。変更しない)。v0.7 の前版は `ui-admin-frontend-module-structure-v0.6.md`(v0.6。変更しない)。v0.6 の前版は `ui-admin-frontend-module-structure-v0.5.md`(v0.5。変更しない)。v0.5 の前版は `ui-admin-frontend-module-structure-v0.4.md`(v0.4。変更しない)。v0.4 の前版は `ui-admin-frontend-module-structure-v0.3.md`(v0.3。変更しない)、v0.3 の前版は `ui-admin-frontend-module-structure-v0.2.md`(v0.2。変更しない)、v0.2 の前版は `ui-admin-frontend-module-structure-v0.1.md`(v0.1。2026-11-23。変更しない)
- 位置づけ: Admin View(`apps/web/`)のコード上の**モジュール分割・ディレクトリ・依存ルール・画面とモジュールの対応**を定める。「何を、どのモジュールが担うか」を一目で分かるようにする。技術構成・データ取得の方針・エラー処理の UI 対応・テスト方針は E、見た目・部品の仕様は DS と画面仕様、EP・DTO・エラー code は B と実 OpenAPI が正本で、本書は**参照して置き場を決める**(再掲しない)。**v0.2 だけで実装を始められる**ように、v0.1 の内容を保ったまま書き直している(v0.1 の参照は要らない)。
- 本書は **Admin View のフロントエンド設計 v0.2 の作成タスク(`20261126_create_admin_ui_system_design`)の成果物**で、SD・PD・DS・画面仕様・B・C・D・v0.1 を変更せず、A は冒頭と 9 章(HO の追記・状態更新)を除き変更しない。E・B に直してほしい点は 8.7 に「修正依頼」として挙げる。既存設計との食い違いは `I-n`(8.5)に挙げる。追従改訂が要る点は A の 9章(HO)に集約し、本書は申し送りを持たない。
- 「作業記録 NNNN」は、設計タスク `20261126_create_admin_ui_system_design` の `agent_tasks/20261126_create_admin_ui_system_design/NNNN-*.md`(本書の「本タスク」はこのタスクを指す。ほかのタスクの記録は、タスク名を付けて書く。v0.5 の履歴の「同タスク」は `20261204_improve_e2e`)。**v0.7 で足した記録の番号の読み方**: 断りのない「0011〜0033」の番号(0030・0031 ほか)は、実装タスク `20261127_implement_admin_view`(`agent_tasks/_archive/` 配下)の記録(0030 は結果・差異・申し送り、0031 はタスクレビュー、0032 はユーザー決定)。Issue #39 のタスク `20261202_update_design_docs_for_admin_view` の記録(0001・0002・0005 の対応表など)は「Issue #39 のタスクの 00NN」と書く。本書で「確認(2026-11-26)」と書いた事実は、実装済みの Admin API から書き出した OpenAPI(OpenAPI 3.1・12 パス・14 EP。作業記録 0004)と、Hey API・Vite・Nginx の検証(作業記録 0005)で確かめたもの。**v0.8 で足した記録の読み方**: 「Issue #62 のタスクの 00NN」は、タスク `20261207_check_shared_support_dependency` の記録(0001 は要件確認とユーザー回答、0002 は作業プラン、0003 はプランの承認とフェーズ 1・2(設計書の起草・レビュー・ユーザー回答)の記録)。**v0.9 で足した記録の読み方**: 「Search タスクの 00NN」は、タスク `20261208_create_search_view_design` の記録(0007 はゲート 1(VG1-n)、0014 はゲート 3(VG3-n))。

## 改訂履歴(v0.10 からの変更点)

**v0.11(2026-12-19)**: v0.10 で書いた Web Connector の Admin View の変更点は、PR #124 で実装した。本版は、実装したファイル(`apps/web/src/admin/`。main `a8e556f` との差分)を読んで、v0.10 の記述を実装の置き場・名前に合わせた。出典: 同タスクの作業記録 0036(P2-1)・0037(P2-2 とコードレビュー)と、2026-12-19 のユーザー回答(作業記録 0040)。**ビルド・テストは本版では実行していない**(読んで確認した。検証の結果は作業記録 0036・0037・0039)。

- **区分**: 下の内容は**実装で確定**(実装で確かめた事実。ユーザーの確認ではない)。ただし、種別の選択部品が `v-select` であること、S3 で種別を切り替えたときの挙動と、起点の `範囲の外にある` が範囲・除外の編集で消える挙動は、**確定**(ユーザー回答 2026-12-19。`ui-design/admin/sources-v0.5.md`)。更新日が日時として読めない値の表示は**確定**(同。`documents-v0.4.md`)。

| 変更した節 | 内容 |
| --- | --- |
| 2.1 | `admin/lib/validation/` に `webConfig.ts` を足した |
| 3.5 | `fieldMap.ts` の行: `obey_robots` は入力欄に結ばず、上部アラート(想定外の応答)にすることを書いた(v0.10 は「Web の入力欄・行を足す」の列挙に含めていた)。`expectedFields.ts`・`features/jobs/catalogs/` の行: 実装済みと書いた |
| 3.6 | 4.18 `PatternListInput`・4.19 `SettingSwitch` の行: 足した props の名前を書いた。4.18 の「初期の行数」は props にせず、フォームの初期値(`emptyWebConfig` の `startUrls: ['']`)で持つ。4.20 `FormDisclosure` の行: 見出し行の要約の末尾に強調の注意を出す `summaryWarning` を足した |
| 3.9(sources) | `components/` の行に `FileSystemConfigFields.vue`・`WebConfigFields.vue`・`HelpText.vue`・`WebScopeHelp.vue`・`WebOperationNotes.vue` と、`SourceFormAlerts.vue` の S4 の変更の注意を足した。`form/` の表: 「種別の選択」の行を `connectors/registry.ts` にし、`connectors/webHelp.ts`・`connectors/listErrors.ts` の行を足した。`ADVANCED_FIELD_PREFIXES` は作らず、種別ごとの `advancedKeys` にした。`sourceFormModel.ts`・`fromSettings.ts`・`toRequest.ts`・`serverErrors.ts`・`useSourceForm.ts`・`models/settingsView.ts` の行の「現行は…」を、実装の内容に改めた |
| 3.9(X1) | 更新日の行: `MissingMark.vue` は変えず、`DateCell.vue` の `noneText` と `columns.ts` で「なし」を出すことにした |
| 7.2 | v0.10 で足したテストの行に、実装したテストのファイルを書いた |
| 8.4 | FMOD-U-13 の状態に、v0.11 の実装の結果を書いた |
| 関連文書 | Web Connector 設計書に追補 `connector-web-v0.5.md` を、画面仕様に `sources-v0.5.md`・`documents-v0.4.md` を足した |

- **変えていないもの**: R1〜R17、FMOD-K・P・U・I-n の ID と決定(FMOD-U-13 の状態欄の追記を除く)、上に挙げていない節、v0.2〜v0.10 の改訂履歴・版記述(「実装はまだ」などの当時の記述を含む)、旧版。E(`ui-admin-frontend-architecture-v0.8.md`)は改版していない。
- **本文の読み方**: 本文の「**v0.10**」の注記のうち、本版で直さなかったものは、実装済みと読む(v0.10 で「実装する」と書いた内容は、PR #124 で実装した)。

## 改訂履歴(v0.9 からの変更点)

**v0.10(2026-12-18)**: Web Connector(`connector_type: "web"`)を MVP の種別に加えるタスク `20261217_create_web_connector` の工程 D4b で、Admin View のモジュールへの影響(Web Connector 設計書 16章の Admin View の行・13.6)を、E v0.8 と合わせて書いた。出典: 同タスクの作業記録 0011(回答 1)・0013(追加回答 1)。**新しい FMOD-K・FMOD-P・FMOD-U・I-n は作っていない**。

- **区分**: `source_updated_at` が値なしになりうること(**確定**。CW-K-14)。件数の警告をジョブ記録に残して Admin View に既知の警告として出すこと(**確定**。CW-K-22)。警告のコード名 `secret_urls_excluded`・項目 `count`(CW-P-42)、Web の項目と `config_invalid` の固定文(CW-P-8)は Web Connector 設計書の**案**(設計 PR のマージで承認)。`connectors/web.ts` を足すこと(Web Connector 設計書 16章の「`web.ts` 相当」と、本書 3.9 の既存の規則「種別ごとにこの形のファイルを足す」からの導出)。種別 → 項目定義の対応を 1 か所に持ち、`file_system` 固定の分岐をやめること(3.9 の「種別の選択」の行)と、Web の 7 項目を常に送ることは**確定**(U3 回答 5。作業記録 0019)。UI デザイン仕様の WU-P-1〜11(DS 4.18・4.19 の拡張を含む)・DOC-P-1・JOB-P-1・JOB-P-2 は**確定**(U3 回答 3・4。文言の調整は実装時に可)。残りの案(CW-P-8・42 など)は、U3(2026-12-18)でユーザーが PR マージで承認と回答した(回答 7。個別の承認ではない)。
- **変更した節**: 3.5(`fieldMap`・`expectedFields`・`features/jobs/catalogs/` の行(JOB-P-1・2)、「`unavailable` の参照」の `expected`)、3.6(4.18 `PatternListInput`・4.19 `SettingSwitch` の拡張)、3.9(`connectors/web.ts`・「種別の選択」の行の追加、`sourceFormModel.ts`・`fromSettings.ts`・`toRequest.ts`・`fieldMap.ts`・`serverErrors.ts`(`ADVANCED_FIELD_PREFIXES` を含む)・`useSourceForm.ts`(S4 の変更の注意)・`models/settingsView.ts`(`connectorTypeLabel`)の行への追記、X1 の `documentRows.ts`・`DateCell`・`MissingMark` の行の追加)、7.2(テストの表)、8.4(FMOD-U-13)、関連文書(E v0.8・B v0.7・Web Connector 設計書・画面仕様の新しい版)。
- **D4d の申し送り(作業記録 0018)との対応**: `expectedFields.ts`(3.5)、`documentRows.ts`・`MissingMark`・`DateCell`(3.9 X1)、`KNOWN_WARNINGS`(3.5)、`serverErrors.ts`・`fieldMap.ts`・`ADVANCED_FIELD_PREFIXES`(3.5・3.9)、`fromSettings.ts`・`fromSettings.test.ts:256`・`settingsView.ts` の `connectorTypeLabel`・`sourceFormModel.ts`(3.9・7.2)、`failureReasons.ts`・`warningCatalog.ts` の文言(3.5。JOB-P-2)、DS 4.18・4.19 の拡張(3.6)。Admin API 経由の警告の `{code, count}` は B v0.7 5.2(コード変更なし)。
- **実装との関係**: いずれも Web Connector の実装タスクで実装する。本版の時点で `apps/web/` のコードは変わっていない(`connectors/web.ts` はなく、`expectedFields.ts` は `source_updated_at` を含み、`KNOWN_WARNINGS` に `secret_urls_excluded` はなく、`fromSettings.ts` は `web` を未対応とする。2026-12-18 に確認)。
- **書かなかったこと**: 画面の並び・ラベル・説明文・`data-testid`・各文言(正本は UI デザイン仕様 `sources-v0.4.md`・`documents-v0.3.md`・`jobs-v0.3.md`。本書は再掲しない)。
- **既存テストとの食い違い(実装時に直す)**: `apps/web/src/admin/features/sources/form/fromSettings.test.ts:256`(`'web'` を未対応とする例)、`failureReasons.test.ts`・`warningCatalog.test.ts` の「共有のマウント」の期待値(JOB-P-2)、`expectedFields`・`cells.test.ts` の該当のテスト。
- **変えていないもの**: R1〜R17、FMOD-K・P・U・I-n の ID と決定(FMOD-U-13 の状態欄の追記を除く)、上に挙げていない節、v0.2〜v0.9 の改訂履歴・版記述、旧版。

## 改訂履歴(v0.8 からの変更点)

**v0.9(2026-12-08)**: Search View(利用者向けの検索画面)のフロントエンド設計 SFE(`system-design/ui-search/frontend/ui-search-frontend-v0.1.md`)が決まり、Admin と同じ `apps/web` に `src/search/` を足すこと、`shared/api` の範囲を広げること(HTTP の汎用処理を `admin/api` から移す)、依存規則の文言を直すことが、本書への反映点(SFE 17 章の RF-9〜RF-11)になった。本版はそれを書き写した。出典: Search タスクの 0007(VG1-5)・0014(VG3-1・VG3-4)と SFE 11〜13・15・17 章。**新しい FMOD-K・FMOD-P・FMOD-U・I-n は作っていない**。FMOD-U-7 を解消にした(ID は残す)。

- **区分**: 次の内容はすべて**確定**(ユーザーがゲートで承認した SFE の内容。置き場と別ビルドは VG1-5、`shared/` の範囲は VG3-1、それ以外の SFE-P-1〜26・RF-1〜16 は VG3-4 の一括承認)。
- **実装との関係**: いずれも**前提タスク「土台」(SFE 16 章の ST-3〜8。Search View の実装タスクの最初のフェーズ)で実装する**。本版の時点で `apps/web/` のコード・設定・テストは変わっていない(`src/search/`・`vite.search.config.ts`・`tests/support/search/`・`tests/e2e/search/` はなく、`shared/api` への移動も未実施)。本文では該当箇所に「v0.9」「未作成」「未実施」と書いた。**2026-12-12 に前提タスク「土台」(ST-3〜8)を実施した**(タスク `20261208_implement_search_view_1_foundation`。独立したタスクにした。A の HO-96)。**本文の「未実施」「未作成」「まだ変わっていない」は、次の 2 つを除いて、実施済みと読む**: (a) `tests/support/search/`(`mount.ts`・`mockApi.ts`・`fixtures/`。今も未作成で、Search View の実装タスクで作る)、(b) 配信(「配信」ST-1・2。A の HO-97。未実施)。実施済みの内容は実装(`apps/web/`)を参照する。

| 変更した節 | 内容 | 反映点 |
| --- | --- | --- |
| 1.2 | 表の前に `src/search/` を足す予定と、その正本が SFE 11 章であることを書いた。`shared/api` の行に HTTP の汎用処理を足した | RF-9 |
| 2.1 | 木に `vite.search.config.ts`・`src/search/`・`tests/support/search/`・`tests/e2e/search/` の行(未作成)を足し、`shared/api/` の行に移す予定のものを足した。冒頭に「未作成」の行の読み方を足した | RF-9・RF-11 |
| 2.3 | 共有する `shared/api` の説明を「API 共通のエラーの形と HTTP の汎用処理」に直し、共有しないものに SFE 12.1 の「移さないもの」を足した。「Search View の配置・同一ビルド・`search/` の構成は決めない」を、決まった内容(VG1-5)と SFE の参照に置き換えた | RF-9 |
| 2.4 | `vite.search.config.ts` の行を足した(SFE 3.2 の要点) | RF-11 |
| 3.1 | `shared/theme/icons.ts` の行に、Search 用のアイコンを足すこと(個別の名前は UI 仕様 11.1。未実施。ST-5)を注記した(P5 のレビュー対応) | RF-9 |
| 3.2 | `shared/api/apiError.ts` の行に正規化の汎用部分の移動を注記し、HTTP の汎用処理の行を足した(SFE 12.1) | RF-9 |
| 3.3 | 表の後に、`client.ts`・`errors/toApiError.ts`・`responseShapes.ts` の汎用部分を `shared/api` へ移すこと、Admin に残るもの、公開口と振る舞いを変えないことの注記を足した(SFE 12.1・12.3) | RF-9 |
| 6章 | R1(`shared/` は `search/` も import しない)・R3(`search/api/` と文字列 `'/api/search/v1'`)・R13(`search/app/setupVuetify.ts`)・R15(Admin の `src/main.ts` のこと。Search は SR-5)の文言を SFE 13.1 のとおりに直した。表の後に、R1〜R17 の効く範囲と、Search の規則(SR-1〜10)・ESLint のゾーンは SFE 13.2・13.3 が正本であることの注記を足した | RF-10 |
| 7.1 | 木に `tests/support/search/`・`tests/e2e/search/`(未作成)を足し、Search のテストの配置は SFE 15 章が正本であることの補足を足した | RF-11 |
| 8.4 | FMOD-U-7 を「解消(v0.9)」にした | RF-9 |
| 1.1 | 「Search View と共有できる層を分ける」の共有するものに、HTTP の汎用処理(v0.9。未実施)を足した | RF-9(古い記述の整合) |
| 2.2 | 「将来 `search/` が同じ `shared/` を使える」を、`shared/` は `search/` も import しないこと(R1)と、`src/search/` が `shared/` を使うこと(SFE 12 章。未作成)に直した | RF-9・RF-10(古い記述の整合) |
| 6章(冒頭の段落) | 検査の対象から除くものに、Search の生成ディレクトリ(`src/search/api/generated/`)と `dist-search/` を足した(SFE 13.3・3.5。未実施。前提タスク「土台」ST-3・ST-6) | RF-10(古い記述の整合) |
| 8.8 | 「Search View のモジュール構成…は決めない(FMOD-U-7)」を、SFE が決めたこと(FMOD-U-7 は解消(v0.9))に直した | RF-9(古い記述の整合) |
| 関連文書 | SFE の行を足した。E の行を v0.7(`ui-admin-frontend-architecture-v0.7.md`。Search View への追従。RF-3〜8)、A の行を v0.9(`api-base-design-v0.9.md`)にそろえた。DS の行に `design-system-v0.3.md` を足した(P5 のレビュー対応) | — |

- **変えていないもの**: R1〜R17 の番号、R1・R3・R13・R15 以外の規則の文言、FMOD-K・FMOD-P・FMOD-U(U-7 の状態欄を除く)・I-n の ID と決定、8.6 などの上の表にない節、v0.2〜v0.8 の改訂履歴・版記述、E・B・A・C・D・DS・画面仕様・SFE・旧版。関連文書の表のうち B・C・D・画面仕様の版は v0.8 のまま(DS は下の「レビューへの対応」で v0.3 を足した)。本文中の「E v0.6 の 10.2 と同じ」「E v0.5 で解消」など、特定の版の記述を指す当時の記録は書き換えていない(節番号は E v0.7 でも変わらない)。
- **レビューへの対応(2026-12-08。Search View の設計タスクの P5 の R-X。作業記録 0016)**: (1) 「前提タスク「土台」ST-n」「「配信」ST-1・2」と書いた段落・行(1.1・1.2・2.1・2.2・2.3・2.4・3.2・3.3・6 章の冒頭の段落・6 章の注記・7.1・8.4 の FMOD-U-7)に、A 9.2.17 の HO-96(土台)・HO-97(配信)への参照を足した。(2) 0 章の関連文書の表: DS の行に `design-system-v0.3.md`(Search View の流用方針の差分版)を足し、A の行の「A v0.9 への追記で入る」を完了形にした。(3) 3.2 の `StatusTag.vue`・`statusMaps.ts` の行に「v0.9: Search 用に `kind=document` を足す(DS v0.3 の 4.1。未実施。ST-5)」を、3.1 の `icons.ts` の行に「Search 用のアイコンを足す(個別の名前は UI 仕様 11.1。未実施。ST-5)」を注記した(`icons.ts` は `shared/theme` なので 3.1 の表にある)。(4) 6 章の R13 の前半に「Admin と `shared` の範囲。Search の部品は SFE 13.3 のゾーン」を足した。いずれも書き写しで、新しい判断・ID はない。現行のコードは変わっていない。
- **本書が持たないもの**: Search View の構成・層・依存規則(SR-1〜10)・ESLint のゾーン・テストの中身は SFE が正本で、本書は参照だけにした(RF-10)。

## 改訂履歴(v0.7 からの変更点)

**v0.8(2026-12-07)**: v0.5 で `tests/support/` を `admin/`・`shared/`・直下に振り分けた(7.1)が、`shared/` が admin に依存しないことは再編時の grep で確かめただけで、機械的に守られていなかった。そこで、`apps/web/tests/support/shared/` から admin 固有のもの(`tests/support/admin/`・`src/admin/`・`@/admin/**`・Admin API のパス `/api/admin/v1`)への依存を、ESLint の専用ゾーンで検査する設計を足した(GitHub Issue #62。出典: Issue #62 のタスクの 0001(要件確認。ユーザー回答 Q1・Q2 と確定した要件)・0002(作業プラン。承認は 2026-12-07(Issue #62 のタスクの 0003 に記録))。設計の細部(下の区分の「確定(2026-12-08 ユーザー回答)」)は、本版の起草後のユーザー回答と文書レビューの指摘を反映した)。v0.7 の 6 章の「`apps/web/tests/**`・`*.test.ts` に適用するのは R2 と R3 の一部だけ。他の規則は対象外」が新しい検査と食い違うため、6 章の適用範囲の段落を直し、新しい注記を足した。**R1〜R17 の番号と内容は変えていない**。新しい FMOD-K・FMOD-P・FMOD-U・I-n は作っていない(FMOD-P-18・19 に v0.8 の追記をした)。実装・設定・テストは**読んで確認した**(`apps/web/eslint.config.js`・`apps/web/tests/support/` の各ファイル・`apps/web/README.md`。2026-12-07)。lint・テストは本版では実行していない。

- **区分**:
  - **確定(ユーザー回答・確定した要件。Issue #62 のタスクの 0001。2026-12-07)**: 本書を v0.8 として差分改訂すること(Q1)。`unmockedApi.test.ts` のサンプル URL は、該当する行ごとに理由つきの `// eslint-disable-next-line no-restricted-syntax -- 理由` で許すこと(Q2)。検査は既存の ESLint の仕組みで行い、`tests/support/shared/**` 専用のゾーンを新設すること。新ゾーンは既存の tests ゾーンの規則をすべて引き継ぎ、既存の tests ゾーンの `ignores` に shared を足し、ゾーンの印を付けること。禁止するもの(`tests/support/admin/` と `src/admin/` への相対 import、`@/admin`・`@/admin/**` の import(型だけの import を含む)、それらへの動的 `import()`、文字列 `/api/admin/v1`(リテラルとテンプレートリテラル))。`e2eServer.ts` の `E2E_BASE_URL` はどの検査にもかからず、設定・無効化コメントでの例外は要らないこと。回帰テストは `dependencyRules.test.ts` に行を足し(違反・許される・ゾーンの所属)、既存の行を消さないこと。`shared/` に R1 に相当するその他の禁止(`vue-router`・`@tanstack/vue-query` など)は足さないこと(スコープ外)。
  - **確定(2026-12-08 ユーザー回答)**: (1) 新しい規則に R 番号を付けず、6 章の注記「`tests/support/shared/` の依存の制限」とすること。(2) ゾーン名 `tests-support-shared` と、ESLint のメッセージの接頭辞 `依存ルール(tests/support/shared):`。(3) 相対 import の判定を「`./`・`../` で始まり、`admin` という区切りを含む指定」とすること(`tests/support/admin/`・`src/admin/` のほか、`tests/e2e/admin/` への相対 import や、`shared/` の中に `admin` という名前のディレクトリを作った場合の import も禁止の対象になる)。(4) 動的 `import()` の判定は、指定が文字列リテラルのときだけとすること(テンプレートリテラル・変数の指定は対象外。既存の tests の R2 の検査と同じ限界)。(5) `EXPECTED_ZONE` に足す代表のパス(`tests/support/shared/e2eTest.ts`・`tests/support/shared/unmockedApi.test.ts`)。(6) 型の位置の `import()`(`type T = import('@/admin/api').JobStatus`・`typeof import('../admin/mount')`。TypeScript の AST では `TSImportType`)も検査で止める((f))。(7) shared で `@/admin/api/…` を import したときに R2 と新しい規則の両方が報告される(二重の報告)ことを許し、R2 はそのまま引き継ぐ。新しい規則のメッセージに「shared では公開口 `@/admin/api` の型も使えない」と書く。
  - **文書レビューの指摘への対応(メインエージェントの判断。上の確定の範囲の細部)**: `import.meta.glob('../admin/*')` は止めず、検査の限界に書く。(a)・(b) のメッセージを「admin という名前のディレクトリへの相対 import」とすること。回帰テストで確かめる引き継ぎの行(R2・R3 の 4 種)と、引き継ぎの行と (f) の違反行は ruleId だけでなくメッセージで判定すること。`EXPECTED_ZONE` に `tests/support/setup.ts` → `tests` の行を足すこと(直下が新ゾーンに入らないことの確認)。(d)・(f) の判定式の例(typescript-eslint 8.74 の AST に合わせる)。

| 変更した節 | 内容 | 区分・出典 |
| --- | --- | --- |
| 6章(冒頭の段落) | テストへの適用範囲の段落に、「`apps/web/tests/support/shared/` には、tests の規則に加えて『`tests/support/shared/` の依存の制限』を適用し、そこではモックのパス(`/api/admin/v1`)の文字列も許さない」を足した。「他の規則は対象外」の対象を「R1・R3 の残り・R4〜R17」と明記した | 確定(0001。v0.7 の 6 章との食い違いの解消) |
| 6章(注記「`tests/support/shared/` の依存の制限」。新設) | 対象・禁止する依存・引き継ぐ規則・許すもの・例外(`unmockedApi.test.ts` の行ごとの無効化コメント)・検査の限界・ESLint での実現・回帰テストの行 | 禁止の内容・専用ゾーン・例外は確定(0001)。R 番号にしないこと・ゾーン名・判定方法・型の位置の `import()`・二重の報告・限界の扱い・代表のパスは確定(2026-12-08 ユーザー回答)。`import.meta.glob` を止めないこと・(a)(b) のメッセージの文言・判定式の例・回帰テストの判定方法・`setup.ts` の行は文書レビューの指摘への対応(メインエージェントの判断) |
| 2.1 | ツリーの `tests/support/shared/` の行に、admin に依存しないこと(6章の注記で検査)を足した | 確定の内容の参照 |
| 2.4 | `eslint.config.js` の行に、v0.8 の専用ゾーンを足した | 同上 |
| 7.1 | ツリーの `shared/` の行に v0.8 の注記を足した。`apps/web/tests/` が公開口の型を import できる旨の補足に、`tests/support/shared/` は型も import しないことを足した。振り分け基準(v0.5)の補足に、検査と 2 つの例外の扱いを足した | 確定(0001) |
| 8.3 | FMOD-P-18・19 に v0.8 の追記 | 同上 |

- **変えていないもの**: R1〜R17 の番号と内容、`src/` の依存規則(2.2 の「`shared/` は `admin/` を import しない」は `src/shared/` の規則(R1)で、本版の注記とは別)、`tests/support/` の直下と `admin/` の検査、`dependencyMatrix.test.ts`、FMOD-K・FMOD-P・FMOD-U・I-n の ID と決定、v0.2〜v0.7 の改訂履歴・版記述、E・B・A・C・D・DS・画面仕様・旧版。E の「F 6章(R1〜R17)」の参照は、R 番号を足さないので変わらない。E(`ui-admin-frontend-architecture-v0.6.md:176`)・A(`api-base-design-v0.9.md:96`)が本書の版として v0.7 を指している参照は、本タスクでは変えない(版番号が最大のものが最新という規約で読む)。
- **実装との関係**: 専用ゾーン・回帰テストの行・無効化コメントは、Issue #62 のタスクのフェーズ 3・4 で実装済み(同タスクの 0004・0005)。`apps/web/eslint.config.js:3` のコメントと、`apps/web/README.md` の「依存ルール」・関連文書が指す本書の版は、同じ実装で v0.8 に直した。

## 改訂履歴(v0.6 からの変更点)

**v0.7(2026-12-05)**: 実装タスク `20261127_implement_admin_view` が完了し、実装と設計書の食い違いが記録された(アーカイブ済みの 0030 の B・C 章。0031 の 3 章の訂正を反映。0032 のユーザー決定)ので、本書を実装に追従させた(GitHub Issue #39。タスク `20261202_update_design_docs_for_admin_view` の 0001(要件確認)・0002(プラン)・0005(対応表。行 ID は下の表のとおり))。**記録の番号の読み方**: 以下の「0030」「0031」「0014」などの番号は、断りがなければ実装タスク `20261127_implement_admin_view`(`agent_tasks/_archive/` 配下)の記録。Issue #39 のタスクの記録は「Issue #39 のタスクの 00NN」と書く。「本タスク」は設計タスク `20261126_create_admin_ui_system_design` を指す。実装の確認は、`apps/web/src`・`apps/web/tests`・`apps/web/playwright.config.ts`・`apps/web/scripts/`・`apps/web/eslint.config.js` と、`apps/api`・`deploy/compose` の該当箇所を **2026-12-05 に読んで**行った(ビルド・テスト・E2E は実行していない)。**設計の内容・FMOD の既存の決定(値・方針)は変えていない**。新しい FMOD-K・FMOD-P・FMOD-U は作っていない。新しい I-n も作っていない(0001 の Q3。予約範囲 I-130〜139 も使っていない)。

- **区分**(0031 の 3 章に従う。E v0.6 の改訂履歴の「確定の区分」と同じ使い方): 「実装で確定」=実装・実機・実ブラウザで確認した事実(ユーザーの確認ではない)。
  - **確定(ユーザー決定)**: 0030 の B-15・B-35・B-41・B-43・B-49・B-59・B-60・B-61(0031 の 3 章 2 が、ユーザー確認の根拠を個別に確認した項目)のうち、本書に出るもの。B-15(X1 の 404 のときのキャッシュの破棄。3.4)、B-35(S2 の「ロックを解放…」は `status` に依存しない。3.9)、B-41 のうち読めない cron の明示選択(3.9。**ユーザーのレビューの推奨案**。実装タスクの 0015 の 3 章「(レビュー推奨案)」。0031 が確認)、B-43(S2 の「最終更新+更新」と案 A。3.9)、B-49 の前半(J2 の「削除を再実行」の出し分けを EP-02 の現在の状態で決める。3.9。実行直前の再確認(`precheck`)は単独のユーザー確認の記録がなく、実装で確定)。B-59・B-60・B-61 は画面仕様・UI の側の事項で、本書に反映先がない。ほかに、実装タスクの 0001 の「`tests/integration/<名前>/` は作らない」(FMOD-U-8)。
  - **ユーザーのレビューのコメントへの対応**(解決策の細部はユーザー決定ではない): B-41 の再送ボタンの無効化(入力が直前に送った内容と違う間は「もう一度保存」を押せない。3.9。PR #29 Important-2。0015 の 1 章は「すべて妥当と判断し対応した」で、推奨案・ユーザーが選んだ旨の記録はない。0031 は B-41 全体を確認済みとする)。B-10(PR #27 のユーザーレビュー Important 1・2。response interceptor・`responseShapes.ts` はこの指摘への解決策)。B-40(PR #29 Minor-3 は丸め注意の出し分けで、本書に記述はない。**置き場所(欄の `help`)は実装担当の判断**で、このコメントへの対応ではない。実装タスクの 0014 の 5 章 2・0015 の 1 章)。B-52(PR #31 Important-2 は「想定外の応答で行アダプタが例外を投げる(`title` キー欠落)」で、本書に反映先がない)。
  - **ユーザー未確認(実装担当・メインエージェントの判断)**: B-56 の 3 項目(E 10.2 の項目。本書に反映先がない)。
  - **0030 が「ユーザー」と記録するが 0031 の個別確認の対象外**: 「0030 は『ユーザー』と記録(0031 の個別確認の対象外)」と書き、確定とは書かなかった(B-3 の E2E の 15173、FMOD-U-11 の現状維持ほか)。記録がないものは「記録なし」「実機未確認」と書いた。

| 行 ID(0005) | 変更した節 | 内容 | 区分・出典 |
| --- | --- | --- | --- |
| C2-01・IN-08 | 2.1・3.3・7.2・8.3(FMOD-P-6) | `client.ts` の interceptor は 3 つ(`request`・`response`・`error`)。`parseAs: 'json'`・`responseValidator`・2xx 応答の形の検査(204・205 は `invalid_response`)を追記し、3.3 の「interceptor が受け取る値」の表に `responseValidator` の `SyntaxError` の行と `ResponseShapeError` の行を足した(E v0.6 の 5.3 の表と同じ。`TimeoutError`・`AbortError` の行の「設計で未確認」は外した。0030 の U-22)。冪等性の判定は `client.interceptors.error.exists(toApiError)`(`client.ts:148`)。公開口は SDK 関数・生成の `client`・`{fn}QueryKey` を出さない。Admin 固有の code は 15 種(`delete_rerun_not_allowed`)。7.2 の件数も 15 種・17 種に | 実装で確定(`client.ts`・`api/index.ts` の冒頭コメント・`errorTable.ts`)。response interceptor の追加は、ユーザーの PR #27 のレビュー(Important 1・2)への対応(0030 の B-10。実装タスクの 0009 の 1 章・2 章)。解決策(response interceptor・`responseShapes.ts`)はユーザー決定ではない |
| C2-02・IN-09 | 3.9・4.1・8.3(FMOD-P-31) | S2 に「最終更新+更新」(`SourceRefreshControl`・`refresh`・`refreshView`・`refreshAnnouncement`)を追記。「`status=null` は操作を出さない」は、`sourceActions.ts` の表の操作に限ると直し、**ロック状態カードの「ロックを解放…」は `status` に依存せず出す**(`canReleaseLock`)と追記。丸めの注意の置き場は、`SourceFormAlerts` ではなく、しきい値の欄の `#help` | 「ロックを解放…」は**確定**(ユーザー決定 2026-11-29。0030 の B-35。0031 が根拠を確認)。S2 に手動の更新ボタンと最終更新日時を置くこと、および案 A(見出しの右・操作ボタン群の先頭・押下の成功時だけ `role="status"`)は**確定**(ユーザー決定 2026-11-29・2026-12-01。実装タスクの 0014 の 4 章 3・0026 の 3 章。0030 の B-43。0031 が確認)。ボタンの形・通知の細部は実装で確定。丸めの注意の置き場(欄の `help`)は実装担当の判断(実装タスクの 0014 の 5 章 2。E 7.7 に従った。ユーザー確認ではない)。0030 の B-40(PR #29 Minor-3)は出し分けの条件で、本書に記述はない |
| C2-03 | 2.1・2.4・7.1〜7.3・6章・8.3(FMOD-P-18・19)・8.4(FMOD-U-8)・8.8・8.9 | `tests/integration/<名前>/` は**作らなかった**(木・7.1・7.2・6章・FMOD-U-8 を直した。設計時の内容は「作るときの参考」として残した)。`tests/support/` の木を実ファイルに合わせた。`setup.ts` の説明(絶対 `baseUrl` への上書き・jsdom のスタブ・`TZ` は `vite.config.ts`)を直した。E2E の `baseURL` を 15173(専用ポート・`reuseExistingServer: false` ほか)に | `tests/integration/<名前>/` を作らない件は**確定**(ユーザー確認の根拠が記録にある。実装タスクの 0001・0021 の H 章・0030 の U-8・0031 の 3 章 1。E v0.6 の 10.2 と同じ)。15173 は実装で確定(0030 は B-3 を「ユーザー承認(プランレビュー I-3)+実装」と記録。0031 の個別確認の対象外)。木・`setup.ts` は実装で確認(`find`・ファイルを読んだ) |
| C2-04 | 2.1・2.4・3.4〜3.9・6章・8.3(FMOD-P-1・10・12・17・18) | ルート直下の補助ファイル(`.dockerignore`・`README.md`・`scripts/`・`tsconfig.test.json`)、`app/` に `index.ts` はない、`router/`・`shell/`・`templates/`・`composables/`・`lib/`・`dialogs/`・`shared/api/` の補助ファイルを 2.1 に追記。`tsconfig.test.json` と `typecheck`(3 本)。実装で足した lint 規則(2.4。R1〜R17 の番号と内容は変えていない。R10 に `router` を明記)。`navGroups` は `app` が props で `shell` に渡す。失敗理由の見出しは `lib/failureReasons.ts`。`ActionSpec` はアイコンの項目を持たない。ダイアログは `defineExpose({ open })` で対象を受け、成功後の通知と遷移はダイアログの中。`useOperationDialog` のオプション。FMOD-P-17 に「実装後に測って現状維持」を追記 | 実装で確定(0030 の B-5・B-6(実装・code-reviewer の判断)・B-7・B-8(`Dockerfile` の `COPY` に設定・`tests/` を足した。`vue-tsc` が検査するため)・B-12・B-19・B-21・B-31・B-32(実装)。ユーザー確認ではない)。`ActionSpec` がアイコンの項目を持たないこと(B-20)は実装で確定。S2 の「編集」「クロール起動」が文字のみである点は、実装タスクの 0028 でユーザー承認(0030 の B-20)。ビルドサイズの判断(現状維持)は「0030 は『ユーザー決定』と記録。実装タスクの 0022 の 1 章『ユーザー決定』に「FMOD-U-11(ルート遅延読み込み)は現状維持」の記録がある。0031 の個別確認の対象外」。ビルドサイズの数値は 0030 の記録で、本版では再計測していない |
| C2-05 | 1.2・2.1・3.5・3.7・6章(R10)・8.3(FMOD-P-29) | 外部リンクの定義表の項目は `id`・`label`・`source` の 3 つ(`icon`・`featureFlag` は持たない)。route の `meta.featureFlag` の評価は `SideNav` だけで、MVP は `isFeatureEnabled: () => false` の固定値。外部リンクの側に評価はない。1.2 の router の行(認証・`featureFlag` の評価はない)は変えていない | 実装で確定(`shell/externalLinks.ts`・`SideNav.vue`・`navItems.ts`・`router/meta.d.ts`・`router/guards.ts`。E v0.6 の FARC-P-18 と同じ) |
| C2-06 | 8.4・8.5 | FMOD-U-1〜13 の状態欄に「v0.7」で 0030 の結果を追記(U-7 は「未確認(対象外)=Search View の設計で決める」、U-8 は「作らない」と確定、U-11 は現状維持)。I-134 を「解消(v0.7)」にした(実装を読んで確認。I-138 は下の「対応表にない追記」の (8))。新しい I-n は作っていない。AAM-U の状態は変えていない | 実装で確定(0030 の A 章)。0030 の U-1・U-4〜U-6・U-9〜U-13 は本版では再確認していない(行に書いた)。U-11 は上の C2-04 の区分のとおり |
| HO70-2 | 3.4・3.8・3.9・4.1〜4.3・5.4・7.2 | 削除の再実行: EP-05 に `rerun_of`、`lib/deleteRerun.ts` の `isFailedDeleteJobOfSource`、J2 の出し分け(`DeleteRerunCheck`)、`SourceDeleteRerunDialog` の実行直前の再確認(J2 から開いたときだけ)、409 `delete_rerun_not_allowed` の表示(`source-delete/refusal.ts`。「再読み込み」はダイアログを閉じない=現状の挙動の記録で、設計上の決定ではない)、`useFetchLatestSource`・`useFetchLatestJob`、S1 の行モデルの `deleteJobId` | 実装で確定(B v0.4・A v0.5 の HO-70 に対応)。EP-05 の仕様はユーザー回答(Issue #38。B・A の改訂履歴)。J2 の出し分けを EP-02 の現在の状態で決めること(`DeleteRerunCheck`)は**確定**(ユーザー決定 2026-11-29。選択肢 ①。実装タスクの 0017 の 2 章。0030 の B-49。0031 が確認)。実行直前の再確認(`precheck`)・文言は実装で確定(単独のユーザー確認の記録なし。0031 は B-49 を分割していない) |
| HO71-F1 | 3.3 | タイムアウト付き fetch の「仮値。FARC-U-16」の語を外した(FARC-U-16 は E v0.5 で解消。値 45 秒・90 秒は変えていない) | E v0.5・v0.6 に対応。値は変更なし |
| HO71-F2・X-H3-F(要確認 5) | 冒頭・1.1・2.1・2.4・3.3・3.9・5.2・5.3・7.1・7.2・8.1・8.6・8.8・8.9 | 前提タスク A・B+C の完了を冒頭に記録し(確認した事実つき)、将来形の記述(「前提タスク B+C の完了後に有効」「Nginx 設定の最終値は前提タスク」など)を「完了」「実装済み」に直した。関連文書の表を最新の版(E v0.6・B v0.5・A v0.5・C v0.5・D v0.3・DS v0.2・admin-view v0.3・画面仕様の差分版)に。`WEB_DIST_DIR` は I-134 の履歴の説明にだけ残した。`%2F`・`%2E` の保持は E の FARC-U-21(実機確認済み)に | 実装で確認(`types.gen.ts:933`・`openapi_export.py`・`compose.yaml`・`dashboard.py:35`・`apps/web/nginx/default.conf`)。履歴(v0.2〜v0.6 の改訂履歴・8.1 の確認の記録)は書き換えていない |

- **対応表にない追記(10 件)**: (1) 3.4 に `queries/params.ts` の行(0030 の B-12。実装にあるが本書に記載がなかった)、(2) 3.4 の `invalidation.ts` の行に、`useInvalidatingMutation`(0030 の B-12。層の規則上の置き場がなかった抽象。実装で確定)と、404 のときのキャッシュの破棄 `discardSourceQueries`・`useDiscardSourceQueries`・`keys.documents.ofSource`(0030 の B-15。**確定**(ユーザー決定。実装タスクの 0022 の 1 章。0031 が確認)。破棄の範囲は実装判断。E v0.6 の 5.7・5.8 と同じ)、(3) 3.6 に `DetailCard`(`components/detail-card/`)の行、(4) 3.9 の sources に補助ファイル(`LastCrawlCell.vue`・`SourceEditView.vue`・`useSourceEditPage.ts`・`useCronTimezone.ts`・`models/lastCrawl.ts`)と、3.9 冒頭の「補助ファイルは網羅しない」の注記(sources の補助ファイルは、S2 の更新・S4 の編集などの v0.7 の説明に必要なものだけを足した。documents・jobs の補助ファイルと `sources/form/fieldIds.ts` は記載していない)、(5) 3.9 の sources のフォーム関連の行: `SourceFormAlerts` の行を、v0.6 の「読めない項目・丸め・削除中・上部アラート」から実装の内容(S4 の反映の注意・削除中・読めない項目・保存の失敗と、「もう一度保存」の押せない条件(保存中は `isSubmitting`、入力が直前に送った内容と違う間は `resendDisabled`。B-41 の再送ボタンの無効化。ユーザーのレビュー指摘(PR #29 Important-2)への対応で、解決策の細部はユーザー決定ではない)。丸めの注意は欄の `#help` に移ったので外した(C2-02))に書き直し、`fromSettings.ts` の行に「読めない cron だけは明示選択」(B-41。ユーザーのレビューの推奨案。E 7.6)を足した、(6) 2.1 の冒頭と 7 章の冒頭に、「案」「作らない」は設計タスクの制約であり、木・記述は v0.7 で実装済みのファイルに合わせた旨の注記(2.1 の注記は、`components/`・`dialogs/`・`features/` の中の補助ファイルを列挙しない旨を含む)、(7) 8.1 の冒頭に「v0.7 の読み方」(8.1 は当時の記録)、(8) 8.5 の I-138(docstring の修正済み)の状態更新、(9) 8.8 の CI の記述を実装済み(Issue #56)に更新、(10) 事実の注記 3 点(設計判断なし): (a) 3.3 の「14 EP を `try/catch` で包む案」に「v0.2 当時の数。現在は 15 EP」、(b) 7.1 の `setup.ts` の行に、生成クライアントの `client` を直接 import するため ESLint を行単位で無効にしている(R2 の例外。`tests/support/setup.ts:7-9`。実装で確認)、(c) 7.1 の「作らなかった」の段落に、`tests/integration/api/` の結合テストは実物の `web`(`apps/web` のビルド)を起動して EP-13 の `web` 判定を確認する(`test_01_startup.py:57-64`・`compose.test.yaml:15,68`。実装で確認)。いずれも実装・本書の既存の記述から読み取れる事実で、設計の判断は足していない(確定と書いたものはユーザー決定の記録の転記)。
- **変えていないもの**: 設計の内容・FMOD-K・FMOD-P・FMOD-U の決定(値・方針)・ID・節番号・R1〜R17、v0.2〜v0.6 の改訂履歴・版記述、8.1 の確認の記録(読み方の注記だけ追記)、1.2 の router の行、E・B・A・C・D・DS・画面仕様・旧版。documents・jobs の補助ファイル(`documentsLayout.ts`・`catalogs/skipReasons.ts`・`models/*`・`jobs/models/*`・`OptionTags.vue` など)は、実装にあるが本書に追記していない(対応表の対象外。**記録なし**)。
- **確認できなかったこと**: ビルド・テスト・E2E の実行結果(本版では実行していない)。0030 の B・C 章の各項目のうち、本表に挙げたもの以外(本書に関わらないもの)。SideNav の `featureFlag` の評価以外のシェルの挙動。`tests/support/` の各ファイルの内部の記述の細部。

## 改訂履歴(v0.5 からの変更点)

- **v0.6(2026-12-05)**: 3.3 の `withKey.ts` の行(v0.5 の 350 行)の**表の体裁だけ**を直した。3 列(ファイル・内容・EP)の表で、行末に `| — | 依存が重くなったときの代替…` と 4 つ目のセルがあり、GFM では列を超えたセルとして描画されなかった。その文を「内容」列の末尾に移し、3 セルにした(文面は変えていない)。この不具合は v0.2〜v0.5 に引き継がれていた。**変えていないもの**: 本文の他の行、ID、状態、版の参照。コードスパン内の `\|` を含む表の行(53・232・385・388・541・829・856・1012 行)は GFM の正しいエスケープで崩れていないため変えていない。出典: Issue #54、作業記録 0001(ユーザー回答 Q3)・0003 の 5 章。区分: 実装・設計の変更ではなく、表の体裁の訂正(ユーザー承認は 0001 の Q3「はみ出しだけ直す」)。

## 改訂履歴(v0.4 からの変更点)

v0.5(2026-12-04)は、**E2E テストを機能ごとのディレクトリに再編し、`tests/support/` をアプリ固有と共通に分けた**ことによるテスト配置の変更を反映した(GitHub Issue #59 「E2E テスト効率化」。出典: タスク `20261204_improve_e2e` の 0001・0002・0003・0005・0006。目的は、全件(約 18 分)を通常作業では実行せず、変更範囲に対応する部分だけを実行できるようにすること)。**これ以外の設計は変えていない**。新しい FMOD-P の ID は作らず、FMOD-P-19 に v0.5 の追記をした。

- **確定(ユーザー回答 2026-12-04。タスク `20261204_improve_e2e` の 0001 の Q1)**: `tests/support/` の部品は `admin/` と `shared/` に振り分ける。
- **方針(ユーザーの意向。確定にしていない)**: 全件実行は GitHub Actions(Issue #56)に任せたい、という意向(0001 の Q2)。マージ前の全件実行は CI の責務とし、通常の作業は部分実行を基本とする。この方針は Issue #56 で GitHub Actions の CI として実現した(2026-12-04 マージ。2026-12-05 追記。PR の CI は変更箇所から選んで実行し、定期実行・手動実行は全件を実行する。運用はルートの `README.md` の「CI」)。本書はテスト配置(7.1)の設計書で、部分実行のルールは再掲しない(`apps/web/README.md` と `.claude/rules/e2e-testing.md`)。
- **案/実装で決めた内容**(同タスクのプラン 0002・0003 の案。実装済み。確定にしていない。0001 の「推奨案どおり進める事項」でユーザーから異論はなかった): Vitest の基盤とルール系テスト(`setup.ts`・`dependencyRules.test.ts`・`dependencyMatrix.test.ts`・`eslintInstance.ts`・`environment.test.ts`)は `tests/support/` の直下に残す。E2E の配置 `tests/e2e/admin/<機能>/`(機能: `smoke`・`shell`・`dashboard`・`sources`・`jobs`・`documents`・`opensearch`・`cross-cutting`・`api-client`)と `tests/e2e/infrastructure/`(E2E 基盤の確認。`mockApi.spec.ts` と、`smoke.spec.ts` のうち未モックの `/api/` の検出とタイムゾーン。Admin API のモックの確認を含み、`tests/support/admin/` の `blankPage.ts`・`apiErrors.ts`・`mockApi.ts`・`fixtures/` を使う)。`jobs`・`sources`・`documents` の spec を describe 単位で分割し、機能内の複数の spec が使うヘルパーは `<機能>Helpers.ts`(`*.spec.ts` ではない)に置く。`shared/` は、アプリ固有の実装・型・フィクスチャに依存しない共通利用を想定したテスト基盤とし、現時点の実行環境の設定値(`e2eServer.ts` の `/admin/` を含む base URL など)は許容する。`playwright.config.ts` の `testDir`(`tests/e2e`)・`globalSetup`・`webServer` は変えていない。
- **変更した節**: 2.1(ツリーの `tests/`)、7.1(配置と補足)、7.2(O1 の E2E のパス)、7.3(fixtures の置き場)、8.3(FMOD-P-19)。**他の節・ID は v0.4 のまま**。
- **変えていないもの(v0.4 の記述が残る)**: FMOD-U-8 の候補名 `tests/e2e/smoke.spec.ts`(実 API の接続確認の置き場の候補で、現在の実体とは別。8.4)、2.1・7.1 の `playwright.config.ts` の `baseURL` の記述(`http://localhost:5173/admin/`。実際の E2E は専用ポート 15173 を使う。`tests/support/shared/e2eServer.ts`)。いずれも本改訂の範囲外。

## 改訂履歴(v0.3 からの変更点)

v0.4(2026-12-03)は、OpenSearch 画面(O1)を**「クラスタ状態」「リクエスト送信」の 2 タブにし、Admin API の EP-15 `POST /opensearch/request` を呼べるようにする**ことによる `features/opensearch/`・`queries`・`api` の変更を反映した(GitHub Issue #36。出典: タスク `20261202_add_opensearch_request_tab` の 0001・0002、UI デザイン仕様 `opensearch-v0.2.md`。E v0.4・B v0.3 の 7.2・A v0.2 の HO-69 に対応)。**これ以外の設計は変えていない**。依存規則(R1〜R17)の変更はなく、ディレクトリの追加は `features/opensearch/` の中だけ。

- **ユーザー回答 2026-12-03**: 0001 の Q1〜Q3(GET・HEAD のみ・O1 を 2 タブ・結果はステータスと整形した本文)と、UI 仕様の承認 6 点(タブの配置・タブ切替は `push`・`q`/`state` は `replace`・クラスタ状態はタブ表示時に取得し往復で再取得しない・画面説明文・503 等に「再試行」を置かない・ステータスのタグの色分けと「リクエスト」の行)。詳細は E v0.4 の改訂履歴。
- **案/実装で決めた内容**(ユーザーの個別確認はしていない。確定にしていない): **新規のファイル名・composable 名・分割はすべて案**(0002 の 3 章の名前を、既存の命名慣例に合わせて直したもの)。具体的には、`features/opensearch/` の `composables/useOpenSearchRequest.ts`・`models/requestForm.ts`・`models/responseBody.ts`・`components/OpenSearchRequestPanel.vue`・`opensearchTabs.ts`、`queries/mutations/sendOpensearchRequest.ts`(0002 は `queries/mutations/opensearch.ts`。既存の `mutations/` は操作名のファイル名のため合わせた)、`useOpenSearchClusterQuery` の `enabled` の追加、`api/responseShapes.ts` の EP-15 の項目。新しい ID は FMOD-P-37〜39(8.3)・FMOD-U-14・15(8.4)。**新しい `-K-` と `I-n` は作っていない**(E の改訂履歴と同じ理由。F の予約範囲 I-130〜139 も本版では使っていない)。
- **訂正・追記**(O1 とは別): `api/responseShapes.ts` は実装にあるが、v0.3 までの本書に記載がなかった(確認 2026-12-03)。2.1・3.3 に追記した(内容は同ファイルの冒頭コメントによる。EP-15 の項目を足す置き場のため)。
- **変更した節**: 0(関連文書の版)、2.1(ツリー)、3.3(`responseShapes.ts`)、3.4(`opensearch.ts`・`mutations/`)、3.5(定義表)、3.6(`CountTabs` の扱い)、3.9(O1)、4.1・4.2・4.3(O1・EP-15)、5.6(新設)、6(注記)、7.1〜7.3、8.1・8.3・8.4・8.6・8.9。**他の節・ID は v0.3 のまま**。

- **実装結果の反映**(2026-12-03。出典: タスク `20261202_add_opensearch_request_tab` の 0010〜0015、Web の code-reviewer の結果): 新規のファイル名・composable 名を実装に合わせて確定し、実装時確認事項(FMOD-U-14・15)を確認済みにした。新しい `-K-`・`I-n` は作っていない。E の改訂履歴の「実装結果の反映」と対応する。
  - **実装レビュー後の判断**(メインエージェント。ユーザーの確認ではなく、ユーザーには最終報告で伝える): (a) 整形ガード(8 MiB)の追加を受け入れる(E 7.8。`models/responseBody.ts` の `MAX_FORMATTED_LENGTH`)。(b) 2 MiB 超の本文で `web` の Nginx が HTML の 413 を返す制約を受け入れる(E 6.8)。(c) NDJSON の末尾改行を本文欄のヘルプに足さない(E の FARC-U-29)。
  - **実装で確定**: (1) 名前は案のとおり実装した: `composables/useOpenSearchRequest.ts`・`models/requestForm.ts`・`models/responseBody.ts`・`components/OpenSearchRequestPanel.vue`・`opensearchTabs.ts`・`queries/mutations/sendOpensearchRequest.ts`(hook は `useSendOpensearchRequestMutation`)。(2) **案と違う点**: ステータスの区分表は `models/responseBody.ts` ではなく **`models/responseStatus.ts`**(別ファイル)に置き、タグの部品を **`components/ResponseStatusTag.vue`** とした。(3) タブの部品は素の `VTabs` ではなく既存の **`CountTabs`**(`count` を省略可にし、無いときは数字ボックスを出さない。`components/count-tabs/CountTabs.vue`・`countTabs.ts`)。(4) `api/responseShapes.ts` の EP-15 の項目は `status`・`content_type`・`body`・`truncated`(`content_type` も含める)。(5) `describeError` の文脈は `{ operation: 'sendOpensearchRequest' }`。(6) `eslint.config.js` で `vue/no-v-html` を `error` にした。(7) `useOpenSearchClusterQuery` は `enabled` を引数に取る。
  - **PR #55 のレビュー後の追記(2026-12-04。作業記録 0017)**: `mutations/sendOpensearchRequest.ts` に `gcTime: 0`(3.4)、`useOpenSearchRequest.ts` の `mutation.reset()`(3.9)、`requestForm.ts` の `keepUnchangedFieldErrors`(3.9)、`responseBody.ts` の整形ガードを最後のトークンの追加後にも確認すること(3.9)を反映した(E の FARC-P-53・54。メインエージェントの判断。ユーザー未確認。実装済み・単体テストあり)。
  - **変更した節(実装結果の反映)**: 0・3.3・3.4・3.5・3.6・3.9・4.1〜4.3・5.6・7・8.3・8.4・8.6。

## 改訂履歴(v0.2 からの変更点)

v0.3(2026-12-02)は、データソースに**任意の説明(`description`)を追加**したことによる `features/sources/` と `admin/lib/validation/` の変更を反映した(出典: タスク `20261202_add_datasource_description` の 0001・0002・0006。E v0.3・画面仕様 `sources-v0.2.md` に対応)。ディレクトリ構成・依存規則・ファイルの追加はない(既存ファイルへの項目の追加だけ)。**これ以外の設計は変えていない**。

- **ユーザー回答 2026-12-02**: 説明は任意・上限 1,000 文字・改行可・前後空白除去・空は null。Admin View は S2・S3・S4 だけ。読めない説明は警告のみ。
- **案/実装で決めた内容**(FMOD-P-36。確定にしていない): `form/` 配下と `lib/validation/` の項目の置き場(下の変更点)、S2 の表示モデル `models/settingsView.ts` の `multiline` の値の種類。
- **変更した節**: 0(関連文書の版)、3.5(`fieldMap`・検証規則の置き場)、3.9(S1〜S4 `features/sources/` と `form/`)、5.3(S3 の送信)、7.2(テスト)、8.3(FMOD-P-36)。

## 改訂履歴(v0.1 からの変更点)

v0.1 の承認済み方針(FMOD-P)は中身を保って引き継いだ。変えたのは次の表のもの(ゲート4。2026-11-26。ユーザー承認。執筆中に決めた設計の詳細と軽微な導出はゲート5。2026-11-26 で追認)だけ。v0.1 の改訂履歴(レビュー対応・ゲートごとの区分の変遷)は本文から外した。ID の欠番(FMOD-K-1)は欠番のまま残している。

| 変更 | 内容 | 本書の節 |
| --- | --- | --- |
| 配信方式 | Web UI は `api` ではなく **`web` コンテナ(Nginx)が静的配信**し、`/api/` を `api` へプロキシする(ブラウザから見て同一オリジン。CORS 不要は維持)。FMOD-K-4 を更新(確定(ユーザー指示 2026-11-26。作業記録 0003))。`api` は compose でホストに publish せず、ブラウザ・開発・結合テストは `web` 経由 | 1.1・2.1・2.4 |
| 版・Node | Vue Router 5.5.1、Node 下限 `^22.22.2 \|\| ^24.15.0 \|\| >=26`、jsdom 31、`sass`・`@types/node` を明記、固定範囲の具体化(E 2 章) | 2.4 |
| `admin/api` の責務 | クライアントの設定 `configureApiClient()`(タイムアウト付き fetch・`interceptors`。`baseUrl` は生成物が持つ)、**実行時エラーの正規化**(`interceptors.error` に `toApiError`。FMOD-P-34。FARC-P-44)、**パス値の送信前検証**(`interceptors.request`。FMOD-P-4 の拡張)、生成型は `{Op}Response2` でなくスキーマ型を使う、生成・ビルド設定(FARC-P-45)。いずれも E 5.3 に合わせた | 1.2・3.2・3.3 |
| ルート直下の設定ファイル | `.nvmrc`・`engines`・`.npmrc`(`engine-strict=true`)・`Dockerfile`(web)・`nginx/default.conf` を追加(FMOD-P-35) | 2.1・2.4 |
| 実 OpenAPI との照合による訂正 | 単一応答の最上位 `unavailable` を持つのは EP-02・10・11 だけ(EP-12・13・14 は持たない)。EP-01 の `status=null` の行、行型ごとの `expectedFields`、`documentTabs` の行型とアダプタ、`SourceSettings` が 2 種類、`fieldMap` の追加、`stalled=true` かつ `lease_expires_at=null`、`released=false`、`existing_job` の未知値、O1 は API の並びを使う、EP-12〜14 には query を付けない | 3.3〜3.5・3.8・3.9 |
| DLG-4 の null | J2 の `force_delete`・`rewrite_mode` が null のときは false として送り、「記録なし(なしとして実行)」と表示(FARC-P-46) | 3.8 |
| 画面 → EP の対応 | 実 OpenAPI で照合し、生成 SDK の関数名・Query の名前に直した。EP-05 の 202 直後に S1 の行が「削除中」になるとした v0.1 の記述を訂正(S1 の行は変わらないことがある) | 4章 |
| 主要シナリオ以降 | 5.1・5.3 の訂正、6 章の生成コードの注記、7 章の契約テスト(`errorTable` ↔ OpenAPI)、8 章の確認状況(U の状態、前提タスクへの依存) | 5〜8章 |

**前提タスク**(本書の範囲外の実装作業。本書は完了への依存を該当箇所に書く。**v0.7(2026-12-05): A・B+C とも完了した**。確認した事実: `apps/web/src/admin/api/generated/types.gen.ts:933` の `ttl_days` が `ttl_days?: number`、`apps/api/src/loreley_api/admin/openapi_export.py` の docstring が「リポジトリにコミットする」、`deploy/compose/compose.yaml` に `web` サービス(`build: ../../apps/web`、`127.0.0.1` にだけ publish)があり `api` は publish しない、`apps/api/src/loreley_api/admin/services/dashboard.py:35` の `WEB_HEALTH_PATH` が `{WEB_URL}/admin/` への HTTP 確認。**将来形(「完了後に有効」「着手し…完了する」など)は、v0.7 で現在形に直した。残した将来形は、設計時(v0.2)の記録である冒頭の「前提タスク」の B+C の項・FMOD-U-8 の v0.2 の記述・8.9 の表の説明だけで、いずれも完了済みと読む(それぞれに v0.7 の注記がある)**):

- **A**(完了): Admin API の OpenAPI の型・docstring の修正(`apps/api` のみ)。`ttl_days`・`ttl_seconds` を「任意かつ非 null」にし、`openapi_export.py` の docstring を「コミットする」に合わせる。**型の生成の前が望ましい(必須ではない。前でも `toRequest` が `ttl_*` の null を送らないので進められる。8.9)**。
- **B+C**(完了): `web` コンテナ(Nginx。`apps/web` の Dockerfile・Nginx 設定・compose の `web` サービス)の追加と、`api` 側の追従(EP-13 の `web` 判定を `web` への HTTP 確認に置換、`api` の `ports` を compose から外し結合テストの上書きで publish、README・テストの更新)。**`apps/web` の最初のスキャフォールドの後に着手し、`web` 経由の接続確認と初回リリースの前に完了する(8.9)**。開発は Vite の dev サーバーと `/api` プロキシで始められる。

区分の凡例(A・B・E と同じ):

| 区分 | 意味 |
| --- | --- |
| 確定 | ユーザーが明示的に回答・確定した事項(出典を書く)、または確定として書かれた既承認文書の引用 |
| 承認済みの案 | ユーザーが承認したゲート(ゲート1〜3=v0.1、ゲート4・5=2026-11-26)で承認された案。確定ではない。**v0.2 で新規・変更した判断は「承認済みの案(ゲート4。2026-11-26)」。ゲート4 の承認後に執筆中に決めた設計の詳細と軽微な導出は、ゲート5 で追認された「承認済みの案(ゲート5。2026-11-26)」**。区分欄に承認したゲートを書く |
| 案 | ユーザーが承認していない提案。確定(`-K-`)にしない |
| 未決 | 決めていない。実装時に確認するものを含む |
| 推測 | 根拠が弱い想定 |
| 導出 | 他の記述から導いた事項 |

ID 体系: `FMOD-K-n` / `FMOD-P-n` / `FMOD-U-n`。既存設計との不整合は `I-n`(本書の予約範囲は I-100〜109 と I-130〜139。E は I-80〜89 と I-120〜129、B は I-70〜79、A は I-60〜69、C は I-90〜99、D は I-110〜119)。E の ID は `FARC-*`、A は `BAPI-*`、B は `AAPI-*`、エンドポイントは B の `EP-nn`。DS・画面仕様の節は `DS 4.5`・`sources 2.3` のように書く。

関連文書(いずれも `docs/v0.x/` 配下):

| 略称 | 文書 | 本書との関係 |
| --- | --- | --- |
| E | `system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.8.md`(v0.8。**v0.10 で v0.7 から更新**。v0.8 は Web Connector の追加に伴う変更点(5.7・5.9・6.4・7.5・7.6)を書き写した版。以下は v0.9 の記述: v0.7 は Search View の決定(SFE 17 章の RF-3〜8)を書き写した版で、実装は前提タスク) | 技術構成・ビルド・配信(Nginx)・データ取得層・エラー処理・テスト方針の正本。本書は置き場を決める。節番号は v0.1 を保ち(5.3 API クライアント、5.7 画面別の取得、5.8 mutation、5.9 Vue の注意、6 章 エラー、7 章 フォーム)、3.6(`web` と `api` の関係)・12.7(照合の差分一覧)・12.8(前提タスク)が増えた |
| B | `system-design/api/admin/admin-api-v0.7.md`(v0.7。**v0.10 で v0.5 から更新**。v0.6 は `web`(Nginx)の死活判定の記述の訂正、v0.7 は Web Connector の追加への追従(EP・DTO・code は変えていない)。**EP-15 `POST /opensearch/request`(7.2)(v0.3)、EP-05 の任意クエリ `rerun_of` と 409 `delete_rerun_not_allowed`(v0.4)を含む。いずれも実装済み**) |
| Web Connector 設計書 | `system-design/crawler/connector/connector-web-v0.4.md`(**v0.10 で追加**)と、実装結果の追補 `connector-web-v0.5.md`(**v0.11 で追加**。v0.4 と組で読む。16章に Admin View の実装の状態) | Web の `connector_config` の項目(3.1)・検証の順序と `config_invalid` の固定文の一覧(3.2)・警告 `secret_urls_excluded`(10.1)・Admin View のテスト観点(13.6)の正本。本書は置き場だけを決める | EP・DTO・code の正本。実装・OpenAPI と食い違う箇所は実装が正(差分は E 12.7) |
| A | `system-design/api/api-base-design-v0.9.md`(v0.9。**v0.9 で v0.5 から更新**。Search View の配置による BAPI-U-4 の解消と申し送りは、A v0.9 への追記(2026-12-08)で入れた(前提タスクは A 9.2.17 の HO-96(土台)・HO-97(配信))。v0.5 の時点では HO-69・HO-70 が本書・E の改版を求めていた) | URL・エラー形式・OpenAPI。9章が申し送り(HO)の置き場 |
| C・D | `system-design/api/admin/admin-api-architecture-v0.5.md`(v0.5)、`admin-api-module-structure-v0.3.md`(v0.3)(いずれも EP-15 の中継の層を含む版) | Admin API の内部設計。本書は EP・code の結果だけを使い、内部には依存しない |
| DS | `ui-design/design-system-v0.1.md`(v0.1 に、実装への追従の差分版 `design-system-v0.2.md`、Search View の流用方針の差分版 `design-system-v0.3.md` を、この順に重ねて読む) | 共通コンポーネント(4章)・シェル(5章)・テンプレート(6章)・`data-testid`(9章) |
| admin-view・画面仕様 | `ui-design/admin-view-v0.1.md`(O1 のクエリ `tab` と #40 は差分版 `admin-view-v0.2.md`、実装への追従は差分版 `admin-view-v0.3.md` を、この順に重ねて読む)、`ui-design/admin/*.md`(sources は `sources-v0.2.md`(説明の追加)→ `sources-v0.3.md`、opensearch は `opensearch-v0.2.md`(2 タブ化)→ `opensearch-v0.3.md`、jobs は `jobs-v0.2.md`、documents は `documents-v0.2.md`、dashboard は `dashboard-v0.2.md` の差分版を、それぞれ v0.1 に重ねて読む。**v0.10 で追加**: sources は `sources-v0.4.md`(Web Connector。WU-P-1〜11)、documents は `documents-v0.3.md`(更新日の「なし」。DOC-P-1)、jobs は `jobs-v0.3.md`(Web の警告・失敗の次の行動。JOB-P-1・2)を、さらに重ねる。いずれも U3(2026-12-18)で確定。**v0.11 で追加**: sources は `sources-v0.5.md`(種別の部品・切り替えたときの挙動・範囲外のエラーが消える条件)、documents は `documents-v0.4.md`(日時として読めない更新日は「なし」)を、さらに重ねる。いずれも実装への追従で、ユーザー回答 2026-12-19 で確定) | route `meta`(4.2)・画面ごとの部品・状態・`data-testid` |
| v0.1 | `ui-admin-frontend-{architecture,module-structure}-v0.1.md` | 前版。参照は不要(本書が内容を含む) |
| SFE | `system-design/ui-search/frontend/ui-search-frontend-v0.1.md`(v0.1。**v0.9 で追加**) | Search View のフロントエンド設計(アーキテクチャとモジュール構成)。`src/search/` の構成(11 章)・`shared/` の範囲の見直し(12 章)・依存規則(13 章。SR-1〜10)・テストの配置(15 章)・前提タスク(16 章の ST-n)・本書への反映点(17 章の RF-9〜11)の正本 |

---

## 1. 概要

### 1.1 設計の考え方(前提: FMOD-P-26・FMOD-K-2・FMOD-K-3・FMOD-K-4)

- **層で分ける**。下の層は上の層を知らない。データ取得(`api`・`queries`)と見た目(`components`・`templates`)と画面(`features`)を混ぜない(2章・6章)。
- **画面は薄く**する。画面は「どのデータを、どの部品に、どの状態で見せるか」だけを持ち、取得・エラーの変換・検証・URL の読み書きは下の層の共通部品に任せる(E 1.2。対応表を 1 か所に持つ)。
- **生成コードと HTTP は `admin/api` に閉じ込める**。生成型・生成クライアントを直接 import してよい層は `admin/api` だけで、外には公開口(`@/admin/api`)の再 export だけを見せる(3.3・6章 R2)。API の形・実行時エラーの形の変化を `admin/api` で吸収する。
- **DS の共通コンポーネントはすべて決まった場所に置く**(3.6)。画面固有の組み合わせだけを `features` に置く。
- **Search View と共有できる層を分ける**(DS 11)。共有するのはトークン・Vuetify `defaults`・共通の状態表示と、API 共通のエラーの形だけ(**v0.9**: これに HTTP の汎用処理を足す。`admin/api` から `shared/api` へ移す。確定(VG3-1)。未実施。前提タスク「土台」ST-5。A の HO-96。3.2)。Search View は設計しない(境界だけ。**v0.9**: Search View の設計は SFE。2.3)。
- **配信**(FMOD-K-4。**v0.1 から更新**): Admin View は `/admin/` 配下の SPA で、**`web` コンテナ(Nginx)が静的に配信**し、`/api/` を `api` コンテナへリバースプロキシする。ブラウザから見て同一オリジンなので CORS は要らない。`apps/web/` が自前の Dockerfile を持つ(Node でビルド → Nginx に `dist/` を載せる。E 3.5)。`api` は静的配信をしない。Nginx の設定の中身は E 3.3(FARC-P-40・41)で、実装済み(`apps/web/nginx/default.conf`。v0.7 で「前提タスク B+C の完了後に有効になる」から訂正)。

### 1.2 モジュール表

`apps/web/src/` 配下。上の行ほど上位の層(2.2 の層番号)。**v0.9**: Search View の `src/search/` を足す(確定(VG1-5)。未作成。前提タスク「土台」ST-3〜8 で作る。A の HO-96)。そのモジュールと層は SFE 11・13 章が正本で、本表には Admin と `shared` だけを書く。

| モジュール | 層 | 役割 | 主な入力 | 主な出力 |
| --- | --- | --- | --- | --- |
| `admin/app` | 7 | アプリの組み立て(Vuetify・Query・Router の登録、`App.vue`、マウント) | 各モジュール | 起動した SPA |
| `admin/router` | 6 | route 定義(`meta`)、`navGroups`、ガード(MVP は遷移後の処理だけ。認証・`featureFlag` の評価はない)、`RouteMeta` の型 | `features` のページ | `Router` |
| `admin/features/*` | 5 | 画面(D1・S1〜S4・J1・J2・X1・O1)。ページ・画面の composable・画面固有の部品・定義表・フォームモデル | `queries`・`dialogs`・`components`・`templates`・`lib` | 画面 |
| `admin/dialogs` | 4 | 複数の画面から開く操作ダイアログ(DLG-1〜5・削除の再実行)と、その状態機械 | `queries`(書き込み)・`components` | ダイアログ |
| `admin/shell` | 4 | サイドバー(route の `meta.featureFlag` の評価と、外部リンク領域(外部リンクの定義は `featureFlag` を持たない)を含む)・上部バー・スキップリンク。パンくずの組み立て(`useBreadcrumbs`)を `PageHeader` に provide する | `composables`・`queries/meta`・`vue-router` | シェル |
| `admin/templates` | 3 | ページテンプレート 4 型、`PageHeader`(パンくずは inject)、操作の出し分け(`PageActions`)。状態は `viewState` を props で受ける | props・inject | ページの骨格 |
| `admin/components` | 3 | DS 4章の共通部品のうち Admin 専用のもの | props | 部品 |
| `admin/queries` | 2 | key factory と `withKey`(生成 Options の key の差し替え)・読み取りの composable・書き込み(mutation)・invalidate の表・ポーリング・Query の既定値 | `admin/api` | Query の結果 |
| `admin/composables` | 2 | 汎用の composable(URL ↔ 条件、要素の幅、debounce、タイトル、`useBreadcrumbs`、`useViewState`) | vue・vue-router・`@/admin/api`(公開口の `describeError`)・`lib` | composable |
| `admin/api` | 1 | 生成コード・クライアントの設定(`configureApiClient`。タイムアウト付き fetch・`interceptors`)・公開口・**実行時エラーの正規化**(error interceptor)・エラー変換表・**パス値の検証**(request interceptor と画面側のガードが共有する純関数) | OpenAPI 生成物、`shared/api`(`admin/` 内の他モジュールは import しない。R17) | 生成の Options・Mutation と型(公開口)、`configureApiClient`、`ApiError`、`describeError`、`isValidPathId` |
| `admin/lib` | 1 | 純粋な関数・型(`unavailable` の参照・セルの表示状態、番兵日時、検証規則、単位・丸め、route 名の定数、`ViewState`・`lockStateView`・inject の key、`existing_job` の判定、OpenSearch の状態値) | — | 値 |
| `shared/ui` | 0 | Search View と共有できる共通部品(`StatusTag`・状態ブロック・アラート・フォーム項目・スナックバー) | props | 部品 |
| `shared/theme` | 0 | トークン(色・variables)・Vuetify `defaults`・`display`・SASS・アイコン | — | `createVuetify` の設定 |
| `shared/api` | 0 | `ApiError` の型・型ガード・A 5.2 のエラー本文の読み取り(生成型に依存しない)。**v0.9**: HTTP の汎用処理(タイムアウト付き fetch・2xx の本文の検査・投げられた値の正規化の汎用部分・形の検査の関数)を `admin/api` から移し、Admin と Search が共有する(3.2。確定(VG3-1)。未実施。前提タスク「土台」ST-5。A の HO-96) | JSON の値 | `ApiError`、本文の判定 |
| `shared/lib` | 0 | 日時・数値の整形 | — | 文字列 |

---

## 2. 構成

### 2.1 ディレクトリ構成(FMOD-P-1・FMOD-P-35)

名前は案(コード・設定ファイルは設計タスクでは作らない)。`@` は `src` の別名(案)。**v0.7(追記)**: 「案」「作らない」は設計タスク(`20261126_create_admin_ui_system_design`)の制約で、v0.7 で下の木を、実装済みのファイルに合わせて直した(`find` で確認)。`components/`・`dialogs/<名前>/`・`features/` の中のファイルは、部品・画面のディレクトリ単位で書き、補助ファイル(例: `components/data-table/tableModel.ts`・`dialogs/crawl-start/crawlOptions.ts`)は個別に列挙しない(`features/` は 3.9)。**v0.9**: 「v0.9。未作成」「未実施」と書いた行は、Search View の追加で予定しているもので、現行のコードにはない(前提タスク「土台」ST-3〜8 で作る。SFE 16 章。A の HO-96)。Search 側の木の全体は SFE 11 章。

```text
apps/web/
├─ index.html                      # <html lang="ja">。外部リソースなし(E 3.1)
├─ package.json / package-lock.json   # engines は Node の下限(2.4)
├─ .nvmrc                          # Node 24 系(24.15.0 以上。推奨。E 2.1)
├─ .npmrc                          # engine-strict=true
├─ Dockerfile                      # web イメージ: Node 24 系(24.15.0 以上)でビルド → Nginx に dist/ を載せる(E 3.5。実装済み)
├─ .dockerignore                   # ビルドコンテキストから除くもの(node_modules・dist・README など)
├─ .gitignore
├─ README.md                       # apps/web の使い方(開発・テスト・E2E の部分実行。本書の再掲ではない)
├─ scripts/                        # gen-api.sh(OpenAPI の書き出し → openapi-ts)・gen-api-check.sh(gen:api:check。一時ディレクトリに生成して差分を調べる。E 11.2)
├─ nginx/
│  └─ default.conf                 # /admin/ の配信と /api/ のプロキシ(E 3.3。FARC-P-40・41。実装済み)
├─ vite.config.ts                  # base '/admin/'、vuetify プラグイン、dev proxy、Vitest 設定
├─ vite.search.config.ts           # (v0.9。ST-3 で作成済み)Search View 専用の Vite 設定。base '/search/'(2.4。SFE 3.2)。共通部分は `vite.shared.ts`(設計の木にはなかったもの。Admin の `vite.config.ts` と共有)
├─ tsconfig.json / tsconfig.app.json / tsconfig.test.json / tsconfig.node.json   # test は tests/ と src/**/*.test.ts 用(2.4)
├─ eslint.config.js / .prettierrc / .prettierignore     # 依存ルールは 6章。生成コード・`openapi/` は対象外
├─ openapi-ts.config.ts            # Hey API の設定(3.3)
├─ playwright.config.ts            # baseURL は http://localhost:15173/admin/(E2E 専用ポート。tests/support/shared/e2eServer.ts。E 10.2)
├─ openapi/
│  └─ admin-v1.json                # Admin API の OpenAPI の書き出し(コミット。E 5.2)
├─ src/
│  ├─ main.ts                      # import 'vuetify/styles'(2.4)・configureApiClient() の 1 回の呼び出し(E 5.3)・admin/app の起動
│  ├─ shared/                      # ── Search View と共有できる層(層 0)──
│  │  ├─ theme/                    # tokens.ts・defaults.ts・display.ts・icons.ts・settings.scss・global.css
│  │  ├─ ui/                       # StatusTag・statusMaps・StateBlock・PageAlert・FormField・ErrorSummary
│  │  │                            # AppSnackbar・useSnackbar・TopProgress・IdText・TimeText
│  │  ├─ api/                      # apiError.ts(ApiError・isApiError・readErrorBody)・unicode.ts(孤児サロゲートの検査。admin/api と admin/lib が共有。R17)
│  │  │                            # (v0.9。未実施。ST-5)admin/api から移す: fetchWithTimeout.ts・normalizeFetchError.ts・responseShape.ts・2xx の本文の検査(3.2。SFE 12.1)
│  │  └─ lib/                      # datetime.ts・number.ts
│  ├─ search/                      # ── Search View 専用(v0.9。未作成。ST-3〜8)。中の構成は SFE 11 章 ──
│  └─ admin/                       # ── Admin View 専用 ──
│     ├─ app/                      # App.vue・setupVuetify.ts・setupQuery.ts・setupRouter.ts(`index.ts` はない。main.ts が組み立てる)
│     ├─ router/                   # routes.ts・navGroups.ts・guards.ts・scroll.ts・samePage.ts・meta.d.ts・NotFoundPage.vue・index.ts
│     ├─ shell/                    # AppShell.vue・SideNav.vue・MobileAppBar.vue・SkipLink.vue・ExternalLinks.vue・externalLinks.ts・navItems.ts
│     ├─ templates/                # ListPage.vue・DetailPage.vue・FormPage.vue・DashboardPage.vue・PageHeader.vue・PageBreadcrumbs.vue・PageActions.vue・ViewStateBody.vue・types.ts
│     ├─ components/               # DS 4章の Admin 専用部品(3.6 の表)。部品ごとに 1 ディレクトリ
│     ├─ dialogs/                  # crawl-start/・source-delete/・job-cancel/・job-rerun/・lock-release/・useOperationDialog.ts・operationFailure.ts・OperationFailureAlert.vue
│     ├─ features/
│     │  ├─ dashboard/             # D1
│     │  ├─ sources/               # S1・S2・S3・S4
│     │  ├─ jobs/                  # J1・J2
│     │  ├─ documents/             # X1
│     │  └─ opensearch/            # O1(v0.4: 2 タブ。クラスタ状態+リクエスト送信。3.9)
│     ├─ queries/                  # keys.ts・withKey.ts・queryClient.ts・polling.ts・placeholder.ts・invalidation.ts
│     │                            # meta.ts・dashboard.ts・sources.ts・jobs.ts・documents.ts・opensearch.ts・params.ts・mutations/
│     ├─ composables/              # useListParams.ts・useContainerWidth.ts・useDebouncedRef.ts・useDocumentTitle.ts・useBreadcrumbs.ts・useViewState.ts
│     │                            # routeTitle.ts・useRouteTitle.ts・useActionMenu.ts・useLastPageRedirect.ts
│     ├─ api/                      # 生成コードと、それを包む手書きの層(3.3)
│     │  ├─ generated/             # Hey API の出力(手で編集しない。コミットする。lint・format の対象外)
│     │  │  ├─ index.ts・client.gen.ts・sdk.gen.ts・types.gen.ts
│     │  │  ├─ @tanstack/vue-query.gen.ts
│     │  │  └─ client/・core/      # 生成クライアントのランタイム
│     │  ├─ client.ts              # configureApiClient(): setConfig(タイムアウト付き fetch・parseAs・responseValidator)・interceptors 3 つ(request・response・error)。baseUrl は設定しない(生成物が持つ)
│     │  ├─ pathParams.ts          # パス値の検証の純関数(isValidPathId。値全体が . か ..・空・制御文字を含む・文字列でない、を拒否)。request interceptor と画面側のガードが共有
│     │  ├─ responseShapes.ts      # 2xx 応答の最小限の形の検査(実装にあり、v0.3 までの本書に記載がなかった。v0.4 で追記。EP-15 の項目を足す。3.3)
│     │  ├─ index.ts               # 公開口: スキーマ型・生成の Options・Mutation・configureApiClient・isValidPathId・ApiError・describeError の再 export(SDK 関数・生成の client・{fn}QueryKey は出さない)
│     │  └─ errors/                # toApiError.ts(error interceptor に登録)・errorTable.ts・describeError.ts
│     └─ lib/                      # unavailable.ts・expectedFields.ts・leaseExpiry.ts・existingJob.ts・clusterValues.ts・routeNames.ts
│                                  # actions.ts・units.ts・lockStateView.ts・viewState.ts・injectionKeys.ts・validation/(limits.ts・patterns.ts・rules.ts・webConfig.ts(v0.11。Web の URL と数値の画面の検証))
│                                  # deleteRerun.ts・failureReasons.ts・pagination.ts・rerunBlockedReason.ts(3.5・3.8)
└─ tests/
   ├─ support/                     # テストの共通部品(7.1)
   │  ├─ search/                   # (v0.9。未作成。ST-7)Search 固有: mount.ts・mockApi.ts・fixtures/(7.1。SFE 15 章)
   │  ├─ admin/                    # Admin 固有: mount.ts・composableTesting.ts・fetchStub.ts・mockApi.ts・apiErrors.ts・blankPage.ts・screenCases.ts・documentsByTab.ts・routeStubs.ts・sourceFormPages.ts・viewStates.ts・fixtures/
   │  ├─ shared/                   # アプリ固有でない共通基盤: e2eTest.ts・unmockedApi.ts(と `unmockedApi.test.ts`)・e2eServer.ts(E2E 専用ポート 15173)・browser.ts・layout.ts・queryTesting.ts・resizeObserverStub.ts。admin に依存しない(v0.8: lint で検査。6章の「`tests/support/shared/` の依存の制限」)
   │  └─ (直下)                    # setup.ts・dependencyRules.test.ts・dependencyMatrix.test.ts・eslintInstance.ts・environment.test.ts
   └─ e2e/                         # Playwright。globalSetup.ts は直下
      ├─ admin/<機能>/             # *.spec.ts と <機能>Helpers.ts(smoke・shell・dashboard・sources・jobs・documents・opensearch・cross-cutting・api-client)
      ├─ search/                   # (v0.9。未作成。ST-7)Search View の E2E(7.1。SFE 9.2・15 章)
      └─ infrastructure/           # E2E 基盤の確認(*.spec.ts)
```

- **実 API の接続確認の `tests/integration/<名前>/` は作らなかった**(**確定**(ユーザー確認の根拠が記録にある。E v0.6 の 10.2 と同じ。実装タスク `20261127_implement_admin_view` の 0001・0021 の H 章・0030 の FMOD-U-8・0031 の 3 章 1)。FMOD-U-8)。リポジトリ直下の `tests/integration/` には `{api,crawler,indexer}/` だけがあり、`web` 経由の自動スモークは別タスク(未作成)。代わりに実機の確認を手動で行った(E 10.2)。
- **ファイル名**: Vue の部品は `PascalCase.vue`、composable は `useXxx.ts`、それ以外は `camelCase.ts`、ディレクトリは `kebab-case`(FMOD-P-24)。
- **単体テストは対象の隣**(`*.test.ts`。7章)。
- **生成コード**(`src/admin/api/generated/`)と `dist/` は lint・format の対象外(E 11.1)。生成コードは**専用のディレクトリに置く**(手書きの `client.ts` と、生成の `client/`・`client.gen.ts` が同じ場所に並ぶと紛らわしく、再生成でも手書きを消さないため。導出)。
- **生成ディレクトリの中身**は、実 OpenAPI から Hey API 0.99.0 で生成した結果(確認 2026-11-26。作業記録 0005): `infiniteQueryOptions: false` の設定で**約 111KB・17 ファイル・約 4,260 行**(`@tanstack/vue-query.gen.ts` は約 286 行)。既定の設定では 114KB・375 行(vue-query)。再生成しても出力は同一(タイムスタンプ・絶対パスなし。**同一性は既定の設定で確認した**)なので、コミットしても spec の更新時以外に差分は出ない。

### 2.2 層と依存の向き(詳細は 6章)

```text
層 7  admin/app
層 6  admin/router ──▶ features の各ページ
層 5  admin/features/*   (features どうしは import しない)
層 4  admin/dialogs        admin/shell
層 3  admin/components     admin/templates
層 2  admin/queries        admin/composables
層 1  admin/api            admin/lib
層 0  shared/{theme,ui,api,lib}      ← Search View と共有できる
```

- 上の層は下の層だけを import する(同じ層のモジュールどうしは原則 import しない。6章の例外を除く)。
- `shared/` は `admin/` を import しない(**v0.9**: `search/` も import しない(R1)。Search View の `src/search/` が同じ `shared/` を使う(SFE 12 章。確定(VG3-1)。`src/search/` は未作成。前提タスク「土台」ST-3〜8。A の HO-96)。以下は v0.8 までの記述: 将来 `search/` が同じ `shared/` を使える)。
- `queries` は UI を知らず、`components`・`templates` はデータ取得を知らない。画面(`features`)と `dialogs` が両者を結ぶ。
- **生成コードは層 1 の `admin/api` の内側に閉じる**。層 1 より上のモジュールは、生成型を `@/admin/api`(公開口)の再 export としてだけ使う(3.3)。

### 2.3 Search View との境界(FMOD-P-2)

- **共有する**: `shared/theme`(トークン・`defaults`・`display`・SASS・アイコン。DS 11)、`shared/ui`(`StatusTag` と `statusMaps`、状態ブロック、アラート、フォーム項目、スナックバー)、`shared/api`(API 共通のエラーの形(A 5.2)と HTTP の汎用処理。**v0.9**: HTTP の汎用処理は `admin/api` から移す(3.2。確定(VG3-1)。未実施))、`shared/lib`。
- **共有しない(Admin 専用)**: シェル(サイドバー)、テンプレート 4 型、データテーブル(行の操作つき)、危険度別の確認ダイアログ、`KeyValueList`(DS 11)、`admin/` 配下すべて。**v0.9**: `shared/` へ移さないもの(SFE 12.1): Admin API 固有の `RESPONSE_SHAPES`・`pathParams`・`describeError`・`errorTable`、`admin/queries`・`admin/composables` の Query・Router に関わるもの(`shouldRetryRead`・`createAppQueryClient`・`keepPreviousWithinScope`・`useLastPageRedirect`・`useListParams`。R1 のため)、`useDocumentTitle`、`setupVuetify` の `vuetifyOptions`(Search は同じ値で `createVuetify` する)。
- **v0.9**: Search View の配置は決まった(確定(VG1-5))。URL は `/search/`、同じ `apps/web` の中で Search 専用の Vite 設定(`vite.search.config.ts`。2.4)による別ビルドで、コードは `src/search/` に置く。`web` コンテナ(Nginx)が `/search/` も配信する。`search/` の構成・層・依存規則は SFE(11〜13 章)が正本で、本書は再掲しない(FMOD-U-7 は解消。8.4)。**現行のコードはまだ変わっていない**: 土台(`src/search/`・ビルド・依存規則・テストの置き場)は前提タスク「土台」ST-3〜8(A の HO-96)、配信(Nginx・Dockerfile)は前提タスク「配信」ST-1・2(Search View の実装の後。A の HO-97)で入れる(SFE 16 章)。以下は v0.8 までの記述: Search View の配置・同一ビルドにするか・`search/` の構成は決めない(FARC-U-17。FMOD-U-7)。`web` コンテナは将来 Search View も配信しうる(Nginx の配信の枠組みは Admin View 専用ではない)が、その配置は決めない。

### 2.4 ルート直下の設定ファイル(名前と要点だけ。FMOD-P-25・FMOD-P-35)

中身は実装で書く。ここには、他の節・E と整合させる要点だけを書く。

| ファイル | 要点 |
| --- | --- |
| `package.json` | `engines.node` は `^22.22.2 \|\| ^24.15.0 \|\| >=26`(jsdom 31 の要件。推奨は 24。Docker・CI は 24.15.0 以上の 24 系。FARC-P-3)。スクリプトは E 11.1。`sass` は **dependencies**(`vite-plugin-vuetify` の `styles.configFile` を使うと必須。`sass-embedded` は不要)、`@mdi/js` も明記、`@types/node` は `^24`(devDependencies)。固定範囲は E 2 章(Vuetify `4.3.4`・Hey API `0.99.0`・Playwright `1.65.1` は exact、Vite `~8.3.8`・`vue-tsc ~3.3.14`・TypeScript `~6.0.3`・Vue Router `~5.5` ほか) |
| `.nvmrc`・`.npmrc` | Node 24 系(24.15.0 以上)。`engine-strict=true`(下限を満たさない Node での `npm ci` を失敗させる)ので、Docker・CI の Node も **24.15.0 以上の 24 系**にする |
| `Dockerfile`・`nginx/default.conf` | `web` イメージの定義と Nginx 設定。中身は E 3.3・3.5(実装済み)。ビルドの段で設定ファイル・`tsconfig.test.json`・`tests/` も取り込む(`Dockerfile` の `COPY` で確認。`vue-tsc` がテストも検査するため。実装で確定。0030 の B-8。ユーザー確認ではない) |
| `vite.config.ts` | `base: '/admin/'`、`@vitejs/plugin-vue`、`vite-plugin-vuetify`(`styles.configFile`)、dev proxy(`/api` の転送先は、compose で起動した `web` の公開ポート(`http://127.0.0.1:<WEB_HOST_PORT>`)が既定で、dev 専用の環境変数で上書きできる。`api` に直接つながらない。E 3.4。FARC-P-19)、Vitest 設定。`process.env` を読むので `tsconfig.node.json` に `@types/node` と `"types": ["node"]` が要る。`build.target` は既定のまま |
| `vite.search.config.ts` | **v0.9(確定。SFE 3.2。未作成。前提タスク「土台」ST-3。A の HO-96)**: Search View 専用の Vite 設定。`root` は `src/search`(Search の `index.html` の置き場)、`base` は `/search/`、`build.outDir` は `dist-search`、開発サーバーのポートは 5174(Admin の 5173 と同時に起動できる)、`cacheDir` は Admin と分ける。`plugins`・`resolve.alias`・`server.proxy` は Admin と同じ値にし、Admin の `vite.config.ts` の値は変えない。Vitest の設定は持たない(Vitest は `vite.config.ts` の 1 つで Admin と Search の両方を実行する)。値と理由の詳細、`package.json` のスクリプト・Nginx・Dockerfile の変更は SFE 3.2〜3.6 |
| `tsconfig*.json` | `strict`。**`exactOptionalPropertyTypes` は有効にしない**(生成コードの型検査が通らない。確認 2026-11-26)。生成ディレクトリは型検査の対象に含める(除外するのは lint・format)。**v0.7(実装で確定)**: `tsconfig.json` は `tsconfig.app.json`・`tsconfig.test.json`・`tsconfig.node.json` を参照するだけ。`tsconfig.test.json` は `tsconfig.app.json` を拡張し、`types` に `vite/client` と `node` を足して `tests/**/*.ts`・`src/**/*.test.ts`・`src/**/*.d.ts` を検査する(`tsconfig.app.json` は `tests` と `*.test.ts` を除外し、`types` は `vite/client` だけ。`src/` はブラウザで動くため)。`typecheck` は 3 つに対して `vue-tsc --noEmit` を実行する(E 11.1) |
| `eslint.config.js`・`.prettierrc`・`.prettierignore` | 依存ルールは 6章。生成コード(`src/admin/api/generated/`)・`dist/`・`openapi/admin-v1.json`(API の出力をそのままコミットする。E 11.1)は lint・format の対象外。**v0.7(実装で確定。実装・code-reviewer の判断で、ユーザー確認ではない。E 11.1)**: 設計になかった規則を足した: 親ディレクトリへの相対 import(`../`)の禁止、`process`・`Buffer` の禁止、動的 `import()`・`import.meta.glob` の禁止(FMOD-P-17)、`@/admin/api/**` の深い import の禁止(R2)、素の `setTimeout`・`setInterval` の禁止(`window.` を付ける)、`vue/no-v-html` の `error` 化。どのゾーンにも属さないファイルは lint が失敗する。違反サンプルのテストは `tests/support/dependencyRules.test.ts`・`dependencyMatrix.test.ts`。**v0.8**: `tests/support/shared/` 専用のゾーン `tests-support-shared` を足し、tests の規則に admin への依存の禁止を加える(6章の注記「`tests/support/shared/` の依存の制限」。禁止の内容と専用ゾーンにすることは確定(Issue #62 のタスクの 0001)、ゾーン名は確定(2026-12-08 ユーザー回答)。実装済み(Issue #62 のタスクの 0004・0005)) |
| `openapi-ts.config.ts`・`openapi/admin-v1.json` | 生成設定と入力の OpenAPI(3.3。E 5.2) |
| `playwright.config.ts` | `baseURL` は **`http://localhost:15173/admin/`**(**v0.7(実装で確定。E 10.2)**: v0.6 までは 5173。手動確認・UI レビュー用の dev サーバー(5173)と衝突させないため、E2E 専用のポート 15173(`tests/support/shared/e2eServer.ts` の `E2E_PORT`・`E2E_BASE_URL`)にした)。`webServer` は `npm run dev -- --port 15173 --strictPort`・`reuseExistingServer: false`・`env` の `LORELEY_DEV_API_TARGET=http://127.0.0.1:1`(到達できない転送先。モックの漏れた `/api/` 要求を実 API に届かせない)。`globalSetup`(dev サーバーの暖機)・`timeout` 60 秒・`retries` は CI のときだけ 2 |
| `scripts/`・`.dockerignore`・`README.md` | **v0.7(実装で確定)**: `scripts/gen-api.sh`(OpenAPI の書き出し → `openapi-ts`。`gen:api`)、`scripts/gen-api-check.sh`(`gen:api:check`。一時ディレクトリへ生成して `openapi/` と生成ディレクトリを比べる。作業ツリーは変えない。E 11.2)。`.dockerignore` はビルドコンテキストから `node_modules`・`dist`・`README.md` などを除く。`README.md` は `apps/web` の使い方(本書・E の再掲ではない) |
| `src/main.ts` | `import 'vuetify/styles'` が**必須**(`vite-plugin-vuetify` はコンポーネント単位の CSS しか入れず、これが無いとリセット CSS・タイポグラフィ・ユーティリティが入らない。確認 2026-11-26。`styles.configFile` の変数もここに効く)。FARC-P-45。加えて **`configureApiClient()`(`@/admin/api`)を admin/app の起動より前に 1 回呼ぶ**(関数は冪等で、2 回目以降は何もしない。interceptor は二重に登録されない。3.3。E 5.3) |

---

## 3. モジュール詳細

### 3.1 `shared/theme`

| ファイル | 内容(正本) |
| --- | --- |
| `tokens.ts` | `theme.themes.light.colors`(DS 2.1 の色名と値。独自の色名 `*-container`・`on-*-container`・`focus`・`ink`・`line-strong` を含む。DS 3.1・3.4)・`variables`(`border-color`・`border-opacity`・`medium-emphasis-opacity`。DS 3.1) |
| `defaults.ts` | Vuetify の `defaults`(DS 3.2 の表) |
| `display.ts` | `display.mobileBreakpoint: 'md'`(DS 3.1・7。実機確認は FARC-U-14) |
| `icons.ts` | 使う `@mdi/js` のアイコンを**ここだけ**で名前付き import して再 export。`mdi-svg` の iconset 設定(DS 3.1。FMOD-P-23)。**v0.9**: Search 用のアイコンを足す(個別の名前は UI 仕様 `search-view-v0.1.md` の 11.1。未実施。ST-5。A の HO-96) |
| `settings.scss` | `vite-plugin-vuetify` の `styles.configFile`(DS 3.3)。`$body-font-family` など。`sass` が必須(2.4) |
| `global.css` | フォーカスリング・役割名のタイポグラフィのクラス(`text-page-title` など。DS 2.2・2.6)・`prefers-reduced-motion` |

`createVuetify` の組み立ては `admin/app/setupVuetify.ts`(`shared/theme` を読むだけ)。Search View も同じ 3 ファイルを読む。

### 3.2 `shared/ui`・`shared/api`・`shared/lib`(`shared/api` は FMOD-P-3・FMOD-P-34)

| モジュール | 内容 | 根拠 |
| --- | --- | --- |
| `StatusTag.vue`・`statusMaps.ts` | `kind`(`job`・`source`・`health`・`deletion`・`cluster` ほか)と `value` を受け、**1 つのマップ**から色・アイコン・形・文言を引く。未登録の値は中立+開発時に警告(OpenSearch の状態値は API が string で返すため、未知値はここで中立表示になる。3.5 の `clusterValues.ts`)。値の追加は行を足すだけ。**v0.9**: Search 用に `kind=document` を足す(DS v0.3 の 4.1。未実施。ST-5。A の HO-96) | DS 4.1 |
| `StateBlock.vue` | 空・エラー(データなし)・見つかりません・読み込み中(スケルトン)の共通ブロック。`role`・`aria-busy`・視覚的に隠した文言を持つ。**v0.9(2026-12-12。実施済み)**: 名前付きスロット `illustration` を持つ(既定の中身は今の枠とアイコン。Admin の見た目・振る舞いは変わらない)。Search が枠ごと差し替えて、キャラクターの画像を入れる(SFE v0.2 12.4。SFE-P-33。SFE 17 章の RF-19) | DS 4.5。E 6.2 |
| `PageAlert.vue` | 左帯つきのページ内・ダイアログ内アラート(`info`・`warning`・`error`。`role` を props で切替) | DS 4.7 |
| `FormField.vue`・`ErrorSummary.vue` | ラベル上・「必須」表示・ヘルプ・検証エラー(`aria-invalid`・`aria-describedby`)、エラー要約(件数つき・項目へのリンク) | DS 4.6 |
| `AppSnackbar.vue`・`useSnackbar.ts` | アプリで 1 つの `VSnackbar`(同時に 1 つ、新しい通知で置き換え)と、呼び出しの composable(モジュール内の `ref`。永続化なし) | DS 4.7。E 4.2・8章 |
| `TopProgress.vue` | カード上端の進行バー(再取得中) | DS 4.5 |
| `IdText.vue`・`TimeText.vue` | 識別子(等幅・折り返し可)、日時(`<time>`。ブラウザのローカル時刻) | DS 4.9 |
| `shared/api/apiError.ts` | `ApiError`(E 5.3 の概形。`kind` は `api`・`network`・`timeout`・`invalid_response`)、`isApiError`(型ガード)、A 5.2 のエラー本文(`{ error: { code, message, retryable, details? } }`)を読む `readErrorBody`(本文が JSON でこの形かを判定する)。**`invalid_response` は `status`(HTTP ステータス)を持つ**(Nginx 由来の 502・503・504・413 を診断で区別し、書き込みの結果不明を判定するため。FARC-P-43)。生成型・`fetch` に依存しない純粋な定義で、Search View も使える。**正規化(投げられた値 → `ApiError`)は `admin/api/errors/toApiError.ts`**(3.3。**v0.9**: パス値以外の汎用部分は `shared/api/normalizeFetchError.ts` へ移す。次の行) | E 5.3。A 5.2。FMOD-P-34 |
| `shared/api` の HTTP の汎用処理(**v0.9。未実施。前提タスク「土台」ST-5。A の HO-96**) | `admin/api` から移し、Admin と Search の両方が使う(振る舞いは変えない): `fetchWithTimeout.ts`(本文の受信完了までのタイムアウト・利用者の中断の伝搬・`content-length` の除去。タイムアウトの値はメソッドから値を返す関数で受け、Admin は 45 秒・90 秒を渡す)、`validateResponseBody`(空・オブジェクトでない 2xx の拒否)、`normalizeFetchError.ts`(`isAbortError`・`isTimeoutError` と、`toApiError` のうちパス値以外の正規化)、`responseShape.ts`(形の検査の関数 `findShapeProblem`・`ResponseShapeError`・型。EP ごとの表は各アプリに残す)。移した関数のテストは `src/shared/api/*.test.ts` へ移す。`shared/api` は既に `fetch` を使ってよい(R3)ので、規則の変更は要らない | SFE 12.1・12.3。確定(VG3-1) |
| `shared/lib/datetime.ts` | `YYYY-MM-DD HH:mm`(秒が要る箇所だけ `:ss`)で `Intl.DateTimeFormat` により整形(ブラウザのローカル時刻。日時ライブラリを足さない) | DS 4.9。E 5.9(FARC-P-24) |
| `shared/lib/number.ts` | 3 桁区切り・「—」の扱い | DS 4.9 |

### 3.3 `admin/api`(生成コード・クライアントの設定・エラー・パス値。FMOD-P-3・FMOD-P-4・FMOD-P-6・FMOD-P-34)

| ファイル | 内容 |
| --- | --- |
| `generated/` | Hey API の出力(型・SDK 関数・Query 用の `{fn}Options`・`{fn}QueryKey`・`{fn}Mutation`)。**`admin/api` の外から import しない**(R2)。置き場は 1 か所に固定し、再生成の差分をレビューする(FARC-P-6)。設定は下の「生成設定」 |
| `client.ts` | **`configureApiClient()`**(E 5.3): 生成クライアント(`client.gen.ts` の `client`)を **1 つだけ**使い、`client.setConfig` に**タイムアウト付き fetch**(下)と `parseAs: 'json'`・`responseValidator`(2xx の本文が空・JSON のオブジェクトでないときは成功にせず `invalid_response` にする)を渡し、**interceptor を 3 つ**登録する: `client.interceptors.request.use`(パス値の検証)・`client.interceptors.response.use`(**v0.7 追記**: 2xx 応答の形の検査。`validateSuccessResponse`。`responseShapes.ts` の表で検査し、204・205 は `invalid_response` にする)・`client.interceptors.error.use`(`toApiError`)。**`baseUrl` は設定しない**(生成物が spec の `servers[0].url` から `/api/admin/v1` を持つ。E 5.2。同一オリジンで認証情報・CORS の設定も要らない)。`main.ts` が 1 回呼ぶ。**冪等にする**(2 回目以降は何もしない。interceptor が二重に登録されない。承認済みの案(ゲート5。G5-3。2026-11-26)。**v0.7(実装で確定。`client.ts:148`)**: 設定済みかは、error interceptor に `toApiError` が登録済みか(`client.interceptors.error.exists(toApiError)`)で判定し、モジュール内の状態は持たない。3 つの interceptor は同じ関数の中で続けて登録する(0009 の 3 章))。**単体テストの setup**(`tests/support/setup.ts`)も同じ関数を呼ぶ(Playwright の E2E は実アプリが `main.ts` から呼ぶので、E2E の setup では呼ばない)。自動再送はしない(再試行は Query だけ)。通知は出さない |
| `pathParams.ts` | パス値の検証の純関数 `isValidPathId(value: unknown)`(下の「パス値の送信前検証」)。request interceptor と、画面側の事前のガードが共有する |
| `responseShapes.ts` | **2xx 応答の最小限の形の検査**(実装にあり、v0.3 までの本書に記載がなかった。確認 2026-12-03: 同ファイルの冒頭コメントと、`client.ts` が `メソッド 生成 SDK の url` をキーに表を引く実装)。生成型を信じると、プロキシの誤配信などで型と違う JSON が 2xx で届いたとき画面が実行時例外になる。そこで、画面の描画と成功判定に使う項目だけを検査し、満たさなければ `invalid_response`(`status` つき)にする。OpenAPI との整合は `responseShapes.contract.test.ts` が担保する。**v0.4: EP-15(キーは `POST /opensearch/request`)の項目を足した**(実装で確定: `status`・`content_type`・`body`・`truncated`。`content_type` は画面が使わないが、OpenAPI の項目に揃えて検査に含める。FMOD-U-14) |
| `index.ts` | **公開口**。(1) 生成型のうち使うもの(**スキーマ名の型**。下の「型の名前」)、(2) 生成の `{fn}Options`・`{fn}Mutation`(**そのまま再 export**。Options を包むラッパーは作らない。エラーの正規化は client の interceptor が行う)、(3) `configureApiClient`・`isValidPathId`、(4) `ApiError`・`isApiError`・`describeError` を再 export する。**SDK 関数(`listSources` など)・生成の `client`・`{fn}QueryKey` は再 export しない**(Query・mutation 経由だけ。key は `queries` の key factory。E 5.3。**v0.7 追記**: 実装の `index.ts` の冒頭コメントで確認)。`queries` と `tests` は `@/admin/api` だけを import する |
| `errors/toApiError.ts` | **error interceptor に登録する正規化関数**: interceptor が受け取った値(`unknown`。応答があれば応答も)→ `ApiError`(下の表)。投げられる値を常に `ApiError` にする(利用者側の中断 `AbortError` だけは除き、そのまま通す) |
| `errors/errorTable.ts` | **エラー変換表**(E 6.3 の表をデータにしたもの): `code`(と `lock_state` などの `details`)→ 表示先(項目別・ダイアログ内アラート・状態ブロック・成功扱い)・variant・再試行の可否・結果不明。Admin 固有 15 種+共通 6 種を網羅する(B 2.3。E 10.1 のテストの正。**v0.7**: 削除ジョブの再実行の 409 `delete_rerun_not_allowed` が加わって 14 → 15 種。`errorTable.ts` で確認)。**OpenAPI では `code` は string で列挙がない**(確認 2026-11-26。どの code が返るかは各 EP の `{Op}Errors` の説明文にしか出ない)ため、**手書きの表が正本**で、型生成からは作れない。OpenAPI の説明文と突き合わせる契約テストを 7 章に置く |
| `errors/describeError.ts` | `error`(**`unknown`** で受ける)と文脈(読み取り・書き込み・フォーム・ダイアログの種類)から、**`isApiError` で `ApiError` かを確認し、そうでなければ `invalid_response`(`status` なし)として扱い**(生成型の `ErrorResponse` を信用しない二重の備え。E 5.3)、`errorTable` と `kind` の規則を引いて**表示の記述**(`{ target, variant, retryable, outcomeUnknown, fieldErrors, diagnostic }`)を返す純関数。画面は結果を表示するだけで、`error.error.code` を直接読まない。`kind` の規則: 読み取りの `invalid_response`・`network` は「再試行」ボタンを出すエラーブロック(Query の自動再試行とは別。`retryable` の表示)、書き込みの `invalid_response`・`network`・`timeout` は結果不明(下) |

**v0.9(`shared/api` への移動。確定(VG3-1)。SFE 12.1・12.3。2026-12-12 に実施済み。前提タスク「土台」ST-5(A の HO-96))**: 上の表のうち、汎用の部分を `shared/api` へ移す(3.2)。`client.ts` のタイムアウト付き fetch(下の「タイムアウト付き fetch」。`client.ts:37-`)は `shared/api/fetchWithTimeout.ts` に、2xx の本文の検査(`validateResponseBody`。`client.ts:98-`)は `shared/api/` に、`errors/toApiError.ts` の `isAbortError`・`isTimeoutError` とパス値以外の正規化は `shared/api/normalizeFetchError.ts` に、`responseShapes.ts` の形の検査の関数は `shared/api/responseShape.ts` に移る。**Admin に残るもの**: `responseShapes.ts` の表(`RESPONSE_SHAPES`)、`pathParams.ts`、`errors/errorTable.ts`・`errors/describeError.ts`。`toApiError` は、`InvalidPathParamError`・`URIError` を先に判定してから共通の関数を呼ぶ形にする。**公開口(`@/admin/api`)・`configureApiClient()` の振る舞い・Admin の画面は変えない**(移した後に Admin の単体テスト・E2E が通ることで確かめる)。以下の本節の記述は、移動の前後で振る舞いが同じなので、そのまま読む。

**クライアントの設定の要点**(E 5.3。承認済みの案(ゲート3・4・5)):

- `throwOnError` はクライアントの既定(`false`)のまま。**生成された `queryFn`・`mutationFn` が内部で `throwOnError: true` を渡して失敗を例外にする**(確認 2026-11-26。0005)。SDK 関数を画面・composable から直接呼ばない。
- **EP-12・13・14 は query を付けない**(下の「EP-12・13・14 に query を付けない」)。

**実行時エラーの正規化(FMOD-P-34。FARC-P-44。正規化層を置くことは承認済みの案(ゲート4。2026-11-26)、`interceptors.error` に登録する方式は承認済みの案(ゲート5。2026-11-26)。E 5.3)**:

- **なぜ要るか**(確認 2026-11-26。作業記録 0005): TanStack Query の `error` の**型は `ErrorResponse | null` だが、実行時の値は型と食い違う**。404 などの JSON エラーはパース済みの `ErrorResponse` オブジェクト、**Nginx が返す HTML(502・503・504・413)は `string`**、**通信断は `TypeError`** で、`Error` インスタンスではない値が投げられる。`error` を `ErrorResponse` と信じて `.error.code` を読むと実行時に壊れる。
- **方針**: `client.interceptors.error.use(…)` に **`toApiError` を 1 つ登録**し、**投げられる値を常に `ApiError` にする**(利用者側の中断 `AbortError` を除く。interceptor が返した値がそのまま投げられる。E 5.3 が確認)。さらに、`queries` 以降は `error` を **`unknown` として扱い**、`isApiError(e: unknown)` で確認し、`ApiError` でなければ `invalid_response` として扱う(`describeError` の入口。二重の備え)。公開口の Options・Mutation を包むラッパー(14 EP(v0.2 当時の数。現在は 15 EP)を `try/catch` で包む案)は、`error` interceptor 1 つで足りるため採らない。**interceptor の引数の形・実機での挙動の確認は E の FARC-U-22(FMOD-U-12)に従う**。

| interceptor が受け取る値(E 5.3 の表に合わせた。2026-11-26 に E 5.3 が確認(作業記録 0005)し、**v0.7** で実装時の確認(0030 の U-22。下の注)を反映した) | 応答 | `ApiError` |
| --- | --- | --- |
| パース済みの JSON オブジェクトで、`readErrorBody` が A 5.2 の形(`error.code` が string)と判定(4xx・5xx) | あり | `kind='api'`(`status`・`code`・`retryable`・`details`・`outcomeUnknown`。`outcomeUnknown` は `details.outcome_unknown` から) |
| JSON だが `error.code` を持たない | あり | `kind='invalid_response'`(`status`) |
| `string`(Nginx の HTML(502・503・504・413 など)。空の本文は `''`) | あり | `kind='invalid_response'`(`status`) |
| `SyntaxError`(2xx で本文が JSON でない。誤配信の HTML など。`parseAs: 'json'` のため、`text/html` の本文も文字列では通らず `SyntaxError` になる) | あり(200) | `kind='invalid_response'`(`status` 200) |
| `SyntaxError`(2xx で本文が空、または JSON のオブジェクトでない(`null`・配列・文字列)。`responseValidator` が投げる。**v0.7 追記。実装で確定**) | あり(2xx) | `kind='invalid_response'`(`status` 2xx) |
| `ResponseShapeError`(204・205(Admin API は返さない)、または 2xx のオブジェクトが EP ごとの最小限の形を満たさない。response interceptor が投げる。**v0.7 追記。実装で確定**) | あり(2xx) | `kind='invalid_response'`(`status` 2xx。項目名・値は引き継がない) |
| `TypeError`(接続できない・切断) | なし | `kind='network'` |
| `TimeoutError`(クライアントのタイムアウト。下) | なし | `kind='timeout'` |
| `AbortError`(利用者側の中断。Query の破棄・キャンセル) | なし | **`ApiError` にせず、そのまま通す**(結果は使われない) |
| request interceptor の例外(パス値の検証の拒否。下) | なし | 合成した `kind='api'`・`status=400`・`code='invalid_request'`・`retryable=false`(`details` なし。読み取りでは E 6.2 の「見つかりません」と同じ扱い。書き込みでは `details` がない `invalid_request` として想定外。E 6.3) |

**v0.7(実装で確定。条件つき。0030 の U-22。E v0.6 の FARC-U-22 と同じ)**: この表の `error` interceptor が受ける値は、jsdom で全行、実 Chromium で主要 8 行を確認した。`AbortError` と `TimeoutError` は区別でき、時計で 45 秒進めて確認した(v0.6 までの「`TimeoutError`・`AbortError` の 2 行は設計で未確認」は解消)。**(5) 本文の受信の停止は実ブラウザで再現できず、jsdom の単体のみ**(0031 の 3 章 3)。

- **本文が JSON で `error.code` を持つか**で、Admin API(または `api` の共通のエラー)と、Nginx・プロキシの HTML を区別する(FARC-P-44)。上の表の 1 行目(`kind='api'`)と 2・3 行目(`invalid_response`)の分かれ目が、この判定。
- **HTTP ステータス**は、interceptor が応答を受け取れるときだけ取れる(上の「応答」列)。応答がなければ `invalid_response` に `status` を付けない(`ApiError` の概形は E 5.3)。
- **書き込み(EP-03〜08)の結果不明**(FARC-P-43): 書き込みの `invalid_response`(Nginx の 502・504 を含む。`api` が Crawler を呼んだ後かもしれない。`status` を問わず結果不明とする点は承認済みの案(ゲート5。G5-1。2026-11-26))・`network`・`timeout` は**結果不明**で、`describeError` は `outcomeUnknown=true` を返す。再試行を出さず、確認する導線を出す(起動系 EP-05・06・取消 EP-07・解放 EP-08。FARC-P-15)。**保存系(EP-03・04)は再送が安全な例外**を維持し、「もう一度保存」を出してよい。**読み取り**は、`network`・`retryable=true` の 5xx・`invalid_response`(502・503・504)に限り Query が 1 回だけ再試行し(**`timeout` は再試行しない**。E 5.4。3.4)、なお失敗すれば(`timeout` は最初から)エラーブロック。
- Nginx 由来の 413(1 MiB 超)は、`client_max_body_size` を `api` の上限より少し大きくして `api` の JSON の 400 を出させる(E 3.3)ので、通常は `invalid_response` にならない。Nginx の `error_page` で JSON は返さない(承認済みの案(ゲート4)。FARC-P-43)。

**タイムアウト付き fetch(E 5.3。承認済みの案(ゲート3)。FARC-U-16 は E v0.5 で解消済み(v0.7 で「仮値」の語を外した。値は変えていない。根拠は E 5.3))**: `configureApiClient()` が `setConfig({ fetch })` に渡す。**読み取り(GET)45 秒・書き込み 90 秒**(メソッドで切り替える。`api` の最悪の待ち時間より先に切らない値。根拠と Nginx との順序は E 5.3)。

- 自前の `AbortController` と `setTimeout` で中断する。呼び出し側の `signal`(Query が破棄したとき)の中断も内側の `AbortController` に伝える。時間切れは `TimeoutError` として投げて `timeout` に正規化し、利用者側の中断は `AbortError` のまま通す(上の表。両者を区別する)。
- **時間切れの対象は、ヘッダー受信までではなく本文の取得完了まで**(E 5.3。承認済みの案(PR #21 のレビュー指摘への対応。ユーザー指示 2026-11-26)): ヘッダー受信の時点でタイマーを止めない。呼び出し側の `signal` の中断も本文の取得完了まで伝える。実装方式は E の FARC-U-22 の (5)(実装時確認)。
- **`AbortSignal.any` は使わない**(対応下限の Safari 16.4 で使えない可能性があるため。推測。未確認。E の FARC-U-22)。
- 実機での確認(タイムアウトと Query のキャンセルの区別、`TypeError` の捕捉、`api` 側の最悪の合計との整合)は E の FARC-U-22 に従う(FMOD-U-12)。

**パス値の送信前検証(FMOD-P-4 の拡張。検証することは承認済みの案(ゲート4。2026-11-26)、request interceptor による実装はゲート5。E 5.3)**: **パスに入れる値すべて**(`source_id`・`job_id` に限らない)を **`admin/api` の層で保証**する。

- **理由**: 生成 SDK はパスの値を `encodeURIComponent` で変換する。`a%b?c#d` → `a%25b%3Fc%23d`、`a/b` → `a%2Fb`、日本語は正しくエンコードされる(確認 2026-11-26。作業記録 0005)。ところが **値全体が `.` なら `/jobs/`(一覧の EP)、`..` なら 1 階層上の URL、空文字なら `/jobs/` に化ける**(ブラウザの URL の正規化。`%2e%2e` は二重にエンコードされ回避にならない)。API は `job_id` の `.`・`..` を 404、`source_id` の `.`・`..` を 400 で拒否するが、SDK が URL を壊して**別の EP を叩く**ため、フロントで送信前に弾く。`undefined` はプレースホルダ(`%7Bjob_id%7D`)が残る。
- **規則**: `isValidPathId(value)` は、次の**どれかに当たる値を拒否**する: **文字列でない**、**空**、**値全体が `.` または `..` に等しい**、**制御文字(U+0000〜U+001F・U+007F)を 1 文字でも含む**。**`.` や `..` を一部に含むだけの値(`a.b`・`my.source`・`..a`・`a..`)は拒否しない**(正当な `source_id` がありうる。URL の正規化で化けるのは値全体が `.`・`..` のときだけ。導出)。それ以外(`%`・`?`・`#`・`/`・空白・日本語)は SDK のエンコードに任せ、API の判断(400・404)を E 6.2 の「見つかりません」で扱う(`source_id` は `[A-Za-z0-9._-]` で先頭は英数字なので、値全体が `.`・`..` なら API でも 400)。
- **二重の保証**: (1) **画面側**: `queries` の composable と `features` のページの composable は、route の `:sourceId`・`:jobId` などを `isValidPathId` で事前に判定し、不正なら**取得せず**(`enabled: false`)、`useViewState` に「見つかりません」(`notfound`)を渡す(FMOD-U-9 の案を引き継ぐ)。(2) **最終防衛**: `configureApiClient()` が登録する **request interceptor が `opts.path` のすべての値を検証**し、不正なら**送信せずに**専用の例外を投げる。この例外は error interceptor を通り、`toApiError` が上の表の**合成した `invalid_request`(400)**にする。mutation の対象 ID(API の応答から取る値を含む)もここを通る。request interceptor に渡る `opts.path` は元の値(`.` など)のまま(E 5.3 が確認)。
- `/` を含む ID は Admin API が 404 `not_found` を返す(B 2.12)ので、E 6.2 のとおり「見つかりません」の扱い。
- **`encodeURIComponent` で変換されない `!`・`'`・`(`・`)`・`*`**: URL のパスで有効な文字なので補わない(推測。`!`・`'`・`(`・`)`・`*` の Nginx 越しの保持は、実機で確認した記録がない。一方、`%2F`・`%2E` を含む実リクエストの保持は E の FARC-U-21 で実機確認済み(v0.7。`%2E` は保持され、`%2F` は API が `/` に復号して 404 `not_found`。Nginx は壊していない。E 12.4))。
- 契約テスト(7章): `job_id='a%b?c#d'` などを渡した**実際のリクエスト URL**(生成 SDK を通す)と、値全体が `.`・`..`・空・制御文字を含む値・文字列でない値が、**送信されずに合成の `invalid_request` になる**こと、`a.b`・`..a`・`a..` は**拒否されずそのまま送られる**ことを検証する。

**型の名前(承認済みの案(ゲート4))**: 生成物は、スキーマ名の型(`CancelJobResponse`・`ReleaseLockResponse`・`SourceSettings` など)と、EP 側の型(`{Op}Data`・`{Op}Responses`・`{Op}Errors`・`{Op}Response`)を出す。**スキーマ `CancelJobResponse`・`ReleaseLockResponse` と EP 側の `{Op}Response` が衝突し、EP 側が `CancelJobResponse2`・`ReleaseLockResponse2` という名前になる**(確認 2026-11-26)。そのため、**公開口は `{Op}Response2` を再 export せず、応答・本文の型は常にスキーマ名の型**(`SourceListResponse`・`JobDetailResponse`・`RegisterSourceBody`・`StartCrawlBody` など)を使う。`{Op}Data`・`{Op}Responses`・`{Op}Errors` は `admin/api` の中でだけ使う。

**生成設定(FARC-P-45。承認済みの案(ゲート4))**:

- `openapi-ts.config.ts`: 入力は `openapi/admin-v1.json`、出力は `src/admin/api/generated`、プラグインは `@hey-api/client-fetch`・`@hey-api/typescript`・`@hey-api/sdk`・`@tanstack/vue-query`。**`@tanstack/vue-query` は `infiniteQueryOptions: false`**(`page` を持つ EP-09・11 に `*InfiniteOptions` が自動生成され、中に `@ts-ignore`・`as any` を含むため。MVP は通常のページ送りで使わない)。
- 書き出しは `uv run python -m loreley_api.admin.openapi_export <出力>`(`openapi_export.py` の docstring は「リポジトリにコミットする」に修正済み。前提タスク A。v0.7)。OpenAPI JSON と生成コードを**コミットし**、CI が再生成して**差分がないこと**を検査する(FARC-P-6。生成が決定的なので成り立つ。E 11.2)。生成コードは lint・format の対象外(生成物は 4 スペース・クォート混在)。
- **生成クライアントの `servers` と `baseUrl`**: OpenAPI の `servers` は `[{url: '/api/admin/v1'}]` 固定で `paths` は相対。Hey API は `servers` から `baseUrl` を作り、`client.gen.ts` に入れる(確認 2026-11-26)。**手書きのコードは `baseUrl` を設定しない**(`servers` が変われば再生成で追従する。E 5.3)。単体テストで `client.getConfig().baseUrl` が `/api/admin/v1` であることを確認する(7.2。導出。setup で絶対 `baseUrl` に上書きするときは、上書き前の値で別に確認する。E 10.1)。
- Node 単体では相対の `baseUrl` で `new Request()` が失敗し、`{error: TypeError}` が黙って返る(確認 2026-11-26)。**jsdom 環境では解決されない**(**v0.7(実装で確定)**: E の FARC-U-9 の解消。7.1)ので、**テストの setup で `client.setConfig({ baseUrl: 'http://localhost/api/admin/v1' })` を呼んで絶対 URL に上書きしている**(`tests/support/setup.ts:19`。`client.ts` にテスト用の形は持たせない)。

**EP-12・13・14 に query を付けない(承認済みの案(ゲート4))**: EP-12(`getCluster`)・EP-13(`getDashboard`)・EP-14(`getMeta`)は query を一切受けず、**未知のクエリは 400 `unknown_field`**(B 8.1・8.2 は「エラーなし」とするが、実装は 400。確認 2026-11-26)。`getClusterOptions()`・`getDashboardOptions()`・`getMetaOptions()` は**引数なしで呼び**、cache-busting 用の `_=` なども足さない。URL にクエリが付かないことをテストで確認する(7.2)。

**生成コードの依存ルール上の扱い(6章への前提)**: 生成型・生成クライアント(`client`)を直接 import してよい層は `admin/api` だけ(`client.ts`・`index.ts` など `admin/api` の中の手書きのコード)。生成ディレクトリは lint の対象外なので、中の `fetch`・`@tanstack/vue-query` の import は R3・R4 の検査に掛からない(生成コードの実装。手書きのコードには適用する)。

### 3.4 `admin/queries`(FMOD-P-5。FARC-P-8・11・27 の置き場)

読み取りも書き込みも、**サーバーとのやりとりはすべてここ**に置く(画面・ダイアログは `queries` の composable だけを呼ぶ)。`queries` が使う `{fn}Options`・`{fn}Mutation` は、`@/admin/api`(公開口)が再 export する生成のもの。失敗は client の error interceptor が `ApiError` にして投げる(3.3)ので、`queries` に正規化の処理は要らない。

| ファイル | 内容 | EP(生成 SDK) |
| --- | --- | --- |
| `queryClient.ts` | `QueryClient` の既定値(E 5.4。`retry` 1(`network`・`retryable=true` の 5xx・**読み取りの `invalid_response`**(Nginx 由来の 502・503・504。FARC-P-43)に限る。`timeout` は再試行しない。判定は `error` を `unknown` として `isApiError` で確認して行う)・`retryDelay` 1 秒・`staleTime` 0・フォーカス・再接続での再取得なし・**マウント時は再取得**・mutation の再試行なし・グローバル通知なし) | — |
| `keys.ts` | **key factory**(E 5.4 の表。`['meta']`・`['dashboard']`・`['sources','list']`・`['sources','detail',sourceId]`・`['sources','edit',sourceId]`・`['jobs','list',params]`・`['jobs','detail',jobId]`・`['documents',sourceId,params]`・`['opensearch','cluster']`)。生成の `{fn}QueryKey` は使わず、`withKey` で生成 Options の key を上書きする(Hey API 0.x の key の形の変更に引きずられない) | — |
| `withKey.ts` | **`withKey(options, key)`**: 生成 Options の key を差し替えて返す 1 つのヘルパー。`{ ...{fn}Options(…), queryKey: keys.… }` をそのまま `useQuery` に渡すと**型検査が通らない**(TS2769。`staleTime` などの型が、生成された key の型に結びつくため。確認 2026-11-26。E 5.4)ので、**key の型を合わせるキャストをここ 1 か所に閉じ込める**(承認済みの案(ゲート5。2026-11-26)。E 5.4)。実行時は、生成された `queryFn` が `{fn}Options` の引数(クロージャ)から URL を作り、key から作らないので、key を差し替えても正しい URL へ送られる(E 5.4)。`@tanstack/vue-query` の型を import してよい(R4)。依存が重くなったときの代替(SDK 関数から独自の Options を組み立てる)は E の FARC-U-22 の (6)。 | — |
| `polling.ts` | `refetchInterval`: D1 の 30 秒(スイッチ連動)・J2 の関数(`queued`・`running` のときだけ 10 秒。E 5.5) | — |
| `params.ts` | 一覧の条件の型(`JobsSort` など。URL から正規化した型付きの条件で、key になる。E 5.4・5.6)。key factory(`keys.ts`)と取得の composable(`jobs.ts`・`documents.ts`)が共有する。**v0.7(実装で確定)**: v0.6 までの本書に記載がなかった | — |
| `placeholder.ts` | `placeholderData` の関数(**同じスコープの**ページ・並べ替えの変更だけ前回データを保持。E 5.6)。**`isPlaceholderData` が `true` の間は、行単位の更新操作(J1 の取消など)を無効にする**判定を、画面が使えるように返す(承認済みの案(PR #21 のレビュー指摘への対応。ユーザー指示 2026-11-26)) | — |
| `invalidation.ts` | **invalidate の表**(E 5.8)。操作 → prefix の配列を 1 か所に持ち、mutation が呼ぶ。**v0.7(追記。実装で確定。0030 の B-12。ユーザー確認ではない)**: 同じファイルに `useInvalidatingMutation`(`mutations/` の `createSource`・`updateSource`・`startCrawl`・`deleteSource`・`cancelJob`・`releaseLock` が使う共通の `useMutation` ラッパー。成功時に表で invalidate し、失敗でも成功扱い(取消の 409 `job_already_finished`)・結果不明・状態の食い違い(ロック・削除中・データソースの消失・取消できないジョブ・ジョブの消失)のときは取り直す。S4 の編集用クエリは成功・失敗とも対象外(`keepEditQueries`)。`sendOpensearchRequest` は使わない。下の行)を置く。**v0.7(追記。確定: ユーザー決定。実装タスクの 0022 の 1 章。0030 の B-15。0031 が根拠を確認)**: 404 `source_config_not_found` のとき、そのデータソース ID の、**いま表示していない(inactive な)** `['documents', id, …]`・`['sources','detail',id]`・`['sources','edit',id]` を破棄する `discardSourceQueries`(`invalidation.ts:68`)と、画面から呼ぶ `useDiscardSourceQueries`(`:80`。X1 の `useDocumentsPage` が使う。vue-query を使えるのは `queries/` だけ(R4)のため)。prefix は `keys.documents.ofSource(sourceId)`(`keys.ts:26`)。破棄の範囲(表示中は破棄しない。他のデータソース・`jobs`・`sources.list`・`meta` に触れない)は実装判断(0022 の 2 章) | — |
| `meta.ts` | `useMetaQuery`(`staleTime: Infinity`。FARC-P-25)、`useDashboardsUrl`・`useCronTimezone`(失敗は `null` と同じ) | EP-14(`getMeta`) |
| `dashboard.ts` | `useDashboardQuery(autoRefresh)` | EP-13(`getDashboard`) |
| `sources.ts` | `useSourcesListQuery`・`useSourceDetailQuery(id)`・`useSourceEditQuery(id)`(`gcTime: 0`・`staleTime: Infinity`。E 5.8。FARC-P-12)。**v0.7(実装で確定)**: `useFetchLatestSource()`(キャッシュを使わず EP-02 を取り直す関数を返す。結果は S2 と同じ key に入る。再試行しない。J2 の「削除を再実行」の実行直前の再確認が使う。3.8) | EP-01(`listSources`)・EP-02(`getSource`。詳細と編集は同じ EP で key が別) |
| `jobs.ts` | `useJobsListQuery(params)`・`useJobDetailQuery(id)`(ポーリング)。**v0.7(実装で確定)**: `useFetchLatestJob()`(キャッシュを使わず EP-10 を取り直す関数を返す。再試行しない。DLG-4 の実行直前の再確認が使う。3.8) | EP-09(`listJobs`)・EP-10(`getJob`) |
| `documents.ts` | `useDocumentsQuery(source, params)`(`source` 未選択は `enabled: false`) | EP-11(`listDocuments`) |
| `opensearch.ts` | `useOpenSearchClusterQuery`(**v0.4: 引数に `enabled` を足す**。クラスタ状態タブを一度でも表示したら `true` のまま。往復で再取得しない。E 5.5・8) | EP-12(`getCluster`) |
| `mutations/createSource.ts`・`updateSource.ts` | S3・S4 の保存 | EP-03(`registerSourceMutation`)・EP-04(`updateSourceMutation`) |
| `mutations/startCrawl.ts` | クロールの起動(DLG-1 と DLG-4 の再実行が**共有**) | EP-06(`startCrawlMutation`) |
| `mutations/deleteSource.ts` | ソース削除ジョブの起動(DLG-2 と削除の再実行が共有)。**v0.7(実装で確定)**: 削除の再実行は `query: { rerun_of: <失敗した削除ジョブの ID> }` を付けて呼ぶ(DLG-2 は付けない。mutation 自体は同じ。Admin API が条件を検証し、満たさなければ 409 `delete_rerun_not_allowed`。3.8) | EP-05(`startSourceDeleteMutation`) |
| `mutations/cancelJob.ts`・`releaseLock.ts` | 取消・ロック解放 | EP-07(`cancelJobMutation`)・EP-08(`releaseLockMutation`) |
| `mutations/sendOpensearchRequest.ts`(**v0.4。実装済み**) | `useSendOpensearchRequestMutation`: `useMutation` で EP-15 を呼ぶだけ。**invalidate なし**(`useInvalidatingMutation` を使わず、`invalidation.ts` の表・`WriteOperation` に加えない)。`retry: 0`・`gcTime: 0`。key を持たない(結果は `queries` に残さず、ページの composable の状態に置く。**MutationCache にも要求・応答を残さない**。E 5.8・FARC-P-53。PR #55 のレビュー指摘 I-1。2026-12-04。実装済み・単体テストあり)。呼ぶのはページの composable(`features`)。ファイル名は既存の `mutations/` の流儀(操作名)に合わせた(0002 は `opensearch.ts`)。実装は `useMutation({ ...sendOpensearchRequestMutation(), retry: 0, gcTime: 0 })` | EP-15(`sendOpensearchRequestMutation`。実装で確定) |

- 各 composable は `computed(() => withKey({fn}Options({ … }), keys.…))`(E 5.9)で生成された `{fn}Options` を包み、key を key factory で上書きする。引数は**型付きの条件**(URL から導いた `params`。3.5)。
- **EP-12・13・14 の composable は `getClusterOptions()`・`getDashboardOptions()`・`getMetaOptions()` を引数なしで呼ぶ**(query を渡さない。3.3)。`/meta` もクエリなし。**EP-15 も URL にクエリを付けない**(メソッド・パス・本文は JSON の本文。E 5.3)。
- ID を引数に取る composable(`useSourceDetailQuery`・`useSourceEditQuery`・`useJobDetailQuery`・`useDocumentsQuery`)は、`isValidPathId` が偽なら `enabled: false`(3.3)。
- `queries` は `vue-router`・UI・`admin/components` を import しない(URL を直接読まない。条件は引数で受ける)。
- mutation は「実行 → 成功時に `invalidation.ts` の表で invalidate」までを担い、**成功後の遷移・スナックバー・ダイアログの開閉は呼び出し側**(`dialogs`・`features`)が決める。
- Query の `error` は `unknown` として扱い、`isApiError` で確認してから使う(FARC-P-44。E 5.3)。生成型の `ErrorResponse` を信用して `error.error.code` を直接読まない。`queries` が `ApiError` に読み替えて持つことはしない(通常は error interceptor が既に `ApiError` にして投げている。`ApiError` でなければ `describeError` が `invalid_response` として扱う。3.3)。

### 3.5 定義表・共通ロジックの置き場(E 12.6 の引き継ぎ 5。FMOD-P-12・FMOD-P-13)

「対応を 1 つの表(データ)に持ち、画面で分岐を散らさない」(E 1.2)ための置き場を決める。

| 定義表・ロジック | 置き場 | 内容・規則 |
| --- | --- | --- |
| route 定義(`meta`) | `admin/router/routes.ts` | admin-view 4.2 の表をそのまま。`name` は `admin/lib/routeNames.ts` の定数 |
| `navGroups` | `admin/router/navGroups.ts` | DS 5.3 の定義表(`overview`・`operate`・`inspect`)。新しいグループは 1 行足す。**v0.7(実装で確定)**: `shell`(層 4)は `router`(層 6)を import できないため、`App.vue`(`app`)が `@/admin/router` から取り、`AppShell` → `SideNav` へ **props**(`navGroups`)で渡す。`shell/navItems.ts` の `buildNavGroups`・`navItemCurrent` が `meta.nav` の route と並べる(型は構造で受ける) |
| route 名の定数 | `admin/lib/routeNames.ts` | features が `routes.ts` を import せずに遷移できるようにする(循環を避ける。R8) |
| 外部リンクの定義表 | `admin/shell/externalLinks.ts` | route を持たない外部リンク項目(MVP は OpenSearch Dashboards 1 件)。**定義の項目は `id`・`label`(表示名)・`source`(URL の取得元。`dashboards` = `/meta` の `dashboards_url`)の 3 つ**で、`featureFlag` とアイコンの項目は持たない(**v0.7(実装で確定)**: v0.6 までは「アイコン・`featureFlag`」を持つとしていた。実装の `ExternalLinkDefinition` で確認。外部リンクの印(`mdiOpenInNew`)は `ExternalLinks.vue` が描く)。`ExternalLinks.vue` が描き、URL が `null`(EP-14 の失敗を含む)のときは領域ごと出さない。**外部リンクの側に `featureFlag` の評価はない**。route の `meta.featureFlag` の評価は `SideNav`(`shell/navItems.ts`)が行い、MVP は `isFeatureEnabled: () => false` の固定値(E 4.2・4.5。I-89。FMOD-P-29) |
| ロック状態の写像 | `admin/lib/lockStateView.ts` | `lock.state` 7 値+取得失敗 → S2 のロック状態カードの 6 種+取得失敗(E 5.10。FARC-P-34)。S2 の `LockStateCard`・J2 の `LockCard`・DLG-1 の拒否表示が共有する(features どうしを import しないため `lib`。FMOD-P-30) |
| `existing_job` の判定 | `admin/lib/existingJob.ts` | 409 `lock_held`・`lock_in_use` の `details.existing_job` から「ジョブを表示」(J2)へ導けるかの判定 `canLinkToJob`: **`status`・`job_type` が `null`、または既知の値でない(未知の文字列)ときは導かない**(EP-10 が 404 になりうる。FARC-P-35。承認済みの案(ゲート4。2026-11-26)で「または未知の値」を追加)。OpenAPI の型は列挙だが、実装は Crawler の文字列をそのまま通すため未知値がありうる(確認 2026-11-26)。既知の値の一覧は生成型の `JobStatus`・`JobType` から `satisfies` で型検査して持つ。DLG-1・DLG-4・DLG-5 が共有(`lib`) |
| `RouteMeta` の型 | `admin/router/meta.d.ts` | E 4.3 の概形(`title` は `string \| (route) => string`。I-83) |
| `dashboardComponents` | `features/dashboard/dashboardComponents.ts` | D1 の 8 コンポーネント(`id`・役割・必須/任意・導線。dashboard 3.2)。タイルはこの表から描く |
| `documentTabs` | `features/documents/documentTabs.ts` | 4 タブ。**URL の `id`(kebab)↔ API の `tab`(snake)**(I-85)・ラベル・列定義・並べ替え可能な列・既定の並び・注記・空状態の文・件数の取得(documents 5章)。**各定義が行の型とアダプタ(型ガード)を持つ**(下の「`documentTabs` の行型」) |
| URL ↔ API の対応(一覧の条件) | `features/{jobs,documents,opensearch}/*Params.ts` | 画面ごとの条件の定義(URL のキー・API のキー・既定値・正規化・`push`/`replace`)を、`composables/useListParams` に渡す。E 5.6 の対応表の実体。`jobsParams.ts` は `sort` を union(`'queued_at' \| '-queued_at'`。OpenAPI では素の string のため FE が型を持つ)、`status` を `JobStatus` と複合値 `active` の union で持つ |
| フォーム `field` 対応 | `features/sources/form/fieldMap.ts` | API の `details.errors[].field`(`ttl_days`・`ttl_seconds`・`ratio_threshold_percent`・`min_delete_count`・`schedule_cron`・`description`・`source_id`・`connector_config.root`・`connector_config.include_patterns[i]` …)→ 入力欄・行。**`ttl_days`・`ttl_seconds` の排他・必須の違反は `field` が両方とも `ttl_days` 固定**なので TTL 欄(モードによらず)に写す。**添字なしの配列エラー**(`connector_config.include_patterns`・`exclude_patterns` の 100 件超)は該当の一覧の下、**`connector_config` 自身のエラーは上部アラート**。表にない `field` も上部アラート(E 6.4)。**v0.10**: Web の項目(`connector_config.start_urls[i]`・`include_prefixes[i]`・`exclude_prefixes[i]`・`login_url_prefixes[i]` と添字なしの各一覧、`request_interval_seconds`・`max_pages`・`obey_robots`)→ Web の入力欄・行を足す(E 6.4。項目は Web Connector 設計書 3.1。案。CW-P-8)。**v0.11(実装で確定)**: 取得設定の `field` は、送った種別の表(`CONFIG_FIELDS`)で引く(`resolveFieldTarget(field, connectorType)`)。`obey_robots` は FS のスイッチ(`follow_symlinks`・`include_hidden`)と同じく表に入れず、上部アラート「想定外の応答です」+項目名にする(スイッチの値の型の違反は起きないため。`sources-v0.4.md` 2.3.4 の型の違反の行) |
| `unavailable` を引く関数 | `admin/lib/unavailable.ts` | 下の「`unavailable` の参照」 |
| 値があるはずの項目の表 | `admin/lib/expectedFields.ts` | 下の「`unavailable` の参照」の `expected`。**v0.10**: `extractFailedDocument`・`summaryPendingDocument` から `source_updated_at` を外す(値なしは「値がない」。CW-K-14。E 5.7・5.9)。**v0.11**: 実装済み(キーの欠落・型の違反を「読み取れません」にする判定は `features/documents/models/documentRows.ts` の `sourceUpdatedAtCell` が持つ。3.9 の X1) |
| OpenSearch の状態値 | `admin/lib/clusterValues.ts` | `cluster.status`・`indices[].status`・`shards[].role`・`shards[].state` は OpenAPI で素の string(列挙なし。確認 2026-11-26)。FE が union とガード(`toClusterStatus` など)を**ここ 1 か所**に定義し、**未知の値は中立表示**(`StatusTag` の未登録の扱い。`indexFilter` では未知の状態値は除外)。値の一覧は B 7.1・opensearch 画面仕様に従う |
| O1 のタブ定義(v0.4。案) | `admin/features/opensearch/opensearchTabs.ts` | `cluster`・`request` の `id` とラベル。追加は行を足すだけ。URL の `tab` に出る値は `request` だけ(既定の `cluster` は URL に出さない。E 5.6) |
| HTTP ステータスの区分(v0.4。実装で確定) | `admin/features/opensearch/models/responseStatus.ts`(`shared/ui` の `statusMaps` の `kind` は足さなかった。`StatusTone` を使う。FMOD-U-14) | 2xx・3xx・4xx・5xx・それ以外 → 色・アイコン・形・文言(画面仕様 `opensearch-v0.2.md` 2.5.1。DS 4.1 の「対応を 1 か所に」)。値の追加は行を足すだけ |
| 番兵の日時・期限 | `admin/lib/leaseExpiry.ts` | 下の「番兵の日時」 |
| 失敗理由・警告・削除結果のコードの日本語表記 | `features/jobs/catalogs/`(`failureReasons.ts`・`warningCatalog.ts`・`deletionStatus.ts`)。**v0.7(実装で確定)**: 失敗理由の**見出し**の対応は S2(`LastJobCard`)と J2 が共有するため `admin/lib/failureReasons.ts`(R8)に置き、`catalogs/failureReasons.ts` は J2 の「次の行動」(`FAILURE_ADVICE`)だけを持つ | jobs 2.5・2.7・2.9 の表。**未知のコードは一般的な文言**(B 5.2)。**`warnings[]` の要素は OpenAPI で `{[k: string]: unknown}`**(`code` が型に出ない)ため、`warningCatalog.ts` に型ガード(`typeof code === 'string'`)を持ち、満たさない要素は一般的な文言にする(承認済みの案(ゲート5。2026-11-26))。**v0.10**: `warningCatalog.ts` の `KNOWN_WARNINGS` に `secret_urls_excluded`(項目 `count`。Web のクロールで認証値を含みうるため範囲外にした URL の件数。記録は確定(CW-K-22)、コード名・項目は案(CW-P-42))を足し、見出し「認証値を含みうる URL を範囲外にしました(N 件)」と詳細文を返す(「(N 件)」は `count` が正の整数のときだけ。文言は `ui-design/admin/jobs-v0.3.md` 2.7 が正本。確定。JOB-P-1。E 5.7)。**v0.10(確定。JOB-P-2)**: `catalogs/failureReasons.ts` の `enumeration_failed` の次の行動(`text`・`withoutRerun`)を取得元の種類に依らない一般文にし、`link: 'source-edit'`(「設定を確認」)を足す。`warningCatalog.ts` の `enumerated_zero_after_nonzero` の詳細からも「共有のマウント」を外し、「取得元の設定とアクセスを確認してください。削除対象が最小件数以下の小さなデータソースでは、割合ルールで守られません。」にする(見出し・コード・前回のジョブへのリンクは変えない。`jobs-v0.3.md` 2.5。`file_system` の既存の文言の変更を含む。E 5.7)。**v0.11**: 上の v0.10 の 3 点は実装済み(`warningCatalog.ts` の `KNOWN_WARNINGS` の `secret_urls_excluded`、`catalogs/failureReasons.ts` の `enumeration_failed`、`enumerated_zero_after_nonzero` の詳細) |
| 画面の検証規則 | `admin/lib/validation/`(`rules.ts`・`patterns.ts`) | 項目 → 規則の表と純関数(E 7.1)。パターンの最大 100 件・1,024 バイトは仮値として 1 か所の定数(`limits.ts`)。**説明は、上限 `DESCRIPTION_MAX_CHARS`(1,000)を `limits.ts` に、`normalizeDescription`(前後の空白を除き、空は null)・`countDescriptionChars`(前後の空白を除いたコードポイント数)・`validateDescription`(上限だけ)を `rules.ts` に置く**(E 7.2。FMOD-P-36) |
| 単位変換・丸め | `admin/lib/units.ts` | 日 ↔ 秒の表示、しきい値の桁判定と丸め(E 7.3・7.7)。**小数桁の判定に `String(n)` を使わない**(極小値は指数表記になり桁数を誤る)。**`Number(n.toFixed(2)) !== n` なら小数第 3 位以下を持つ**とする(E 7.7。承認済みの案(ゲート5。2026-11-26))。**丸めに `toFixed(2)` をそのまま使わない**(2 進の誤差で `(2.675).toFixed(2)` は `'2.67'`、`(1.005).toFixed(2)` は `'1.00'` になる)ので、丸めは十進で行い、境界値(`2.675`・`1.005` など)を単体テストで確認する |
| 操作の出し分けの型 | `admin/lib/actions.ts` | `ActionSpec`(`id`・`label`・`visible`・`disabledReason`・`level`。**v0.7(実装で確認)**: アイコンの項目は持たない)。`PageActions` が描き、画面ごとの表(`sourceActions.ts`・`jobActions.ts`)が返す(DS 4.13) |

**`documentTabs` の行型(承認済みの案(ゲート4。2026-11-26)。X1)**: EP-11 の `items` は、判別子(`type` などの共通の識別キー)を持たない **4 つの型の `anyOf`**(`SkippedDocument`・`ExtractFailedDocument`・`OversizeDocument`・`SummaryPendingDocument`)で、生成型は 4 型の union になる(確認 2026-11-26)。そのため:

- `documentTabs` の各定義は、**そのタブの行の型**と**アダプタ**(応答の `items` をその行型の配列にする型ガード)を持つ。アダプタは、応答の `tab` が自分のタブであることと、各行が**他の 3 型にないキー**を持つことで判定する(`skipped` は `existence`、`extract_failed` は `last_seen_at`、`oversize` は `detected_by`、`summary_pending` は `indexed_at`。実 OpenAPI のスキーマで確認 2026-11-26)。判定に合わない行・タブは想定外の応答(診断つきのエラーブロック)として扱う(導出)。
- `DocumentsTable` は**タブごとの行型**を受ける(行型を総称にした部品。列定義 `columns` も行型ごと。型の付け方は実装時)。ページ(`DocumentsPage`)が `tab` で定義を選び、`rows`・`columns` を渡す。タブの追加(AF-29)は、定義(行型・アダプタ・列)を足すだけで済む。
- 行ごとの `unavailable`・`expectedFields` も行型ごとに引く(下の `expected`)。

**`unavailable` の参照(`admin/lib/unavailable.ts`。FMOD-P-14・FMOD-P-33)**:

- **行の `unavailable`(一覧の EP。EP-01・09・11。FMOD-P-33)**: `rowUnavailableReason(row, path)` は、各 `items[i]` の `unavailable`(常に存在)を**行内の相対パス**(EP-01: `last_crawl`・`last_crawl.stalled`・`last_completed_at`・`delete_job`・`delete_job.stalled`・`document_count`、EP-09: `stalled`、EP-11: `existence`)で引き、理由コードまたは `undefined` を返す。**取得できなかったか否かは、その行の `unavailable` のキーだけで判定する**(他の行の失敗に影響されない)。
- **最上位の `unavailable`**: `topUnavailableReason(response, path)` は、最上位の `unavailable` を応答の項目の**正式なパス**で引く。**対象の EP は EP-02・EP-10・EP-11 だけ**(承認済みの案(ゲート4。2026-11-26)。v0.1 は EP-12・13・14 も対象としていたが、実装・OpenAPI では `ClusterResponse`・`DashboardResponse`・`MetaResponse` に `unavailable` が**ない**。確認 2026-11-26): EP-02 は `index.document_count`・`lock`・`last_crawl.stalled` など、EP-10 は `stalled`・`lease_expires_at`・`latest_for_source`・`rerunnable`・`deletion.current` など、EP-11 は**行に属さない項目だけ**(`tab_counts.<タブ>`・`document_count`)。EP-01・09 の最上位は常に `{}` で引かない。
- **`unavailable` を持たない EP(EP-12・13・14)**: D1(EP-13)は `unavailable` を引かない(取得できないコンポーネントは `components[].state=undetermined` と `reason` で表す)。O1(EP-12)も引かない(部分失敗はなく、どれかの読み取りが失敗すれば全体が 503。B 7.1)。値の `null`(`indices[].status`・`document_count` など)は「—」で表示し、`cellState` は使わない。シェルの EP-14 も同様(失敗は `dashboards_url=null`・`cron_timezone=null` と同じ扱い)。
- 旧規則の `isRowUnavailable`(一覧でキーがあり行が `null` なら取得できません)は**廃止**した(行ごとに失敗を区別できるため。AAPI-P-42)。
- `cellState(unavailable, path, value, { expected })`: セルの表示状態を返す(E 5.9 の (a)・(b)。FMOD-P-31)。`unavailable` は**引く対象の 1 つの `unavailable` オブジェクト**で、呼び出しは薄い 2 つのラッパー `rowCell(row, path, value, opts)`(行の `unavailable`)と `topCell(response, path, value, opts)`(最上位)を通す。`value` があれば `value`。`null` でその `unavailable` にキーがあれば `unavailable`(「—」+「取得できません」)。キーがなく `null` のとき、`expected=true`(値があるはずの項目)なら `unreadable`(「—」+視覚的に隠した「読み取れません」)、`expected=false`(`started_at`・未実行の `last_crawl` など)なら `none`(「—」+「なし」。`last_crawl` は「未実行」)。`unavailable` の見える文言の有無は画面仕様に従う(表のセルは視覚的に隠した「取得できません」、S2 のカードは見える文言。E 5.9)。
- **`expected` の項目の表(`admin/lib/expectedFields.ts`。FMOD-P-31)**は、**EP・応答の型・行の型(EP-11 は `tab`)ごと**に持つ(承認済みの案(ゲート4。2026-11-26)): `JobBrief`(`status`・`job_type`・`trigger`・`queued_at`)、`registration`(件数・`partial`・`phase`)、**EP-01 の行(`status`。`status=null` は読めない値として扱う)**、**EP-02 の設定項目(`connector_type`・`status`・`updated_at` など。null 許容)**、**EP-11 の 4 つの行型**(下。**v0.10**: `ExtractFailedDocument`・`SummaryPendingDocument` の `source_updated_at` は B v0.7 6.1 が「なければ `null`」とした項目で、`expected` に含めない)。EP-11 の行は、B が null と書く項目以外も null になりうる: 実 OpenAPI では `SkippedDocument` の `existence`、`ExtractFailedDocument`・`SummaryPendingDocument` の `document_id` が非 null で、それ以外は null 許容(確認 2026-11-26)。**行型ごとのどの項目を「値があるはず」とするかは B 6 章の項目表と documents 6 章の列から導いて実装時に確定する**(FMOD-U-13)。
- 画面は `unavailable` を直接読まず、これらの関数だけを使う(行の関数と最上位の関数を取り違えないよう、一覧の行には `rowCell`、単一の応答・EP-11 の最上位には `topCell` を使う)。理由コードは画面では区別しない(E 6.2。`malformed` だけ S4 で扱いが違う)。パスの文字列は定数にまとめ、B の変更に追従する場所を 1 か所にする。

**番兵の日時・期限(`admin/lib/leaseExpiry.ts`。FMOD-P-15)**:

- 409 の `details.existing_job.lease_expires_at` は、Crawler が日時として読めないときだけ `0001-01-01T00:00:00.000Z` を返す(B 2.11・I-73)。`formatLeaseExpiry(value, { expired })` が番兵を判定し、**「期限切れ」の値**を返す(日時として整形しない)。
- **`stalled=true`(リース切れ)かつ `lease_expires_at=null`** のときは「**期限を確認できません(期限切れ)**」を返す(`expired: true` を渡す。承認済みの案(ゲート4。2026-11-26))。EP-10 の `lease_expires_at` は、ロック文書がない・ロックが別のジョブのもの・期限が読めないときも `null` になりうる(`stalled=true` の経路は実機で未検証=推測を含む。AAPI-U-9)。`expired: false` の `null` は「期限なし(実行待ち)」で別。`expired` は、J2 では `stalled=true`、S2 のロック状態カードでは `lock.state=lease_expired`(E 5.10)から呼び出し側が渡す。
- `lease_expires_at` を表示する箇所(DLG-1 の `lock_held`・DLG-5 の `lock_in_use`・S2 のロック状態カード・J2 の概要)は、すべて `formatLeaseExpiry` を通す。一般の日時整形は `shared/lib/datetime.ts`。S2 の `lock.job.lease_expires_at` は読めなければ `null` で、番兵は出ない(B 3.2。EP-02・10 の `lease_expires_at` も同じ)。

### 3.6 DS 共通コンポーネントの置き場(全件。FMOD-P-7)

規則: **DS 4 章に名前・仕様がある部品は、使う画面が 1 つでも `admin/components/`(または共有できるものは `shared/ui`)に置く**。画面固有の「組み合わせ」だけを `features` に置く。

| DS | 部品 | 置き場 | 使う画面 |
| --- | --- | --- | --- |
| 4.1 | `StatusTag`・状態のマップ | `shared/ui/StatusTag.vue`・`statusMaps.ts` | D1・S1・S2・J1・J2・O1 |
| 4.2 | ボタン(primary・tonal・outlined・text・danger・warning) | 部品なし。`shared/theme/defaults.ts` と色トークン(danger・warning は theme の色名) | 全画面 |
| 4.3 | データテーブル(`VDataTable`・`VDataTableServer`) | `admin/components/data-table/`(`AdminDataTable.vue`・`AdminDataTableServer.vue`・`RowActions.vue`・`columnPriority.ts`) | S1(client)・J1・X1(server) |
| 4.3 | 列の省略 | **J1 だけ**カード幅(コンテナクエリ・`ResizeObserver`。`admin/composables/useContainerWidth.ts`)で決める。**S1・X1 は viewport 基準**(`useDisplay`)のまま(DS 4.3 の区別)。画面ごとの列定義は `features/*/columns.ts` | J1(カード幅)・S1・X1(viewport) |
| 4.4 | `KeyValueList` | `admin/components/key-value-list/` | S2・J2 |
| 6.2 | `DetailCard`(カード。見出し `h2`+本文+末尾のリンク。**v0.7(実装で確認): v0.6 までの本表になかった**) | `admin/components/detail-card/DetailCard.vue` | S2(4 つのカード)・S3・S4(`SourceForm`)・J2(`JobDetailPage` と各カード)・O1(`OpenSearchRequestPanel`) |
| 4.5 | 空・エラー・読み込み・古いデータ | `shared/ui/StateBlock.vue`・`TopProgress.vue`・`PageAlert.vue`(stale)。状態の決定(Query の結果+`describeError` → `viewState`)は `features` の composable が `admin/composables/useViewState.ts` で行い、`templates` は `viewState` だけを受けて描く(E 4.4・6.2。FMOD-P-27) | 全画面 |
| 4.6 | フォーム項目・検証エラー・エラー要約 | `shared/ui/FormField.vue`・`ErrorSummary.vue` | S3・S4・DLG 入力確認 |
| 4.7 | アラート・スナックバー | `shared/ui/PageAlert.vue`・`AppSnackbar.vue`・`useSnackbar.ts` | 全画面 |
| 4.8 | 確認ダイアログ(通常・標準・警告つき・要入力確認) | `admin/components/confirm-dialog/`(`ConfirmDialog.vue`・`ConfirmCheck.vue`・`TypeToConfirm.vue`・`dialogLevel.ts`=最も重い指定の色の規則) | `dialogs/*` |
| 4.9 | 日時・数値・識別子 | `shared/ui/TimeText.vue`・`IdText.vue`・`shared/lib/{datetime,number}.ts` | 全画面 |
| 4.10 | `StatList`(件数ブロック) | `admin/components/stat-list/` | J2(登録結果)・O1(概況の小型版は `ClusterSummary` が使う) |
| 4.11 | `WarningList` | `admin/components/warning-list/` | J2 |
| 4.12 | `FilterBar` | `admin/components/filter-bar/` | J1・X1 |
| 4.13 | 操作の出し分け | `admin/lib/actions.ts`(型)・`admin/templates/PageActions.vue`(描画)・`features/*/*Actions.ts`(表) | S2・J2 ほか |
| 4.14 | `CountTabs` | `admin/components/count-tabs/` | X1。**v0.4: O1 のタブ(件数なし。見た目は件数の数字ボックスを除いたもの。画面仕様 1.2)にも使う(実装で確定): `count` を省略可にし(`countTabs.ts`)、無いときは数字ボックスを出さない。DS 4.14 のキーボードフォーカスでの自動選択・id・`aria-controls` を保つため、素の `VTabs` を別に置かなかった(FMOD-U-14 (3))**。web-ui-reviewer が、共通部品の既存の挙動として次を報告した(出典: 作業記録 0015。未修正。別タスクの候補。詳細は UI 仕様 `opensearch-v0.2.md` 9 章): 広い幅から狭い幅へリサイズ・回転するとタブ列に前後の矢印(`show-arrows`)が出る / キーボードでタブにフォーカスしたとき、フォーカスリングの上・左・下が切れて見える(親の `overflow` が原因と推測。未確認)。X1 でも同様の可能性があるが未確認 |
| 4.15 | `ShardMatrix`(+凡例・ページ送りバー・列見出し) | `admin/components/shard-matrix/`(`ShardMatrix.vue`・`ShardLegend.vue`・`ShardPager.vue`・`ShardChip.vue`・`columnsPerPage.ts`) | O1 |
| 4.15 | `ClusterSummary`(概況) | `admin/components/shard-matrix/ClusterSummary.vue` | O1 |
| 4.15 | `IndexFilter`(絞り込みフォーム) | `admin/components/shard-matrix/IndexFilter.vue`(`FilterBar` の変種。DS 4.12・4.15 と同じ位置づけ) | O1 |
| 4.16 | `SummaryBand`・`ComponentTile` | `admin/components/dashboard-parts/` | D1 |
| 4.17 | `AutoRefreshSwitch` | `admin/components/auto-refresh-switch/` | D1 |
| 4.18 | `PatternListInput` | `admin/components/form-parts/PatternListInput.vue` | S3・S4。**v0.10(確定。WU-P-3。U3 回答 3)**: 追加ボタン・空のときの文言、件数の上限、バイト数の表示の開始、初期の行数を**一覧ごとの props で渡せる**ようにする(Web の URL 一覧 4 つで使う。FS の既存の使い方は変えない。`ui-design/admin/sources-v0.4.md` 2.3.2・7 章)。**v0.11(実装で確定)**: 足した props は `addLabel`(追加ボタンの文言)・`byteNotice`(`{ max, threshold }`。1 行のバイト数の上限と表示の開始)・`required`(「必須」の印)・`placeholder`・`holdsUrls`(URL の一覧: フォーカスが外れたときに前後の空白を除き、前後の空白の注記を出さない。`inputmode="url"`)と、太字を含む説明のための `help` スロット。空のときの文言(`emptyText`)・件数の上限(`max`)は既存の props。**初期の行数は props にしない**(フォームの初期値で決める。`connectors/web.ts` の `emptyWebConfig` は `startUrls: ['']` で 1 行から始める)。省略時の値は FS の既存の見た目のまま |
| 4.19 | `SettingSwitch` | `admin/components/form-parts/SettingSwitch.vue` | S3・S4。**v0.10(確定。WU-P-5)**: **警告を出す側(オン/オフ)と状態文字**(Web の `obey_robots` は「オン(既定)」「オフ」で、オフのときに警告。既定で robots.txt に従うことは Web Connector 設計書の確定 CW-K-30、項目を置いて無効化できることは同書の案 CW-P-16)を props で指定できるようにする。警告は `aria-describedby` に含める(`sources-v0.4.md` 2.3.1・2.7)。**v0.11(実装で確定)**: 足した props は `warningValue`(警告を出す側の値。省略時は `true`=オンのときに警告。FS のまま)と `describesState`(状態の文字を `aria-describedby` に含める)。状態の文字の「(既定)」は既存の `defaultValue` で決める |
| 4.20 | `FormDisclosure` | `admin/components/form-parts/FormDisclosure.vue` | S3・S4。**v0.11(実装で確定)**: 見出し行の要約の末尾に、警告アイコン付きの強調(600・`on-warning-container`)で注意を出す `summaryWarning` を足した(Web の「robots.txt: 従わない」。`sources-v0.4.md` 2.3.3)。省略時は出さない |
| 5 | シェル(サイドバー・上部バー・パンくず・スキップリンク・外部リンク領域) | `admin/shell/` | 全画面 |
| 5.2 | パンくず | `admin/templates/PageBreadcrumbs.vue`(描画。`PageHeader` と同じ `templates` に置き、同層の import を避ける)・`admin/composables/useBreadcrumbs.ts`(項目の組み立て)・`shell/AppShell`(provide)・`templates/PageHeader`(inject) | 2 階層以上の全画面 |
| 6 | ページテンプレート 4 型・ページ見出し領域 | `admin/templates/`(`ListPage`・`DetailPage`・`FormPage`・`DashboardPage`・`PageHeader`) | 全画面 |
| (画面仕様) | 注記ブロック(アイコン+文。`role` なし) | `admin/components/note-block/` | X1(documents 4章) |

- DS に独立した節がない部品(`PageHeader`・注記ブロック・確認ダイアログの名前・`IndexFilter`・`ClusterSummary`)の命名は本書が決める(I-100〜103)。
- 部品の `data-testid` は、部品が**ルート要素に付ける `testid` の props**を持ち、画面側が DS 9 の名前を渡す(Vuetify の部品ごとに付く位置が違うため、付く位置は部品の中で固定する。DS 9)。命名そのものは DS 9・画面仕様に従い、本書は付ける場所を決める(FMOD-P-21)。

### 3.7 `admin/templates` と `admin/shell`(FMOD-P-8・FMOD-P-9)

| モジュール | 内容 |
| --- | --- |
| `ListPage`・`DetailPage`・`FormPage`・`DashboardPage` | DS 6 の 4 型の骨格。`PageHeader`+本文のスロット。**状態ブロックの出し分け**を持つ: 画面(`features` の composable)が `useViewState` で作る **`viewState`**(`loading`・`empty`・`error`・`notfound`・`stale`・`ready`+更新中・更新時刻・診断・再試行の可否。`admin/lib/viewState.ts` の型)を props で受け、E 6.2 の表で スケルトン・エラー・見つかりません・stale アラート・進行バーを描く。**`templates` は `error.code` を判定せず、Query・`admin/api` に依存しない**(R7。FMOD-P-27) |
| `PageHeader` | `h1`(`tabindex=-1`。遷移後のフォーカス先)、状態タグ、説明、`PageActions`。**パンくずは inject で受ける**(`admin/lib/injectionKeys.ts` の key)。描画は同じ `templates` の `PageBreadcrumbs.vue`(props の項目を描くだけ) |
| `PageActions` | `ActionSpec[]` を描く(主操作は 1 つ。出さない/無効+理由 `aria-describedby`。DS 4.13) |
| `shell/AppShell` | `VApp`+`SideNav`+`VMain`+(840px 未満のみ)`MobileAppBar`+`AppSnackbar`(DS 5.1)。`navGroups` を props で受けて `SideNav` に渡す(3.5) |
| `shell/SideNav` | `router.getRoutes()`(vue-router)の `meta.nav` を抽出して描く(抽出と並びは `shell/navItems.ts` の `buildNavGroups`。順は `navGroups`→`nav.order`)。**`navGroups` は props で受ける**(`admin/app` の `App.vue` が `@/admin/router` から取り、`AppShell` 経由で渡す。`shell` は `router` を import しない。3.5)。下部の**外部リンク領域**は `shell/ExternalLinks.vue` が `shell/externalLinks.ts` の定義表から描き、`useDashboardsUrl`(`queries/meta`)が `null`(EP-14 の失敗を含む)なら領域ごと出さない。**route の `meta.featureFlag` の評価はここだけ**(`isFeatureEnabled`。MVP は常に `false` を返す固定値で、`featureFlag` を持つ route は出さない(安全側。MVP には持つ route がない)。**v0.7**: 外部リンクの側に評価はない。E 4.2・4.5。I-89) |
| `shell/AppShell` のパンくず | `AppShell` が `composables/useBreadcrumbs`(`meta.parent` を辿り、現在の `params` を引き継いで親の URL を作る。E 4.2)で項目を作り、`provide` する。**理由**: `PageHeader`(`templates`、層 3)は `shell`(層 4)を import できないため、また各ページがパンくずを渡す繰り返しを避けるため(FMOD-P-28)。動的な `meta.title`(関数。I-83)の解決は FMOD-U-10 |

### 3.8 `admin/dialogs`(FMOD-P-10)

複数の画面から開く操作ダイアログは `features` の外(`dialogs`)に置く。`features` どうしを import しないため、S1・S2・J2 で共有するダイアログを 1 か所にまとめる。

| ダイアログ | 場所 | 開く画面(admin-view 4.1) | mutation(`queries/mutations`。生成の名前) | 水準(admin-view 6章) | `data-testid` |
| --- | --- | --- | --- | --- | --- |
| DLG-1 クロール起動 | `dialogs/crawl-start/` | S1・S2 | `startCrawl`(EP-06。`startCrawlMutation`) | 要確認(標準/警告つき) | `dlg-crawl-start` |
| DLG-2 データソース削除 | `dialogs/source-delete/SourceDeleteDialog.vue` | S1・S2 | `deleteSource`(EP-05。`startSourceDeleteMutation`) | 要入力確認 | `dlg-source-delete` |
| 削除の再実行 | `dialogs/source-delete/SourceDeleteRerunDialog.vue` | S1・S2・J2 | `deleteSource`(EP-05。**`query: { rerun_of: <失敗した削除ジョブの ID> }` を付ける**。下の「削除の再実行」) | 要確認・標準 | `dlg-source-delete-rerun` |
| DLG-3 取消 | `dialogs/job-cancel/` | J1・J2 | `cancelJob`(EP-07。`cancelJobMutation`) | 要確認・標準 | `dlg-job-cancel` |
| DLG-4 再実行 | `dialogs/job-rerun/` | J2 | `startCrawl`(EP-06。J2 の `source_id`・`force_delete`・`rewrite_mode` を渡す。下の null の扱い) | 指定による | `dlg-job-rerun` |
| DLG-5 ロック解放 | `dialogs/lock-release/`(S2 の孤児ロック版と J2 のリース切れ版を `variant` で切替) | S2・J2 | `releaseLock`(EP-08。`releaseLockMutation`) | 要確認・警告つき | `dlg-lock-release` |

- 共通の状態機械は `dialogs/useOperationDialog.ts`: 開閉・実行中(二重送信防止・入力の無効化)・失敗(`describeError` の結果を**ダイアログ内アラート**に。消えない)・成功(閉じる+`useSnackbar`+呼び出し側の `onSuccess`)。E 7.4・6.3 の流れの実装。**v0.7(実装で確定)**: オプションは `operation`・`execute`・`precheck`(実行直前の再確認。送らないと決めたら `execute` を呼ばず、理由を `blocked` に残す)・`holdOpen`(true なら成功の応答でも閉じず、結果を `heldResult` に残す。DLG-5 の `released=false`)・`successNotice`・`onSuccess`・`onAlreadyDone`(取消の 409 `job_already_finished` のように成功扱いになる失敗。閉じてから呼ぶ)。返す値は `isOpen`・`isPending`・`error`・`blocked`・`heldResult`・`open`・`close`・`onUpdateOpen`・`run`。**実行中は `close()` を無視する**(失敗のアラートを見逃さない・二重送信の途中で状態を失わない)。
- 拒否・失敗の組み立て(`lock_held` の variant・既存ジョブ・「指定は反映されていない」・`lock_state` による warning/error、結果不明)は `dialogs/crawl-start/refusal.ts` など、ダイアログごとの純関数にする(admin-view 7.7。E 6.3・FARC-P-35)。**v0.7(実装で確定)**: 共通の型と組み立ては `dialogs/operationFailure.ts`(`OperationFailure`)、描画は `dialogs/OperationFailureAlert.vue`(失敗を消えない `role="alert"` で出し、表示されたらフォーカスを移す)。ロック状態の写像は `admin/lib/lockStateView.ts` を共有する。**`existing_job` の `status`(または `job_type`)が `null` または未知の値のとき「ジョブを表示」を出さず、S2 のロック状態カードへ導く**(`admin/lib/existingJob.ts` の `canLinkToJob`。I-88。E 6.3)。
- **DLG-4 の `force_delete`・`rewrite_mode` が null のとき(FARC-P-46。承認済みの案(ゲート4。2026-11-26))**: J2 の応答(EP-10)の `force_delete`・`rewrite_mode` は `boolean | null` だが、EP-06 の本文は null を受けず(400 `invalid_request`。`StartCrawlBody` は非 null の真偽値)、破壊的な指定(`force_delete=true`)を推測で付けてはならない。そこで **null は「指定なし(false)」として送り**、DLG-4 には**読み取り専用で「記録なし(なしとして実行)」と表示**する。値があるときは従来どおり、J2 の値を読み取り専用で提示してそのまま渡す(`requested` と同じ値が `options_applied` で返る)。
- **DLG-5 の `released=false`(J-E6。承認済みの案(ゲート4。2026-11-26))**: EP-08 は、ロック文書がない `stalled` のジョブでは 200 で `released=false`・`failed_job_id=null` を返し、ジョブは `running` のまま残る(実機未検証=推測を含む)。`released=false` のときは**成功のスナックバーを出さない**。**ダイアログは閉じず**、内側に **info アラート**「解放するロックがありませんでした」を出して実行ボタンを「閉じる」に置き換え、状態を確認できるよう `['sources']`・`['jobs']` を invalidate する(E 6.3。表示は導出で、文言は画面仕様に委ねて HO)。再送で `released=false` になりうる(B 9.2.3)ことと同じ扱い。
- **ダイアログの開き方と成功後の動作(v0.7(実装で確定)。v0.6 までは「対象と成功時の動作を props・イベントで受ける(遷移は呼び出し側)」と書いていた)**: 各ダイアログは `defineExpose({ open })` で `open(対象)` を公開し、**呼び出し側(ページ)が `ref` 経由で `open` を呼んで対象を渡す**(対象は props では受けない。DLG-1 は `open(sourceId)`、DLG-2 は `open({ sourceId, documentCount })`、DLG-3 は `open({ jobId, sourceId, status })`、DLG-4 は `open({ jobId, sourceId, forceDelete, rewriteMode })`、DLG-5 は `open({ sourceId, variant, job })`、削除の再実行は `open({ sourceId, jobId }, fetchLatestSource?)`)。**props を取るのは DLG-4 の `fetchLatestJob`(`queries/jobs.ts` の `useFetchLatestJob`)だけ**。成功後のスナックバーと遷移は**ダイアログの中**で行い(`successNotice` の「ジョブを表示」が `router.push` で J2 へ。DLG-4 の成功は `onSuccess` で新しいジョブの J2 へ。#32)、親へ出すイベントは `reload`(画面の再読み込み)だけ。
- 書き込みの結果不明(`invalid_response`・`network`・`timeout`・`crawler_response_lost`)は、`describeError` の `outcomeUnknown` で、再試行を出さず確認の導線(J1・S2・J2)を出す(3.3。FARC-P-43)。
- **削除の再実行(HO-70。v0.7(実装で確定。出典: 実装・B v0.4 の 3.5。EP-05 の `rerun_of` は実装済み))**: `SourceDeleteRerunDialog` は DLG-2 と同じ EP-05(`useDeleteSourceMutation`)に `query: { rerun_of: <失敗した削除ジョブの ID> }` を付けて呼ぶ。Admin API は、データソースが削除中・最新の削除ジョブが指定と一致・そのジョブが失敗、のすべてを満たすときだけ受け付け、満たさなければ 409 `delete_rerun_not_allowed` を返す。画面側の判定は純関数 `admin/lib/deleteRerun.ts` の `isFailedDeleteJobOfSource(source, jobId)`(`status=deleting` かつ `delete_job` がこのジョブで失敗)に 1 か所にまとめ、(1) **J2 の出し分け**(`useJobDetailPage`。現在のデータソースを EP-02 で取り、`DeleteRerunCheck` を `jobActions.ts` に渡す。3.9)と、(2) **J2 から開いたときの実行直前の再確認**(`precheck`。`useFetchLatestSource` で EP-02 をキャッシュを使わず取り直し、満たさなければ送らず「状態が変わっています」を出す。取得に失敗したときは、404 なら「削除済み」、それ以外は「確認できないので送らない」)が使う。S1・S2 は現在の状態を表示している画面なので再確認を足さず、サーバーの 409 に任せる。409 `delete_rerun_not_allowed` の表示は `source-delete/refusal.ts` の `deleteRerunFailure`(「削除を受け付けられませんでした: 状態が変わっています」。「削除は実行されていません」。次の行動は「再読み込み」)。**「再読み込み」は `reload` を出すだけで、ダイアログは閉じない**(現状の挙動の記録で、設計上の決定ではない)。

### 3.9 `admin/features`

**v0.7(追記)**: 本節の表は、補助ファイルを網羅しない(実体は `find apps/web/src/admin/features -type f`)。v0.7 は、S2 の更新・S4 の編集・S1 の最終クロール列など、v0.7 の説明に必要な sources の補助ファイルだけを足した。documents・jobs の補助ファイル(`documentsLayout.ts`・`catalogs/skipReasons.ts`・`models/*`・`OptionTags.vue` など)と、`sources/form/fieldIds.ts` は記載していない(「記録なし」ではなく、実装にあるが本書に追記していない)。

各 feature は同じ形(FMOD-P-11):

```text
features/<名前>/
  pages/         ルートに対応するページ(*Page.vue)。ページ = テンプレート+画面の composable の結果を部品に渡す
  components/    その画面だけの部品(DS 4章の部品の組み合わせ)
  composables/   画面の composable(use<Screen>Page.ts)。queries・URL の条件・状態の決定を束ねる
  models/        純粋なロジック(表示用の変換、フォームモデル、絞り込み、並べ替え)
  *.ts           定義表(3.5)・画面ごとの操作表(*Actions.ts)・条件の定義(*Params.ts)
```

#### D1 `features/dashboard/`

| 要素 | 内容 |
| --- | --- |
| `pages/DashboardPage.vue` | `DashboardPage` テンプレート+`SummaryBand`+タイル+「この表示について」。`AutoRefreshSwitch`・手動の「更新」 |
| `composables/useDashboardPage.ts` | `useDashboardQuery(autoRefresh)`・自動更新スイッチの状態(`ref`。永続化なし)・最終取得成功日時=`dataUpdatedAt` |
| `models/dashboardViewModel.ts` | **取得失敗時の降格**(純関数): `isRefetchError` のとき、前回「正常」「異常」のタイルを判定不能にし「前回の状態」を添える。未設定は維持(dashboard 4.3。E 5.7)。概況の件数・優先順位(3.4)も算出 |
| `dashboardComponents.ts` | 8 コンポーネントの定義表(3.5) |

- D1 は EP-14 を直接使わない(Dashboards のリンクはシェル。I-104 は解消済み)。
- **D1 は `unavailable` を引かない**(EP-13 の応答に `unavailable` がない。3.5)。取得できないコンポーネントは `components[].state=undetermined` で表す。
- `web` タイルの判定は API が行い(`web` への HTTP 確認。実装済み。v0.7 で「前提タスク B+C の完了後は」から訂正)、FE は `state`・`reason` を表示するだけで変更がない。

#### S1〜S4 `features/sources/`

| 要素 | 内容 |
| --- | --- |
| `pages/SourcesListPage.vue`(S1) | `ListPage`+`SourcesTable`。主操作「データソースを登録」。行の操作から `dialogs`(DLG-1・DLG-2・削除の再実行)を開く |
| `pages/SourceDetailPage.vue`(S2) | `DetailPage`+4 つのカード(`SourceSettingsCard`・`LockStateCard`(`lockStateView` の写像。E 5.10)・`LastJobCard`・`IndexCard`)。操作は `sourceActions.ts` の表。**`status=null`(EP-02 も null 許容)のときは S1 と同じく「削除中」の判定をせず、クロール起動・編集・削除などの操作を出さない**(E 5.7。承認済みの案(ゲート5。2026-11-26))。**ただし、ロック状態カードの「ロックを解放…」は `status` に依存せず、ロック状態だけで出す**(`sourceActions.ts` の `canReleaseLock`。`status=null`・削除中でも出る。EP-08 は設定がなくても解放できる。**v0.7(ユーザー決定 2026-11-29。実装タスクの 0011 の 6 章・0012。0030 の B-35。E v0.6 の IN-09)**: v0.6 までは「操作をすべて出さない」とだけ書き、この入口を区別していなかった)。**v0.7(E 5.4・5.7)**: 見出しの右(操作ボタン群の先頭)に「最終更新 日時+更新」の `SourceRefreshControl` を置く(`DetailPage` の `actions-lead` スロット。下の `components/`・`composables/`)。**置くこと・案 A(見出しの右・操作ボタン群の先頭・押下の成功時だけ `role="status"`)は確定**(ユーザー決定 2026-11-29・2026-12-01。実装タスクの 0014 の 4 章 3・0026 の 3 章。0030 の B-43。0031 が確認)。ボタンの形・通知の細部は実装で確定 |
| `pages/SourceCreatePage.vue`(S3)・`SourceEditPage.vue`(S4) | `FormPage`+`SourceForm`(**共有**)。S4 は現在値を取得できなければフォームを出さない。**S4 は `SourceEditPage` を `sourceId` で `:key` し、編集対象の ID が変わったら再マウントして、フォームの値・検証エラー・サーバーエラー・送信状態を作り直す**(E 5.8。承認済みの案(PR #21 のレビュー指摘への対応。ユーザー指示 2026-11-26)) |
| `components/` | `SourcesTable.vue`(S1。クライアント側のページ・並べ替え。`AdminDataTable`)・`SourceRowActions.vue`・`SourceSettingsCard.vue`(S2 の設定値カード。**説明は Vue の補間だけで描き、`white-space: pre-wrap` で改行を保つ。`v-html` を使わない**)・`LockStateCard.vue`・`LastJobCard.vue`・`IndexCard.vue`・`SourceForm.vue`(基本カードに説明の複数行入力欄と、前後の空白を除いたコードポイント数のカウンタ。カウンタと読めないときの注意は `FormField` の `#help` スロットに入れる。**v0.7(実装で確定): しきい値の丸めの注意(`roundedNoticeText`)も、`SourceFormAlerts` ではなく、しきい値の欄の `#help` に出す**)・`SourceFormAlerts.vue`(フォーム上部のアラート: S4 の反映の注意・削除中・読めない項目・保存の失敗(想定外の応答・接続エラー・結果不明の「確認」と「もう一度保存」)。**v0.7**: 「もう一度保存」は、保存中は `isSubmitting` で押せず、入力が直前に送った内容と違う間は `resendDisabled`(`!form.canResend`。`SourceForm.vue:180`・`useSourceForm.ts:203`)で押せない(画面と違う内容を再送しない。通常の保存ボタンで送る)。**ユーザーのレビュー指摘(PR #29 Important-2)への対応。解決策の細部はユーザー決定ではない**(0030 の B-41。実装タスクの 0015 の 1 章。「すべて妥当と判断し対応した」で、推奨案・ユーザーが選んだ旨の記録はない。0031 は B-41 全体を確認済みとする。E 6.5)。**説明が読めないときは「(対象: …)」の一覧に入れず、別の段落で警告する**。項目別のエラーはここに出さない)・**`SourceRefreshControl.vue`(v0.7。S2 の見出しの右の「最終更新 日時」+「更新」。日時は S2 の詳細を最後に取得できた時刻で、再取得に失敗している間は「最終更新(成功)」にする。「更新」は取得中も無効にせず、文言・スピナーも変えない(進行は上端の進行バー)。日時に `aria-live` は付けず、押した結果「データソース詳細を更新しました」だけを常設の `role="status"` に出す)**・**`LastCrawlCell.vue`(v0.7。S1 の「最終クロール」列のセル)**・**`SourceEditView.vue`(v0.7。S4 の本体。`SourceEditPage` が `sourceId` で `:key` して置く)**。**v0.11(実装で確定。Web Connector)**: 「取得設定」のカードの中身は、種別ごとの部品 **`FileSystemConfigFields.vue`**(FS の 5 項目。`SourceForm.vue` から移した)と **`WebConfigFields.vue`**(Web の 7 項目・常時の短い注意・「詳細な取得設定」)を、`SourceForm.vue` が選択中の種別で差し替える(`CONFIG_FIELD_COMPONENTS`)。種別のセレクトは `v-select`(`sources-v0.5.md` 2.3)。`WebConfigFields.vue` が使う部品: **`WebScopeHelp.vue`**(「範囲の決まり方と例」の `<details>` と例の表)・**`WebOperationNotes.vue`**(「運用上の注意(登録前に確認)」の `<details>`)・**`HelpText.vue`**(一部を太字にする説明文。`connectors/web.ts` の `HelpSegment` を描く)。文言は `form/connectors/webHelp.ts`・`web.ts` が持ち、部品は描くだけ。`SourceFormAlerts.vue` は S4 の「起点や範囲の変更は、登録済みの文書に影響します」の注意(`source-form-web-change-warning`)を、`showsScopeChangeWarning`(`useSourceForm` の `affectsRegisteredDocuments`)が真で削除中でないときに出す |
| `composables/` | `useSourcesListPage`(EP-01・EP-14。表の行モデル)、`useSourceDetailPage`(EP-02・EP-14。**v0.7(実装で確定)**: 「更新」のための `refresh`(`refetch({ cancelRefetch: false })`。取得中の二重取得を避ける)・`refreshView`(最終更新の時刻・`isStale`)・`refreshAnnouncement`(押した結果の通知文)も返す)、`useSourceForm`(下)、`useSourceEditPage`(**v0.7**。S4 の編集用の取得(EP-02)・画面の状態・フォームの初期値)、`useCronTimezone.ts`(**v0.7**。cron の適用タイムゾーンの状態。EP-14。ファイル名と違い、export は `useCronTimezoneState`(`useMetaQuery` を使い、`isLoading`・`timezone` を返す)。`queries/meta.ts` の `useCronTimezone`(`cron_timezone` の値だけを返す)とは別の関数。実装で確認) |
| `models/settingsView.ts` | S2 の設定値カードの行の表示モデル(保存値が読めない項目は「—」+読めない旨)。v0.2 の本文には項目がなかったが、実装にはある。**説明の行は、種別と取得元のパスの間**に置き、値の種類 `multiline`(改行を保って折り返す)で返す。保存値のキーなし・null・空白だけは補助色の「未設定」(読めないのではない)、`unavailable.description=malformed` は「—」。**v0.10(確定。WU-P-10・U3 回答 3・5)**: 取得設定の行は `connector_type` ごとの項目定義(3.9 の `connectors/`)から作り、`web` は Web の行を並べる(v0.10 の時点では `file_system` の 5 項目を固定で並べ、種別の表示名も `file_system` だけを持っていた)。`connectorTypeLabel` に `web` →「Web サイト」を足す。行の並び・「自動」の見せ方・robots.txt がオフのときの強調は `ui-design/admin/sources-v0.4.md` 1.4 に従う。**v0.11(実装で確定)**: 取得設定の行は種別ごとの関数の表(`file_system`・`web`)から作る。保存値の項目の読み取り(`readStartUrls`・`readPrefixes`・`readRequestIntervalSeconds`・`readMaxPages`・`readObeyRobots`)は `connectors/web.ts` のものを S4 と共有する。必須の `start_urls` を除き、キーがない項目は既定として読む(`start_urls` はキーがなければ読めない値)。型が違う・範囲外は読めない値にする。種別の表示名は `connectors/registry.ts` の `CONNECTORS[…].typeLabel` から引き、**未知の種別は種別の文字列をそのまま出し、取得設定の行は `file_system` の行で出す** |
| `models/lastCrawl.ts`(**v0.7**) | 「最終クロール」の表示モデル(S1 の列・S2 の見出しと「直近のジョブ」。`rowCell`・`topCell` で引いた `last_crawl` のセルを受ける) |
| `models/sourceRow.ts` | 一覧の行の表示用変換(`last_crawl` と `delete_job` からタグ・補足文。行の `unavailable` を `rowCell` で引く。source-a の未実行と source-b の読み取り失敗を区別する)。**`status=null`(保存値が読めない。EP-01 の `status`・`connector_type` は null 許容。確認 2026-11-26)の行は「削除中」と判定せず**、状態は「—」+視覚的に隠した「読み取れません」にする(FARC-P-36)。**`last_completed_at`・`connector_type` は S1 では使わない**(使う画面仕様がない。要件にない追加をしない。B 1.4 が S1 の項目とする点は AF-U-9 が未決。承認済みの案(ゲート5。2026-11-26))。**v0.7(実装で確定。HO-70)**: 行モデルは `deleteJobId`(「削除を再実行」が `rerun_of` で送る削除ジョブの ID。取得できない行・削除ジョブがない行は `null`)も持つ(3.8) |
| `sourceActions.ts` | 状態 → 操作の表(DS 4.13・sources 1.8): 削除中は起動・編集・削除を出さない、削除ジョブが失敗なら「削除を再実行」。**v0.7(実装で確定): 「ロックを解放…」はこの表に含めない**(入口はロック状態カードで、可否は `canReleaseLock(lockView)` がロック状態だけで決め、`status` に依存しない。IN-09)。**`status=null` の行(S2 も同じ)は、「削除中」の判定をせず、この表の操作(クロール起動・編集・削除など)を出さない**(状態が読めないため。ジョブ記録の `status=null` と同じ扱い。承認済みの案(ゲート4。2026-11-26)。EP-02 の `status` も null 許容なので S2 も S1 と同じ扱いにする(E 5.7。S2 の扱いは承認済みの案(ゲート5。2026-11-26))。詳細への遷移は操作ではないので残す(導出)) |
| `form/` | S3・S4 のフォーム(下) |

- **EP-05(削除)を受け付けた直後の S1 の行は、「削除中」にならないことがある**(承認済みの案(ゲート4。2026-11-26)。**v0.1 の「202 直後に S1 の行が『削除中』になる」は誤り**。確認 2026-11-26): 受付直後は設定の `status` が `active` のままで、`deleting` は削除ジョブの開始後。直後の S1 は `delete_job=null`・`status=active` のままで、これは正常。S2 のロック状態カード(EP-02 の `lock.state`)は即時に `held_delete` になる。画面は「行が変わる」ことを前提にせず、スナックバー(`job_id`)と invalidate による再取得で足りる(4.2)。
- **登録直後の EP-01 には新規ソースが見えないことがある**(EP-01 は検索ベースで反映が遅れうる。EP-02 は ID 指定で即時。最大遅延は未測定。S-E5。この注記は承認済みの案(ゲート5。2026-11-26))。S3 の成功は S2 へ移動する(E 5.8)ので影響は小さいが、S1 に戻ったときに無いことがあるのは想定内。実装時に確認する。

**`features/sources/form/`(S3・S4 共有。FMOD-P-16)**:

| ファイル | 内容 |
| --- | --- |
| `connectors/fileSystem.ts` | `file_system` の取得設定 5 項目の**項目定義の表**(項目名・型・必須・既定・部品・ラベル・説明文・検証・`data-testid`。sources 2.3.1 と同じ形)。Connector の種別を足すときは、種別ごとにこの形のファイルを足す(admin-view 8.3.1) |
| `connectors/web.ts`(**v0.10。新規**) | `web` の取得設定の**項目定義の表**(`fileSystem.ts` と同じ形。項目・型・範囲・既定は Web Connector 設計書 3.1(案。CW-P-8)が正本で、ここは画面の検証と表示のための写し)。`connector_type` の値 `'web'` の定数もここに置く(`fileSystem.ts` の `FILE_SYSTEM_CONNECTOR_TYPE` と同じ)。ラベル・ヘルプ・部品・`data-testid` は `ui-design/admin/sources-v0.4.md` 2.3.1 の表に従う(確定。WU-P-1〜6。U3 回答 3。文言の調整は実装時に可)。数値の 2 項目は既定値(1・10000)を入力済みで始める(WU-P-4)。Web Connector 設計書 16章の「`web.ts` 相当」。**v0.11(実装で確定)**: 定数は `WEB_CONNECTOR_TYPE`・`WEB_TYPE_LABEL`・`WEB_TYPE_DESCRIPTION`、項目定義は `WEB_FIELDS`。フォームの値の型 `WebFormConfig` と初期値 `emptyWebConfig`(`startUrls: ['']`・数値は既定値の文字列・`obeyRobots: true`)、検証 `validateWebConfig`、送信前の空白の除去 `trimWebUrls`、送る値の組み立て `toWebConnectorConfig`、保存値の読み取り `readWebConfig`(未知の項目があれば読めない)、「詳細な取得設定」の初期の開閉 `hasNonDefaultWebAdvancedConfig` と要約 `summarizeWebAdvancedConfig`、S4 の変更の注意の判定 `hasScopeChanged` も、このファイルに置く。上限・既定の数値は `admin/lib/validation/limits.ts`、URL と数値の画面の検証は `admin/lib/validation/webConfig.ts`(3.5 の「画面の検証の定数は 1 か所」) |
| `connectors/webHelp.ts`(**v0.11。新規。実装で確定**) | Web の取得設定に添える固定の説明文: 常時の短い注意(`WEB_NOTICE`)・「範囲の決まり方と例」(`SCOPE_HELP`。7 行の例)・「運用上の注意」の 8 項目(`OPERATION_NOTES`)。文言の正本は `sources-v0.4.md` 2.3.1・2.3.5 |
| `connectors/listErrors.ts`(**v0.11。新規。実装で確定**) | 一覧入力の検証の結果(一覧のエラーと行ごとのエラー)を、フォームのエラーの形(`ListErrors`)にする `toListErrors`。`fileSystem.ts`・`web.ts` が共有する |
| 種別の選択 = `connectors/registry.ts`(**v0.10。確定。U3 回答 5。v0.11 でファイル名を実装に合わせた**) | `connector_type` → 項目定義(`fileSystem.ts`・`web.ts`)の対応を 1 か所に持つ(置き場は `connectors/` の中。**v0.11: `connectors/registry.ts` の `CONNECTORS`**。種別ごとに、表示名・種別の説明・切り替えたときの読み上げ・取得設定の項目の並び(`configKeys`)・「詳細な取得設定」の中の項目(`advancedKeys`)・エラー要約の項目名・検証・送る値・保存値の読み取り・空白の除去・S4 の変更の注意の判定を持つ。種別を足すときは、項目定義のファイルを足して、この表に 1 件足す)。`sourceFormModel.ts`・`fromSettings.ts`・`toRequest.ts`・`rules.ts`・`serverErrors.ts`・`fieldMap.ts` と S2 の `models/settingsView.ts`(種別の表示名と設定値カードの行)は、`file_system` 固定の分岐をやめ、この対応から種別ごとの定義を引く。v0.10 の時点では `sourceFormModel.ts` の型が `typeof FILE_SYSTEM_CONNECTOR_TYPE`、`fromSettings.ts` が `file_system` 以外を `unreadable-config`、`settingsView.ts` が `file_system` の 5 項目を固定で並べていた(実装で確認した事実。2026-12-18)。**v0.11**: いずれも改めた(`rules.ts`・`toRequest.ts`・`serverErrors.ts`・`fromSettings.ts` は `CONNECTORS[種別]` を引く。`fieldMap.ts` は種別ごとの `field` の表 `CONFIG_FIELDS` を持つ。`settingsView.ts` は上の行)。`sourceFormModel.ts` は、種別ごとの入力(FS・Web を両方)と選択中の種別を持ち(`connectorType` は `'file_system' \| 'web'`)、種別を切り替えても画面を離れるまで両方の入力を保ち、送るのは選択中の種別の項目だけ(WU-P-1。`sources-v0.4.md` 2.3・7 章) |
| `sourceFormModel.ts` | フォームの値の型(`connector_config` の 5 項目・**説明(入力欄の値のまま。前後の空白・改行を含みうる)**・TTL のモード(日・秒)と値・しきい値・最小件数・`schedule_cron`・S3 では `source_id`・`connector_type`)と初期値(必須は空欄。既定を補わない。説明は空) |
| `fromSettings.ts` | **EP-02 の応答(`SourceDetailResponse`。null 許容の型)** → フォームの値。**TTL のモード**は応答の `ttl_days` の有無で決める(`null` なら秒)。**しきい値の丸め注意**: 応答の値が小数第 2 位を超えるとき、丸めた値(四捨五入が案)を入れ、`roundedNotice`(元の値・丸めた値)を返す(E 7.7)。**読めない項目**(`unavailable.<項目名>=malformed`)は空欄・必須にし(**v0.7: 読めない cron だけは、「必須」ではなく、cron 式の入力か「手動実行のみにする」の明示選択を求める**。空は「手動のみ」という正当な値で、空のまま保存すると読めなかった値を上書きするため。**確定(ユーザーのレビューの推奨案。0030 の B-41。実装タスクの 0015 の 1 章 Important-1・3 章「(レビュー推奨案)」。0031 が確認)。E 7.6**)、`connector_config` が読めないときは「フォームを出さない」判定を返す(E 7.6。**v0.10**: 読めるかは保存値の `connector_type` の項目定義で判定し、`web` は対応する種別として読む。対応する定義のない種別・`null` は従来どおり「フォームを出さない」)。**説明が読めないときは、空欄にして `unreadableFields` に `description` を足すが、必須にしない**(保存されている値が消えて未設定になる旨の警告だけ。E 7.6。`UNREADABLE_FIELD_LABELS` は説明を除く表で、「(対象: …)」の一覧に説明を出さない)。説明の null・キーなしは未設定(空欄。警告なし) |
| `toRequest.ts` | フォームの値 → EP-03 の `RegisterSourceBody`・EP-04 の `UpdateSourceBody`(E 7.5): 文字列を検証してから数値化、`ttl_days` か `ttl_seconds` の一方、S4 は `source_id`・`connector_type` を含めない、`connector_config` は 5 項目を常に全部(`file_system`。**v0.10**: `web` は `web.ts` の定義から 7 項目を常に組み立てる。空の一覧は `[]`、`request_interval_seconds` は数(小数可)、URL の前後の空白は除く。確定。U3 回答 5。E 7.5)、`schedule_cron` の空は `null`、**`description` は前後の空白を除き、空は `null` で、常に明示する**(S4 は全置換なので、省略すると説明が消える。E 7.5)。**`ttl_days`・`ttl_seconds` は null を送らず、使わない方のキーを省く**(前提タスク A の完了前は、生成型が `ttl_*` を `number \| null` とするため型は通るが、実行時は明示的な null を 400 `type` で拒否した。**A は完了し、型でも非 null になった**(v0.7)。どちらでも出力は同じで、`toRequest` の単体テストが null の不在を検証する。E 7.5。承認済みの案(ゲート4)) |
| `rules.ts` | 項目 → 検証規則(`admin/lib/validation` を使う) |
| `fieldMap.ts`・`serverErrors.ts` | サーバーの `details.errors` を入力欄・行・上部アラートに振り分ける(3.5。`config_invalid` の `detail` は完全一致の対応表で照合、照合不能は上部アラート。E 6.4)。**v0.10**: `serverErrors.ts` の固定文の対応表(v0.10 の時点では `file_system` の固定文だけ)に、Web Connector 設計書 3.2 の固定文の表(FS と共通の文言を含む)→ 画面の文言を足す。固定文は Connector との契約で、文言の変更は照合が外れて上部アラートになる(E 6.4)。画面の文言は `ui-design/admin/sources-v0.4.md` 2.3.4 の表(確定。WU-P-9)。`components/SourceForm.vue` の `ADVANCED_FIELD_PREFIXES` に Web の 6 項目(`start_urls` 以外)の入力欄の ID を足し、閉じた「詳細な取得設定」の中のエラーで開く(WU-P-2)。**本文の違反は 2 段階で返る**(形 → 範囲・桁・排他の順に、最初の 1 群だけ。送信後に別の違反が出うる。画面側の検証が同じ規則を持つので通常は出ない)。**`invalid_request` で `details.errors` がないときは想定外**(本文が読めない・Content-Type 違い・1 MiB 超など。フォーム上部のアラートに診断として `code` と HTTP ステータス)。**v0.11(実装で確定)**: (1) Web の固定文の表は、URL の行の共通の表に、項目ごとの追加(`start_urls` の `接続できないホスト`・`重複している`・`範囲の外にある`、接頭辞の `クエリを含む` など)を重ねた `URL_ROW_DETAIL_MESSAGES` と、数値の `WEB_NUMBER_DETAIL_MESSAGES`。件数の超過 `{n} 件を超えている` は数値を見ずに一致させる。`start_urls` の添字なしの `空の配列` は一覧の下。(2) Web の型の違反(`真偽値でない`・`文字列でない` など。`UNEXPECTED_VIOLATIONS`)は項目に出さず「想定外の応答です」にする(`sources-v0.4.md` 2.3.4)。FS は従来どおり。(3) **`ADVANCED_FIELD_PREFIXES` は作らなかった**。閉じた「詳細な取得設定」を開く判定は、`SourceForm.vue` が `connectors/registry.ts` の種別ごとの `advancedKeys` で行う(FS も同じ)。(4) サーバーの項目別エラーを出し続けるかの判定(`visibleServerErrors`)は、送ったときの種別を選んでいる間だけ取得設定のエラーを出し、起点の行の `範囲の外にある` は、巡回する範囲・除外する URL を編集しても消す(`sources-v0.5.md` 2.3.4。確定。ユーザー回答 2026-12-19) |
| `composables/useSourceForm.ts` | フォームの状態(値・クライアント検証・サーバーエラー・送信中)。保存は `createSource`・`updateSource`。成功は S2 へ移動+スナックバー(sources 2.5)。`describeError` の結果をフォームの 3 つの表示先に分ける。**v0.10(確定。WU-P-8)**: S4 で、保存値と現在の入力の `start_urls`・`include_prefixes`・`exclude_prefixes` を比べ、変わっているとき(並べ替えだけは除く)だけ「起点や範囲の変更は、登録済みの文書に影響します」の注意を出す判定を返す(`ui-design/admin/sources-v0.4.md` 2.5)。置き場の細部は実装で決める。**v0.11(実装で確定)**: 判定は `affectsRegisteredDocuments`(S4 だけ真になりうる)で、中身は `CONNECTORS[種別].affectsRegisteredDocuments` → `connectors/web.ts` の `hasScopeChanged`(並べ替えに加え、前後の空白と空の行も変更に数えない。FS は常に偽)。送信の直前に `CONNECTORS[種別].trimInput` で URL の前後の空白を除く。**S3 で種別を切り替えたとき**は、「送信済み」の状態(`submitted`)とエラー要約を解き、上部アラートのうち `config-message`・`unexpected-response` だけを閉じる(結果不明などは残す。`sources-v0.5.md` 2.3。確定。ユーザー回答 2026-12-19) |

- **`SourceSettings` が 2 種類ある**(確認 2026-11-26): EP-02 の応答 `SourceDetailResponse` は保存値が読めないときに備えて各項目が null 許容、EP-03・04 の応答 `SourceSettings`(200・201)は厳格な型で、B 2.11 の「共通」の記述とは異なる。`fromSettings.ts` は前者(EP-02)だけを受け、EP-03・04 の応答(後者)は保存後の遷移先(`source_id`)にだけ使う。

#### J1・J2 `features/jobs/`

| 要素 | 内容 |
| --- | --- |
| `pages/JobsListPage.vue`(J1) | `ListPage`+`FilterBar`(データソース・状態)+`JobsTable`(`AdminDataTableServer`)。取消は `dialogs/job-cancel`。取消ボタンは、前回データの表示中(`isPlaceholderData`)は無効にする(E 5.6) |
| `pages/JobDetailPage.vue`(J2) | `DetailPage`+カード(`JobSummaryCard`・`FailureAlert`・`WarningList`・`RegistrationCard`(`StatList`。件数・`partial`・`phase` が `null` なら「—」。`cellState`)・`DeletionCard`・`LockCard`)。操作は `jobActions.ts` |
| `composables/useJobsListPage.ts` | `jobsParams.ts` による URL の条件・`useJobsListQuery`・EP-01 の選択肢 |
| `composables/useJobDetailPage.ts` | `useJobDetailQuery`(10 秒のポーリング)・最終更新・「見つかりません」の判定(`isValidPathId` が偽、または 404)。**v0.7(実装で確定)**: ソース削除ジョブでは、現在のデータソース(`useSourceDetailQuery`。EP-02)を取り、`isFailedDeleteJobOfSource` で `DeleteRerunCheck` を作って `jobActions` に渡す |
| `jobsParams.ts` | J1 の条件(URL `source`↔API `source_id`・`status`・`page`・`size`↔`items_per_page`・`sort`)の定義(E 5.6)。`sort` は union(3.5)。**API の `status=failed` にリース切れは含まれない**(リース切れは保存上 `running` のため、「失敗(リース切れ)」の行は `active` でしか出ない。画面で補わない。確認 2026-11-26) |
| `jobActions.ts` | **J2 の操作の出し分けの表**(jobs 2.3 の表)。取消: `cancellable=true` のときだけ。再実行: `rerunnable=true` なら「再実行」、`rerun_blocked_reason` が `superseded`・`stalled` なら**無効+理由**(「新しいジョブがあるため」「ロックを解放すると再実行できます」)、`not_failed`・`not_crawl`・`source_deleting` は出さない(DS 4.13。削除中は補足)。**`source_missing`(データソースの設定がない=削除済み。AAPI-P-41)も出さない**(削除済みのソースを再実行しない。専用文言は画面仕様に足す(HO-30)。E 6.7。FMOD-P-32)。**`status=null` のジョブには操作を出さない**。**`stalled`・`rerunnable`・`latest_for_source` が `null`(`rerunnable=null` は設定の読み取り失敗を含む)なら再実行・取消を出さず、理由を補足に**(E 1.2・6.7)。ロック解放は `stalled=true` のとき。**ソース削除ジョブの「削除を再実行」は、ジョブが失敗で、かつ現在のデータソース(EP-02)がこのジョブの削除の失敗で止まっているときだけ**(`DeleteRerunCheck`: `checking`・`allowed`・`not-current`・`source-missing`・`unavailable`。`allowed` のときだけ出す。確認中は出さず補足も出さない。**v0.7(実装で確定。HO-70)**: v0.6 までは「失敗のときだけ」。削除が完了して同じ ID で再登録されたデータソースを、古い削除ジョブから削除させないため。判定は `admin/lib/deleteRerun.ts` の `isFailedDeleteJobOfSource`。3.8) |
| `catalogs/` | 失敗理由の「次の行動」・警告・削除結果の日本語表記(3.5。`warnings[]` の型ガードを含む。失敗理由の見出しは `admin/lib/failureReasons.ts`) |
| `components/` | 上のカード・`JobsTable.vue`・`JobStatusCell.vue`(`stalled` でタグを切替。**`status=null` のジョブにはタグを出さず「—」**(読み上げは「読み取れません」)。取消・再実行も出さない。E 5.9・FMOD-P-31) |

- **J2 の `LockCard`・概要のリース期限**: `stalled=true` かつ `lease_expires_at=null` は「期限を確認できません(期限切れ)」(`formatLeaseExpiry(…, { expired: true })`。3.5)。
- **J2 の `DeletionCard`**: `deletion.current_state` が `unavailable`・`not_found` のとき、`deletion.fetched_at` を現在値の「取得時刻」として**出さない**(実装は `queued` 以外で、読み取りに失敗したときも「読もうとした時刻」を入れる。確認 2026-11-26。承認済みの案(ゲート4))。`deletion.current` の取得失敗は最上位 `unavailable` のキー(`topCell`)。

#### X1 `features/documents/`

| 要素 | 内容 |
| --- | --- |
| `pages/DocumentsPage.vue` | `ListPage`+データソース選択(`FilterBar`)+`CountTabs`+注記+`AdminDataTableServer`。タブごとに独立した状態(エラーはパネルだけ)。`tab` で `documentTabs` の定義を選び、`DocumentsTable` に行型つきの `rows`・`columns` を渡す |
| `composables/useDocumentsPage.ts` | `documentsParams.ts`(`source`・`tab`・`page`・`size`・`sort`)・`useDocumentsQuery`・`useSourcesListQuery`(選択肢。削除中は選べない)・タブ件数(**応答の `tab_counts`**。データソースが同じ間だけ前回の値を残す。E 5.6)・`existence` の扱い・アダプタによる行の絞り込み(3.5) |
| `documentTabs.ts`・`columns.ts` | タブ定義(行型・アダプタを含む)と列定義(3.5)。列は優先順位つきで、カード幅の閾値は画面ごと(DS 4.3) |
| `components/` | `SourceSelect.vue`・`DocumentsTable.vue`(行型ごとの列定義から描く)・`NoSourceState.vue`(未選択・登録 0 件) |
| `models/documentRows.ts`・`components/cells/DateCell.vue`・`MissingMark.vue`(**v0.10。確定。DOC-P-1。U3 回答 4**) | 「抽出失敗」「要約未生成」の更新日(`source_updated_at`): `documentRows.ts` は `null` のとき `{ kind: 'none' }`、キーの欠落・型の違反は `{ kind: 'unreadable' }`、日時は値。`DateCell`・`MissingMark` は `none` を**補助色の文字「なし」**で表示できるようにする(表示する文字は props で渡す。ほかの列の `none` の見た目は変えない)。正本は `ui-design/admin/documents-v0.3.md` 6.2・6.4・8 章と実装への引き継ぎ(E 5.7)。**v0.11(実装で確定)**: `documentRows.ts` の `sourceUpdatedAtCell` が、値が `null` でも文字列でもないとき(キーの欠落を含む)を `unreadable` にし、`null` は `cellOf`(行の `unavailable` の参照)に渡して `none` にする。**`MissingMark.vue` は変えていない**。`DateCell.vue` に props `noneText`(`none` のとき「—」の代わりに補助色で出す文字)を足し、`columns.ts` が「抽出失敗」「要約未生成」の「更新日」の列にだけ `noneText: 'なし'` を渡す(ほかの列の `none` の見た目は変わらない)。保存値が日時として読めないときは Admin API が `null` を返すので「なし」になる(`documents-v0.4.md`。確定。ユーザー回答 2026-12-19) |

#### O1 `features/opensearch/`

| 要素 | 内容 |
| --- | --- |
| `pages/OpenSearchPage.vue` | `DashboardPage` テンプレート+**タブ(見出し領域とカードの間。「クラスタ状態」「リクエスト送信」。v0.4)**+選択中のタブの中身。**クラスタ状態タブ**=1 カード「クラスタ状態」(`ClusterSummary`・`IndexFilter`・`ShardMatrix`。v0.1 のまま)、**リクエスト送信タブ**=「リクエスト」「結果」の 2 カード(`OpenSearchRequestPanel`)。見出し右の「最終更新・更新」は**クラスタ状態タブのときだけ**出す。パネルは 1 つの `role="tabpanel"`。タブの中身は切替で描画から外す(`v-if`。E 8) |
| `composables/useOpenSearchPage.ts` | `useOpenSearchClusterQuery`(**query なし**)・`opensearchParams.ts`(`tab`・`q`・`state`。`page` は URL に入れない)・絞り込み・`useContainerWidth` による 1 ページの列数。**v0.4**: Query の `enabled` を「クラスタ状態タブを一度でも表示したら `true` のまま」にする(E 8。FARC-U-27)。`useOpenSearchRequest` を呼んで、入力と結果を**ページの生存期間だけ**保持する(タブの中身のコンポーネントには持たせない)。`tab` と「最終更新・更新」の出し分けをページに渡す |
| `opensearchTabs.ts`(**v0.4。実装済み**) | タブ定義の表(`id`・ラベル。3.5)。`documentTabs.ts` と同じ位置づけだが、行型・アダプタは持たない |
| `opensearchParams.ts`(**v0.4 で変更**) | `tab`(`request` 以外はクラスタ状態。既定は URL に付けない)・`q`・`state`。**定義は `navigation: 'push'`**(タブの切替)にし、**`q`・`state` の更新だけ `update(…, { replace: true })`** で呼ぶ(現行の定義は `navigation: 'replace'`。確認 2026-12-03)。タブの変更で `q`・`state` を落とさない。API には渡さない(E 5.6) |
| `composables/useOpenSearchRequest.ts`(**v0.4。実装済み**) | リクエスト送信の**ページ単位の状態**: 入力(メソッド・パス・本文)・入力のエラー・最後の結果(自前の `ref`。E 5.8)・実行中。`useSendOpensearchRequestMutation` を呼ぶ。実行(二重実行のガード)・400 の入力欄への写像・503 等の状態の決定を束ねる。結果・失敗を自前の状態に移した後(`finally`)に `mutation.reset()` を呼ぶ(E 5.8・FARC-P-53。2026-12-04)。**保存しない**(R14) |
| `models/requestForm.ts`(**v0.4。実装済み**) | 純粋なロジック: フォームのモデル、パスの検証(E 7.8)、送信値の組み立て(HEAD・空白だけの本文は `null`)、EP-15 の 400(`field`・`reason`)→ 入力欄・文言の表(画面仕様 2.3)・エラー要約。エラーの写像は分けず、このファイルに置いた(FMOD-U-14 (5))。サーバー 400 の項目エラーを、送信時から変わっていない項目だけに絞る `keepUnchangedFieldErrors` もここ(E 6.8・FARC-P-54。PR #55 のレビュー指摘 S-1。2026-12-04。実装済み・単体テストあり) |
| `models/responseBody.ts`(**v0.4。実装済み**) | 純粋なロジック: 本文の整形(**トークン単位の再インデント**。`JSON.stringify` を使わない。切り詰めた本文・JSON でない本文はそのまま。**整形後の長さが 8 MiB(UTF-16 のコードユニット数)を超えるときは、整形せずそのまま**。実装で追加。最後のトークンの追加後にも確認する(PR #55 の S-2。2026-12-04)。E 7.8)、本文の見せ方(HEAD・空の本文の理由の文) |
| `models/responseStatus.ts`(**v0.4。実装済み。案の `responseBody.ts` から分けた**) | 純粋なロジック: ステータスの区分表(2xx・3xx・4xx・5xx・それ以外 → 色・アイコン・文言。3.5)・タグの文言・OpenSearch の 4xx・5xx の判定 |
| `components/ResponseStatusTag.vue`(**v0.4。実装済み**) | 応答のステータスのタグ(`responseStatus.ts` の区分で色・アイコン・文言を描く) |
| `components/OpenSearchRequestPanel.vue`(**v0.4。実装済み**) | リクエスト送信タブの 2 カード(フォームと結果。本文は `<pre>` への補間だけで、`v-html` を使わない)。状態と操作は `useOpenSearchRequest` の結果を props・emits で受ける |
| タブの部品(**v0.4。実装で確定**) | 既存の `CountTabs` の `count` を省略可にして再利用した(画面仕様 1.2。素の `VTabs` は置かなかった。FMOD-U-14) |
| `models/indexFilter.ts` | 絞り込みの純関数(名前=部分一致・大文字小文字無視・空白だけは条件なし、状態=OR、3 つ選択=条件なし、未知の状態値は除外。opensearch 3.5。状態値は `admin/lib/clusterValues.ts`) |
| `models/matrixModel.ts` | 行=ノード(+`node=null` の未割り当ての行)・列=インデックスのモデル。**行・列の並び(状態の悪い順→名前)は API の応答の並びをそのまま使い、`indices[]` にないインデックスの補完もしない**(API が並びと補完の両方を保証済みで、二重実装を避ける。確認 2026-11-26。承認済みの案(ゲート5。2026-11-26))。凡例の対象を決める |
| (部品の `columnsPerPage.ts`) | 1 ページの列数 `max(1, floor((W − H) ÷ 112))`(DS 4.15。`components/shard-matrix/`) |

- **EP-15 の応答にも `unavailable` はない**(部分失敗を持たない。B 7.2)。ステータスが 400 以上の応答は失敗ではなく通常の結果で、`describeError` を通さない(E 6.8)。
- O1 は `unavailable` を引かない(3.5)。`cluster.status`・`indices[].status`・`shards[].role`・`state` は string で、`clusterValues.ts` のガードを通して未知値は中立表示にする。`truncated=true` の注記は E 6.7。

---

## 4. 画面 → route → ページ → composable → EP の対応表

### 4.1 画面ごとの対応(FMOD-P-22)

B 1.3 の画面×EP 対応表と、実装済みの Admin API の OpenAPI の `paths` を突き合わせた(9 画面+シェルで一致。確認 2026-11-26。作業記録 0004)。EP の欄の括弧内は生成 SDK の関数名で、読み取りは `{fn}Options`(Query)、書き込みは `{fn}Mutation` が使える(4.3)。key・更新・失敗時の表示は E 5.4・5.5・5.7、`data-testid` は各画面仕様に従う。

| 画面 | route(`name`・path。admin-view 4.2) | ページ | 画面の composable | queries(composable と、E 5.4 の key) | EP(生成 SDK) | 更新 | 状態の `testid` の接頭辞 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| D1 | `dashboard`・`/` | `DashboardPage.vue` | `useDashboardPage` | `useDashboardQuery`(`['dashboard']`) | EP-13(`getDashboard`) | 30 秒+手動 | `d1-` |
| S1 | `sources`・`/sources` | `SourcesListPage.vue` | `useSourcesListPage` | `useSourcesListQuery`(`['sources','list']`)、`useMetaQuery`(`['meta']`) | EP-01(`listSources`)、EP-14(`getMeta`) | 手動 | `s1-` |
| S2 | `source-detail`・`/sources/:sourceId` | `SourceDetailPage.vue` | `useSourceDetailPage` | `useSourceDetailQuery`(`['sources','detail',sourceId]`)、`useMetaQuery` | EP-02(`getSource`)、EP-14(`getMeta`) | 開いたとき・操作後・手動(見出しの「更新」。v0.7) | `s2-` |
| S3 | `source-new`・`/sources/new` | `SourceCreatePage.vue` | `useSourceForm` | `useMetaQuery`、`createSource`(EP-03 の mutation) | EP-14(`getMeta`)、EP-03(`registerSource`) | — | `s3-`・`source-form-` |
| S4 | `source-edit`・`/sources/:sourceId/edit` | `SourceEditPage.vue` | `useSourceForm` | `useSourceEditQuery`(`['sources','edit',sourceId]`)、`useMetaQuery`、`updateSource`(EP-04 の mutation) | EP-02(`getSource`)、EP-14(`getMeta`)、EP-04(`updateSource`) | 開くたび(編集中は再取得しない) | `s4-`・`source-form-` |
| J1 | `jobs`・`/jobs` | `JobsListPage.vue` | `useJobsListPage` | `useJobsListQuery`(`['jobs','list',params]`)、`useSourcesListQuery`(`['sources','list']`) | EP-09(`listJobs`)、EP-01(`listSources`) | 手動 | `j1-` |
| J2 | `job-detail`・`/jobs/:jobId` | `JobDetailPage.vue` | `useJobDetailPage` | `useJobDetailQuery`(`['jobs','detail',jobId]`)、`useSourceDetailQuery`(`['sources','detail',sourceId]`。**v0.7**: ジョブのデータソースの現在の状態。「削除を再実行」の出し分け。3.9) | EP-10(`getJob`)、EP-02(`getSource`。v0.7) | 10 秒(実行待ち・実行中) | `j2-` |
| X1 | `documents`・`/documents` | `DocumentsPage.vue` | `useDocumentsPage` | `useDocumentsQuery`(`['documents',sourceId,params]`)、`useSourcesListQuery`(`['sources','list']`) | EP-11(`listDocuments`)、EP-01(`listSources`) | 手動 | `x1-` |
| O1 | `opensearch`・`/opensearch`(クエリ: `tab`・`q`・`state`) | `OpenSearchPage.vue` | `useOpenSearchPage`(内部で `useOpenSearchRequest`) | `useOpenSearchClusterQuery`(`['opensearch','cluster']`。**クラスタ状態タブを表示したとき取得**)、`useSendOpensearchRequestMutation`(**v0.4**。key なし) | EP-12(`getCluster`)、**EP-15(`sendOpensearchRequest`。実装で確定)** | クラスタ状態タブは手動。リクエスト送信は「実行」のときだけ | `o1-` |
| シェル | (全画面) | `shell/AppShell.vue` | — | `useMetaQuery`(`useDashboardsUrl`。`['meta']`) | EP-14(`getMeta`) | 再読み込みまで | `nav-` |
| (404) | `not-found`・`/:pathMatch(.*)*` | `admin/router/NotFoundPage.vue`(`StateBlock` の最小ページ) | — | — | — | — | — |

- 「更新」列の「手動」は、定期更新とフォーカス・再接続による再取得をしない意で、**画面を開く・戻るときの再取得は行う**(E 5.4・5.5)。
- ページの `.vue` は `features/<名前>/pages/`(3.9)。すべての route は同期 import(単一チャンク。FMOD-P-17)。
- 404 の route は、新しい画面を作らず `ListPage` のエラーブロックを使う(admin-view 4.2)。`admin/router/NotFoundPage.vue` に置く。**Nginx は `/admin/` 配下の未知のパス(`assets/` 以外)に `index.html`(200)を返す**ので、未知の URL は SPA が起動し、この 404 の route が描く(E 3.2・3.3)。
- **EP-12(O1)・EP-13(D1)・EP-14(シェル・S1〜S4)は query を受けず、`getClusterOptions()` などを引数なしで呼ぶ**(3.3)。D1・O1 は `unavailable` も持たない(3.5)。
- **O1 は 2 タブ(v0.4)**: タブは同じ route のクエリ `tab`(E 5.6)で、別の route・別の画面ではない。**ナビ・route `meta`・D1 からの導線は変えない**(admin-view 4.2)。リクエスト送信タブは画面を開いても何も取得しない(EP-15 は「実行」のときだけ)。
- `source`・`job` の ID を route から受ける画面(S2・S4・J2・X1)は、`isValidPathId`(3.3)が偽なら取得せず「見つかりません」にする。

### 4.2 操作(ダイアログ・保存)ごとの対応

E 5.8 の表を、置き場に対応づけた。

| 操作 | ダイアログ/画面 | mutation(生成の名前) | EP | 成功後 | invalidate(`invalidation.ts`) |
| --- | --- | --- | --- | --- | --- |
| クロール起動 | DLG-1(S1・S2) | `startCrawl`(`startCrawlMutation`) | EP-06 | スナックバー+「ジョブを表示」 | `['sources']`・`['jobs']` |
| 再実行 | DLG-4(J2) | `startCrawl`(`startCrawlMutation`。J2 の null の `force_delete`・`rewrite_mode` は false で送る。FARC-P-46) | EP-06 | 新しいジョブの J2 へ移動 | 同上 |
| データソース削除・削除の再実行 | DLG-2・再実行ダイアログ(S1・S2・J2) | `deleteSource`(`startSourceDeleteMutation`。削除の再実行は `rerun_of` を付ける。**v0.7**) | EP-05 | スナックバー(`job_id`)。**S1 の行が「削除中」になるとは限らない**(受付直後は設定の `status` が `active` のまま。削除ジョブの開始後に `deleting`。S2 のロック状態カードは即時に `held_delete`。3.9) | `['sources']`・`['jobs']` |
| 取消 | DLG-3(J1・J2) | `cancelJob`(`cancelJobMutation`) | EP-07 | スナックバー(200・202・409 `job_already_finished` を成功扱い) | `['jobs']`・`['sources']` |
| ロック解放 | DLG-5(S2・J2) | `releaseLock`(`releaseLockMutation`) | EP-08 | 200 かつ `released=true` ならスナックバー。**`released=false` は成功文言にせず、スナックバーも使わない**(ダイアログ内の info アラート「解放するロックがありませんでした」。3.8) | `['sources']`・`['jobs']` |
| 登録 | S3 | `createSource`(`registerSourceMutation`) | EP-03 | S2 へ移動+スナックバー(200 の冪等応答も同じ) | `['sources']` |
| 保存 | S4 | `updateSource`(`updateSourceMutation`) | EP-04 | S2 へ移動+スナックバー | `['sources']` |
| OpenSearch へのリクエスト送信(**v0.4**) | O1 のリクエスト送信タブ(ダイアログではない) | `sendOpensearchRequest`(`sendOpensearchRequestMutation`。実装で確定) | EP-15 | 結果を画面に出す(スナックバー・遷移なし)。OpenSearch の 4xx・5xx も通常の結果 | **なし**(読み取りの中継。表に加えない。E 5.8) |

- 書き込み(EP-03〜08)の `invalid_response`(Nginx の 502・504 を含む)・`network`・`timeout`・504 `crawler_response_lost` は**結果不明**(3.3。FARC-P-43)。**EP-15 は POST だが対象外**(結果不明の文言も「再試行」も出さない。E 6.5・6.8)。EP-03・04 は再送が安全なので「もう一度保存」を出してよい。
- 起動系・取消・解放の再試行は出さず、一覧・J2・S2 で確認する導線を出す(E 6.5)。

### 4.3 EP の番号と生成 SDK・Query の名前

実 OpenAPI(`servers=[{url:'/api/admin/v1'}]`。`paths` は相対)の `operationId` と、Hey API 0.99.0 の生成物の名前(確認 2026-11-26。作業記録 0004・0005)。生成名は `operationId`(snake_case)の camelCase。読み取り(GET)は `{fn}Options`・`{fn}QueryKey`(`queries` は key を上書きするので `{fn}QueryKey` は使わない。3.4)、書き込み(POST・PUT・DELETE)は `{fn}Mutation`。応答・本文の型は**スキーマ名**を使う(3.3)。

| EP | メソッド・パス(`/api/admin/v1` からの相対) | `operationId` | 生成 SDK・Query の名前 | 応答(HTTP ステータス)のスキーマ | 本文 | query | `unavailable` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| EP-01 | `GET /sources` | `list_sources` | `listSources` | `SourceListResponse`(200) | — | なし | 行ごと(最上位は常に `{}`) |
| EP-02 | `GET /sources/{source_id}` | `get_source` | `getSource` | `SourceDetailResponse`(200) | — | なし | 最上位 |
| EP-03 | `POST /sources` | `register_source` | `registerSource` | `SourceSettings`(200・201) | `RegisterSourceBody`(必須) | — | なし |
| EP-04 | `PUT /sources/{source_id}` | `update_source` | `updateSource` | `SourceSettings`(200) | `UpdateSourceBody`(必須) | — | なし |
| EP-05 | `POST /sources/{source_id}/delete-jobs` | `start_source_delete` | `startSourceDelete` | `JobAccepted`(202) | なし | `rerun_of`(任意。削除の再実行のとき失敗した削除ジョブの ID。**v0.7**。B v0.4 の 3.5) | なし |
| EP-06 | `POST /sources/{source_id}/crawl-jobs` | `start_crawl` | `startCrawl` | `JobAccepted`(202) | `StartCrawlBody`(任意。画面は常に両方を明示) | — | なし |
| EP-07 | `POST /jobs/{job_id}/cancel` | `cancel_job` | `cancelJob` | `CancelJobResponse`(200・202) | なし | — | なし |
| EP-08 | `DELETE /sources/{source_id}/lock` | `release_lock` | `releaseLock` | `ReleaseLockResponse`(200) | なし | — | なし |
| EP-09 | `GET /jobs` | `list_jobs` | `listJobs` | `JobListResponse`(200) | — | `page`・`items_per_page`・`sort`・`source_id`・`status` | 行ごと(最上位は常に `{}`) |
| EP-10 | `GET /jobs/{job_id}` | `get_job` | `getJob` | `JobDetailResponse`(200) | — | なし | 最上位 |
| EP-11 | `GET /sources/{source_id}/documents` | `list_documents` | `listDocuments` | `DocumentListResponse`(200) | — | `tab`・`page`・`items_per_page`・`sort` | 行ごと+最上位(`tab_counts.<タブ>`・`document_count`) |
| EP-12 | `GET /opensearch/cluster` | `get_cluster` | `getCluster` | `ClusterResponse`(200) | — | **なし** | **なし** |
| EP-13 | `GET /dashboard` | `get_dashboard` | `getDashboard` | `DashboardResponse`(200) | — | **なし** | **なし** |
| EP-14 | `GET /meta` | `get_meta` | `getMeta` | `MetaResponse`(200) | — | **なし** | **なし** |
| EP-15 | `POST /opensearch/request` | `send_opensearch_request`(実装で確定) | `sendOpensearchRequest`・`sendOpensearchRequestMutation`(実装で確定) | `200` のスキーマ名は `OpenSearchRequestResponse`(`status`・`content_type`・`body`・`truncated`。B 7.2)。リクエストは `OpenSearchRequestBody` | 必須(`method`・`path`・`body`) | **なし** | **なし** |

- 失敗の応答は、どの EP も `ErrorResponse`(`{ error: { code, message, retryable, details? } }`)。`code` は string で、EP ごとに返りうる code は B 2.3・各 EP の節に従う(`errorTable`。3.3)。
- 日時は `format` なしの素の string(UTC・ミリ秒・`Z`)。整形は `shared/lib/datetime.ts`(`responseTransformer` は使わない)。
- 書き込みの本文は、EP-03・04 は `Content-Type: application/json` を必ず付ける(B 2.12。ないと 400)。EP-06 の本文は任意だが、画面は常に JSON 本文を付ける(E 7.5)。
- **EP-15(v0.4)**: `Content-Type: application/json` の本文(`method`・`path`・`body`)を必ず付ける。名前は実装で確定した(B v0.3・C v0.3 に `operationId` の記載がなく、C v0.3 のルーター関数名と D v0.2 の「`operationId` は関数名で安定」から見込んだとおり。E 5.2。FMOD-U-14)。OpenSearch が返した 4xx・5xx は 200 の `status` に入る(エラー応答ではない。E 6.8)。

---

## 5. 主要シナリオの流れ

(`→` は呼び出し。EP・code の中身は B と実 OpenAPI、方針は E を参照。)

### 5.1 S1 からのクロール起動と 409 `lock_held`(FARC-P-14・FARC-P-43)

1. `SourcesListPage` が `useSourcesListPage` → `useSourcesListQuery`(EP-01)で一覧を表示。行の「クロール起動」で `CrawlStartDialog`(DLG-1)を開く(`dlg-crawl-start`)。
2. ダイアログで強制削除・再書き込みを指定(`ConfirmDialog` の水準と帯の色は `dialogLevel.ts`)。実行 → `useOperationDialog` が `startCrawl`(EP-06。`force_delete`・`rewrite_mode` を明示)を呼ぶ。
3. **202**: ダイアログを閉じ、`useSnackbar` で「受け付けました(ジョブ ID)」+「ジョブを表示」(J2 へ)。`invalidation.ts` の表で `['sources']`・`['jobs']` を invalidate。S1 の一覧が再取得される。
4. **409 `lock_held`**: 生成クライアントが受け取ったエラー(パース済みの JSON)を、error interceptor に登録した `toApiError` が `ApiError`(`kind='api'`)にして投げ、`describeError`(`errorTable`)が「ダイアログ内アラート」と variant を返す(E 6.3。FARC-P-35・44)。
   - `lease_expired`(ジョブ記録あり)なら warning+「ジョブ詳細でロックを解放」(J2 へ)。`orphan` なら warning+「ロック状態を確認」(**S2 のロック状態カード**。孤児ロックの解放の入口は S2 だけ)。`just_acquired`(取得から 60 秒以内)・`unknown` は「ジョブを表示」を出さず、待って確認する案内(S2 へのリンク)。`held_crawl`・`held_delete`(ジョブ記録あり)は error+「ジョブを表示」(`existing_job`)。
   - **`existing_job.status`(または `job_type`)が `null`、または既知の値でない(未知の文字列)ときは J2 へ導かない**(EP-10 が 404 になりうる。`canLinkToJob`。admin-view 7.7 との差は I-88。ゲート3でユーザー確認済み(2026-11-23)。「または未知の値」はゲート4(2026-11-26)で追加)。
   - `options_applied=false` なので「指定は反映されていない」を太字で出す。`refusal.ts` が文面を組み立て、`existing_job.lease_expires_at` は `formatLeaseExpiry` を通す。ダイアログは開いたまま、実行ボタンは「閉じる」に置き換わる。
   - 同じ EP-06 の 409 には `source_deleting`・`maintenance_enabled` もある(OpenAPI の説明。確認 2026-11-26)。表示先は `errorTable` に従う(E 6.3)。
5. **結果不明**(FARC-P-43。承認済みの案(ゲート4。2026-11-26)。対象を EP-03〜08 とした訂正は承認済みの案(ゲート5。G5-2。2026-11-26)。書き込みの `invalid_response` を `status` を問わず結果不明とする点は承認済みの案(ゲート5。G5-1。2026-11-26)): **書き込み(EP-03〜08)の失敗のうち、504 `crawler_response_lost`(JSON)、`invalid_response`(Nginx が返す HTML の 502・504 など。`status` を持つ)、`network`、クライアントの `timeout` は、結果が分からない**。`api` が Crawler を呼んだ後に切れた可能性があるため、`describeError` は `outcomeUnknown=true` を返し、ダイアログは**再試行を出さず**、一覧(S1・J1)・S2・J2 で確認する導線を出す。文言は画面仕様・E 6.5 に従う。
   - **保存系(EP-03・04)の 504 は例外で、再送が安全**(B 9.2.4・9.2.5。登録の再送は冪等で 200。E 6.5)。「もう一度保存」を出してよい(5.3)。
   - **読み取り**の失敗は結果不明ではない。**`timeout` は再試行せずエラーブロック**。`network`・`retryable=true` の 5xx・`invalid_response`(Nginx 由来の 502・503・504)は、Query が **1 回だけ**再試行し、なお失敗すればエラーブロック(E 5.4)。
6. **削除(EP-05。DLG-2)の場合**: 202 の直後、**S1 の行は「削除中」にならないことがある**(受付直後は設定の `status` が `active` のまま。削除ジョブの開始後に `deleting`)。S2 のロック状態カード(EP-02 の `lock.state`)は即時に `held_delete`。S1 は `delete_job=null` のままで正常なので、「行が変わる」ことを前提にせず、スナックバー(`job_id`)と invalidate による再取得で足りる(3.9。S-E1。v0.1 の「S1 の行が『削除中』になる」は誤りだった)。

### 5.2 D1 の 30 秒ポーリングと取得失敗

1. `useDashboardPage` が `autoRefresh`(`ref`。既定オン)を持ち、`useDashboardQuery(autoRefresh)` が `polling.ts` の `refetchInterval: 30000`(オンのときだけ)・`refetchIntervalInBackground: false` で EP-13(`getDashboard`。**query は付けない**)を取得。
2. 成功のたびに `dataUpdatedAt` が「最終取得成功」の日時になる(クライアント保持)。タイルは `dashboardComponents` の順に `components[]`(8 件)から描き、`SummaryBand` が件数を出す。**EP-13 は `unavailable` を持たない**。取得できないコンポーネントは `components[].state=undetermined` と `reason` で表し、FE は `state`・`reason` を表示するだけ(`web` タイルの判定は API が行う。`web` への HTTP 確認で、実装済み。FE は変わらない)。
3. 取得に失敗(`network`・`timeout`・`invalid_response`(Nginx 由来の HTML の 502・503・504 など)・5xx。EP-13 自体は 200 を返す限り失敗しない): **`timeout` は再試行しない**。`network`・`retryable=true` の 5xx・`invalid_response`(502・503・504)は Query が 1 回だけ再試行する(E 5.4)。再試行してもなお失敗したとき(と `timeout`)は、初回は `StateBlock`(`d1-state-error`)。2 回目以降は `isRefetchError` → `dashboardViewModel` が前回「正常」「異常」のタイルを判定不能に降格し「前回の状態」を添え、`PageAlert`(stale。`d1-state-stale`)を出す。通知(スナックバー)は出さない。成功すれば通常の表示に戻る。
4. スイッチをオフにすると `refetchInterval` が `false` になり、「自動更新は停止中」の文を出す。手動の「更新」は `refetch()`。

### 5.3 S3 の登録と `config_invalid` の項目別表示・上部アラート

1. `SourceCreatePage` → `useSourceForm`。入力はフォーカスが外れたとき・送信時に `rules.ts` で検証。エラーがあれば `ErrorSummary`(件数つき・項目へのリンク)を出して送信しない(DS 4.6)。
2. 送信: `toRequest.ts` が文字列を検証してから数値化し、`ttl_days` **または** `ttl_seconds`(**使わない方のキーは省き、null を送らない**。生成型が `number \| null` だった A の完了前と、非 null になった完了後で同じ)・`ratio_threshold_percent`・`min_delete_count`・`connector_config`(5 項目)・`description`(前後の空白を除き、空は `null`)を組む → `createSource`(EP-03。`Content-Type: application/json`)。
3. **201・200**(冪等): S2 へ移動+スナックバー、`['sources']` を invalidate。登録直後に S1 へ戻ると新規ソースが見えないことがある(EP-01 は検索ベースで反映が遅れうる。S-E5。最大遅延は未測定)が、S3 の成功は S2 へ移動するので影響は小さい。
4. **400 `invalid_request`・`config_invalid`**: `serverErrors.ts` が `details.errors[]` を `fieldMap` で振り分け、`reason` を文言にして出す。入力内容は残す。
   - `field` が `connector_config.include_patterns[2]` のような**添字つき**なら、該当の行の下(`config_invalid` の `detail` は完全一致の対応表で画面の文言に)。
   - **添字なしの配列エラー**(`connector_config.include_patterns`・`exclude_patterns`。100 件超)は、該当の**一覧の下**。
   - **`connector_config` 単体**(`field="connector_config"`。プレフィックスなし。S-E3)は、フォーム**上部のアラート**。
   - `ttl_days`・`ttl_seconds` の排他・必須の違反は、`field` が両方とも `ttl_days` 固定のため、TTL 欄(モードによらず)に写す(S-D5)。
   - `errors` が空、照合できない `detail`、表にない `field` は、フォーム上部のアラート。
   - **本文の違反は 2 段階で返る**(形 → 範囲・桁・排他の順に、最初の 1 群だけ。S-D4)。送信後に、直した後で別の違反が出うる。画面側の検証が同じ規則を持つので、通常は出ない。
   - **`invalid_request` で `details.errors` がない**のは想定外(本文が読めない・Content-Type 違い・1 MiB 超など。S-E4): フォーム上部のアラートに診断として `code` と HTTP ステータスを出す。
5. **409 `source_already_exists`**: 識別子の項目の下(`details.status=deleting` なら補足)。**503**(`crawler_unavailable`・`crawler_unreachable`): フォーム上部の消えないアラート。**結果不明**(504 `crawler_response_lost`・`invalid_response`(Nginx の HTML の 502・504)・`network`・`timeout`): フォーム上部の消えないアラートに「S2 で確認する」と「**もう一度保存**」を出す(**保存系は再送が安全**。5.1。E 6.5)。

### 5.4 J2 の取消と再実行(EP-06 を呼ぶ)

1. `JobDetailPage` → `useJobDetailPage` → `useJobDetailQuery`(EP-10)。実行待ち・実行中は `polling.ts` が 10 秒ごとに再取得(終端で停止)。`job_id` が `isValidPathId` を満たさなければ取得せず「見つかりません」(3.3)。
2. `jobActions.ts` が応答(`cancellable`・`rerunnable`・`rerun_blocked_reason`・`stalled`・`latest_for_source`)から操作を返す。**`status=null` のジョブには操作そのものを出さない**。`null` のフラグ(`stalled`・`rerunnable`・`latest_for_source`)は「不可」で、取消・再実行を出さず、補足に「確認できません」。`cancellable=true` のときだけ「取消」。再実行は `rerunnable=true` なら「再実行」(primary)、`superseded`・`stalled` は**無効+理由**、`not_failed`・`not_crawl`・`source_deleting`・`source_missing`(AAPI-P-41)は出さない。`PageActions` が描く(jobs 2.3)。**ソース削除ジョブの「削除を再実行」は、ジョブが失敗で、かつ現在のデータソース(EP-02)がこのジョブの削除の失敗で止まっているときだけ出す**(`useJobDetailPage` が `isFailedDeleteJobOfSource` で `DeleteRerunCheck` を作って渡す。**v0.7**。3.8・3.9)。
3. **取消**: `JobCancelDialog`(DLG-3)→ `cancelJob`(EP-07)。200・202 はスナックバー。**409 `job_already_finished` は成功扱い**(ダイアログを閉じ「すでに終了しています(状態: …)」)。202 の後も終端までポーリングが続く。結果不明(5.1 の 5)は確認の導線。
4. **再実行**: 専用の EP はない(B 4.1)。`JobRerunDialog`(DLG-4)が J2 の応答の `source_id`・`force_delete`・`rewrite_mode` を**読み取り専用で提示**し、確認チェックの後、`startCrawl`(EP-06。同じ値を渡す)を呼ぶ。**`force_delete`・`rewrite_mode` が `null` のとき(FARC-P-46)は false として送り、「記録なし(なしとして実行)」と表示する**(破壊的な指定を推測で付けない)。成功は**新しいジョブの J2 へ移動**(#32)。409 `lock_held` なら 5.1 と同じ表示。
5. リース切れ(`stalled=true`)は「ロックを解放…」(DLG-5 → `releaseLock`(EP-08))が主操作。J2 の `LockCard`・概要のリース期限は、`lease_expires_at=null` なら「期限を確認できません(期限切れ)」(`formatLeaseExpiry(…, { expired: true })`。3.5)。EP-08 の 200 で **`released=false`**(解放するロックがなかった)のときは成功のスナックバーを出さず、ダイアログ内の info アラート「解放するロックがありませんでした」を出す(3.8。J-E6。実機未検証=推測を含む)。`lock_in_use` の `lock_state=unknown` は理由を断定しない文言。
6. **削除の再実行**(ソース削除ジョブの J2。**v0.7(実装で確定)**。HO-70): 「削除を再実行」→ `SourceDeleteRerunDialog` が、実行ボタンを押した時点で現在のデータソース(EP-02)をキャッシュを使わず取り直し(`useFetchLatestSource`)、削除中・このジョブが最新の削除ジョブで失敗、を満たすときだけ `deleteSource`(EP-05。`rerun_of` を付ける)を呼ぶ。満たさなければ送らず「状態が変わっています」を出す(取得に失敗したときは、404 なら削除済み、それ以外は確認できないので送らない)。送った後に状態が変わっていれば、API が 409 `delete_rerun_not_allowed` を返し、「削除は実行されていません」+「再読み込み」を出す(ダイアログは開いたまま)。成功は、スナックバー+「ジョブを表示」(新しい削除ジョブの J2 へ)。

### 5.5 X1 のタブ切替

1. `DocumentsPage` → `useDocumentsPage`。URL の `source`・`tab`・`page`・`size`・`sort` を `documentsParams` で正規化(不正値は既定値にして `replace`)。
2. `source` 未選択、または `isValidPathId` を満たさないなら `useDocumentsQuery` は `enabled: false`(「データソースを選んでください」/「見つかりません」)。選択肢は `useSourcesListQuery`(EP-01。削除中は選べない)。
3. タブの切替は `router.push` で `tab` を変え、1 ページ目に戻る(`documentTabs` の kebab の `id` を URL に、snake の `tab` を API に)。`useDocumentsQuery`(EP-11 `listDocuments`。query は `tab`・`page`・`items_per_page`・`sort`)が取得。前回データは**同じデータソース・同じタブ**のページ・並べ替えの変更のときだけ保持(`placeholder.ts`)。
4. **行の型の絞り込み**: ページが `tab` で `documentTabs` の定義を選び、その**アダプタ**が応答の `items`(判別子のない 4 型の `anyOf`)を、そのタブの行型の配列にする(応答の `tab` が自分のタブで、各行が他の 3 型にないキーを持つか。3.5)。合わなければ想定外の応答として診断つきのエラーブロック。
5. 応答の `tab_counts` を `CountTabs` の件数に使う(`null`・最上位 `unavailable` の `tab_counts.<タブ>` は「—」。引くのは `topCell`)。スキップのタブは各行の `existence`(`unknown` は「確認できません」。その行の `unavailable` の `existence`。一括検索(1 回の `ids` クエリ)の失敗は全行。行ごとに成否が分かれることはない。引くのは `rowCell`)。
6. エラーはパネルだけ(`x1-state-error`)。タブ名・データソースの選択は操作できる。更新は手動の「更新」のみ(`refetch()`)。

### 5.6 O1 のタブ切替とリクエスト送信(v0.4。E 5.5・5.6・5.8・6.8・7.8・8)

1. `OpenSearchPage` → `useOpenSearchPage`。URL の `tab`・`q`・`state` を `opensearchParams` で正規化する(`tab` が `request` 以外・未知の `state` は `replace` で直す)。
2. `tab` がクラスタ状態(既定)のとき、`useOpenSearchClusterQuery`(EP-12。query なし)が取得する。**`?tab=request` で開いたときは取得しない**。クラスタ状態タブのときだけ、見出し右に「最終更新・更新」(`refetch()`)を出す。
3. タブの切替は `update({ tab })`(**`push`**。`q`・`state` を保つ)。タブの中身は `v-if` で描画から外れるが、Query の `enabled` は一度 `true` になったら戻さないので、**往復しても EP-12 を再取得しない**。入力・結果・実行中の mutation はページの composable にあるので、タブの往復で消えない。`q`・`state` の変更は `replace`。
4. 「実行」: `requestForm` がパスを確認する(空・形式。エラーなら送らず、エラー要約を出してフォーカスを移す。画面仕様 2.3)→ 送信値(HEAD・空白だけの本文は `null`)を作り、`useSendOpensearchRequestMutation` で EP-15 `POST /opensearch/request` を呼ぶ。実行中は「実行」を `aria-disabled` にし、ハンドラでも二重実行をガードする。前回の結果は残し、進行バーを出す。
5. 結果: 200 は、`status`・`body`・`truncated` を自前の状態に置く(`status` が 400 以上でも失敗ではない)。`responseBody` が本文を整形する(JSON のみ。切り詰め・非 JSON はそのまま)。400 は `requestForm` の表で入力欄に写し、結果は変えない。503・`network`・`timeout`・`invalid_response` は結果のカードの中のエラーブロック(「再試行」なし。前回の結果は消える)。
6. 他の画面へ移る・再読み込みで、入力と結果は消える(保存しない。R14)。同じ画面の中の「戻る」「進む」では消えない。

---

## 6. 依存ルール

機械検査は **ESLint の `no-restricted-imports`**(flat config の `files` ごとの設定)を第一候補とする(E 11.1。FMOD-P-18)。パターンで書けない規則は FMOD-U-1。**検査の対象は、生成ディレクトリ(`src/admin/api/generated/`)と `dist/` を除く `apps/web/` のすべてのソース**(E 11.1)。**v0.9**: Search の生成ディレクトリ(`src/search/api/generated/`)と `dist-search/` も除く(SFE 13.3・3.5。確定(VG3-4)。未実施。前提タスク「土台」ST-3・ST-6(A の HO-96)。現行の `eslint.config.js` はまだ変わっていない)。**リポジトリ直下の `tests/integration/<名前>/`(`apps/web/` の外)は `apps/web` の ESLint の対象外で、R2・R3 は適用しない**(**v0.7**: 作らなかった。FMOD-U-8。7.1)。**`apps/web/tests/**`・`*.test.ts` に適用するのは R2 と、R3 のうち `fetch`・`XMLHttpRequest` の呼び出しと `@hey-api/*` の import の禁止だけ**(生成コードと HTTP を直接使わない。fixtures の型は公開口 `@/admin/api` から。7.1)。`fetch` の**差し替え**(`fetchStub.ts`。呼び出しではない)と、モックのパス(`**/api/admin/v1/**`)は許す(承認済みの案(ゲート5。2026-11-26))。他の規則(R1・R3 の残り・R4〜R17)は対象外。**v0.8: ただし `apps/web/tests/support/shared/` には、これに加えて下の注記「`tests/support/shared/` の依存の制限」を適用する**(そこでは公開口 `@/admin/api` の型の import と、文字列 `/api/admin/v1`(モックのパスを含む)も許さない。確定。Issue #62 のタスクの 0001)。

| # | 規則 | 理由 |
| --- | --- | --- |
| R1 | `shared/` は `admin/`・`search/`・`vue-router`・`@tanstack/vue-query`・生成コードを import しない(**v0.9**: `search/` を足した。SFE 13.1) | Search View と共有するため(2.3) |
| R2 | `admin/api/generated/` を import してよいのは `admin/api/` の中だけ。外は `@/admin/api`(公開口)だけ | 生成物の形の変更を `admin/api/` に閉じる(Hey API 0.x。E 5.2) |
| R3 | `fetch`・`XMLHttpRequest`・`@hey-api/*` は `admin/api/`・`search/api/`・`shared/api/` の中だけ。文字列 `'/api/admin/v1'` は `admin/api/` と `shared/api/` の中だけ、文字列 `'/api/search/v1'` は `search/api/` の中だけ(**v0.9**: `search/api/` と `'/api/search/v1'` を足した。SFE 13.1) | HTTP の入口を 1 か所にする(E 5.3) |
| R4 | `@tanstack/vue-query` を import してよいのは `admin/queries/` と `admin/app/setupQuery.ts` だけ(例外: **型の import(`import type`)は `admin/composables/useViewState.ts` でも可**。入力を構造的な型で受ける形にしてもよい)。`admin/api/` の手書きのコード(`client.ts` など。3.3)も import しない(Options を包まず、型を構造的に受ける必要もない) | 画面が Query の API を直接使わない |
| R5 | `admin/lib/` は `vue`・`vue-router`・`vuetify`・`.vue`・`queries` を import しない(純粋。ただし `import type { InjectionKey } from 'vue'` は可)。**型の import(`import type`)は `@/admin/api`(公開口)から可**(`existingJob.ts` の `JobStatus`・`JobType`、`expectedFields.ts`・`clusterValues.ts` の型など)。`generated/` は直接 import しない(R2) | 単体テストしやすく、サーバー・UI から独立 |
| R6 | `admin/queries/` は `vue-router`・`.vue`・`vuetify`・`components`・`templates`・`dialogs`・`shell`・`features`・`router`・`app` を import しない | データ取得を UI から分ける |
| R7 | `admin/components/`・`admin/templates/` は `queries`・`admin/api`(値の import)・`vue-router`・`features`・`dialogs`・`shell` を import しない(`admin/api` は `import type` のみ可)。`templates` が必要とする状態は **`viewState`(`admin/lib/viewState.ts` の型)を props で受け**、`error.code` を判定しない。パンくずは `admin/lib/injectionKeys.ts` の key で inject する(`shell` を import しない)。`composables`・`lib`・`shared` は可 | 見た目の部品はデータ取得を知らない(DS 11)。`templates` が `shell`(層 4)・`admin/api`(値)を import しない理由 |
| R8 | `admin/features/<A>/` は他の `features/<B>/` を import しない。`admin/router/`(`routeNames` は `admin/lib/` にあるので不要)・`admin/app/` も import しない。共有したいものは `components`・`dialogs`・`queries`・`lib` に移す | features どうしの結合を避ける |
| R9 | `admin/dialogs/` は `features`・`shell`・`router`・`app` を import しない。`admin/queries/mutations/` と `@/admin/api`(公開口。`describeError` など)を使ってよい | 画面から独立した操作の部品 |
| R10 | `admin/shell/` は `features`・`dialogs`・`router`・`app` を import しない(**v0.7(実装で確認)**: `router` を明記した。`eslint.config.js` の `admin-shell` ゾーンの許可は `shell`・`composables`・`lib`・`shared/*`・`queries/meta` と、型だけの `api`。`navGroups` は `app` が `@/admin/router` から取って props で渡す。3.5・3.7)。`queries/meta`・`composables`(`useBreadcrumbs`)・`vue-router` は可。route の `meta.featureFlag` の評価は `shell`(`SideNav`)だけで行う(外部リンクの定義は `featureFlag` を持たない。v0.7) | I-89 |
| R11 | `admin/router/` は `features` のページ・`templates`(404)・`lib` を import する。`queries`・`shell`・`app` は import しない(ガードは認証・`featureFlag` を持たない。MVP は遷移後の処理だけ) | |
| R12 | `@mdi/js` を import してよいのは `shared/theme/icons.ts` だけ(他はそこから)。`@mdi/font` は禁止 | アイコンを 1 か所で管理し、tree-shaking とポリシー確認(FARC-U-3)を 1 か所にする |
| R13 | `vuetify` の部品を import してよいのは `shared/ui`・`shared/theme`・`admin/components`・`templates`・`shell`・`dialogs`・`features` の `.vue` だけ(`api`・`queries`・`lib`・`composables` は不可。Admin と `shared` の範囲。Search の部品は SFE 13.3 のゾーン)。`createVuetify` を呼ぶのは `admin/app/setupVuetify.ts` と `search/app/setupVuetify.ts` だけ(**v0.9**: `search/app/setupVuetify.ts` を足した。SFE 13.1) | Vuetify の設定の入口を 1 か所にする(DS 3) |
| R14 | `localStorage`・`sessionStorage` を使わない(ユーザー設定を持たない) | E 8章 |
| R15 | `admin/app/` を import するのは `main.ts`(Admin の `src/main.ts`)だけ(**v0.9**: Admin の `src/main.ts` のことと明記した。Search の入口 `src/search/main.ts` は SFE 13.2 の SR-5。SFE 13.1) | 最上位 |
| R16 | `admin/composables/` は `queries`・`components`・`templates`・`dialogs`・`shell`・`features`・`router`・`app` を import しない。`vue`・`vue-router`・`@/admin/api`(公開口。`useViewState` が `describeError` を使う)・`lib` は可 | 汎用の composable を層 2 に保つ |
| R17 | `admin/api/` は `admin/` 内の他のモジュール(`lib`・`queries`・`composables` など)を import しない。import してよいのは `shared/api` と自分の `generated/` だけ(承認済みの案(ゲート5。G5-3。2026-11-26)) | `lib` は型を公開口から import する(R5)ので、逆向きを許すと循環する。層 1 の最下部に保つ |

- **v0.9(Search View の追加。確定(VG3-4)。SFE 13 章。実装は前提タスク「土台」ST-6(A の HO-96)。2026-12-12 に実施済み。ゾーンの名前と、テストへの規則の追加は A の HO-96 を参照)**: R1〜R17 は Admin と `shared` に効く(R1・R3・R13・R15 の文言だけを上のとおり直した)。Search(`src/search/`・`tests/support/search/`)の規則(SR-1〜10。`admin/` と `search/` は互いに import しないこと(SR-1)、`tests/support/search/` と `tests/support/admin/` の相互の禁止(SR-6)を含む)・層・ESLint のゾーンは **SFE 13.2・13.3 が正本**で、本書は再掲しない。R12・R14 など `eslint.config.js` の全体の規則は Search にも効く(SFE 13.2)。
- **層の向き**(2.2)は R1〜R17 の組み合わせで表す。同じ層どうし(`dialogs` と `shell`、`components` と `templates`、`queries` と `composables`)の import は、上の規則に書いたもの以外は**禁止**とする(案)。
- **生成コードの扱い**(承認済みの案(ゲート4。2026-11-26)。FARC-P-45):
  - `src/admin/api/generated/` は lint・format の対象外なので、**中の `fetch`・`@tanstack/vue-query`・`@hey-api/*` の import は R3・R4 の検査に掛からない**(生成物の実装。手書きのコードには適用する)。
  - 除外されるのは**生成ファイル自身の検査**だけで、**R2 は import する側に掛かる**ので除外の影響を受けない(生成ディレクトリの外から `generated/` を import すると R2 で落ちる)。
  - `admin/api/` の手書きのコード(`client.ts`・`index.ts` など)は検査の対象で、`generated/` を import してよいが(R2)、`@tanstack/vue-query` は import しない(R4。エラーの正規化は client の interceptor で行い、Options を包まないので不要。3.3)。
- **`src/main.ts` の `import 'vuetify/styles'` は R13 の対象外**: R13 は Vuetify の**部品(コンポーネント・composable)**の import を制限する規則で、`vuetify/styles` は CSS の副作用 import であり部品ではない。必須(`vite-plugin-vuetify` はコンポーネント単位の CSS しか入れない。2.4)で、`main.ts` だけに置く。`main.ts` は `admin/app/` の import(R15)・`vuetify/styles` の import・`@/admin/api` の `configureApiClient` の呼び出し(2.4。E 5.3)だけをする。
- **`admin/lib` が型を `@/admin/api` から import する**のは、R5 の「型の import(`import type`)は公開口から可」のとおり。公開口は、`lib` が使う型(`JobStatus`・`JobType` など。スキーマ名の型)を再 export する(3.3)。
- 規則はパターンの否定(`!`)で書けるか、`import type` だけを許す例外(R4・R5・R7)を `no-restricted-imports` で表せるか、`features` ごとの override が冗長にならないかを実装時に確認する(FMOD-U-1)。足りなければ `eslint-plugin-boundaries` か `dependency-cruiser` を足す(E 11.1)。
- **v0.7(実装で確定。E 11.1)**: R1〜R17 のほかに実装で足した規則(親ディレクトリへの相対 import・`process`・`Buffer`・動的 `import()`・`import.meta.glob`・`@/admin/api/**` の深い import・素のタイマーの禁止など)は 2.4 の `eslint.config.js` の行にまとめた。**R1〜R17 の番号と内容は変えていない**。
- **`tests/support/shared/` の依存の制限(v0.8。7.1 の振り分け基準の機械検査。R 番号は付けない(確定。2026-12-08 ユーザー回答))**: `tests/support/shared/` を、アプリ(現在は Admin View)固有の実装・型・フィクスチャ・API パスに依存しない共通のテスト基盤に保つ(7.1。将来、別のアプリのテストからも使えるようにするため。Issue #62)。禁止する依存・専用ゾーンにすること・例外の扱いは**確定**(Issue #62 のタスクの 0001)。
  - **対象**: `apps/web/tests/support/shared/` 配下の `.ts`(`*.test.ts` を含む)。
  - **禁止する依存**: (a) `tests/support/admin/` への相対 import(`../admin/mount` など)、(b) `src/admin/` への相対 import(`../../../src/admin/api` など)、(c) `@/admin` と `@/admin/**` の import(`import type`・`export … from` を含む。公開口 `@/admin/api` の型も不可)、(d) (a)〜(c) を指す動的 `import()`、(e) 文字列 `/api/admin/v1` を含む文字列リテラルとテンプレートリテラル(Admin API のパス)、(f) (a)〜(c) を指す型の位置の `import()`(`type T = import('@/admin/api').JobStatus`・`typeof import('../admin/mount')`。確定。2026-12-08 ユーザー回答)。
  - **引き継ぐ規則**: tests の規則(上の冒頭の段落。R2 と、R3 のうち `fetch`・`XMLHttpRequest`・`@hey-api/*`)もそのまま適用する。flat config では、同じ規則を設定するブロックが複数あると後のブロックが前を置き換える(`apps/web/eslint.config.js:6-9`)ため、shared 用のブロックは、tests の規則のオプションに (a)〜(f) を足した 1 つのブロックにする。shared で `@/admin/api/…`(深い import)を書くと、引き継いだ R2 と (c) の両方が報告される。この二重の報告は許し、R2 はそのまま引き継ぐ(確定。2026-12-08 ユーザー回答)。
  - **許すもの**(検査にかからない): `shared/` の中どうしの相対 import。外部パッケージ(`@playwright/test`・`vitest`・`@tanstack/vue-query` など。R1 に相当する `vue-router`・`@tanstack/vue-query` などの禁止は足さない。`queryTesting.ts` が `@tanstack/vue-query` を使うため。確定(0001 のスコープ外))。`/admin/` を含む URL(`e2eServer.ts` の `E2E_BASE_URL` = `` `http://${E2E_HOST}/admin/` ``。Vite の `base` 由来の、現時点の実行環境の設定値で、Admin API のパスではない。(e) にかからないので、設定・無効化コメントでの例外は置かない)。`tests/support/admin/` から `shared/` への import は従来どおり可(`admin/` には tests の規則だけを適用する)。
  - **例外**: `unmockedApi.test.ts` の `isApiRequestUrl` のテストのサンプル URL のうち、`/api/admin/v1/…` を含む 2 行(作成時点の 7・8 行目)は (e) にかかる。**該当する行ごとに `// eslint-disable-next-line no-restricted-syntax -- <理由>` を付ける**(確定。0001 の Q2)。理由には、Admin API への依存ではなく判定のサンプルであることを書く。ファイル単位・ゾーン単位の除外や、パターン側の例外は置かない。同じファイルの `/admin/src/admin/api/…` などのサンプル(作成時点の 16〜20 行目)と、`unmockedApi.ts` のコメントの `/admin/src/admin/api/…` は検査にかからない。
  - **検査の限界**(確定。2026-12-08 ユーザー回答。ただし `import.meta.glob` を止めないことはメインエージェントの判断): 文字列の引数でモジュールを指す書き方(`vi.mock('<パス>')` など)は (a)〜(c) の対象外(`/api/admin/v1` を含めば (e) にかかる)。(d) は、指定が文字列リテラルのときだけ検査する(テンプレートリテラル・変数の指定は対象外。tests の R2 の動的 import の検査と同じ限界)。`import.meta.glob('../admin/*')` などの glob の指定は止めない(tests のゾーンは `import.meta.glob` 自体を禁止していない。glob のパターンは (a)〜(c) の判定の対象外。文書レビューの指摘への対応)。コメントは検査しない。`.ts` 以外のファイルは対象外(tests のゾーンと同じ)。
  - **ESLint での実現**(名前と判定の方式は確定。2026-12-08 ユーザー回答。判定式は例): ゾーン `tests-support-shared`(ブロック名 `loreley/zone/tests-support-shared`、`files: ['tests/support/shared/**/*.ts']`、印 `loreley-zone:tests-support-shared`)を足し、既存の `loreley/zone/tests` の `ignores` に `tests/support/shared/**` を足す(`files` を重ねない。`eslint.config.js:6-9` の約束)。ゾーン名は、`RULE_BY_ZONE` の `shared-` 接頭辞(`src/shared/` のゾーン。R1)と区別するため `shared-` で始めない。(a)・(b) は「`./`・`../` で始まり、パスの区切りの間に `admin` という区切りを含む指定」で判定する(例: 正規表現 `^\.{1,2}/(?:.*/)?admin(?:/|$)`。`../admin/mount`・`../../../src/admin/api`・`../../e2e/admin/x` が当たり、`./unmockedApi`・`../setup` は当たらない)。(c) は `no-restricted-imports` の `group`(`@/admin`・`@/admin/**`。`allowTypeImports` は付けない)、(d)・(e)・(f) は `no-restricted-syntax`。
    - (d) の判定式の例: `ImportExpression[source.value=/^(?:@\/admin(?:\/|$)|\.{1,2}\/(?:.*\/)?admin(?:\/|$))/]`(esquery の正規表現では `/` を `\/` にエスケープする。`eslint.config.js` の JavaScript の文字列に書くときは、さらに `\` を重ねる。既存の `eslint.config.js:328` と同じ書き方)。
    - (f) の判定式の例: `TSImportType[source.value=/^(?:@\/admin(?:\/|$)|\.{1,2}\/(?:.*\/)?admin(?:\/|$))/]`((d) と同じ正規表現)。このリポジトリの typescript-eslint 8.74 では、`TSImportType.source` が `Literal` そのものである(走査キーは `source`・`options`・`qualifier`・`typeArguments`。旧版の `argument`(`TSLiteralType`)は走査されないので、`TSImportType > TSLiteralType > Literal` の形では 1 件も報告されない。文書レビューで lintText により確認)。`typeof import('…')` も `TSTypeQuery` の中の `TSImportType` なので、同じセレクタで止まる。**typescript-eslint の版を上げたときは、回帰テストの (f) の違反行で、実際に報告されることを確かめる**。
    - (e) は R3 の文字列の検査(`eslint.config.js:279-286`)と同じセレクタ。
    - メッセージは `依存ルール(tests/support/shared):` で始める。(a)・(b) のメッセージは「admin という名前のディレクトリへの相対 import」とする(判定の範囲に合わせる。文書レビューの指摘への対応)。(c)・(f) のメッセージには「shared では公開口 `@/admin/api` の型も使えない」と書く(確定。2026-12-08 ユーザー回答)。
  - **回帰テスト**(`tests/support/dependencyRules.test.ts`。行を足し、既存の行は消さない。確定): `tests/support/shared/` のファイルとして書いたときの行を足す。
    - **違反の行**: (a)〜(f) の違反になる行(値と型の import、リテラルとテンプレートリテラル、動的 `import()`、型の位置の `import()`(`type T = import('@/admin/api').JobStatus` と `typeof import('../admin/mount')`))。(f) の違反行は、ruleId(`no-restricted-syntax`)だけでなく、`依存ルール(tests/support/shared)` を含むメッセージで判定する(同じ ruleId の (d)・(e) や R2 の報告で通ってしまわないように)。
    - **tests の規則の引き継ぎの行**: `@/admin/api/**`(R2)・`@hey-api/*`(R3)・`fetch`(R3)・`XMLHttpRequest`(R3)の違反。**引き継ぎの行は、ruleId だけでなく、R 番号を含むメッセージ(`依存ルール(R2)`・`依存ルール(R3)`)で判定する**(shared の新しい規則の報告で通ってしまわないように。`@/admin/api/**` は (c) と二重に報告されるため)。
    - **許される行**: `e2eServer.ts` と同じ形の `/admin/` を含む URL、`shared/` の中どうしの相対 import、`tests/support/admin/` から `shared/` への import(tests ゾーン)、tests の規則で許される書き方のうち admin に依存しないもの(`fetch` の差し替えなど)。
    - **`EXPECTED_ZONE`**: `tests/support/shared/e2eTest.ts` と `tests/support/shared/unmockedApi.test.ts`(`**/*.test.ts` にも一致するファイル)が `tests-support-shared` だけに属する行と、`tests/support/setup.ts` が `tests` だけに属する行(直下が新ゾーンに入らないことの確認)を足す。
- **v0.4(O1 の 2 タブ・EP-15)で規則は変えない**(実装後も同じ): EP-15 の `useMutation` は `queries/mutations/` に置き(R4・R6)、ページの composable(`features`。`queries` の composable を呼ぶのは従来どおり)から呼ぶ。`features/opensearch/` の中の新規ファイルは R8(他の `features` を import しない)の範囲に収まる。入力と結果を保存しないことは R14 が検査する。**`v-html` の禁止**は E 11.1 のとおり ESLint の `vue/no-v-html` で行い、`eslint.config.js` の `base-rules` で `error` にした(実装で確定。FMOD-U-15)。
- **規則を破りやすい場所**(実装時にレビューで見る): `features` からの `vue-query` 直接利用(R4)、`components` からの `useRoute`(R7)、`api` の `generated` の直接 import(R2)、公開口が返さない `{Op}Response2` の型の利用(3.3)、Query の `error` を `ErrorResponse` と信じて `.error.code` を読むこと(FARC-P-44。`isApiError`・`describeError` を通す。lint では検出しにくい)、`configureApiClient()` の冪等性を壊すこと(呼ぶたびに interceptor を登録する書き方。3.3。7.2 の単体テストで見る)、EP-12・13・14 への query の付与(3.3。lint では検出しにくい。7.2 のテストで見る)、`lease_expires_at` を `formatLeaseExpiry` を通さず整形すること(3.5。lint では検出しにくい)。

---

## 7. テスト構成

E 10 の方針の置き場。テストコード・設定ファイルは作らない(FARC-P-38。設計タスクの制約。**v0.7(追記)**: テストと設定は実装タスクで作られた。実体に合わせた木と記述は 7.1 以降)。

### 7.1 配置(FMOD-P-19)

```text
# `src/`・`tests/support/`・`tests/e2e/` は `apps/web/` の中(リポジトリ直下の `tests/integration/<名前>/` は作らなかった。下の補足)
src/**/<対象>.test.ts          # Vitest。対象の隣に置く(純粋ロジック・composable・部品)
src/**/<対象>.contract.test.ts # Vitest。OpenAPI・実際に送られる URL との契約テスト。対象の隣(名前は案)
tests/support/                 # 置き場は依存先で決める(下の補足)
  setup.ts                     # (直下)Vitest の setup(単体テストだけ。E2E では呼ばない): `configureApiClient()` の呼び出し(本番と同じ設定。E 5.3。冪等)、生成クライアントの `baseUrl` の絶対 URL への上書き(下の「jsdom と `fetch` の差し替え」)、jsdom に無い API(`ResizeObserver`・`window.scrollTo`・`Element.scrollIntoView`・`visualViewport`)のスタブ、`enableAutoUnmount`・スナックバーの後始末(`test.server.deps.inline: ['vuetify']`・`test.env.TZ=Asia/Tokyo` は vite.config.ts。E 10.1)
  dependencyRules.test.ts      # (直下)依存ルール(6章)の検査と、違反サンプルのテスト。dependencyMatrix.test.ts・eslintInstance.ts・environment.test.ts も直下
  admin/                       # Admin View 固有(`@/admin/**` の型・実装、または `/api/admin/v1` に依存するもの)
    mount.ts                   # createVuetify()+VLayout+Router+QueryClient(retry:false)で包む共通ヘルパー
    fetchStub.ts               # Vitest 用: fetch を差し替え、生成クライアントを実際に通す(MSW は使わない)。受けた Request(URL・メソッド・本文)を記録する
    mockApi.ts                 # Playwright 用: page.route('**/api/admin/v1/**')。未モックの /api/ への要求は失敗させる(E 10.2)
    apiErrors.ts               # A 5.2 の形のエラー応答(JSON)と、Nginx 由来の HTML のエラー応答・通信断を作るビルダー(型付き)
    fixtures/                  # EP ごとの応答。生成した型で `satisfies`(meta.ts・dashboard.ts・sources.ts・jobs.ts・documents.ts・opensearch.ts)
    (ほか)                     # composableTesting.ts・blankPage.ts・screenCases.ts・routeStubs.ts・viewStates.ts・documentsByTab.ts・sourceFormPages.ts
  shared/                      # アプリ固有の実装・型・フィクスチャに依存しない、共通利用を想定したテスト基盤(v0.8: lint で検査。6章の「`tests/support/shared/` の依存の制限」)
    e2eTest.ts・unmockedApi.ts # Playwright の `test` の拡張と、未モックの `/api/` を失敗にするガード(E 10.2)
    (ほか)                     # e2eServer.ts(E2E の dev サーバーの場所)・browser.ts・layout.ts・queryTesting.ts・resizeObserverStub.ts
  search/                      # (v0.9。未作成。ST-7)Search View 固有: mount.ts・mockApi.ts・fixtures/(SFE 15 章)
tests/e2e/
  globalSetup.ts               # dev サーバーの暖機(直下)
  admin/<機能>/                # Playwright(API モック)。機能ごと: smoke・shell(ガード・SPA 内 404)・dashboard・sources・jobs・documents・opensearch・cross-cutting・api-client。`*.spec.ts` と、機能内の複数の spec が使う `<機能>Helpers.ts`
  search/                      # (v0.9。未作成。ST-7)Search View の E2E(SFE 9.2・15 章)
  infrastructure/              # E2E の基盤そのものの確認(API モックの動作・未モックの /api/ の検出・タイムゾーン)。Admin API のモックの確認を含み、`tests/support/admin/`(blankPage・apiErrors・mockApi・fixtures)を使う
```

- **v0.9(Search View のテストの配置。確定(VG3-4)。SFE 15 章。未作成。前提タスク「土台」ST-6・ST-7。A の HO-96)**: 単体・部品のテストは `src/search/**` の対象の隣、移した `shared/api` のテストは `src/shared/api/*.test.ts`、テストの補助は `tests/support/search/`、E2E は `tests/e2e/search/`、依存ルールの回帰は `tests/support/dependencyRules.test.ts`・`dependencyMatrix.test.ts` に行を足す。`tests/support/search/` と `tests/support/admin/` は互いに import しない(SFE 13.2 の SR-6)。Playwright の 2 つ目のプロジェクト・開発サーバー、E2E の規約・README の変更は SFE 9.2・16 章(ST-7)。
- `apps/web/tests/` は `@/admin/api`(公開口)の**型だけ**を import し、`generated/` を直接 import しない(R2 を `apps/web/tests/` にも適用する。fixtures の型付けのため)。公開口は `{Op}Response2` を再 export しない(3.3)ので、fixtures は**スキーマ名の型**(`JobDetailResponse` など)で `satisfies` する。**v0.8**: `tests/support/shared/` は、公開口の型も含めて `@/admin/**` を import しない(6章の注記「`tests/support/shared/` の依存の制限」)。
- **`tests/support/` の振り分け基準(v0.5)**: `@/admin/**` の型・実装や `/api/admin/v1` に依存するものは `admin/`、アプリ固有の実装・型・フィクスチャに依存しないものは `shared/`、Vitest の基盤と依存ルール・環境の検査は直下。`shared/` は、現時点の実行環境に固有の設定値(`e2eServer.ts` の `/admin/` を含む base URL、`unmockedApi.test.ts` の URL のサンプル)は許容する。アプリを追加するときに必要な汎用化はそのとき行う。**v0.8**: `shared/` が admin に依存しないことは lint が検査する(6章の注記「`tests/support/shared/` の依存の制限」。確定。Issue #62 のタスクの 0001)。上の 2 つの許容のうち、`e2eServer.ts` の base URL はどの検査にもかからない。`unmockedApi.test.ts` のサンプルのうち `/api/admin/v1` を含む行は、行ごとの理由つきの無効化コメントで許す。
- **E2E の spec の振り分け(v0.5)**: 画面・機能の確認は `tests/e2e/admin/<機能>/`、画面をまたぐ確認は `cross-cutting/`、E2E の基盤の確認は `infrastructure/`。`jobs`・`sources`・`documents` は describe 単位で複数の spec に分ける。部分実行(機能・spec・題名・`file:line`)と、変更箇所に応じた実行範囲は `apps/web/README.md` の「E2E の実行範囲」と `.claude/rules/e2e-testing.md`(本書は配置だけを定める)。
- `apps/web/` 直下の `playwright.config.ts` が `tests/e2e/`(配下の `admin/`・`infrastructure/` を含む)を指す。`baseURL` は `http://localhost:15173/admin/`(末尾スラッシュ。E2E 専用ポート。**v0.7(実装で確定)**: v0.6 までは 5173。2.4・E 10.2)。`tests/e2e/` は API モックのテストだけで、実 API のスモークは置かない(下)。
- **jsdom と `fetch` の差し替え**(確認 2026-11-26。作業記録 0005 の 3a): Node 単体では、生成クライアントの相対 `baseUrl`(`/api/admin/v1`)で `new Request()` が `Invalid URL` になり、`{error: TypeError}` が**黙って返る**。そのため Vitest は jsdom 環境(E 10.1。jsdom 31)で `fetch` を差し替えてテストする。**jsdom 環境で相対 `baseUrl` の `Request` は解決されない**(**v0.7(実装で確定): E の FARC-U-9 の解消**。`fetch` の差し替え先は、`configureApiClient()` が `setConfig` で渡すタイムアウト付き fetch の内側で呼ばれるもの)。そのため **`tests/support/setup.ts` が `client.setConfig({ baseUrl: 'http://localhost/api/admin/v1' })` を呼んで絶対 URL に上書きする**(`client.ts` にテスト用の形は持たせない。`baseUrl` が `/api/admin/v1` であることの確認(3.3)は、上書き前の値で別に行う。E 10.1)。**この `client` は公開口に出さないため、`setup.ts` だけが生成ディレクトリから直接 import し、ESLint の `no-restricted-imports` を行単位で無効にしている**(R2 の例外。テスト基盤だけ)。
- **実 API の接続確認(`tests/integration/<名前>/` は作らなかった。v0.7。確定: ユーザー確認の根拠が記録にある。E v0.6 の 10.2 と同じ。FMOD-U-8)**: 実装タスクでは作らず、手動の実機確認で代替した。**`web` 経由の自動スモークは別タスク(未作成)**。以下は設計時の内容(案)で、**作るときの参考**として残す(リポジトリ直下の `tests/integration/api/` の結合テストは、`web` を実物(`apps/web` のビルド)で起動して EP-13 の `web` 判定を確認するが、`web` の画面操作はしない)。**設計時の内容(案)**: `web` 経由で実 API に接続する確認は、既存の結合テスト(リポジトリ直下の `tests/integration/{api,crawler,indexer}/`)の慣習に倣い、**リポジトリ直下の `tests/integration/<名前>/`(`apps/web/` の外)** に置く(FMOD-U-8 の候補 (b)。0004 で「現実的」とした。名前・ツールは実装時に決める)。既存の結合テストと同じく、固定のホストポート(**9200・8000・8001・8080**。`web` の公開ポートは `WEB_HOST_PORT`)と compose のプロジェクト名を共有するので**同時に動かさない**(排他ロックと共通ファイルは `scripts/lib/` の流儀に揃える)。内容の案(読み取りのみ。E 10.2): D1・S1・O1 が `web` 経由で開く、`/admin/sources` の再読み込みが SPA を返す、`/admin/assets/` の欠落ファイルが 404、`/api/admin/v1/…` の未知のパスが JSON の 404、`%2F`・`%2E` を含む `job_id` が `web`(Nginx)を素通しされること(E 12.4 の FARC-U-21。FMOD-P-4 の確認)。期待値の案(文書レビューの指摘): `GET /api/admin/v1/jobs/a%2Fb` → 404 `not_found`、`GET /api/admin/v1/jobs/%2E` → 404 `job_not_found`(**v0.7**: 実機で確認済み。E の FARC-U-21。手動の確認で、自動のテストはない)。変更操作は含めない。

### 7.2 モジュール別のテストの種類

| 対象 | 種類 | 内容 |
| --- | --- | --- |
| `admin/api/errors/errorTable`・`describeError` | Vitest(単体) | **B 2.3 の全 `code`(Admin 固有 15 種+共通 6 種)を表から網羅**(code を足すとテストが落ちる。E 10.1)。`lock_state` ごとの variant。書き込み(EP-03〜08)の `invalid_response`・`network`・`timeout`・`crawler_response_lost` で `outcomeUnknown=true`(EP-03・04 は再送可)、読み取りは「再試行」ボタンを出す |
| **`errorTable` ↔ OpenAPI の `description`**(`admin/api/errors/errorTable.contract.test.ts`) | Vitest(契約。承認済みの案(ゲート4。2026-11-26)) | コミット済みの `openapi/admin-v1.json` を読み、全 EP の `responses` の説明文(`… error.code: a, b` の書式)から code を集めて、(1) **OpenAPI に出る code が全部 `errorTable` にある**、(2) **`errorTable` の Admin 固有 15 種が OpenAPI のどれかの説明文に出る**ことを検証する。OpenAPI で `code` は string で列挙がなく、**code は各 EP の説明文にしか出ない**ため、表(手書き)と説明文(API の実装由来)のずれをここで検出する。OpenAPI の説明文に出る code は Admin 固有 15 種+共通の `invalid_request`・`unavailable` の計 17 種(**v0.7**: 14 → 15 種、16 → 17 種。`delete_rerun_not_allowed`。契約テストの期待値で確認)で、共通のうち `not_found`・`method_not_allowed`・`http_error`・`internal_error` は OpenAPI に宣言がない(確認 2026-11-26)ので、A 5.2・B 2.3 から作った表の側だけで網羅する。JSON は CI の「再生成して差分ゼロ」(E 11.2)で実装と一致が保たれるので、実行時に API を呼ばない。説明文の書式が変わるとテストが落ちる(それで検出してよい) |
| `admin/api/errors/toApiError` | Vitest(単体) | 3.3 の「interceptor が受け取る値」の表の全行: パース済みの JSON(A 5.2 の形)→ `kind='api'`(`outcomeUnknown` は `details.outcome_unknown` から)、`string`(HTML)→ `invalid_response`(`status` つき)、`TypeError` → `network`、タイムアウト → `timeout`、`Error` でない値・`error.code` を持たない JSON → `invalid_response`。`fetchStub` で JSON のエラー・HTML の 502・504・通信断を返したとき、生成 SDK を通した実際の失敗が、error interceptor 経由で `ApiError` として投げられること。Query の `AbortError`(キャンセル)は `ApiError` にならずそのまま通り、タイムアウト(`TimeoutError`)は `timeout` になる(区別。E 5.3)。**`isApiError` でないものを `describeError` に渡すと `invalid_response`** |
| **`admin/api/pathParams`**(`pathParams.contract.test.ts`)・`client` | Vitest(契約。承認済みの案(ゲート4)) | **パス値の検証**: `fetchStub` で**実際に送られる URL**を捕捉して(生成 SDK を通す)、`job_id='a%b?c#d'` → `/jobs/a%25b%3Fc%23d`、`a/b` → `%2F`、日本語が正しくエンコードされることを検証する。値全体が `.`・`..`・空文字・制御文字を含む値・文字列でない値は、**パスに入れる値のどれ**(`source_id`・`job_id`)でも**リクエストを送らず**拒否され、合成した `invalid_request`(400)になること(送ると `/jobs/`・1 階層上など別の EP に化けるため)。`a.b`・`my.source`・`..a`・`a..` は拒否されず、そのまま送られること。`isValidPathId` の純関数としての網羅。`client`(`configureApiClient()`): `client.getConfig().baseUrl` が `/api/admin/v1`・タイムアウト(偽のタイマー。読み 45 秒・書き 90 秒)・利用者の中断(`AbortError`)とタイムアウトの区別・`ApiError` への正規化・**2 回呼んでも interceptor が二重に登録されない**(冪等) |
| `admin/queries/*` | Vitest | key factory、`polling.ts`(D1 のオン・オフ、J2 の状態ごとの間隔)、`placeholder.ts`(同スコープだけ)、`invalidation.ts` の表、`enabled: false`(`isValidPathId` が偽・`source` 未選択)、**EP-12・13・14 のリクエスト URL に query が付かない**(`fetchStub` で `?` の不在を確認) |
| `admin/lib/unavailable`・`expectedFields`・`leaseExpiry`・`existingJob`・`clusterValues`・`lockStateView`・`viewState`・`units`・`validation` | Vitest(純粋) | 正式パス(最上位)と行内の相対パス(行の `unavailable`)・`cellState` の 4 状態(行・最上位のそれぞれ)・**source-a の未実行(キーなし)と source-b の読み取り失敗(キーあり)の区別・全行失敗(全行に同じキー)・1 行だけの失敗(他の行に影響しない)**・`expectedFields` の行型ごとの表(**v0.10**: `extract_failed`・`summary_pending` の `source_updated_at=null`(行の `unavailable` にキーなし)が `none`(値がない)になり、`unreadable` にならないこと。Web Connector 設計書 13.6)・番兵と `stalled=true` かつ `lease_expires_at=null`(`expired: true`)・`canLinkToJob`(`status`・`job_type` の null・未知の値)・OpenSearch の状態値の未知値(中立)・ロック状態 7 値+取得失敗の写像(E 5.10)・`viewState` の写像(E 6.2)・日 ↔ 秒・丸め(`String(n)` に頼らない桁判定 `Number(n.toFixed(2)) !== n`・十進での丸めの境界値 `2.675`・`1.005`)・9 桁・パターンのバイト数 |
| `admin/composables/useListParams`・`useBreadcrumbs`・`useViewState` | Vitest | URL ↔ 条件、不正値の正規化(`replace`)、条件を変えたら 1 ページ目に戻る、`push`/`replace`。パンくずの親の解決(`params` の引き継ぎ)。`viewState` の組み立て(404 の「見つかりません」・stale・`describeError` の結果) |
| `features/*/models`・`*Actions.ts`・`*Params.ts` | Vitest(純粋) | `dashboardViewModel`(降格)、`indexFilter`・`matrixModel`(API の並びを保つ。補完しない)、`jobActions`・`sourceActions`(状態 → 操作の全組合せ。`status=null` は操作なし)、`documentTabs` の kebab ↔ snake と**行型のアダプタ**(4 型を他の型にないキーで判別、合わない行・タブは想定外)、`sourceRow`(`status=null` の行は「削除中」にしない)、`fromSettings`(TTL モード・丸め・`malformed`) |
| **`features/opensearch/models/requestForm`・`responseBody`・`responseStatus`・`opensearchParams`**(v0.4。実装済み。それぞれ `.test.ts`) | Vitest(純粋) | E 10.1 の「O1 のリクエスト送信」: 整形(ネスト・空のオブジェクトと配列・文字列の中の記号・**2^53 を超える数値が変わらない**・非 JSON はそのまま・切り詰めはそのまま)、パスの検証、送信値(HEAD・空白だけの本文は `null`)、400 の `field`・`reason` → 入力欄・文言の表(画面仕様 2.3 の全行)、ステータスの区分の表、`tab` の既定・`request`・未知の値の正規化と、`q`・`state` の維持 |
| **`OpenSearchPage`・`useOpenSearchRequest`**(v0.4。実装済み。`OpenSearchPage.test.ts`・`pages/OpenSearchRequestTab.test.ts`。E2E は `tests/e2e/admin/opensearch/opensearchRequest.spec.ts`) | Vitest(コンポーネント) | 「最終更新・更新」がクラスタ状態タブだけ、タブの往復で入力と結果が残り EP-12 を再取得しない、`?tab=request` で開いたとき EP-12 を呼ばない、タブの切替が `push`・`q`/`state` が `replace`、実行中の二重実行ガード、400・503・OpenSearch の 404 の見え方、メソッドの選択肢が GET・HEAD だけ、`v-html` を使わない(本文の `<b>` が文字のまま出る)。**既存の `OpenSearchPage.test.ts` のクラスタ状態タブの検証は変えない**(リグレッション) |
| **`api/responseShapes`・`queries/mutations/sendOpensearchRequest`**(v0.4。実装済み。`responseShapes.contract.test.ts` の 2xx の件数は 16 → 17) | Vitest(契約・単体) | `responseShapes.contract.test.ts` が EP-15 の項目を OpenAPI の required・型・null 許容と突き合わせる。`fetchStub` で、URL が `/opensearch/request`・メソッドが POST・本文が 3 項目・クエリなし・応答の形が違うとき `invalid_response`・タイムアウトが 90 秒 |
| **`features/sources/form/toRequest`** | Vitest(純粋。承認済みの案(ゲート4)) | **説明(v0.3)**: 前後の空白(全角空白・改行を含む)を除き、空・空白だけは `null`、**キーを常に持つ**(S3・S4)。 **`ttl_days` と `ttl_seconds` の使わない方が、キーごと存在しない**こと(`'ttl_seconds' in body` が偽。`JSON.stringify` した結果に `null` の `ttl_*` が現れない)。日・秒の両モード。A の完了前(生成型が `ttl_*` を `number \| null` としていたため型は通った)でも後でも同じ出力であること。S4 は `source_id`・`connector_type` を含めない。`connector_config` は 5 項目を常に全部 |
| **S4 の編集対象 ID の切り替え**(`SourceEditPage`) | Vitest(コンポーネント。承認済みの案(PR #21 のレビュー指摘への対応。ユーザー指示 2026-11-26)) | `sourceId` が変わったとき(a → b)、フォームの値・検証エラー・サーバーエラー・送信状態が作り直され、`updateSource` に前の ID の入力が送られないこと(E 5.8・10.1) |
| **タイムアウトが本文の取得完了までを対象にすること**(`configureApiClient` のタイムアウト付き fetch) | Vitest(`fetch` の差し替え。承認済みの案(PR #21 のレビュー指摘への対応。ユーザー指示 2026-11-26)) | ヘッダー受信後に本文の受信が止まったとき、時間切れ(`timeout`)になること。呼び出し側の中断が本文の取得完了まで伝わること(E 5.3・10.1。方式は FARC-U-22 の (5)) |
| **J1 の行操作の無効化**(`JobsListPage`・`JobsTable`) | Vitest(コンポーネント。承認済みの案(PR #21 のレビュー指摘への対応。ユーザー指示 2026-11-26)) | `isPlaceholderData` が `true` の間は、行の取消が無効になること(E 5.6・10.1) |
| `features/sources/form/fieldMap`・`serverErrors` | Vitest(純粋) | `description` の `range`・`type`・`format` → 説明の欄(v0.3)、`ttl_days` 固定の排他・必須 → TTL 欄、添字つき・添字なしの配列エラー、`connector_config` 単体 → 上部アラート、照合できない `detail`・表にない `field` → 上部アラート、`invalid_request` で `details.errors` なし → 診断つきの上部アラート。**v0.10**: Web の `field`(添字つき・添字なし)→ Web の入力欄・行、Web Connector 設計書 3.2 の固定文の表の全行 → 画面の文言(完全一致)、Web の固定文に一致しない `detail` → 上部アラート |
| **`features/sources/form/connectors/web`・`fromSettings`・`toRequest`(v0.10)** | Vitest(純粋) | `web.ts` の項目定義が Web Connector 設計書 3.1 の項目・範囲と一致すること、`fromSettings` が `connector_type: 'web'` を読めること(現行の `fromSettings.test.ts` の「種別が未対応」の `'web'` の例は、別の未対応の値に改める。Web Connector 設計書 13.6)、`toRequest` が `web` の 7 項目を常に送ること(空の一覧は `[]`、`request_interval_seconds` は数、URL の前後の空白を除く、FS の項目を混ぜない。E 7.5)。あわせて `features/documents/models/documentRows`(`source_updated_at` の `null` → `none`、欠落 → `unreadable`)と `cells.test.ts`(`none` の「なし」の表示)、`PatternListInput`・`SettingSwitch` の拡張した props(既定で FS の見た目が変わらないこと)。**v0.11(実装済み。PR #124)**: テストは対象の隣に置いた: `form/connectors/web.test.ts`(新規。開閉・要約・`hasScopeChanged`)、`admin/lib/validation/webConfig.test.ts`(新規。URL と数値の画面の検証)、`form/fromSettings.test.ts`(`web` を読む。未対応の種別の例は `'sharepoint'` に改め、`connector_type: 'web'` と FS の取得設定の組み合わせは読めない例にした)、`form/toRequest.test.ts`・`rules.test.ts`・`fieldMap.test.ts`・`serverErrors.test.ts`、`models/settingsView.test.ts`、`pages/SourceCreatePage.test.ts`・`SourceEditPage.test.ts`(種別の切り替え・S4 の変更の注意など)、`documents/models/documentRows.test.ts`・`components/cells/cells.test.ts`、`components/form-parts/PatternListInput.test.ts`・`SettingSwitch.test.ts`。E2E は `tests/e2e/admin/sources/sourceWeb.spec.ts`(新規)ほか、実バックエンドのスモークは `tests/real-backend/admin/sources.spec.ts`(作業記録 0037) |
| `features/jobs/catalogs`・`dialogs` の純関数 | Vitest(純粋) | `warningCatalog` の型ガード(`code` が string でない要素は一般的な文言)、**v0.10**: `secret_urls_excluded` が既知の警告として件数つきの見出しになること(件数あり・なし・整数でない・0・巨大な値(3 桁区切り)。`jobs-v0.3.md` の実装への引き継ぎ)、JOB-P-2 による `failureReasons.ts` の `enumeration_failed` の文と「設定を確認」のリンク、`enumerated_zero_after_nonzero` の詳細の新しい文(`failureReasons.test.ts`・`warningCatalog.test.ts` の既存の「共有のマウント」の期待値を改める)、`refusal.ts`(`lock_held` の variant・`canLinkToJob`)、DLG-4 の `force_delete`・`rewrite_mode` の null → false、`released=false` の文言。**v0.7**: 削除の再実行の `source-delete/refusal.ts`(409 `delete_rerun_not_allowed`・実行直前の再確認の拒否)と `lib/deleteRerun.ts`(`isFailedDeleteJobOfSource`)の純関数 |
| `shared/ui`・`admin/components` | Vitest(コンポーネント) | props と状態の出し分け(`StatusTag` の未登録警告、`ConfirmDialog` の実行ボタンの有効/無効と理由、`PatternListInput` の追加・削除・Enter、`ShardMatrix` の列数)。レイアウト・コンテナクエリ・フォーカスの実挙動は E2E と実機 |
| `admin/dialogs` | Vitest+E2E | 状態機械(`useOperationDialog`)、拒否の組み立て(`refusal.ts`)。フォーカスの閉じ込め・復帰は E2E |
| `features/*` のページ | E2E(Playwright。API モック) | 画面のフロー(5章の各シナリオ)、状態(読み込み中・空・エラー・stale・見つかりません)、URL の同期、ポーリング(時計の操作。FARC-U-8)、書き込みの結果不明(HTML の 502・504・通信断で再試行を出さない・保存系は「もう一度保存」) |
| `admin/router`・`shell` | E2E | ガード・遷移後のフォーカス・タイトル・SPA 内 404・サイドバーの出し分け(840px の境) |
| 実 API の接続確認(`web` 経由) | **作らなかった**(v0.7。FMOD-U-8。手動の実機確認で代替。自動のスモークは別タスク) | 7.1 の末尾 |
| 依存ルール | lint | 6章(ESLint) |

### 7.3 モックとフィクスチャの規約(E 10.2。FMOD-P-20)

- フィクスチャは **EP ごと・状態ごと**(正常・空・部分失敗(`unavailable`。行単位: 全行失敗・1 行だけの失敗・未実行の行と失敗の行が混在)・`null` のフラグ・値の読めない `null`(`status=null` のジョブ・S1 の `status=null` の行)・`source_missing`・番兵日時・`stalled=true` かつ `lease_expires_at=null`・`existing_job` の `status` が null または未知の値・`force_delete`・`rewrite_mode` が null のジョブ・`released=false`・読めない設定項目・保存値のしきい値が小数第 3 位以下・EP-11 の 4 つの行型・**EP-15 の 200 JSON・`_cat` のテキスト・HEAD の空の本文・OpenSearch の 404(`status=404` の 200)・`truncated=true`・400(`details.errors`)・503(v0.4)**)の関数として `tests/support/admin/fixtures/` に集め、Vitest と Playwright で**共有**する。すべて生成した型(スキーマ名の型)で `satisfies` する(B の変更が型エラーになる)。EP-02 の応答(`SourceDetailResponse`)と EP-03・04 の応答(`SourceSettings`)は別の型(3.9)。
- エラー応答は `apiErrors.ts` のビルダーで作る。JSON のエラーは A 5.2 の形(`code`・`retryable`・`details`)。**Nginx 由来の失敗**は、`text/html` の 502・503・504・413 の応答と、通信断(`route.abort()`・`fetch` の `TypeError`)を返すビルダーで作る(`invalid_response`・`network` の再現)。
- `mockApi.ts` は「パス+メソッド → 応答(固定または関数)」の宣言を受け、`**/api/admin/v1/**` に束ねる。ポーリング・再取得のテストのため、応答の差し替え(呼び出し回数ごと)ができる。**未モックの `/api/` への要求はテストを失敗させ**、開発プロキシの先に流さない(E 10.2)。
- **契約テスト**(7.2)は、フィクスチャでなく**コミット済みの OpenAPI JSON と、実際に送られる URL**を正とする(モックで固定した応答では、API の変更もパスの化けも検出できないため)。

---

## 8. 確認状況

### 8.1 確認した事実(2026-11-26)

**v0.7 の読み方**(2026-12-05): 本節は v0.2(2026-11-26)と v0.4(2026-12-03)の作成時の確認の記録で、当時のまま残す(例: 「`apps/web/` は存在しない」「現行の compose は `api` を publish している」は当時の状態)。実装後の状態は、本書の各節の v0.7 の記述と、8.4・8.5・8.9 に従う。

- **読んだ文書**: 作業記録 0003〜0007、v0.1 の本書(5〜8 章)、E v0.2(全章を本書と照合済み(2026-11-26。8.7。作業記録 0011 の文書レビューで確認)。E 4.1 には `configureApiClient()` の呼び出しを追記済み。節番号は 0006 の 4.1 の対応表に従った)、実 OpenAPI。
- **実 OpenAPI の再読**(本書の執筆時): 書き出した JSON(sha256 `ce60fc1a…bf51`。作業記録 0004 と一致。14 EP・12 パス)で、(1) 各 EP の `responses` の説明文が `… error.code: a, b` の書式で、Admin 固有 14 種+`invalid_request`・`unavailable` の計 16 種が出て、`not_found`・`method_not_allowed`・`http_error`・`internal_error` は宣言がない。(2) `ErrorBody.code` は string で列挙なし。(3) EP-11 の `items` は判別子のない 4 型の `anyOf` で、各型の `required` は 3.5 のとおり(`SkippedDocument.existence`、`ExtractFailedDocument`・`SummaryPendingDocument` の `document_id` が非 null)。(4) `RegisterSourceBody`・`UpdateSourceBody` の `ttl_days`・`ttl_seconds` は `integer \| null`(既定 null)。
- **技術検証**(作業記録 0005。リポジトリ外の使い捨て。**本書の作成時には再実行していない**): Hey API 0.99.0 の生成(`infiniteQueryOptions: false` で 17 ファイル・約 111KB。既定は 114KB。出力が決定的なことは既定の設定で確認。`{Op}Response2` の衝突)、生成 `queryFn`・`mutationFn` が `throwOnError: true` で `ErrorResponse`・`string`・`TypeError` を投げうること、パス値のエンコード(`encodeURIComponent`。`.`・`..`・空文字は URL が化ける)、`exactOptionalPropertyTypes` で生成コードの型検査が落ちること、Node 単体の相対 `baseUrl` の失敗、Vite 8 + Vuetify 4.3.4 のビルド(`vuetify/styles`・`sass`・`@types/node`)、Nginx 設定の実機確認(Node 24・`nginx:alpine`)。
- **版・照合**(作業記録 0004。再確認していない): 依存の版と Node 要件(E 2 章)、既存設計と実 OpenAPI の差分(S-/J-/X- の ID)。
- **リポジトリの状態**: `apps/web/` は存在しない(新規)。リポジトリ直下に `tests/integration/{api,crawler,indexer}/` と `scripts/run-{api,crawler,indexer}-integration-test.sh`・`scripts/lib/it-common.sh`(排他ロックの共通ファイル)がある。現行の compose は `api` を `127.0.0.1:${API_HOST_PORT:-8080}:8080` で publish している(前提タスク B+C で外れる。作業記録 0004 の X-C2・0007 の 2 章)。
- **訂正**(I-130): 作業記録 0004 の X-BD1 は EP-11 の行で「`skipped` の `existence` のみ非 null」としたが、実 OpenAPI を読むと `ExtractFailedDocument`・`SummaryPendingDocument` の `document_id` も非 null。本書は**実 OpenAPI を正**とした(3.5)。

**確認していないこと**: 8.4 の FMOD-U 全件。ほかに、(1) Nginx 越しの `%2F`・`%2E` の保持(前提タスク B の実機確認。E 12.4)、(2) jsdom 環境での相対 `baseUrl` の解決(7.1)、(3) `stalled=true` の経路・EP-08 の `released=false`(実機未検証。AAPI-U-9)、(4) `TimeoutError`・`AbortError` が error interceptor に届くこと(3.3 の表の 2 行。設計で未確認。FMOD-U-12)。

**v0.4 の作成時に確認した事実(2026-12-03)**: (1) 読んだもの: E v0.4 の根拠(E 12.1 の v0.4 の項)に加え、`apps/web/src/admin/features/opensearch/`(`composables/useOpenSearchPage.ts`・`models/{clusterNotices,indexFilter,matrixModel}.ts`・`pages/OpenSearchPage.vue`・`opensearchParams.ts`。`components/` はなく、部品は `admin/components/` にある)、`queries/mutations/`(`cancelJob.ts`・`createSource.ts`・`deleteSource.ts`・`releaseLock.ts`・`startCrawl.ts`・`updateSource.ts`。操作名のファイル名)、`api/responseShapes.ts`。**読んだだけで、実行・テストはしていない**。(2) `api/responseShapes.ts` は実装にあるが v0.3 までの本書に記載がなかったため、2.1・3.3 に追記した。同様に `features/opensearch/models/clusterNotices.ts` も実装にあるが本書に記載がない(O1 の `truncated` などの注記と推測。**内容は確認しておらず、本書は変えていない**)。(3) EP-15 とリクエスト送信タブは未実装だった(この段落は設計時の記述。実装後の確認は改訂履歴の「実装結果の反映」)。新規のファイル名はすべて案だった。

### 8.2 確定(FMOD-K)

確定にしたのは、ユーザーの明示回答・指示と、確定として書かれた既承認文書の引用だけ。

| ID | 内容 | 出典 |
| --- | --- | --- |
| FMOD-K-1 | (欠番。確定ではなく承認済みの案(DS のゲート B・C の承認事項の引用)のため FMOD-P-26 に移した) | — |
| FMOD-K-2 | UI は Vuetify 4.3.4(exact pin)・TypeScript 6.x・`@mdi/js`・自前ナビで作る | DS 10.1(承認済み(ゲート B))。E の FARC-K-1。「コード・設定ファイルは作らない」は確定にせず E の FARC-P-38(案を含む)に従う |
| FMOD-K-3 | 要素の特定はロール・ラベル基準で、必要な箇所だけ `data-testid`。命名は DS 9章・画面仕様 | DS 0.1 の前提 6(承認済み)。E の FARC-K-9。名前の細則は案 |
| FMOD-K-4 | **(v0.2 で更新)** Web UI は `web` コンテナ(Nginx)が静的配信し、`/api/` を `api` へプロキシする(ブラウザから見て同一オリジン。CORS 不要)。Search View は設計しない(配置の境界だけ) | **確定(ユーザー指示 2026-11-26。作業記録 0003)**。v0.1 の「`api` が静的配信する」(BAPI-K-2。ユーザー回答 2026-11-22。前提タスク `create_admin_system_design` の 0001 Q2)を上書きする。E の FARC-K-4 |

### 8.3 案・承認済みの案(FMOD-P)

v0.1 の FMOD-P-1〜33 は中身を保って引き継いだ(ゲート3。2026-11-23 の承認)。**v0.2 で変更・追加したものは、区分欄に「承認済みの案(ゲート4。2026-11-26)」と書いた。ゲート4 の後に決めた設計の詳細・軽微な導出は「承認済みの案(ゲート5。2026-11-26)」(G5-1・G5-2)**。区分欄の「承認済みの案」は、E・A・B の承認済みの案を実装に落としたもの。

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| FMOD-P-1 | `apps/web/` の構成: `src/shared/`(共有層)・`src/admin/`(Admin 専用。層 1〜7)・`tests/`、ルート直下の設定ファイル(v0.2 で `.nvmrc`・`.npmrc`・`Dockerfile`・`nginx/default.conf` を追加。FMOD-P-35)。**v0.7(実装で確定): `.dockerignore`・`README.md`・`scripts/`・`tsconfig.test.json` が加わった(2.1・2.4)** | 承認済みの案(ゲート3。2026-11-23。ディレクトリ `apps/web/` は承認済みの案(ゲート2。BAPI-P-11))。v0.7 の追記は実装で確定(ユーザー確認ではない) | 2.1・2.2 |
| FMOD-P-2 | Search View と共有する範囲=`shared/{theme,ui,api,lib}`。Admin 専用=シェル・テンプレート・データテーブル・確認ダイアログ・`KeyValueList` | 承認済みの案(ゲート3。2026-11-23。DS 11 の方針に沿う) | 2.3 |
| FMOD-P-3 | `shared/api` に `ApiError`(**v0.2: `invalid_response` が `status` を持つ**)、`admin/api` に生成コード・クライアント・エラー表。正規化(`toApiError`。error interceptor に登録)は `admin/api/errors/`(FMOD-P-34) | 承認済みの案(ゲート3。2026-11-23。E 5.3 の置き場)。`status` と正規化の置き場は承認済みの案(ゲート4。2026-11-26) | 3.2・3.3 |
| FMOD-P-4 | **パスエンコード(FARC-U-18 への案)**: `admin/api` の層で `pathParams.ts` に集約して保証し、契約テストで検証。**v0.2 で拡張: パス値の送信前検証(値全体が `.`・`..`、空、制御文字を含む、文字列でない値を拒否。パスに入れる値すべて。`a.b` などは拒否しない)。画面側は route の ID が不正なら取得せず「見つかりません」、最終防衛は request interceptor(送信せず、合成した `invalid_request`(400)にする。E 5.3)** | 承認済みの案(ゲート3。2026-11-23)。**拡張は承認済みの案(ゲート4。2026-11-26)。request interceptor で検証する方式は承認済みの案(ゲート5。2026-11-26)** | 3.3・3.4 |
| FMOD-P-5 | `admin/queries`: 読み取りも書き込みもここ。key factory・`polling.ts`・`placeholder.ts`・`invalidation.ts`・`mutations/`。**v0.2: 公開口が再 export する生成の Options・Mutation を `withKey` で key を差し替えて使う(正規化は client の interceptor)。`error` は `unknown` として扱う。EP-12・13・14 は引数なしで呼び query を付けない** | 承認済みの案(ゲート3。2026-11-23。E 5.4・5.5・5.8 の置き場)。v0.2 の追記は承認済みの案(ゲート4。2026-11-26)。ただし `withKey` による key の差し替えは承認済みの案(ゲート5。2026-11-26) | 3.4 |
| FMOD-P-6 | エラー変換表 `errors/errorTable.ts` と `describeError.ts`(Admin 固有 15 種+共通 6 種を網羅。**v0.7: 14 → 15 種。削除の再実行の 409 `delete_rerun_not_allowed` が加わった**)。**v0.2: 手書きの表が正本で、OpenAPI の説明文との契約テストを置く(code は OpenAPI で string)** | 承認済みの案(ゲート3。2026-11-23。E 6.3 の置き場)。契約テストは承認済みの案(ゲート4。2026-11-26) | 3.3・7.2 |
| FMOD-P-7 | DS 4章の部品の置き場の規則(DS に仕様がある部品は `admin/components` か `shared/ui`)と、全件の置き場の表 | 承認済みの案(ゲート3。2026-11-23) | 3.6 |
| FMOD-P-8 | テンプレート 4 型・`PageHeader`・`PageActions`。状態は `viewState` を props で受ける(FMOD-P-27) | 承認済みの案(ゲート3。2026-11-23) | 3.7 |
| FMOD-P-9 | シェルの構成(`AppShell`・`SideNav`・`MobileAppBar`・`SkipLink`・`ExternalLinks`・`externalLinks.ts`)。パンくずの provide は `AppShell` | 承認済みの案(ゲート3。2026-11-23) | 3.7 |
| FMOD-P-10 | 複数画面から開く操作ダイアログは `admin/dialogs/`(`useOperationDialog`・拒否の組み立ての純関数)。**v0.2: `existing_job` の未知値、DLG-4 の null(FARC-P-46)、DLG-5 の `released=false`**。**v0.7(実装で確定): ダイアログは `defineExpose({ open })` で対象を受け、成功後の通知と遷移はダイアログの中で行う。削除の再実行は `rerun_of` と実行直前の再確認を持つ(3.8)** | 承認済みの案(ゲート3。2026-11-23)。v0.2 の追記は承認済みの案(ゲート4。2026-11-26)。v0.7 の追記は実装で確定(0030 の B-31(実装)。HO-70 は B v0.4・A v0.5 に記録)。ユーザー確認ではない | 3.8 |
| FMOD-P-11 | `features/<名前>/` の内部構成(`pages`・`components`・`composables`・`models`・定義表)と各画面のファイル。**v0.2: S1 の `status=null`・`last_completed_at` を使わない・J2 の `deletion.fetched_at`・O1 は API の並びを使う** | 承認済みの案(ゲート3。2026-11-23)。v0.2 の追記は承認済みの案(ゲート4。2026-11-26)。ただし `last_completed_at`・`connector_type` を使わない・O1 が API の並びを使う・S2 の `status=null` は承認済みの案(ゲート5。2026-11-26) | 3.9 |
| FMOD-P-12 | 定義表の置き場(`navGroups`・`documentTabs`・`dashboardComponents`・条件の定義・`fieldMap`・catalogs・検証・単位・操作表)。**v0.2: `documentTabs` の各定義が行の型とアダプタを持つ。`clusterValues.ts`・`existingJob.ts` を追加**。**v0.7(実装で確定): `navGroups` は `app` が props で `shell` に渡す。外部リンクの定義は `id`・`label`・`source` の 3 項目。失敗理由の見出しは `lib/failureReasons.ts`(3.5)** | 承認済みの案(ゲート3。2026-11-23)。v0.2 の追記は承認済みの案(ゲート4。2026-11-26)。v0.7 の追記は実装で確定(0030 の B-19・B-32(実装)・B-12。ユーザー確認ではない) | 3.5 |
| FMOD-P-13 | 一覧の条件は `composables/useListParams` と画面ごとの `*Params.ts` で URL ↔ API を対応づける | 承認済みの案(ゲート3。2026-11-23。E 5.6 の実装) | 3.5・3.9 |
| FMOD-P-14 | `admin/lib/unavailable.ts`: 行の `unavailable` を引く関数(`rowUnavailableReason`・`rowCell`)と最上位を引く関数(`topUnavailableReason`・`topCell`)、`cellState`。**行単位で判定**し、旧規則の `isRowUnavailable` は廃止。値の読めない `null` は `cellState` で別に扱う。**v0.2 の訂正: 最上位の `unavailable` を持つのは EP-02・10・11 だけ(EP-12・13・14 は持たない。D1・O1 は引かない)** | 承認済みの案(ゲート3。2026-11-23)の修正(PR #10 のレビュー指摘への対応。AAPI-P-42。E 5.9・FARC-P-27・36・39 の置き場)。**訂正は承認済みの案(ゲート4。2026-11-26)** | 3.5 |
| FMOD-P-15 | `admin/lib/leaseExpiry.ts`: 番兵日時を判定し「期限切れ」にする 1 か所。`lease_expires_at` の表示はすべてここを通す。**v0.2: `stalled=true` かつ `lease_expires_at=null` は「期限を確認できません(期限切れ)」** | 承認済みの案(ゲート3。2026-11-23。E 5.9・FARC-P-24 の置き場)。追記は承認済みの案(ゲート4。2026-11-26) | 3.5 |
| FMOD-P-16 | S3・S4 共有のフォーム(`form/`): `connectors/fileSystem.ts`・`fromSettings`・`toRequest`・`rules`・`fieldMap`・`serverErrors`。TTL モード・しきい値の丸め注意・`malformed` の判定を `fromSettings` に持たせる。**v0.2: `toRequest` は `ttl_*` の null を送らない。`SourceSettings` が 2 種類。`fieldMap` の添字なし配列・`connector_config` 単体・TTL 欄への写像** | 承認済みの案(ゲート3。2026-11-23。E 7.5〜7.7・FARC-P-16・28・29 の置き場)。v0.2 の追記は承認済みの案(ゲート4。2026-11-26) | 3.9 |
| FMOD-P-17 | ルートは**遅延読み込みしない**(MVP。同期 import の単一チャンク)。根拠: 9 画面で規模が小さく、再配備後の開いたままのタブの旧アセット取得失敗(E 3.3)と構成の複雑さを避けられる。ただし**ビルドサイズの実測前の判断**で、実装後に測って再判断する(FMOD-U-11)。使うことにした場合は `router.onError` を足す(E 3.3・FARC-P-18)。**v0.7: 実装後に測って再判断し、現状維持にした(単一チャンク。FMOD-U-11)。lint の規則でも、動的 `import()`・`import.meta.glob` を禁止している(2.4)** | 承認済みの案(ゲート3。2026-11-23。E 12.6 の「遅延読み込みの判断」への回答)。v0.7 の「現状維持」は、0030 は「確認済み(ユーザー決定)」と記録(0031 の個別確認の対象外。実装タスクの 0022 の 1 章「ユーザー決定」に「FMOD-U-11(ルート遅延読み込み)は現状維持(遅延読み込みしない。FMOD-P-17 を維持)」の記録がある) | 4.1 |
| FMOD-P-18 | 依存ルール R1〜R17(ESLint `no-restricted-imports` を第一候補。`apps/web/tests/` に適用するのは R2 と、R3 のうち `fetch`・`XMLHttpRequest` の呼び出しと `@hey-api/*` の import の禁止だけ。R2・R3 は `tests/integration/<名前>/` に適用しない(**v0.7**: 同ディレクトリは作らなかった。FMOD-U-8))。**v0.2: 生成ディレクトリは検査の対象外である旨の注記(R2 は import する側に掛かる)、`vuetify/styles` は R13 の対象外。R17(`admin/api` は `admin/` 内の他モジュールを import しない)の追加。R9・R16 は `admin/api` の公開口経由に統一**。**v0.7(実装で確定): R1〜R17 のほかに実装で足した規則(2.4)と、R10 への `router` の明記(6章)**。**v0.8: `apps/web/tests/support/shared/` には、tests の規則に加えて「`tests/support/shared/` の依存の制限」(admin への相対 import・`@/admin/**`(型を含む)・それらへの動的 `import()` と型の位置の `import()`・文字列 `/api/admin/v1` の禁止。ESLint の専用ゾーン。6章の注記。R 番号は付けない)を適用する** | 承認済みの案(ゲート3。2026-11-23)。注記は承認済みの案(ゲート4。2026-11-26)。`tests/` への R3 の適用範囲は承認済みの案(ゲート5。2026-11-26)。R17 の追加と R9・R16 の公開口への統一は承認済みの案(ゲート5。G5-3。2026-11-26)。v0.7 の追記は実装で確定(0030 の B-5・B-6(実装・code-reviewer の判断)。ユーザー確認ではない)。v0.8 の追記のうち、禁止の内容・専用ゾーン・例外の扱いは確定(ユーザー回答・確定した要件。Issue #62 のタスクの 0001。2026-12-07)。R 番号にしないこと・ゾーン名・判定の方式・型の位置の `import()` の検査・R2 との二重の報告・検査の限界は確定(2026-12-08 ユーザー回答。ただし `import.meta.glob` を止めないこと・(a)(b) のメッセージの文言・判定式の例・回帰テストの判定方法はメインエージェントの判断) | 6章 |
| FMOD-P-19 | テストの配置: 単体は対象の隣(`*.test.ts`)、`tests/support/`・`tests/e2e/`。**v0.5: `tests/support/` は `admin/`(Admin 固有。fixtures を含む)・`shared/`(アプリ固有でない共通基盤)・直下(Vitest の setup と依存ルール・環境の検査)に分け、`tests/e2e/` は `admin/<機能>/`(`jobs`・`sources`・`documents` は describe 単位で分割)と `infrastructure/`(E2E 基盤の確認)に分ける(7.1。Issue #59)**。**v0.2: 契約テストは対象の隣(`*.contract.test.ts`)、実 API の接続確認はリポジトリ直下(`apps/web/` の外)の `tests/integration/<名前>/`(FMOD-U-8。**v0.7: 作らなかった**)**。**v0.7(実装で確定): E2E の `baseURL` は専用ポート 15173(2.4・7.1)**。**v0.8: `shared/` が admin に依存しないことを lint で検査する(6章の注記「`tests/support/shared/` の依存の制限」。例外は `unmockedApi.test.ts` の行ごとの無効化コメントだけで、`e2eServer.ts` の base URL は検査にかからない。7.1)** | 承認済みの案(ゲート3。2026-11-23。E 10 の置き場)。追記は承認済みの案(ゲート4。2026-11-26)。v0.5 の追記のうち、`tests/support/` の `admin/`・`shared/` への振り分けはユーザー確定(タスク `20261204_improve_e2e` の 0001 の Q1。2026-12-04)。直下に残すもの・`tests/e2e/admin/<機能>/`・`infrastructure/`・spec の分割はプラン(0002・0003)の案で、実装済み(確定にしていない)。v0.8 の追記は確定(Issue #62 のタスクの 0001。2026-12-07) | 7.1 |
| FMOD-P-20 | フィクスチャは EP×状態の関数で Vitest・Playwright が共有し、生成型で `satisfies`。`apiErrors.ts` のビルダー。**v0.2: Nginx 由来の HTML・通信断のビルダー、新しい状態のフィクスチャ** | 承認済みの案(ゲート3。2026-11-23。E 10.2 の実装)。追記は承認済みの案(ゲート4。2026-11-26) | 7.3 |
| FMOD-P-21 | `data-testid` は部品の `testid` props でルート要素に付け、付く位置を部品の中で固定。命名は DS 9・画面仕様 | 承認済みの案(ゲート3。2026-11-23。命名の細則は DS で案) | 3.6 |
| FMOD-P-22 | 画面 → route → ページ → composable → EP の対応表(4.1)と、操作ごとの対応(4.2)。**v0.2: 実 OpenAPI で照合し、生成 SDK の関数名・Query の名前に直した(4.3 を追加)** | 承認済みの案(ゲート3。2026-11-23。B 1.3・E 5.7・5.8 の展開)。照合は承認済みの案(ゲート4。2026-11-26) | 4章 |
| FMOD-P-23 | アイコンは `shared/theme/icons.ts` だけが `@mdi/js` を import | 承認済みの案(ゲート3。2026-11-23) | 3.1・6章 |
| FMOD-P-24 | ファイル名: `PascalCase.vue`・`useXxx.ts`・`camelCase.ts`・`kebab-case` ディレクトリ | 承認済みの案(ゲート3。2026-11-23) | 2.1 |
| FMOD-P-25 | ルート直下の設定ファイルの一覧(名前のみ)。`@` は `src` の別名 | 承認済みの案(ゲート3。2026-11-23) | 2.4 |
| FMOD-P-26 | ナビは route `meta` で一元管理、ページテンプレート 4 型、DS 4.5・4.8 の状態表示(読み込み中・空・エラー・stale)と危険度別の確認ダイアログの規約(旧 FMOD-K-1)。DS 4 章のその他の部品(4.15 の具体値・4.18〜4.20 ほか)は DS の区分に従う(案) | 承認済みの案(DS 4.5・4.8・5.3・6章のゲート B・C の承認事項の引用。ユーザー確認済み(ゲート3。2026-11-23)) | 3.6・3.7 |
| FMOD-P-27 | `viewState`(`loading`・`empty`・`error`・`notfound`・`stale`・`ready`+更新中・更新時刻・診断・再試行の可否)を `features` の composable が `useViewState`(`admin/composables`。`describeError` を使う)で作り、`templates` はそれだけを props で受ける(R7) | 承認済みの案(ゲート3。2026-11-23) | 3.7 |
| FMOD-P-28 | パンくずは `AppShell` が `useBreadcrumbs` で作って provide し、`PageHeader` が inject する(`PageBreadcrumbs` は `templates`)。`shell` と `templates` の層の向き、`templates` と `components` の同層禁止を保つため | 承認済みの案(ゲート3。2026-11-23) | 3.7 |
| FMOD-P-29 | 外部リンクは route を持たない定義表(`shell/externalLinks.ts`)で持ち、`featureFlag` の評価は `SideNav`・外部リンク領域だけ(ガードでは評価しない)。DS 5.3 との差は E の I-89。**v0.7(実装で確定。E v0.6 の FARC-P-18 と同じ): 評価するのは `SideNav` だけで(route の `meta.featureFlag`。MVP は常に偽)、外部リンクの定義(`id`・`label`・`source`)は `featureFlag` を持たず、外部リンクの側に評価はない** | 承認済みの案(ゲート3。2026-11-23)。v0.7 の追記は実装で確定(ユーザー確認ではない) | 3.5・3.7 |
| FMOD-P-30 | ロック状態の写像は `admin/lib/lockStateView.ts`(S2・J2・DLG-1 が共有。E 5.10) | 承認済みの案(ゲート3。2026-11-23) | 3.5 |
| FMOD-P-31 | セルの表示状態 `cellState`(`value`・`unavailable`・`unreadable`・`none`)と、値があるはずの項目の表 `expectedFields.ts`。引く対象の `unavailable`(行または最上位)を引数に取る。`status=null` のジョブはタグ・操作なし(E 5.9。FARC-P-36)。**v0.2 の訂正: `expectedFields` は応答の型・行の型ごとに持つ(EP-01 の行の `status=null`、EP-02 の null 許容の設定項目、EP-11 の 4 行型)。`status=null` の S1 の行は「削除中」判定をせず、操作を出さない(S2 も同じ。E 5.7)**。**v0.7: 「操作」は、クロール起動・編集・削除など `sourceActions.ts` の表の操作を指す。S2 のロック状態カードの「ロックを解放…」は `status` に依存せず、ロック状態だけで出す(3.9。`status=null`・削除中でも出る)** | 承認済みの案(ゲート3。2026-11-23。B の AAPI-P-25 は同じゲート3で承認)の修正(PR #10 のレビュー指摘への対応。AAPI-P-42)。**訂正は承認済みの案(ゲート4。2026-11-26)。S2 の `status=null` の扱いは承認済みの案(ゲート5。2026-11-26)**。v0.7 の「ロックを解放…」は**確定(ユーザー決定 2026-11-29。実装タスクの 0011 の 6 章・0012。0030 の B-35。0031 が根拠の記録を確認)** | 3.5・3.9 |
| FMOD-P-32 | `jobActions.ts` は `rerun_blocked_reason=source_missing` を「出さない」(E 6.7。FARC-P-37) | 承認済みの案(ゲート3。2026-11-23。AAPI-P-41) | 3.9 |
| FMOD-P-33 | 一覧の EP(EP-01・09・11)の画面は、行の `unavailable`(`rowCell`)で取得失敗を判定し、最上位の `unavailable`(`topCell`)は行に属さない項目(EP-11 の `tab_counts.<タブ>`・`document_count`)と単一の応答(EP-02・10)だけに使う。S1・J1・X1 の行モデルは行ごとに失敗を持つ。**v0.2 の訂正: 単一の応答で最上位の `unavailable` を持つのは EP-02・10(・11)だけ** | 承認済みの案(ゲート3。2026-11-23)の修正(PR #10 のレビュー指摘への対応。2026-11-23。AAPI-P-42・FARC-P-39)。**`-K-` ではない**。訂正は承認済みの案(ゲート4。2026-11-26) | 3.5・3.9・5.5 |
| **FMOD-P-34** | `admin/api` に**実行時エラーの正規化**(`errors/toApiError.ts`。FARC-P-44。生成クライアントが投げる値は型と食い違い、`ErrorResponse` のほか Nginx の HTML(`string`)・`TypeError` などになる)と**パス値の検証**(FMOD-P-4 の拡張)を置く。**入口は `configureApiClient()`(`client.ts`。冪等)が設定する client の `interceptors.error`(`toApiError`)・`interceptors.request`(パス値の検証。不正なら合成した `invalid_request`(400))とタイムアウト付き fetch(自前の `AbortController`。`AbortSignal.any` は使わない)で、Options を包むラッパーは作らない。`baseUrl` は設定しない(生成物が持つ)。`describeError` は `unknown` を `isApiError` で確認し、`ApiError` でなければ `invalid_response` として扱う。`shared/api` の `ApiError.invalid_response` は `status` を持つ。生成型は `{Op}Response2` でなくスキーマ名の型を使う。EP-12・13・14 は引数なしで呼び query を付けない。`withKey` は `admin/queries`(FMOD-P-5)** | 承認済みの案(ゲート4。2026-11-26。正規化層とパス値検証を置くこと。FARC-P-43・44・45)。**入口の方式**(`configureApiClient()`・`interceptors.error`・`interceptors.request`・`baseUrl` を設定しない・自前の `AbortController` 付き fetch・`AbortSignal.any` を使わない)は承認済みの案(ゲート5。2026-11-26。G5-1。E 5.3)。実機確認の残りは FARC-U-22(実装時)。`configureApiClient()` の冪等化は承認済みの案(ゲート5。G5-3。2026-11-26) | 3.2・3.3・3.4 |
| **FMOD-P-35** | ルート直下の設定ファイルの一覧に `.nvmrc`・`.npmrc`(`engine-strict=true`)・`engines`・`Dockerfile`(`web` イメージ)・`nginx/default.conf` を追加する(名前と要点のみ。中身は E 3.3・3.5 と実装時) | 承認済みの案(ゲート4。2026-11-26。FARC-P-3・20・40・41) | 2.1・2.4 |
| **FMOD-P-36** | **説明(`description`)の置き場**(v0.3): 検証は `admin/lib/validation/`(上限は `limits.ts`、`normalizeDescription`・`countDescriptionChars`・`validateDescription` は `rules.ts`)、フォームの値・初期値・読み戻し・送信は `form/` の既存ファイル(`sourceFormModel.ts`・`fromSettings.ts`・`toRequest.ts`・`rules.ts`・`fieldMap.ts`・`fieldIds.ts`・`serverErrors.ts`)に項目を足す。S2 は `models/settingsView.ts` の `multiline` と `SourceSettingsCard.vue`。ファイルの追加・依存規則の変更はない | ユーザー回答 2026-12-02(S2・S3・S4 のみ。任意・1,000 文字・改行可)。**置き場は実装で決めた内容(案。ユーザーの個別確認はしていない)**。E の FARC-P-47 に対応 | 3.5・3.9 |
| **FMOD-P-37** | **O1 の feature 構成**(v0.4): `features/opensearch/` を 2 タブにする。`pages/OpenSearchPage.vue` のタブ化(「最終更新・更新」はクラスタ状態タブのみ)、`opensearchParams.ts` に `tab`(`navigation: 'push'`、`q`・`state` の更新だけ `replace: true`)、新規の `opensearchTabs.ts`・`composables/useOpenSearchRequest.ts`・`models/requestForm.ts`・`models/responseBody.ts`・`components/OpenSearchRequestPanel.vue`。タブの部品は `CountTabs` の `count` を省略可にして再利用するか、素の `VTabs`(**実装で確定**: `CountTabs` を再利用。ステータスの区分表は `models/responseStatus.ts`、タグは `components/ResponseStatusTag.vue` に分けた) | **新規のファイル名・分割は案**(0002 の 3 章の名前を既存の命名慣例に合わせて直した。ユーザーの個別確認はしていない)。タブの配置・`push`/`replace`・取得のタイミングは**承認済み(ユーザー回答 2026-12-03。UI 仕様の承認 6 点)**。2 タブ化は要件(ユーザー回答 2026-12-03 の Q2)。E の FARC-P-48・49 | 3.5・3.9・4.1・5.6 |
| **FMOD-P-38** | **`queries`・`api` の変更**(v0.4): `queries/mutations/sendOpensearchRequest.ts`(`useMutation`。invalidate なし・`retry: 0`・key なし)、`useOpenSearchClusterQuery` に `enabled`(クラスタ状態タブを一度でも表示したら true のまま)、`api/responseShapes.ts` に EP-15 の項目、`describeError` の文脈に EP-15 用の種類(実装で確定: `{ operation: 'sendOpensearchRequest' }`)。`invalidation.ts` の表・`WriteOperation`・`errorTable` の code は増やさない。EP-15 の名前は実装で確定 | 案(0002 の 2・3 章。ユーザーの個別確認はしていない)。E の FARC-P-50 | 3.3・3.4・4.2・4.3 |
| **FMOD-P-39** | **ページ単位の状態の置き場と依存規則**(v0.4): 入力・最後の結果・実行中・クラスタ状態の Query は、タブの中身ではなく `useOpenSearchPage`(`useOpenSearchRequest` を呼ぶ)に置く。タブの中身は `v-if` で描画から外す。**依存規則(R1〜R17)は変えない**。`v-html` は使わず、ESLint の `vue/no-v-html` で禁止する(実装で確定: `error`) | **要件**(保持の範囲。0001 の 6 章)。ページに置くこと・`v-if`・`vue/no-v-html` は**案**(0002 の 2 章・UI 仕様 1.6。推測を含む。E の FARC-U-27) | 3.9・5.6・6 |

### 8.4 未決・実装時確認(FMOD-U)

解消した ID は削除せず、状態欄に根拠を書く(欠番にしない)。

**v0.7 では、実装タスク `20261127_implement_admin_view` の 0030(A 章の FMOD-U の結果)の記録を、FMOD-U-1〜13 の状態欄に「v0.7」と付けて足した(多くは末尾。先頭に置いた行もある)**(v0.2・v0.4 の記述は当時の記録として残した。そのため「未決(維持)」の後に「確認済み(v0.7)」が続く行がある)。**「確認済み」は実装・実機・実ブラウザで確認した事実で、ユーザーの確認ではない**。ユーザー決定の記録があるものは、そう書いた。本版では 0030 の記録を再確認していない(確認したものは行に書いた)。FMOD-U-14・15 は v0.4 で確認済みのため足していない。

| ID | 内容 | 状態(v0.2。v0.7 の追記は「v0.7」と付けた。行によって、v0.2 の記述の後ろ(末尾)か前(先頭。FMOD-U-9 など。その場合は「以下は v0.2 の記述」と書いた)にある) | 決める場所 |
| --- | --- | --- | --- |
| FMOD-U-1 | ESLint `no-restricted-imports`(パターン・否定・`files` ごとの設定・`import type` だけを許す例外)で R1〜R17 を表せるか。足りなければ `eslint-plugin-boundaries`・`dependency-cruiser` | 未決(維持)。**確認済み(v0.7。実装で確定。0030 の U-1)**: **表せる**(追加のライブラリは不要)。1 ファイル 1 設定ブロックの「ゾーン表」方式(`eslint.config.js`)。R3・R14 は `no-restricted-globals`・`-properties`・`-syntax`。違反サンプル 18 件で lint が失敗することを確認(0030 の記録。本版では再確認していない) | 実装時 |
| FMOD-U-2 | 生成 SDK がパスの値をどうエンコードするか(`job_id`・`source_id`。FARC-U-18)。FMOD-P-4 の手順 (1)〜(3) の確認 | **解消(v0.2)**: 作業記録 0005 の 3(P2-a)で確認。`encodeURIComponent` で、`.`・`..`・空文字は URL が化けるため、FMOD-P-4 を送信前検証に拡張した。Nginx 越しの `%2F`・`%2E` の保持は E 12.4 の FARC-U-21 | — |
| FMOD-U-3 | Hey API 0.99 の生成物のファイル構成と、`admin/api/index.ts` で再 export する範囲(FARC-U-4・5) | **解消(v0.2)**: 作業記録 0005 の 1(P2-a)で、17 ファイル・公開名・`{Op}Response2` の衝突を確認し、3.3 に反映した。**v0.7(実装で確認)**: 公開口は生成の `client`・SDK 関数・`{fn}QueryKey` を出さない(`api/index.ts` の冒頭コメント)。`generated/` は 17 ファイル(`find` で確認) | — |
| FMOD-U-4 | `AdminDataTable`・`AdminDataTableServer` が `VDataTable`・`VDataTableServer` の差(`@update:options`・`hover`・`aria-sort`・単一ソート。FARC-U-2)を吸収できるか | 未決(維持。`VDataTableServer` は 0005 で未検証)。**確認済み(v0.7。実装で確定。0030 の U-4。本版では再確認していない)**: 吸収できる。変更時だけ発火するイベントで受ける。`aria-sort`・`scope="col"` は `headerProps`。範囲外の `page` の通知の抑止を追加した(0028) | 実装時 |
| FMOD-U-5 | `ConfirmDialog` が Vuetify の `VDialog` で DS 4.8 のフォーカス規則(閉じ込め・復帰・`persistent`)を満たすか(FARC-U-14) | 未決(維持)。**確認済み(v0.7。条件つき。0030 の U-5。本版では再確認していない)**: 初期フォーカス・Tab の閉じ込め(20 回)・Esc・背面クリック・復帰(メニュー項目から開いたら `⋮` へ)を、5 つのダイアログとも E2E(Chromium)で確認。**`RowActions`(S1 の行の `⋮`)の `menu` role は未対応。Safari ではフォーカスが `main` へ戻る**(0030 の記録) | 実装後(`web-ui-reviewer`) |
| FMOD-U-6 | `ShardMatrix` の列数の算出(`ResizeObserver`)の jsdom でのテスト方法(FARC-U-9)と、列見出しの読み上げ(opensearch 7章) | 未決(維持。jsdom 31 を採用したが、Vuetify 4.3.4 の部品が jsdom で動くかは FARC-U-9。相対 `baseUrl` の解決は FMOD-U-12)。**確認済み(v0.7。条件つき。0030 の U-6。本版では再確認していない)**: 偽の `ResizeObserver` で検算表 7 組(幅 1280→7 列、1145→6、1024→5、840→3、768→5、375→2、320→1)を単体と実ブラウザで確認。Chromium のアクセシビリティツリーで読み上げ名を確認。**実機のスクリーンリーダーは未確認** | 実装時 |
| FMOD-U-7 | `shared/` の範囲の見直し(Search View の設計時。FARC-U-17) | **解消(v0.9。VG1-5・VG3-1。ui-search-frontend-v0.1(SFE 12 章))**: Search View の置き場は `/search/`・同じ `apps/web` の中の別ビルド(VG1-5)。`shared/` の範囲は変えず、HTTP の汎用処理を `admin/api` から `shared/api` へ移す(VG3-1。3.2・3.3)。移動の実装は前提タスク「土台」ST-5(未実施。A の HO-96)。以下は v0.7 までの記述: 未決(維持)。**v0.7: 未確認(対象外)**(0030 の U-7)。Search View の設計で決める | 解消(SFE) |
| FMOD-U-8 | 実 API の接続確認の置き場(`tests/e2e/smoke.spec.ts` か、`tests/integration/<名前>/` の慣習か) | **候補 (b)「`tests/integration/<名前>/`」が現実的**(0004。`tests/integration/api/` などが実在する。7.1)。名前・ツール(Playwright か HTTP クライアントか)は未決。前提タスク B+C の完了後。以上は v0.2 の記述。**確定(v0.7。「作らない」)**: `tests/integration/<名前>/` は**作らなかった**。手動の実機確認で代替した。**ユーザー確認の根拠が記録にある**(実装タスクの 0001・0021 の H 章。0030 の U-8。0031 の 3 章 1。E v0.6 の 10.2 と同じ)。`web` 経由の自動スモークは別タスク(未作成) | 確定(v0.7) |
| FMOD-U-9 | `.`・`..` だけの ID の扱い(ブラウザの URL の正規化。推測)。取得しない扱いでよいか | **確認済み(v0.7。実装で確定。0030 の U-9。本版では再確認していない)**: `encodeURIComponent` の後も `.`・`..` は化ける(実測)ので、送信前検証で送らない(jsdom・実 Chromium)。ブラウザは `/jobs/.` を J1、`/jobs/..` を D1 に正規化する。`my.job` は取得できる。以下は v0.2 の記述: 未決(維持)。SDK が `.`・`..` を別の EP に化かすことは確認済み(0005)で、取得しない扱い(3.3・3.4)で書いた。route の `:jobId` が `.`・`..` のときにブラウザ・Vue Router が URL をどう正規化するかは未確認(推測) | 実装時 |
| FMOD-U-10 | 動的な `meta.title`(関数。I-83)と `PageBreadcrumbs`・`useBreadcrumbs`・`document.title` の実装の詳細 | 未決(維持)。**確認済み(v0.7。実装で確定。0030 の U-10)**: 解決は `composables/routeTitle.ts` の `resolveRouteTitle` の 1 か所で、ページ見出し・パンくず・`afterEach`(`document.title`)が共有する(実装で確認) | 実装時 |
| FMOD-U-11 | ルート遅延読み込みをしない判断(FMOD-P-17)を、実装後のビルドサイズ(Vuetify の tree-shaking 後の JS・CSS)の実測で再判断する | 未決(維持。0005 に今回の SPA 相当の実測がある(JS 420KB・CSS 311KB。未圧縮)が、本物の画面ではない)。**確認済み(v0.7。0030 の U-11。本版では再計測していない)**: 実装後の実測は JS 826.43 kB(gzip 266.25 kB)・CSS 411.01 kB(gzip 58.66 kB)の単一チャンクで、Rolldown が 500 kB 超の警告を出す(0030 は「最新は JS 829.31 kB」と記録)。遅延読み込みの試算(一時的に `() => import()`。復元済み)は、初回(D1)が JS 約 491 kB(約 40% 減)・全チャンク合計は +3%。**判断: 現状維持(FMOD-P-17 を維持)**(0030 は「ユーザー決定」と記録。実装タスクの 0022 の 1 章「ユーザー決定」に「FMOD-U-11 は現状維持」の記録がある。0031 の個別確認の対象外)。**再検討の条件**: 画面の追加で gzip 合計が 400 kB を超える見込みのとき(その場合は `router.onError` が要る) | 実装後 |
| **FMOD-U-12** | **(新規)** `configureApiClient()` の**実機確認**。方式は E 5.3 で決まっている(`interceptors.error` に `toApiError`、`interceptors.request` でパス値の検証、タイムアウト付き fetch)ので、**確認の内容は E の FARC-U-22 に従う**: interceptor が受け取る値と応答(HTTP ステータス)、request interceptor の例外が error interceptor を通ること、タイムアウト(`TimeoutError`)と Query のキャンセル(`AbortError`)の区別、`fetch` の失敗(`TypeError`)の捕捉、`AbortSignal.any` を使わない実装の確認。F 側に固有の確認は、`fetch` の差し替え(7.1)。jsdom 環境での相対 `baseUrl` は E の FARC-U-9 に従い、解決しなければ setup で絶対 `baseUrl` を `client.setConfig` する(`client.ts` にテスト用の形は持たせない。7.1)。**`TimeoutError`・`AbortError` が error interceptor に届くかは設計で未確認**(3.3 の表。v0.2 の記述。v0.7 で解消。状態の欄)。実機確認の結果、方式が変わるなら 3.3 を直す | 実装時確認(v0.2。方式は E 5.3 で `interceptors.error`・`interceptors.request` に決定。解消ではなく、E の FARC-U-22 の実機確認に従う)。**確認済み(v0.7。条件つき。0030 の U-12。E v0.6 の FARC-U-22 に従う)**: 実際の interceptor は 3 つ(`request`・`response`・`error`。3.3)。jsdom の相対 `baseUrl` は解決されず、setup で絶対 URL に上書きしている(7.1)。`fetch` の差し替えは `vi.stubGlobal`+`unstubAllGlobals`。`error` interceptor が受ける値は jsdom で全行、実 Chromium で主要 8 行を確認し、`AbortError` と `TimeoutError` は区別でき、時計で 45 秒進めて確認した(v0.2 の「設計で未確認」は解消。E v0.6 の FARC-U-22 と同じ)。**(5) 本文受信の停止は実ブラウザで再現できず、jsdom の単体のみ**(`AbortSignal.any` の不使用(3)は設計の確認で、再現の問題ではない。0031 の 3 章 3 の訂正。E の FARC-U-22) | 実装時 |
| **FMOD-U-13** | **(新規)** EP-11 の行型(`SkippedDocument`・`ExtractFailedDocument`・`OversizeDocument`・`SummaryPendingDocument`)ごとに、**どの項目を `expectedFields` の「値があるはず」とするか**を確定する(B 6 章の項目表と documents 6 章の列から導く。実 OpenAPI で非 null なのは `SkippedDocument.existence`、`ExtractFailedDocument`・`SummaryPendingDocument` の `document_id`) | 未決(新規。v0.2)。**確認済み(v0.7。実装で確定。0030 の U-13。本版では再確認していない)**: B 6.1 が null と明記する項目以外を `expected` とした。X1 で変更不要と最終確認した。**実 API の行型ごとの確認は記録なし**(要約未生成は 0 件)。**v0.10**: B v0.7 6.1 が `extract_failed`・`summary_pending` の `source_updated_at` を「なければ `null`」としたので、同じ規則で `expected` から外す(3.5。CW-K-14。表示は補助色の「なし」(DOC-P-1。U3 回答 4 で確定)。キーの欠落・型の違反は従来どおり「読み取れません」。実装は Web Connector の実装タスクで行う)。**v0.11**: 実装済み(PR #124。`expectedFields.ts` から外し、キーの欠落・型の違反は `documentRows.ts` の `sourceUpdatedAtCell` が「読み取れません」にする。3.9 の X1)。保存値が日時として読めないときは、Admin API が `null` を返すので「なし」になる(`documents-v0.4.md`。確定。ユーザー回答 2026-12-19) | 実装時 |
| **FMOD-U-14** | **(新規。v0.4)** 名前・置き場の確定: (1) EP-15 の `operationId`・生成名・スキーマ名(E の FARC-U-28)、(2) `describeError` の EP-15 用の文脈の名前、(3) タブの部品(`CountTabs` の `count` 省略可 か 素の `VTabs`)、(4) ステータスの区分表の置き場(`StatusTag` の `kind` に足すか、`models/responseBody.ts` の画面専用の表か。DS は変えない前提)、(5) `requestForm.ts` が大きくなったときのエラー写像の分割。**確定(2026-12-03。実装)**: (1) 見込みどおり(E 5.2)。(2) `sendOpensearchRequest`。(3) `CountTabs`(`count` を省略可)。(4) `models/responseStatus.ts`(`responseBody.ts` ではなく別ファイル。`StatusTag` の `kind` には足さなかった)。(5) 分割せず `requestForm.ts` に置いた | 確定(実装。v0.4) | 実装済み |
| **FMOD-U-15** | **(新規。v0.4)** E の FARC-U-27(`enabled` の `false`→`true` の再取得・mutation の `data` の破棄)と、FARC-U-29 のうち、ESLint の `vue/no-v-html` の有無と、R1〜R17 の `no-restricted-imports` に EP-15 の追加で足りないものがないか(足りない見込みはない)。**確認済み(2026-12-03。実装)**: E の FARC-U-27 の結果は E 12.4。`vue/no-v-html` は `base-rules` で `error` に上げた。`no-restricted-imports` に足したものはない(`lint` が通った) | 確認済み(実装。v0.4) | 実装済み |

### 8.5 既存設計との不整合(I-n)

本書の予約範囲は I-100〜109 と I-130〜139。E の 12.5(I-120〜129)・12.7 の差分一覧と同じ事実を指す場合がある。本書は**モジュール構成に関わるもの**だけを挙げる。B・A・DS・画面仕様は変更せず、追従改訂は HO(A 9章に追加)に集約する。

| ID | 内容 | 本書での扱い |
| --- | --- | --- |
| I-100 | 画面仕様(sources 1.3・documents 4章)は `PageHeader`(DS 6.1)と呼ぶが、DS には部品としての節・名前の定義がない(6.1 の「ページ見出し領域」) | `admin/templates/PageHeader` と命名(3.6)。DS への追記は HO-27 |
| I-101 | DS 4.15 は `ShardMatrix`・`ClusterSummary`・`IndexFilter`・凡例・ページ送りバーを 1 つの節に含め、独立した節・部品名の一覧がない | `admin/components/shard-matrix/` にまとめて置く(3.6)。部品名は DS 4.15・opensearch 3章の記述に従う |
| I-102 | 画面仕様(documents 4章)の「注記ブロック」(アイコン+文。`role` なし)は DS 4章に部品の定義がない | `admin/components/note-block/` に置く(3.6)。DS への追記は HO-27 |
| I-103 | DS 4.8 は確認ダイアログを `VDialog` の構成として定義し、部品名がない(admin-view は DLG-1〜5 と呼ぶ) | `ConfirmDialog`・`ConfirmCheck`・`TypeToConfirm` と命名(3.6)。DLG-5 は S2(sources)と J2(jobs)の両方から開くため `dialogs/` に置く(R8) |
| I-104 | (解消済み。前提タスク `create_admin_system_design` の作業記録 0017)B 1.3 と E 5.7 は D1 が EP-14 を使うとしていたが、dashboard 画面仕様に cron のタイムゾーン・Dashboards の URL を使う項目がない(外部リンクはサイドバー。dashboard 3.2) | E 5.4・5.7 と B 1.3 が EP-13 のみに直り、3.9・4.1 の記述(D1 は EP-13 だけ)と一致した |
| I-130 | 作業記録 0004 の X-BD1 は EP-11 の行で「`skipped` の `existence` のみ非 null」としたが、実 OpenAPI では `ExtractFailedDocument`・`SummaryPendingDocument` の `document_id` も非 null(8.1) | **実 OpenAPI を正**とした(3.5)。どの項目を「値があるはず」とするかは FMOD-U-13 |
| I-131 | B 2.11 は `SourceSettings` を EP-02〜04 で共通とするが、実装・OpenAPI では 2 種類(EP-02 の `SourceDetailResponse` は各項目が null 許容、EP-03・04 の `SourceSettings` は厳格) | `fromSettings.ts` は EP-02 の型だけを受ける(3.9)。HO(A 9章に追加) |
| I-132 | v0.1 の E・F は EP-12・13・14 にも最上位の `unavailable` を想定し(0004 の J-E1。B 2.2 への申し送りは HO)、B 8.1・8.2 は EP-12・13・14 のクエリを「エラーなし」とするが、実装・OpenAPI では `unavailable` を持つのは EP-02・10・11 だけで、EP-12・13・14 は未知のクエリを 400 `unknown_field` で拒否する | D1・O1・シェルは `unavailable` を引かず、EP-12・13・14 に query を付けない(3.3・3.5)。HO |
| I-133 | B 2.12 は本文の違反を「すべて返す」とするが、実装は 2 段階(形 → 範囲・桁・排他)で最初の 1 群だけを返す。`ttl_days`・`ttl_seconds` の排他・必須の `field` は両方 `ttl_days` 固定(B 2.4 への申し送りは HO。0004 の S-D4・S-D5) | `fieldMap`・`serverErrors` が TTL 欄に写し、送信後に別の違反が出うる前提にした(3.9。5.3)。HO |
| I-134 | A 2.1・2.2(BAPI-K-2・BAPI-P-2・BAPI-U-1・G3-16・HO-2・HO-36・HO-37)と B 8.1 の `web` の判定・B 10.2 は、(当時)`api` が静的配信する前提(`web` を `WEB_DIST_DIR/index.html` の有無で判定)としていた。ユーザー指示(作業記録 0003)で `web` コンテナ(Nginx)が配信する | FMOD-K-4 を更新(8.2)。D1 の `web` タイルは FE の変更なし(3.9)。追従は HO と前提タスク B+C(8.9)。**解消(v0.7。実装を読んで確認)**: 前提タスク B+C は完了し、`api` は `web` を `{WEB_URL}/admin/` への HTTP 確認で判定する(`apps/api/src/loreley_api/admin/services/dashboard.py:35`)。`WEB_DIST_DIR`・`WebDistProbe`・`static_web` は実装にない。A v0.5・C v0.5・D v0.3 は訂正済み(各文書の版記述で確認)。**B は v0.5 の `admin-api-v0.5.md` の 1082・1472 行に `LORELEY_API_WEB_DIST_DIR` が残っている**(2026-12-05 に確認。B の追従は B の次の改訂) |
| I-135 | J1 の状態フィルタ「失敗」: API の `status=failed` にリース切れは含まれない(リース切れは保存上 `running`。「失敗(リース切れ)」の行は `active` でしか出ない。確認 2026-11-26。0004 の J-E7 が画面仕様 jobs 1.5 への追記候補とした) | 画面で補わない(3.9)。画面仕様への追記は HO |
| I-136 | B 1.4 は S1 が `last_completed_at`・`connector_type`(EP-01)を使うとするが、画面仕様に使う項目がない(AF-U-9 が未決。S-E6) | S1 では使わない(要件にない追加をしない。3.9) |
| I-137 | E v0.1・B は `deletion.fetched_at` を取得時刻として扱うが、実装は `queued` 以外で読み取りに失敗したときも「読もうとした時刻」を入れる(J-E10)。EP-10 の `deletion` は `job_type` が読めないときも null になる(J-B3) | 取得失敗時は `fetched_at` を取得時刻として出さない(3.9)。HO |
| I-138 | `openapi_export.py` の docstring は「リポジトリにコミットしない」とするが、FARC-P-6 は OpenAPI JSON と生成コードをコミットする(X-ED2) | 前提タスク A で docstring を直す。本書は「コミットする」(3.3)。**解消(v0.7。実装を読んで確認)**: docstring は「リポジトリにコミットする(FARC-P-6)」に直っている(`apps/api/src/loreley_api/admin/openapi_export.py`) |

E の I-120(値の読めない `null` の表示)・I-121(`source_missing` の文言)は 3.5・3.9 に反映している(F では再掲しない。ゲート3でユーザー確認済み。2026-11-23)。E の I-88(孤児ロック・取得直後の導線が J2 でなく S2)・I-89(`featureFlag`)は、本書の 3.5・3.7・3.8・5.1・6章に反映している(F では再掲しない。ゲート3でユーザー確認済み。2026-11-23)。E の I-122〜129(v0.2)は E 12.5 に従う。I-139 は予備。

### 8.6 E 12.6「F への引き継ぎ」の割り当て

| E の引き継ぎ(12.6) | 本書での割り当て |
| --- | --- |
| (1) `apps/web/` のディレクトリ構成(生成コード・API ラッパー・key factory と composable・エラー変換表・Router と `meta`・テンプレート 4 型・DS の共通部品・画面ごとのモジュール・テスト・`mockApi`・フィクスチャ) | 2.1(構成)、3.3(生成コード・ラッパー・エラー変換表・正規化・パス値)、3.4(key factory・composable)、3.5・3.7(Router・`meta`・テンプレート)、3.6(DS の共通部品)、3.9(画面ごと)、7章(テスト・`mockApi`・フィクスチャ) |
| (2) 5.7 の表を「画面 → route → ページ → composable → EP」に展開 | 4.1(9 画面+シェル+404)、4.2(操作)、4.3(EP と生成 SDK の名前) |
| (3) DS 4章の全部品の置き場 | 3.6(全件) |
| (4) 依存ルール(ESLint `no-restricted-imports`) | 6章(R1〜R17。生成コードの扱いの注記)。限界は FMOD-U-1 |
| (5) 定義表の置き場(`navGroups`・`documentTabs`・`dashboardComponents`・URL ↔ API・エラー変換表・フォーム `field` 対応) | 3.5(表) |
| (6) トークンと `defaults` を Search View と共有できる置き場 | 2.3・3.1(`shared/theme`) |
| ルート遅延読み込みの判断(`router.onError`) | FMOD-P-17(遅延読み込みしない) |
| `job_id`・`source_id` のパスエンコードをどの層で保証するか(FARC-U-18) | 3.3(FMOD-P-4・FMOD-P-34。`admin/api` の層。確認済みは FMOD-U-2) |
| `unavailable` を引く関数(行の `unavailable`・最上位の `unavailable` の 2 系統。行単位で判定) | 3.5(FMOD-P-14・FMOD-P-33)。最上位の対象は EP-02・10・11 |
| 日時整形の番兵を判定する 1 か所 | 3.5(FMOD-P-15) |
| S4 のフォームモデルのしきい値の丸め注意の状態 | 3.9 の `form/fromSettings.ts`(FMOD-P-16) |
| (v0.2 で増えたもの)実行時エラーの正規化・ステータスの取得(FARC-P-43・44) | 3.3(FMOD-P-34)。方式は E 5.3(`interceptors.error`)。実機確認は FMOD-U-12(E の FARC-U-22) |
| (v0.2 で増えたもの)生成・ビルド設定(FARC-P-45) | 2.4・3.3(生成設定) |
| (v0.2 で増えたもの)DLG-4 の null(FARC-P-46) | 3.8・4.2・5.4 |
| (v0.2 で増えたもの)`web` の Dockerfile・Nginx 設定(FARC-P-20・40・41) | 2.1・2.4 に置き場(中身は E 3.3・3.5。v0.7: 実装済み。前提タスク B は完了) |

**E の FARC への対応**(本書が置き場を決めたもの): FARC-P-6・7(生成とクライアント)→ 3.3、P-8・9・11・12・25・27(Query)→ 3.4、P-10(ページング)→ 3.5・3.9、P-13・14・15(エラー)→ 3.3・3.8、P-16・28・29(フォーム)→ 3.9、P-17(状態管理)→ 3.2・3.4・3.9、P-18(Router)→ 3.5・3.7・4.1、P-21〜23(テスト・静的解析)→ 6・7章、**P-43・44(Nginx 由来の失敗・正規化)→ 3.3・5.1、P-45(生成・ビルド設定)→ 2.4・3.3、P-46(DLG-4 の null)→ 3.8**、**v0.4: P-48・49(O1 の URL・取得・保持)→ 3.4・3.9・5.6、P-50(EP-15 の呼び出しと失敗)→ 3.3・3.4・4.2・5.6、P-51・52(入力・結果の表示)→ 3.9・5.6**。FARC-U のうち、F が引き継ぐのは U-2→FMOD-U-4、U-4・5→FMOD-U-3(解消)、U-9→FMOD-U-6(相対 `baseUrl` は FMOD-U-12)、U-14→FMOD-U-5、U-17→FMOD-U-7、U-18→FMOD-U-2(解消)、**U-27・29→FMOD-U-15、U-28→FMOD-U-14(v0.4)**。

### 8.7 E・B・DS・画面仕様への修正依頼

- **E への修正依頼**: なし。`configureApiClient()` の冪等化は E 4.1・5.3・10.1 に反映済み(確認 2026-11-26)。**E v0.2 の全章と照合済み**(2026-11-26。作業記録 0011 の文書レビューで、契約テスト(`errorTable` ↔ OpenAPI)の置き場(E 10.1)・実 API の接続確認の置き場 `tests/integration/<名前>/`(E 10.2)・lint・format の除外のパス(E 11.1)・FARC-U-22 の一致を確認)。5〜7 章で食い違っていた 3 点(E 5.3)は E に合わせて解消した: (1) 正規化の入口(E は `interceptors.error` に `toApiError` を 1 つ登録。Options・Mutation を包む方式は廃した)、(2) パス値の検証の入口(E は `interceptors.request` が `opts.path` のすべての値を検証し、不正なら合成した 400 `invalid_request`。`isValidPathId` は画面側のガードの純関数として残した)、(3) `baseUrl`(E は設定しない。生成物が `servers` から持つ)。生成物の置き場 `src/admin/api/generated/` は E 5.2 と一致を確認した。**E 4.1 は `configureApiClient()` の呼び出しを追記済み**(確認 2026-11-26)。`web` の Dockerfile・Nginx 設定の置き場(E 3.3・3.5)は、`apps/web/Dockerfile`・`apps/web/nginx/default.conf` で本書の 2.1・2.4 と一致を確認した。
- **B への修正依頼**: なし(B は改訂しない)。実装・OpenAPI との差分(I-131〜133・137 と、B 1.4 の S1 の項目、B 6 章の EP-11 の null 許容、B 7.1 の OpenSearch の状態値、B 8.1・10.2 の `web` の判定)は、HO(A 9章に追加)で申し送る。
- **DS・画面仕様への追記候補**(変更はしない。HO): `PageHeader`・注記ブロック・確認ダイアログの部品名(I-100・102・103。HO-27)、`ShardMatrix` の部品群の名前(I-101)、jobs 1.5 の J1 の状態フィルタ(I-135)、`source_missing` の専用文言(HO-30)、DLG-4 の「記録なし(なしとして実行)」と DLG-5 の「解放するロックがありませんでした」の文言(3.8)。E の I-80〜89・I-122〜129 の追記候補は E に従う。

### 8.8 この文書が決めないこと

- 各部品・composable の内部の実装(Vuetify の props・CSS・アニメーション)。DS・画面仕様に従う。
- Search View のモジュール構成、`search/` の層、同一ビルドにするか。**v0.9**: SFE が決めた(別ビルド・`src/search/` の構成・層・依存規則。SFE 3・11〜13 章)。FMOD-U-7 は解消(v0.9。8.4)。本書は Admin と `shared` への影響だけを書く(2.3・3.2・3.3・6 章)。
- Nginx 設定の最終値(タイムアウト・本文上限・ヘッダ)・`web` の Dockerfile・compose の定義(E 3.3・3.5・11.2。**v0.7: 実装済み**。`apps/web/nginx/default.conf`・`apps/web/Dockerfile`・`deploy/compose/compose.yaml`。値は E に従う)。
- `api` 側の `web` プローブの置換・`api` の公開範囲の変更・結合テストの追従(**v0.7: 実装済み**。API の実装)。
- `tests/integration/<名前>/` のツールと実装(FMOD-U-8。**v0.7: 作らなかった**)。CI の定義(E 11.2。**v0.7: GitHub Actions の CI として実装済み(Issue #56。運用はルートの `README.md` の「CI」)**)。
- API の導出ロジック(C)、API 側のモジュール構成(D)。

### 8.9 前提タスクへの依存(新設)

前提タスクの内容は冒頭の「前提タスク」のとおり。何が終わるまで何ができないかを示す。**v0.7(2026-12-05): 前提タスク A・B+C は完了した。この表は設計時(v0.2)の依存の記録で、説明の欄に v0.7 の状態を足した(v0.2 の文は過去形に直した)**。

| 作業 | 前提 | 説明 |
| --- | --- | --- |
| フロントの最初のスキャフォールド(`apps/web` の `package.json`・`vite build` が通る最小の構成) | なし | B+C の `web` イメージのビルド(Node 24 系(24.15.0 以上)でビルド → Nginx。E 3.5)は、`package.json` と `vite build` が通ることを前提にする。**B+C は、フロントの最初のスキャフォールドの後に着手できる**(`apps/web` の実装の完了は待たない) |
| 型生成(`gen:api`。`src/admin/api/generated/`)と、それに依存する実装 | **前提タスク A の完了後が望ましい**(必須ではない) | A の前に生成すると `ttl_days`・`ttl_seconds` が `number \| null` になるが、`toRequest` は null を送らない(3.9)ので、A の前でも進められる。A の前に生成したときは、`toRequest` の単体テスト(7.2)で補い、A の後に再生成して差分をレビューする。`openapi_export.py` の docstring の修正も A。**v0.7: A は完了し、生成型の `ttl_days`・`ttl_seconds` は任意・非 null(`ttl_days?: number`。`generated/types.gen.ts:933`)になった。docstring も修正済み** |
| O1 のリクエスト送信タブ(EP-15)の型生成と実装(v0.4) | **EP-15 の Admin API の実装と `gen:api` の完了後**(0002 のフェーズ 4 → 5) | 実装済み(2026-12-03。E 12.8 の同じ項目と同じ)。生成型がないと `responseShapes`・mutation・fixtures を型付けできないため、この順にした。A・B+C とは独立(E 12.8)。クラスタ状態タブ(EP-12)の変更(`enabled`・タブ化)は EP-15 を待たずに進められた |
| 開発サーバー(Vite の dev + `/api` プロキシ)での開発 | A・B+C のどちらも不要 | 転送先は dev 専用の環境変数で上書きできる(2.4)。B+C の前は、転送先を当時の compose の `api` の公開ポート(`http://127.0.0.1:8080`)に上書きして着手できた。B+C の後の既定の転送先は `web` の公開ポート(`WEB_HOST_PORT`)。**v0.7: B+C は完了し、`vite.config.ts` の既定の転送先は `http://127.0.0.1:8090`(`WEB_HOST_PORT` の既定。環境変数 `LORELEY_DEV_API_TARGET` で上書き)。`api` は compose で publish しない** |
| D1 の `web` タイルの表示 | B+C の完了後に正しくなる | 設計時(v0.2)の API は `web` を `api` が静的配信する `index.html` の有無(`WEB_DIST_DIR`。廃止済み)で判定していたため、`web` が別コンテナになる前提では、B+C の前は `web=abnormal` に見えた(作業記録 0004 の X-C1。コードの読解)。FE の変更は要らない(3.9)。**v0.7: B+C は完了し、`api` は `{WEB_URL}/admin/` への HTTP 確認で判定する(`dashboard.py:35`。I-134)** |
| `web` 経由の接続確認(`tests/integration/<名前>/`。7.1) | **前提タスク B+C の完了後** | `web` コンテナ・compose の `web` サービス・`api` の publish の外しと結合テストの上書きが要る。**v0.7: 前提は満たされたが、この確認は作らなかった**(FMOD-U-8。手動の実機確認で代替。自動のスモークは別タスク) |
| `%2F`・`%2E` を含む `job_id` の Nginx 越しの保持(FARC-U-21) | 前提タスク B | Nginx の実機で確認(0005 では未実施)。**v0.7: 実機で確認済み(E の FARC-U-21。条件つき。`%2E` は保持され `job_not_found`、`%2F` は API が `/` に復号して 404 `not_found`。Nginx は壊していない)** |
| 初回リリース | **前提タスク B+C の完了**(A は望ましい) | `web` 経由の配信と D1 の `web` タイルが B+C に依存する。A は型の修正で、初回リリースを止めない。開発・単体テスト・API モックの E2E は、B+C の前に進められる。**v0.7: A・B+C とも完了した** |

順序の目安: スキャフォールド →(B+C に着手できる)→ (A の完了後が望ましい)型生成 → 実装・単体テスト・E2E(API モック) → (B+C の完了後)`web` 経由の接続確認 → 初回リリース。
