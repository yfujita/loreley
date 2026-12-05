# Admin API モジュール構成設計書 v0.4

- 版: v0.4(v0.3 の**全文を引き継ぎ**、(1) **削除の再実行の検証(EP-05 の任意クエリ `rerun_of`。GitHub Issue #38 の実装。A の HO-70 (1))**を反映し、(2) **3 章のファイル表と 7.1 のテストの木を、実在のファイルと突き合わせて直し**、(3) **実装で解決を確認できた実装時確認事項(AAM-U-1・7・9 は確認済み、AAM-U-8 は一部確認)の状態を更新した**改訂。**設計の変更ではなく、実装済みの現状への追従**で、新しい設計判断は足していない(検証の内容は B 3.5(AAPI-P-48)・C 5.11 が正本)。区分の使い方: **「実装で確定」「確認済み」は、実装・ファイル(`find`・`grep`・実装とテストを読んだこと)で確かめた事実で、ユーザーの確認ではない**。ユーザー決定(確定)は、B 3.5 の出典のうち 2026-12-04 の Q1〜Q3 だけで(順序・503 の扱いなどの細部は B の「案/実装で決めた内容」で、U1・U2・U6 の承認を受けたが確定にしていない)、ほかに Issue #39 のタスクの 0004 の決定(2026-12-05。D のファイル表・テストの木のずれと AAM-U-9 を D v0.4 で直す)を引いた。**対応表の行にない追記が 3 件ある**(改訂履歴(v0.4)の「対応表の行にない追記」)。出典はタスク `20261202_update_design_docs_for_admin_view`(GitHub Issue #39)の 0005(対応表)の行 HO70-1・D-TBL・D-U9 と、Issue #38 のタスク `20261202_validate_delete_rerun_in_admin_api`。以下は v0.3 以前の版記述)
- 版(v0.3): v0.3(v0.2 に残っていた「admin 実装時」「未実装」の記述と、Web UI の配信・`web` の死活判定の古い記述を、実装済みの現状に合わせて訂正した差分改訂。**設計の変更ではない**。`apps/api` には admin・`infrastructure`・`common` の部品・`admin/openapi_export.py`・テスト・自動の検査が実装済みで、Web UI は `web` コンテナ(Nginx)が配信し、`api` は配信しない(`server/static_web.py`・`probes/web_dist.py`・`WebDistProbe`・`WEB_DIST_DIR` は作らなかった)。`web` の死活は `{WEB_URL}/admin/` への HTTP 確認で、他のコンポーネントと同じ `probe` の枠で並行に確認する。実装済みの範囲・作らなかったもの・実装上の注意は 4.12。ID・節番号・設計の値・実装時確認事項(AAM-U)の状態は変えていない。確定の区分は改訂履歴(v0.3)の「決定の区分」)
- 版(v0.2): 以下は v0.2 の記述(当時の記録で、変えていない)。v0.2(v0.1 に、EP-15 の中継の層と R5・R8 の改訂を反映した差分改訂。EP-15 も 2026-12-03 に実装済み(実装結果を反映済み。「実装で確定」は実装または実機で確認した事項で、ユーザーの確認ではない)。v0.1 の記述はそのまま引き継ぐ: ドラフト。ゲート3(2026-11-23)の承認を反映済み。API 基盤(`apps/api`。`health`・`server`・`common/http`・`main`・`config`)は実装済みで、本書をその実装に追従させた(2026-11-23。HO-51)。admin・`infrastructure` は未実装で、実装時確認事項(AAM-U)が残る)
- 更新日: 2026-12-06(v0.3 は 2026-12-05)
- 前版: [admin-api-module-structure-v0.3.md](./admin-api-module-structure-v0.3.md)(変更していない。v0.3 の前版は [admin-api-module-structure-v0.2.md](./admin-api-module-structure-v0.2.md)。v0.2 の前版は [admin-api-module-structure-v0.1.md](./admin-api-module-structure-v0.1.md))
- 位置づけ: Admin API(`api` コンテナの admin パッケージ)の**コード上のモジュール分割と、モジュール間の依存・呼び出しの流れ**。「何を、どのモジュールが担うか」を一目で分かるようにする。エンドポイント・DTO・Admin 固有 code・Crawler 写像は `admin-api-v0.6.md`(以下 B)が、導出ロジック・データアクセスのクエリ形・環境変数・仮値・並行性の方針は `admin-api-architecture-v0.6.md`(以下 C)が、エラー形式・共通 code・共通設定の規則は `../api-base-design-v0.6.md`(以下 A)が正本で、本書は**参照のみ**で複製しない。Search API・MCP の設計は含まない(同居できる配置の境界だけを書く)。
- 本書は Admin 画面の詳細設計タスク(`20261122_create_admin_system_design`)の成果物で、SD・PD・crawler / indexer 設計・機能設計・画面仕様を変更しない。追従改訂は A 9章(申し送り一覧。HO-1〜HO-72。本書に関わるものは HO-39・HO-48・HO-49・HO-51・HO-65(v0.3 で対応)・HO-70(v0.4 で対応。Issue #39)・HO-71(本書は改訂しない))に集約する。
- **実装との関係**: 本書は実装(`apps/api`)に追従した構成を示す。v0.2 までは admin・`infrastructure` が未実装の時点の「あるべき構成」で、未実装の部分を「admin 実装時」と明記していたが、v0.3 で実装済みの現状に直した。名前・署名・配置は実装が正。実装済みの範囲・作らなかったもの(形を変えたものを含む)・実装上の注意は 4.12 にまとめた。
- 改訂履歴(v0.4。2026-12-06): **(1) 削除の再実行の検証(EP-05 の任意クエリ `rerun_of`)の反映、(2) 3 章のファイル表と 7.1 のテストの木の、実在のファイルとの突き合わせ、(3) AAM-U の状態の整理**(GitHub Issue #39。出典: タスク `20261202_update_design_docs_for_admin_view`(Issue #39)の 0004(ユーザー決定 2026-12-05)・0005(対応表)の行 HO70-1・D-TBL・D-U9、Issue #38 のタスク `20261202_validate_delete_rerun_in_admin_api` の記録、実装タスク `20261123_implement_admin_api` の 0004(AAM-U-1・3・8・9 の実装時の判断)・0021(AAM-U-7 の前半)、A v0.5 の 9.2.13(HO-70)、B v0.5 の 3.5・11.3(AAPI-P-48))。**設計の変更ではなく、実装済みの現状への追従**。**記録の番号の読み方**: 「Issue #39 のタスクの 00NN」は `20261202_update_design_docs_for_admin_view` の記録、「実装タスクの 00NN」は、タスク名を付けて書いた(`20261123_implement_admin_api` の 0004 など)。
  - **決定の区分**: (a) **ユーザー決定(確定)**: Issue #39 のタスクの 0004(2026-12-05)で、D のファイル表・7.1 のテストの木のずれを D v0.4 に反映すること、AAM-U-9 の「決める場所」列と内容の食い違いを整理し、AAM-U の状態は**解決を確認したものだけ**変えることが決まった。HO-70 (1) の内容のうちユーザーが確定したのは、B v0.5 の改訂履歴(v0.4)のユーザー回答 2026-12-04 の Q1(`rerun_of` は任意クエリ。指定時だけ検証・409)・Q2(code は 1 つ・`details` なし・設定なしは 404)・Q3(`rerunnable` は広げない)だけ。(a2) **案/実装で決めた内容(ユーザーは U1・U2・U6 で承認したが、確定(`-K-`)にしていない)**: B 3.5 の、検証の順序(設定 → `deleting` → 最新の削除ジョブ → ID・`failed`)、読み取り失敗を 503 にすること、`failed` 以外(リース切れを含む)を対象外とすること、競合の受容、形式不正の 400 の扱い、`message` の固定文など。承認 U1〜U6 の内訳は、U1 パラメータ名 `rerun_of` と形式不正は 400、U2 code 名、U3 改版の範囲(他の文書の追従は A の HO-70 に未対応として記録し、Issue #39 に回す)、U4 409 の UI 文面、U5 結合テストを足すこと、U6 前提 P4〜P10。本書はこれらを引いただけで、新しく決めていない。(b) **実装で確定・確認済み**(ユーザーの確認ではない): 3 章・7.1 の実在の突き合わせ(`find`・`grep`)、`rerun_of` の実装(5.11 などのファイル・関数・引数)、AAM-U-1・7・9 の確認と AAM-U-8 の一部確認(実装とテストを読んだ。テストは再実行していない)。(c) **AAM-P-25**(ファイル名は目安。追加・改名に改版は要らない)は変えていない。3 章・7.1 を直したのは、0004 のユーザー決定による。(d) **新しい AAM-P・AAM-U は立てていない**(`rerun_of` の判断は B の AAPI-P-48 にあり、本書の 5.11 はその実装方式の記述のため)。
  - **変更した節**: 冒頭の版・更新日・前版・位置づけの A・B・C の版・「本書は Admin 画面の詳細設計タスク…」の段落の HO の範囲の説明(HO-70 の状態。範囲は A v0.6 が HO-72 を足したので HO-1〜HO-72 に直した。版参照の更新に含める)、関連文書の表(A・B・C・E・F の版)、2.2(`opensearch` の枠の注)、3 章(ファイル表)、4.3(`sources.py` の行・`request_input.py`)、4.5(`source_commands` の行・依存)、4.6(`delete_rerun.py`・`document_view.py` の行)、4.7(`base`。409 `delete_rerun_not_allowed`)、5 章の EP の対応表と 5.1(注)・5.11(新設)、7.1(ツリー)・7.3(観点 5)・7.4(結合テストの置き場)、8.1(v0.4 で確認した事実)、8.4(AAM-U-1・7・8・9)、8.5(C の 5 章の行)。
  - **対応表の行ごとの結果**(Issue #39 のタスクの 0005 の行 ID): **HO70-1(D の分)**: 反映(`request_input.py` の `read_rerun_of`=3・4.3、`sources.py` の入口=4.3、`source_commands.start_delete` の入力と依存=3・4.5・5.11、`delete_rerun.py`=3・4.6・5.11、409 `delete_rerun_not_allowed`=4.7・5.11、`opensearch` の枠=2.2、テスト=7.1・7.3、C の章との対応=8.5)。**D-TBL**: 反映(下の件数)。**D-U9**: 反映(AAM-U-9 の「決める場所」を「確認済み」にし、内容に確認の根拠を足した。ほかに解決を確認できた AAM-U-1・7 を確認済みに、API だけ確認できた AAM-U-8 を一部確認に、同じ流儀で更新した)。**HO71-7C** は C の分で、D は変えていない(HO-71 は本書を改訂しない)。
  - **D-TBL の件数**(`find apps/api/src/loreley_api -type f` と `find apps/api/tests`・`find tests/integration/api` に突き合わせた): **3 章のファイル表**: 実在するのに載っていなかった 9 ファイルを足した(5 行に追加。`admin/schemas/` に `request_bodies.py`、`admin/services/` に `crawler_relay.py`・`crawler_responses.py`・`job_brief.py`、`admin/derivation/` に `delete_rerun.py`・`document_view.py`、`infrastructure/opensearch/` に `reading.py`・`responses.py`、`infrastructure/probes/` に `ports.py`)。載っているのに実在しないファイルは 0 件(v0.3 までに `static_web.py`・`web_dist.py` を除いてあった)。ほかに HO-70 の記述を、`admin/routers/` の `request_input.py` と `admin/services/` の `source_commands.py` に足した(`services` の行は上の 5 行と重なる)。表で変えた行は重複を除いて 6 行(`schemas`・`routers`・`services`・`derivation`・`opensearch`・`probes`)。**7.1 のテストの木**: 実在するのに載っていなかったテスト・補助のファイル 23 個を、9 行を足して(うち 1 個は既存の `admin/crawler_mapping/` の行に追記して)載せた(`architecture/test_derivation_purity_rules.py` 1、`fakes/` の 7(`fake_request_relay.py`・`protocol_conformance.py`・`self_signed_certificate.py`・`test_*_protocol*.py` の 4)、`admin/base/` の 2(`test_constants.py`・`test_errors.py`)、`admin/` 直下の 6(`test_app.py`・`test_openapi.py`・`test_openapi_export.py` と補助の `conftest.py`・`factories.py`・`write_requests.py`)、`tests/` 直下の補助 6(`conftest.py`・`api_config.py`・`log_records.py`・`openapi_structure.py`・`secret_assertions.py`・`timing.py`)、`admin/crawler_mapping/` の補助 1(`mapping_rows.py`。B 9.2 の写像表の行を `test_translate.py` と EP 経由のテストが共有する))。`apps/api/tests` の `test_` で始まらない補助ファイルは、basename で照合してすべて載っていることを確かめた。既存の 3 行(`common/`・`infrastructure/opensearch/`・`infrastructure/crawler_client/`)に、載っていなかったテスト(`clock`・`request_path`、`test_responses.py`・`test_readonly_client_transport.py`・`test_secret_output.py` ほか)を足した。罫線の付け替えが 2 行(`fakes/behavior.py`・`test_main.py`。内容は変えていない)。HO-70 で直した行が 3(`admin/derivation/`・`admin/services/`・`admin/routers/`)。載っているのに実在しないテストは 0 件。モジュールごとのテストファイル(`test_<モジュール名>.py`)は、ディレクトリ単位の記述に含まれるので、個別には挙げていない(AAM-P-25)。結合テストの置き場(リポジトリ直下の `tests/integration/api/`)を、7.1 の末尾と 7.4 に書いた。
  - **AAM-U の状態**(解決を確認できたものだけ変えた): **変えた 4 行**(確認済みにしたのは AAM-U-1・7・9 の 3 件。AAM-U-8 は一部確認): AAM-U-1(anyio 4.16.0 の挙動。確認済み。`common/concurrency.py:51-53,55-82`・`tests/common/test_concurrency.py:200,248,271`。放棄後のスレッドは C の AAA-U-10 が閉じた。範囲 `>=4.16,<5` の他の版は未確認のまま)、AAM-U-7(確認済み。`openapi_export.py` の外部接続なし=`openapi_export.py:1-12,44-80`・`tests/admin/test_openapi_export.py`、E の型生成との整合=`apps/web/scripts/gen-api.sh:13`・`.github/workflows/ci.yml:160`・E v0.6 の 5.2・11.2)、AAM-U-8(**一部確認**。`run_all` の API は確認済み=`common/concurrency.py:55-82`・`services/dashboard.py:84`。**代案との比較の記録は見つからず、採用した形が実装済みであることだけを確認した**ので、「決める場所」列は「一部確認(API は確認済み。代案との比較の記録はない)」)、AAM-U-9(確認済み。`tests/architecture/test_http_rules.py:1-19,307`。「決める場所」列が「実装時(admin 実装時)」のままだった食い違いを、内容と合わせた)。**変えなかった行**: AAM-U-3(422 の対応表の網羅。8.1 に「確認していないこと」として残っていて、網羅の確認がない)、AAM-U-4(AST 検査の限界は 6 章に書いたが、許可リストの対象を `readonly_client.py` に限る妥当性の確認がない)、AAM-U-5(結合テスト `tests/integration/api/` は実装済みだが、C の AAA-U-1〜3 の状態が「実機・実装時」のままで、本改訂では C の AAA-U を変えないため。行には、その旨の注を足した)、AAM-U-6(別タスク。Search API・MCP は未着手)。AAM-U-2・10・11 は v0.3 までに確定・確認済み。
  - **対応表の行にない追記(3 件)**(`diff -u` v0.3 v0.4 の全ハンクを読んで数えた): (1) 版参照の更新(冒頭の版・更新日・前版、位置づけの A・B・C の参照、「本書は Admin 画面の詳細設計タスク…」の段落の HO-70 の状態、関連文書の表の A v0.6・B v0.6・C v0.6・E v0.6・F v0.7。Issue #39 のタスクの依頼による)。(2) 5.1 の注(5 章の図の `svc` が行う Crawler の呼び出し・写像・`lock_state` の読み取りは、実装では `services/crawler_relay.py` がまとめて行うこと。図は変えず、注だけ足した)。(3) 8.1 の「v0.4 で確認した事実」。
  - **変えていないもの**: 各版の改訂履歴(v0.1〜v0.3)、ID・節番号(5.11 の新設だけが節の追加)、設計の値、AAM-K・AAM-P の区分と内容(AAM-P-20 の「C 11章の 16 観点」と 8.5 の「7.3(16 観点の配置)」は、7.3 の 17 観点と食い違う古い記述のまま。当時の承認済みの記録のため変えていない。C は AAA-P-15・P-19 の内容欄に v0.6 の注を足したが、D の AAM-P-20 は承認時点の記録なので変えない。出自は 7.3 の「17 観点(17 は v0.2 で追加)」で分かる)、AAM-U-2・3・4・5・6・10・11 の状態(AAM-U-5 は状態を据え置き、行に注だけ足した)、8.1 の「確認していないこと」、4.12(実装状況。HO-70 の分は 3 章・4.3〜4.7・5.11 に書いた)、旧版(v0.1〜v0.3)。
- 改訂履歴(v0.3。2026-12-05): **「admin 実装時」「未実装」と書いていた記述を実装済みの現状へ訂正し、Web UI の配信と `web` の死活判定の古い記述を直した**(GitHub Issue #54。出典: タスク `20261205_fix_stale_design_doc_descriptions` の作業記録 0001〜0004、ユーザー回答 Q1・Q2(2026-12-05))。**設計の変更ではなく、実装済みの現状への訂正**。v0.2 までの本書は、admin・`infrastructure` が未実装の時点の「あるべき構成」で、未実装の部分を「admin 実装時」と書いていた。また、「`api` が Web UI を静的配信し、`web` の死活は `WEB_DIST_DIR` の `index.html` のファイル確認で判定する」とも書いていた。実装は、admin・`infrastructure`・`common` の部品・`admin/openapi_export.py`・テスト・自動の検査が `apps/api` にあり、Web UI は `web` コンテナ(Nginx)が配信し、`api` は `{WEB_URL}/admin/` を HTTP で確認する(A 9.4 の G4-1・G4-4 の方針どおり。C v0.5 の 6.3 と同じ)。
  - **決定の区分**: (a) 「実装で確定」は、実装・ファイル(`ls`・`grep`)で確かめた事実で、ユーザーの確認ではない。実在するものを「実装済み」と書いたこと、作らなかったもの(`server/static_web.py`・`infrastructure/probes/web_dist.py`・`WebDistProbe`・`WEB_DIST_DIR`・`app.frontend()` による配信)を「作らない」としたこと、`create_admin_router` が個別のサービスを受ける形、`HttpHealthProbe.check(url)` の署名、`ClientDisconnect` の実装結果(4.12(c)。v0.2 までの「ERROR ログ・500 になると推測(未確認)」は外れていた。実装は WARNING 1 行と 400 `invalid_request`)。(b) ユーザー決定は 2 つ: Q1(HO-59・HO-65 の全体を #54 で直す。HO-65 は D の静的配信・`web` の判定の記述を含む)、Q2(D の「admin 実装時」を全箇所実装と照らして書き直す。4.12 は実装状況の節に組み直す。実装時確認事項(AAM-U)の「決める場所」と状態は変えない)。(c) 5 章以降の分: AAM-K-1 の内容(`web` が配信し同一オリジン)と出典の追記は、すでに確定済みのユーザー指示(2026-11-26。HO-2・HO-59)の反映で、本改訂のユーザー決定ではない。AAM-P-3・AAM-P-5 は区分(承認済みの案)を変えず、G4-1・G4-4 と実装に合わせた訂正の注を付けただけで、再承認ではない。AAM-P-12・P-14・P-28 は実装に合わせて内容の時制を直しただけで、区分は変えていない。`servers`・`paths` の確認結果(AAM-U-2。BAPI-U-2 の一部)、AAM-U-9 の検査の実装、R5 の所有者の割り当て、R9 に例外がないこと、テストの実在は、実装・ファイル(`ls`・`grep`)で確かめた事実で、ユーザーの確認ではない。AAM-U の状態と「決める場所」は変えていない(例外は AAM-U-2 の BAPI-U-2 の確認結果の文)。
  - **変更した節**: 冒頭の版・前版・位置づけの A・B・C の版・「本書は Admin 画面の詳細設計タスク…」の段落の HO の範囲(HO-1〜HO-71。関わる HO に HO-65・HO-70・HO-71 を足した)・実装との関係、関連文書の表(A・B・C=v0.5、E=v0.5、F=v0.6、`apps/api/`)、1 章(前提・範囲・表の `エントリ`・`server`・`infrastructure.probes`・読み方)、2.1(図に `web`(Nginx)と、`web` を確認する線を足し、`server` の「静的配信」を除いた。箇条書き)、2.2(`probe` の枠に `web` を加えた)、3 章(ツリー・ファイル表の注記。表の `static_web.py`・`web_dist.py` の 2 行を削除。注)、4.1(`config.py` と `main.py` の実装済みの内容と手順)、4.2(静的配信の項を「しない」に)、4.3(`create_admin_router` の形)、4.5(`dashboard` の行)、4.10(`web` を `HttpHealthProbe` で確認。`check(url)`)、4.11(実装済みへ。ロガーの制限・`body.py`)、4.12(実装状況・作らなかったもの・実装上の注意に組み直した。節番号と (a)(b)(c) の符号は保つ。実装のコメントが「D 4.12(c)」を参照している)。
    5 章以降の分: 5.5(図から `WebDistProbe` の参加者と `WEB_DIST_DIR` の確認を除き、`web` を他と同じ `HttpHealthProbe` の並行確認の対象にした。箇条書き)、5.9(冒頭の文と図の「admin 実装時」を除き、`load_settings()`・`Settings` を `load_config()`・`ApiConfig` に、ロガーの制限を 6 つに直した。OpenAPI の書き出しを実装済みにした。`build_app()` の「基盤の」を除いた)、6 章(冒頭の自動の検査の文、R5 の所有者の割り当て、R9 の `WebDistProbe` の例外の削除と根拠・検査の欄、許可表の `main`・`config`・`admin` の行)、7 章(冒頭、7.1 のツリーの注記・`probes/` の `web_dist`・`server/` の注記・`test_config.py` の注記、7.2 の冒頭と注、7.3 の 11・14・15、7.4。`tmp_path` の `web` ディレクトリのフィクスチャは作らなかったので除いた)、8.1(確認していないことから `app.frontend()`・`ClientDisconnect`・admin・`infrastructure` のテストを除き、BAPI-U-2 は `servers`・`paths` 確認済み・入れ子と `FastAPI(root_path=…)` は未検証とした)、8.2(AAM-K-1)、8.3(AAM-P-3・P-5 の注と内容、AAM-P-12・P-14・P-28)、8.4(AAM-U-2 の BAPI-U-2 の文、AAM-U-9 の内容の時制)、8.5(C 7.2 の行)、8.7(AAM-P-5 の行に注)。レビュー(document-reviewer)の指摘で、4.12(a) の自動の検査の列、6 章冒頭の文、R5・R9 の検査の欄(R5 の `LibraryOwners.files` と、R9 のプローブの直接呼び出しの禁止の検査 `test_http_rules.py`・`DIRECT_CHECK_RECEIVERS` が空であること)、7.1 の `test_http_rules.py` の注、7.2 の「偽の中継」の行(`inspect` による検査)、8.6 の I-110(実装済み)・依頼 6 の状態欄の注も直した。
  - **変えていないもの(0〜4 章)**: 各版の改訂履歴(v0.1・v0.2。当時の記録。v0.2 の「v0.1 の『admin 実装時』の記述は追従していない(本改訂では直さない)」も含む)、版(v0.2)の行、3 章のファイル表に載っていない実在のファイル(`crawler_relay.py`・`crawler_responses.py`・`job_brief.py`・`document_view.py`・`request_bodies.py`・`reading.py`・`responses.py`・`probes/ports.py` など。ファイル名は目安で、追加に改版は要らないため足していない。`delete_rerun.py`(HO-70)と合わせて Issue #39 に引き継ぐ)、HO-70(`rerun_of`)の反映(Issue #39)、crawler-module-structure・indexer-module-structure の版(別 Issue)、4.2 の BAPI-U-2 の未検証の記述(入れ子・`FastAPI(root_path=…)`)、4.12(c) の 2026-11-23 の確認記録(FastAPI 0.165.0・Starlette 1.10.0・310 passed。再実行していない)、ID・節番号・設計の値。
  - **変えていないもの(5 章以降)**: AAM-U の状態と「決める場所」(AAM-U-1・3・4・7・8・9 ほか。AAM-U-9 は「実装時(admin 実装時)」のまま、内容の時制だけ直した。AAM-U-2 は BAPI-U-2 の確認結果の文だけ)、8.1 の「v0.2 の改訂で確認した事実」と「基盤の実装への追従で確認した事実」(2026-11-23 などの時点の確認記録で、「`apps/web/` は存在しない」「admin・`infrastructure` は未実装」を含む)、8.4 の AAM-U-10・U-11(確認済み)、8.6 の依頼の表(依頼 6 の A 4 の既定 `/app/web` の記述を含む。当時の記録で、本文は変えず、状態欄に v0.3 の注(A v0.5 で `WEB_URL` に置き換わった)だけを足した)、8.7 のゲート3の確認事項の記録(AAM-P-5 の行は注だけ足した)、旧版名(A v0.2・C v0.3 など)の本文中の言及、AAM-P-30・P-31 ほか v0.2 の追加分、7.1 のテストのツリーに載っていない実在のテストファイル(ファイル名は目安のため足していない。Issue #39 に引き継ぐ)、ID・節番号・設計の値。
- 改訂履歴(v0.2。2026-12-03): EP-15(OpenSearch へのリクエスト中継。B v0.3 の 7.2、C v0.3 の 2.3 (6)・3.8)の**中継の層をモジュール構成に加えた**(GitHub Issue #36。出典: タスク `20261202_add_opensearch_request_tab` の 0001・0002)。既存の 7 API の許可リストのラッパー・Reader・既存の R8 の検査 (a)〜(e) は変えていない。
  - **ユーザー回答 2026-12-03**: 送れるメソッドは GET・HEAD のみで、パスは任意(0001)。
  - **案/実装で決めた内容**(ユーザーの個別確認はしていない。確定(`-K-`)にしていない): `infrastructure/opensearch/request_relay.py` の 1 ファイルに中継の層を置くこと、サービス `opensearch_request.py`、R5 での `urllib3` のファイル単位の許可、R8 の新しい検査 (f)、中継の層の先頭での `path` の不変条件の実行時検査(設計レビューの指摘。C 2.3 (6)・3.8)、ガード違反の専用例外(500。実装で確定。C の AAA-U-14)、読み止め時に接続を閉じること(実装で確定。C の AAA-U-15)。新しい ID は AAM-P-30・P-31(8.3)、AAM-U-10・U-11(8.4)、I-111(8.6)。
  - **変更した節**: 0・1(表)、2.1・2.2、3(ファイル表)、4.1(手順 3 の注)、4.3・4.5、4.8、5(冒頭の表と 5.10 の新設)、6(R5・R6・R8 と限界)、7.1〜7.3、8.1・8.3〜8.6。**他の節・ID は v0.1 のまま**。v0.1 の本文の「admin 実装時」の記述(4.12 を含む)は、`apps/api` に admin・`infrastructure` が実装済みになった現状に追従していない(本改訂では直さない。EP-15 の部分は、下の「実装結果の反映」で実装に合わせた)。
  - **実装結果の反映(2026-12-03。出典: タスク `20261202_add_opensearch_request_tab` の 0010〜0015)**: EP-15 の実装後に、設計と食い違った点・確認できた点を、EP-15 に関わる箇所だけ反映した。新しい `-K-` は作っていない。
    - **実装で確定**(実装で確認した事実。ユーザーの確認ではない): (a) 通信の例外は中継の層が `RelayUnavailableError` に包み、サービスが 503 にする(サービスは R5 により urllib3 を import できないため。当初案の「そのまま送出」から変更)。(b) ガード違反は専用の例外 `RelayGuardViolationError`(`ports.py`)で、サービスは変換せず、ミドルウェアが 500 にする。(c) パスの条件は `common/request_path.py` の `is_relayable_path` の 1 関数で、サービス(入口)と中継の層の両方が呼ぶ(新しいファイル)。(d) `RELAY_RESPONSE_MAX_BYTES` は `admin/base/constants.py` ではなく `request_relay.py` に置く(中継の層だけが使うため)。`constants.py` には EP-15 のメソッド `OPENSEARCH_REQUEST_METHODS` がある。(e) 中継の層のコンストラクタは `(config, *, ca_certs)` で、`main` が `resolve_ca_certs`(`connection.py`)の値を渡す。(f) R5 は `LibraryOwners.files` に `request_relay.py` だけを足した。`urllib3.exceptions` の所有者は変えず、`request_relay.py` は `urllib3.exceptions.HTTPError` を属性アクセスで参照する(最長一致の回避。AAM-U-10 は確認済み)。(g) R8 の検査 (f) は `find_relay_exchange_without_exactly_one_send` ほかで実装した(AAM-U-11 は確認済み)。
    - **PR #55 のレビュー後の追記(2026-12-04。作業記録 0017)**: `BlockingRunner` の区分に `opensearch_request`(上限 4。EP-15 専用)を足した(C の AAA-P-50。案。メインエージェントの判断。ユーザー未確認)。区分の一覧(2.2)、4.5 の区分の列挙、`opensearch_request` サービスの行、5.10 の図を更新した。
    - **レビュー後の追記**(2026-12-04。出典: 作業記録 0015): document-reviewer の指摘を反映した(5.10 の入口の検証の層(ルーター=形、サービス=値)、更新日・出典)。
    - **変更した節(実装結果の反映)**: 3(`common/` と `base/` の注記)、4.3(`base`)、4.5(サービスの行)、4.8(4)、5.10、6(R5・R8)、7.1・7.3、8.3・8.4・8.6。
- 改訂履歴(v0.1): v0.1 は初版(フェーズ2-3)。C 本文中の「(D)」の注(層、導出の純粋関数、写像表のデータ化、`Ok / Failed` と `unavailable` の組み立て、パッケージ構成、`tests/fakes`・`tests/architecture`)をすべて割り当てた(8.5)。R2(作業記録 0027)の指摘を反映した: 依存ルール(`urllib3.exceptions` の import 範囲、`infrastructure` が `common.http` を import しない、`名前空間.メソッド` の許可リスト、`Depends` も `async def`)、uvicorn の起動引数、部分的な失敗の扱い、EP-13 の期限と放棄、`no-store` の範囲、図の修正、ほか。フェーズ5の統合(2026-11-23): 申し送りへの参照を A 9章の実番号に置き換え、関連文書の表に E・F を足し、8.6 の依頼 8・9 の状態を A の現状(反映済み)に更新し、更新日を統一した。R4 指摘の反映(2026-11-23): 2.1 の図の省略の注記、6章の分類の整理、4.1 の uvicorn 引数の記述を Crawler・Indexer の実物に合わせた限定表現に直し、AAM-P-28(`timeout_graceful_shutdown` と停止の流儀。案)を足し、8.5 の `WEB_DIST_DIR` の行を `/app/web` に直した。 ゲート3の承認(2026-11-23)の反映: 案の区分を承認済みの案(ゲート3。2026-11-23)に更新した(設計の内容は変更なし)。 PR #10 のレビュー指摘への対応(2026-11-23): 一覧の EP の `unavailable` を行単位にした(B 2.2・C 5.8。AAPI-P-42・AAA-P-45)。DTO(4.4)、`unavailable` の組み立て(4.5・4.7)、シナリオ(5.7・5.8)、テスト(7.3)、AAM-P-29 を更新した。 API 基盤の実装(`20261123_implement_api_base`。PR #16)への追従改訂(2026-11-23。タスク `20261123_update_api_design_after_base_impl`。A 9.2.10 の HO-51。v0.2 は作らず本版を直接改訂した): ヘルスチェックを `server/health.py` から独立した機能パッケージ `health/` に移し、`server` を機能パッケージを import しない汎用の口(`create_app(*, routers, mounts, debug_access_log_paths, lifespan)`・`SubAppMount`)に改め、組み立てを `main` に移した(1・2.1・3・4.1・4.2・5.9・6章・7章・AAM-P-2・P-3・P-14・P-17)。**AAM-P-23(承認済みの案。アクセスログは外側がサブアプリ担当のパスを除き、サブアプリ側が出す)の分担を、ユーザー回答(2026-11-23)で逆にして確定した**: 外側の middleware だけが 1 回出し、サブアプリには `log_access=False` で設置する(AAM-K-5 を新設し、AAM-U-2 を確定に移し、AAM-P-23 を改めた)。4.11 に `ApiError`・`error_response` の署名と 422 の項目名整形の置き場を反映し、4.12(基盤の実装状況・admin 実装時に追加するもの・実装上の注意)を新設した。8.1 に確認した事実を追加した。節番号は変えていない。

区分の凡例は A 0章・C 0章と同じ(確定 / 案 / 承認済みの案 / 未決 / 推測 / 導出)。**`-K-` にしたのは、ユーザーの明示回答と、確定として書かれた既承認文書の引用だけ**。B・A・C のゲート1・2で承認済みの案は「承認済みの案」として出典の ID を書いて引用し、本書で新たに決めた判断は、ゲート3(2026-11-23)で承認され、「承認済みの案(ゲート3。2026-11-23)」とした(確定にはしていない。本文中で「案」と書いた判断は、ID の区分欄が正で、承認済みの案(ゲート3)に読み替える)。

ID 体系: `AAM-K-n` / `AAM-P-n` / `AAM-U-n`。既存設計との不整合は `I-n`(本書の予約範囲は I-110〜119。A は I-60〜69、B は I-70〜79、C は I-90〜99、E は I-80〜89 と I-120〜129、F は I-100〜109 と I-130〜139)。A の ID は `BAPI-*`、B は `AAPI-*`、C は `AAA-*`。EP は B の通し番号(`EP-01`〜`EP-15`)、読み取り単位は C の `R-1`〜`R-12`。

関連文書(いずれも `docs/v0.x/` 配下):

| 略称 | 文書 | 本書との関係 |
| --- | --- | --- |
| A | `system-design/api/api-base-design-v0.6.md`(v0.6。作成済み) | 層の共通方針(7章)、技術スタック(3章)、compose への要求(8章) |
| B | `system-design/api/admin/admin-api-v0.6.md`(v0.6。作成済み) | EP・DTO・code・Crawler 写像。`schemas`・`routers`・`crawler_mapping` の正本 |
| C | `system-design/api/admin/admin-api-architecture-v0.6.md`(v0.6。作成済み) | 導出・読み取り単位・Crawler クライアント・死活・設定・並行性・テスト観点。各モジュールの中身の正本 |
| E・F | `system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.6.md`、`ui-admin-frontend-module-structure-v0.7.md`(それぞれ v0.6・v0.7。作成済み) | Admin API の呼び手(Web UI)。型生成の入力(`openapi_export.py`。AAM-P-16)で E と合わせる。Web UI の配信は `web`(Nginx)が担い、本書の範囲外 |
| crawler-module-structure | `system-design/crawler/crawler-module-structure-v0.5.md` | 形式・層の考え方・依存ルールの流儀を踏襲(参考) |
| indexer-module-structure | `system-design/indexer/indexer-module-structure-v0.4.md` | 同上 |
| `apps/crawler/`・`apps/indexer/` | 実装 | `pyproject.toml`・`config.py`・`tests/architecture/`・`tests/fakes/` の作り方の参考。コードは変更しない |
| `apps/api/` | 実装(基盤の PR #16 と、admin・`infrastructure` の実装) | 名前・署名・配置は実装が正(4.12(a))。作らなかったもの・形を変えたものは 4.12(b) |

---

## 1. 概要

前提(確定): Admin API は `api` コンテナ内の admin パッケージで、Web UI は `web` コンテナ(Nginx)が `/admin/` を配信し、`/api/` を `api` に中継する。ブラウザから見て同一オリジンになる(AAM-K-1)。Store 層・検索インデックスには書かず(AAM-K-2)、Crawler に送る経路は固定の 6 つだけ(AAM-K-3)。技術スタックは Indexer・Crawler に揃える(AAM-K-4)。

`api` コンテナは、将来 Search API・MCP Server・Admin API を同じプロセスで動かす(A 1章)。本書の範囲は Admin API のコード構成だけで、Web UI の配信は `web`(Nginx)が担う(`api` は静的ファイルを配信しない)。実装済みの範囲は 4.12。

実装は Python 3.12・FastAPI・uvicorn(単一プロセス)。ブロッキングの I/O(OpenSearch・Crawler・プローブ)は、ハンドラ(`async def`)から**区分ごとの上限つきでスレッドに渡す**(C 8.1。AAA-P-33)。コードは Crawler・Indexer に倣って、層(エントリ → `server` → 機能パッケージ → `infrastructure`)と、層の外の `common` に分ける(A 7章。承認済みの案ではなく本書の案で、ゲート3で承認。BAPI-P-18)。

| モジュール | ディレクトリ(`src/loreley_api/` から) | 役割 | 主な入力 | 主な出力 |
| --- | --- | --- | --- | --- |
| エントリ | `main.py`・`config.py` | 環境変数の読み込みと起動時検証、ログ設定、機能(`health`・`admin`)の組み立て(`create_app` の口に渡す)、起動(uvicorn)。クライアントの生成は `build_app`、停止は `build_lifespan`・`close_all`(4.1) | 環境変数 | 起動した `api` プロセス |
| `server` | `server/` | **外側の FastAPI アプリ(汎用の口。機能パッケージを import しない)**: `main` が渡すルーターの取り込み、サブアプリ(Admin API)のマウント、共通のミドルウェア・例外ハンドラの設置(静的配信はしない。Web UI の配信は `web` の Nginx) | HTTP リクエスト | HTTP 応答 |
| `health` | `health/` | 最初の機能パッケージ。`api` 自身のヘルスチェック `GET /healthz`(何も呼ばない) | HTTP リクエスト | `{"status": "ok"}` |
| `admin` | `admin/` | Admin API の本体。FastAPI のサブアプリ(`/api/admin/v1`)。下の 6 つの内部モジュールを持つ | HTTP リクエスト(B の EP-01〜15) | HTTP 応答(B の DTO・エラー) |
| `admin.routers` | `admin/routers/` | EP の受け口。パス・クエリ・本文の検証(B 2.12)と、サービスの呼び出し | HTTP リクエスト | DTO、エラー |
| `admin.schemas` | `admin/schemas/` | B の DTO(リクエスト・応答・エラー応答)の型 | — | pydantic モデル |
| `admin.services` | `admin/services/` | EP ごとのユースケース。読み取り・Crawler 呼び出し・導出を順に組み合わせ、部分失敗を集約する(C 8.6) | 検証済みの入力 | DTO、`AdminApiError` |
| `admin.derivation` | `admin/derivation/` | **純粋関数**による導出(`lock_state`・`stalled`・変換・`cat.*` の正規化など。C 5章・3.4) | 読み取りの結果(素の値)、`now` | 素の値(DTO の元) |
| `admin.crawler_mapping` | `admin/crawler_mapping/` | Crawler の応答・失敗を Admin API のエラーに写す(B 2.6・9.2 の表のデータ化。C 4.4) | Crawler クライアントの返り値 | 成功の本文、`AdminApiError` |
| `admin.failures` | `admin/failures/` | 部分失敗の理由コードと `unavailable` の組み立て(C 5.8・8.6) | `Failed` の結果 | `unavailable` の項目 |
| `admin.base` | `admin/base/` | admin 内の共通の葉: code・理由コードの定数、`AdminApiError`、固定の上限(C 9章) | — | 定数・型 |
| `infrastructure.opensearch` | `infrastructure/opensearch/` | OpenSearch の**読み取り専用**アクセス。許可リストのクライアントのラッパーと、読み取り単位ごとの Reader。`cluster.health` のプローブも持つ。v0.2 で、GET・HEAD だけを中継する別の層(`request_relay.py`。EP-15)も持つ | 読み取りの指示 | `Result`(`Ok` または `Failed`) |
| `infrastructure.crawler_client` | `infrastructure/crawler_client/` | Crawler の 6 API を固定の経路で呼ぶ urllib3 のクライアント(例外分類・`config_invalid` の分解) | 操作の指示 | 型付きの返り値 |
| `infrastructure.probes` | `infrastructure/probes/` | `crawler`・`indexer`・`web`・任意コンポーネントの HTTP の `GET` のプローブ(urllib3。`/healthz`。`web` は `/admin/`) | 確認先の URL(タイムアウトは設定) | `ProbeOutcome` |
| `common` | `common/` | 全層から参照できる共通部品(時計、日時、`Ok / Failed`、`BlockingRunner`、HTTP のエラー形式・ミドルウェア、ログ、URL の検証)。他のモジュールに依存しない葉 | — | 型・関数 |

読み方: 行は層の順(エントリ、`server`、機能パッケージ `health`・`admin`、`infrastructure`、`common`)。**ここに挙げたモジュールはすべて実装済み**(作らなかったものは 4.12(b))。`admin.*` は `admin` の内部で、依存の向きは 6章。ファイル名は目安で、追加・改名に改版は要らない(モジュール境界・入口・依存の変更は要る。Crawler の流儀)。

---

## 2. 構成図

### 2.1 モジュールと依存

責務と依存の向きだけを示す(矢印は「import する」)。処理の順序は 5章。

```mermaid
graph TD
    Browser["ブラウザ(Admin View)"]
    Web["web(Nginx。外部)<br>/admin/ を配信し、/api/ を api へ中継"]
    OS["OpenSearch(外部)"]
    Crawler["Crawler(外部)"]
    Indexer["Indexer・任意コンポーネント(外部)"]

    main["main.py / config.py<br>設定の読み込み・ログ設定・機能の組み立て・起動"]
    server["server<br>外側アプリ(汎用の口): ルーターの取り込み・マウント・共通ハンドラ"]
    health["health(機能パッケージ)<br>GET /healthz"]

    subgraph admin["admin(機能パッケージ。将来 search・mcp が並ぶ)"]
        adminEntry["admin 入口<br>create_admin_app・dependencies"]
        routers["routers"]
        services["services"]
        derivation["derivation<br>純粋関数"]
        cmap["crawler_mapping"]
        failures["failures"]
        schemas["schemas"]
        base["base"]
    end

    subgraph infra["infrastructure"]
        iopen["opensearch<br>許可リストのラッパー・Reader"]
        icrawler["crawler_client"]
        iprobe["probes"]
    end

    common["common(葉)"]

    Browser --> Web
    Web --> server
    main --> server
    main --> health
    main --> adminEntry
    main --> infra
    adminEntry --> routers
    adminEntry --> services
    routers --> services
    routers --> schemas
    services --> derivation
    services --> cmap
    services --> failures
    services --> schemas
    services --> iopen
    services --> icrawler
    services --> iprobe
    cmap --> icrawler
    derivation --> base
    failures --> base
    schemas --> base
    iopen --> OS
    icrawler --> Crawler
    iprobe --> Indexer
    iprobe --> Crawler
    iprobe --> Web
```

- `server` は機能パッケージを import しない汎用の口で、`health` も `admin` も知らない(R3)。`main` が `create_health_router()` と `create_admin_app(...)` を作り、`create_app(routers=[create_health_router(), …], mounts=[SubAppMount("/api/admin/v1", admin_app)], debug_access_log_paths={HEALTH_PATH}, lifespan=…)` に渡して組み立てる。`main` は機能パッケージの入口と `infrastructure` の生成関数を呼ぶ(図の `main --> server`・`main --> health`・`main --> adminEntry`・`main --> infra`)。いずれも実装済み(4.12)。
- 図の矢印のうち `admin` から `infrastructure` への線は、**インターフェース(Protocol)と結果の型だけ**を import する(クライアントの生成は、`main` が各 `infrastructure` モジュールの生成関数を呼んで行う。6章 R6)。`common` への依存は全モジュールにあり、図では省略した。同様に、admin 内の葉 `base`・`config` への辺と、`adminEntry` から `schemas`・`base` への辺も省略した(依存の正は 6章の R4 と 7章の許可表)。
- `iopen` は `cluster.health` のプローブも持つ(`opensearchpy` を import してよい場所が OpenSearch アクセスの層に限られるため。A 3章。AAM-P-12)。例外の分類のために `urllib3.exceptions` の型も import する(`failure.py`・`health_probe.py` だけ。R5)。
- `iprobe` は `crawler`・`indexer` の `GET /healthz` に加え、`web` の `GET {WEB_URL}/admin/` も確認する(C 6.3)。`web` も他と同じ HTTP の確認で、`probe` の枠(2.2)で並行に実行する。`web` は外部のコンテナで、図の `Browser --> Web --> server` は HTTP の経路(import ではない)。
- `iopen` の EP-15 の中継の層(`request_relay.py`。v0.2)は、`opensearchpy` を使わず `urllib3` の本体を直接使う(R5 のファイル単位の許可。AAM-P-31)。`admin` から見ると Protocol の 1 つで、図の線は変えない。

### 2.2 実行の単位

状態をプロセス内に持たない(最終取得成功日時はクライアントが持つ。AAPI-P-8)ので、バックグラウンドのスレッドやタスクはない。実行の単位は次の 4 つ(C 8.1。承認済みの案ではなく本書の案で、ゲート3で承認。AAA-P-33)。

| 単位 | 内容 | 上限(仮値) |
| --- | --- | --- |
| イベントループ | すべてのハンドラ(`async def`)。`GET /healthz` はここだけで完結し、スレッドを使わない | — |
| `opensearch` の枠 | OpenSearch の読み取り(`BlockingRunner` の区分。EP-05 の `rerun_of` の事前読み取りを含む。C 8.1)。待つ要求はイベントループの上で待つ | 16 |
| `crawler` の枠 | Crawler への操作 6 API | 4 |
| `probe` の枠 | EP-13 の確認(`crawler`・`indexer`・`opensearch`・`web`・任意 3 つ) | 8 |
| `opensearch_request` の枠 | EP-15 のリクエスト中継(GET・HEAD)だけ(v0.2 で新設。C の AAA-P-50) | 4 |

- 共有する状態は、起動時に作るクライアント(OpenSearch の読み取り用・プローブ用、urllib3 のプール、EP-15 の中継の層)と、`BlockingRunner` の区分ごとの上限だけ(どちらも不変または内部でスレッド安全)。
- 1 つの要求の中では、読み取りを**逐次**に実行する(EP-13 の確認だけが並行。C 6.1)。
- EP-13 の期限を過ぎて放棄された確認のスレッドは、`probe` の枠の上限の外に残りうる(トークンは放棄時に返る。最大約 6 秒。C 6.1。AAM-P-27)。

---

## 3. ディレクトリ構成

```text
apps/api/
├── Dockerfile
├── README.md                   # 起動・設定(環境変数と既定値)・テストの要点(作成済み。C 7章の環境変数を記載済み)
├── pyproject.toml, uv.lock
├── tests/                      # src の構成に合わせる(7章)
└── src/
    └── loreley_api/            # Python パッケージ層
        ├── main.py             # エントリポイント(Composition Root。機能パッケージの組み立てはここだけ)
        ├── config.py           # 環境変数の読み込みと起動時検証
        ├── common/             # 全層から参照できる共通部品。葉
        │   └── http/           # A 5章の共通 HTTP 規約(エラー形式・ミドルウェア・例外ハンドラ・本文の上限)
        ├── server/             # 外側のアプリ(汎用の口。機能パッケージを import しない)
        ├── health/             # ヘルスチェック(最初の機能パッケージ。GET /healthz)
        ├── admin/              # Admin API(機能パッケージ)。将来 search/・mcp/ が並ぶ
        │   ├── base/           # code・理由コード・AdminApiError・固定の上限
        │   ├── schemas/        # B の DTO
        │   ├── routers/        # EP の受け口
        │   ├── services/       # ユースケース
        │   ├── derivation/     # 純粋関数
        │   ├── crawler_mapping/# Crawler の応答 → Admin API のエラー
        │   └── failures/       # 理由コード・unavailable の組み立て
        └── infrastructure/     # 外部システムへのアクセス(OpenSearch・Crawler・プローブ)
            ├── opensearch/     # 許可リストのクライアント・Reader・cluster.health のプローブ
            ├── crawler_client/ # Crawler の 6 API
            └── probes/         # HTTP の GET のプローブ(crawler・indexer・web・任意コンポーネント)
```

実際のファイル(目安。責務は 4章。AAM-P-25):

| モジュール | ファイル |
| --- | --- |
| 直下 | `main.py`(`build_app(config)`: 外部に接続せず、クライアントの生成・Reader とサービスの組み立てをして `create_app` に渡す。`main()`: `load_config()`・ログ設定・`build_app`・`uvicorn.run`。クライアントの停止は `build_lifespan`・`close_all`)、`config.py`(`Settings`(C 7章の全環境変数)・`load_settings()`・`ConfigError`・`describe_settings_errors`。起動時検証と各モジュールの設定への詰め替え: `ApiConfig`・`build_config`・`load_config()`) |
| `common/` | **実装済み**: `logging_setup.py`(`configure_logging`・制限対象のロガー `RESTRICTED_LOGGER_NAMES`。`uvicorn.access`・`opensearch`・`opensearchpy`・`opensearchpy.trace`・`opensearchpy.helpers`・`urllib3` の 6 つ)、`http/`: `__init__.py`(`install_common_http`)、`errors.py`(A 5.2 のエラー本文・`ApiError` 基底・`error_response`・想定外の例外のログ用の診断)、`handlers.py`(例外ハンドラの設置。422・`HTTPException`・未定義のパス・405・`ApiError`。422 の項目名整形を含む)、`middleware.py`(アクセスログ・`Cache-Control: no-store`・想定外の例外の吸収。`no-store` は `/api/` の応答にだけ付ける。AAM-P-26)、`body.py`(本文の読み取りと 1 MiB の上限。切断の扱いは 4.12(c))。そのほか: `clock.py`(`Clock`・`SystemClock`)、`timestamps.py`(日時の読み取りと UTC ミリ秒の整形。C 5.0)、`results.py`(`Ok`・`Failed`)、`concurrency.py`(`BlockingRunner`)、`urls.py`(URL の検証。C 7.3)、`probe_outcome.py`(`ProbeOutcome`)。**EP-15 で追加・実装済み**(v0.2): `request_path.py`(`is_relayable_path`。EP-15 の `path` の条件。入口の検証と中継の層の両方が使う純粋な関数。実装で確定) |
| `server/` | `app.py`(`create_app`・`SubAppMount`。実装済み)。静的配信のファイルは作らない(Web UI の配信は `web` の Nginx。4.12(b)) |
| `health/` | `__init__.py`(`create_health_router`・`HEALTH_PATH`)、`router.py`(`GET /healthz`)。実装済み |
| `admin/` 直下 | `app.py`(`create_admin_app`)、`dependencies.py`(`AdminDependencies` と組み立て関数)、`settings.py`(Admin API 固有の設定型)、`openapi_export.py`(OpenAPI JSON の書き出し) |
| `admin/base/` | `constants.py`(固定の上限と既定。C 9章)、`codes.py`(B 2.3 の code・`reason` 値・`unavailable` の理由コード・`lock_state`・`state` の値)、`errors.py`(`AdminApiError` と code ごとの生成関数) |
| `admin/schemas/` | `common.py`(`SourceSettings`・`JobBrief`・`JobAccepted`・`ExistingJob`・ページ付き応答・`Unavailable`(最上位と行の `unavailable` の型。キーは項目のパス、値は理由コード))、`sources.py`(`SourceListItem` を含む)・`jobs.py`(`JobListItem` を含む)・`documents.py`(各タブの行)・`opensearch.py`・`dashboard.py`・`meta.py`(EP ごとのリクエスト・応答)、`errors.py`(OpenAPI 用のエラー応答)、`request_bodies.py`(リクエスト本文の OpenAPI 上の宣言(`requestBody` とスキーマ)。本文は `routers/request_input.py` で読み、FastAPI が依存関係の中の本文を OpenAPI に出さないため。A 5.4) |
| `admin/routers/` | `sources.py`(EP-01〜05)、`crawl_operations.py`(EP-06〜08)、`jobs.py`(EP-09・10)、`documents.py`(EP-11)、`opensearch.py`(EP-12・15)、`dashboard.py`(EP-13)、`meta.py`(EP-14)、`request_input.py`(パスの ID・クエリ・本文の検証。B 2.12。EP-05 の任意クエリ `rerun_of` の `read_rerun_of` を含む。依存関係はすべて `async def`) |
| `admin/services/` | `source_catalog.py`(EP-01・02)、`source_commands.py`(EP-03〜05。EP-05 は `rerun_of` を指定したときだけ、Crawler の前に状態を検証する。5.11)、`crawl_commands.py`(EP-06〜08)、`job_queries.py`(EP-09・10)、`document_review.py`(EP-11)、`cluster_overview.py`(EP-12)、`opensearch_request.py`(EP-15。入口の検証の後、中継の層を呼び、`RelayUnavailableError`(通信の失敗)を 503 `unavailable` に写す。ガード違反の専用例外 `RelayGuardViolationError` は変換せず、ミドルウェアが 500 `internal_error` にする。実装で確定。C の AAA-U-14)、`dashboard.py`(EP-13)、`meta.py`(EP-14)、`lock_view.py`(ロック文書 → ジョブ記録 → `lock_state` の読み取りの共通手順。EP-02 と 409 の付随情報で共有)、`stalled_check.py`(`stalled` の確認読みの共通手順。C 5.2)、`crawler_relay.py`(EP-03〜08 の Crawler 中継の共通手順。`crawler` の枠で 1 回送り、`crawler_mapping` で写し、409 `lock_held`・`lock_in_use` のときだけ `lock_view` で `lock_state` を読む。502・503・504 の理由を固定語彙でログに残す。C 4.2・4.6)、`crawler_responses.py`(Crawler の成功の本文を DTO にする(EP-03〜08)。読めない・足りない項目があれば `None` で、呼び出し側が 502 にする)、`job_brief.py`(`JobBrief` の項目の組み立て。EP-01・02・09・10 で共有) |
| `admin/derivation/` | `values.py`(読めない値の扱い。C 5.0)、`lock_state.py`(C 5.1)、`stalled.py`(`stalled`・`cancellable`。C 5.2)、`rerun.py`(`latest_for_source`・`rerunnable`・`rerun_blocked_reason`・`cancel_after_finish_notice`。C 5.3)、`job_view.py`(`JobBrief` の元・`registration`・`warnings`。C 5.4)、`deletion_view.py`(`deletion.*`。C 5.4)、`source_summary.py`(R-3 の結果から `last_crawl`・`last_completed_at`・`delete_job`。C 5.5)、`settings_view.py`(`SourceSettings` の元と `malformed`。C 5.8)、`units.py`(TTL・しきい値の十進数変換。C 5.7)、`cluster_view.py`(`cat.*` の正規化・補完・並び・切り詰め。C 3.4)、`delete_rerun.py`(`is_rerunnable_delete_job`。EP-05 の `rerun_of` が成り立つ削除ジョブか。C 5.11)、`document_view.py`(EP-11 の各タブの行の元。C 3.3 の R-10・5.0) |
| `admin/crawler_mapping/` | `table.py`(B 9.2 の写像表のデータ)、`translate.py`(表の適用・400 の項目の分岐・`existing_job` の取り込み・EP-07 の 404。C 4.4) |
| `admin/failures/` | `reasons.py`(`Failed` → 理由コード。`timeout` 優先。C 5.8)、`unavailable.py`(`unavailable` の組み立て 1 か所。単一応答の最上位(正式なパスのキー)と、一覧の行(相対パスのキー)の 2 つの関数を区別する。C 5.8・8.6。AAM-P-29) |
| `infrastructure/opensearch/` | `ports.py`(Reader・プローブ・EP-15 の中継の層の Protocol と結果の型)、`readonly_client.py`(**許可リストのクライアントのラッパー**)、`connection.py`(読み取り用・プローブ用クライアントの生成。C 3.7)、`config.py`(接続設定)、`queries.py`(R-1〜R-12 のクエリ本文の組み立て。純粋)、`failure.py`(例外・部分的な失敗の応答 → 失敗の種別。`ConnectionError.info` を `urllib3.exceptions` の型で判定する。C 3.2・5.8・6.2)、`sources_reader.py`、`jobs_reader.py`、`deletions_reader.py`、`search_index_reader.py`、`counts_reader.py`(`msearch` による件数)、`cluster_reader.py`、`health_probe.py`(`cluster.health`)、`request_relay.py`(**EP-15 の中継の層**。GET・HEAD だけを urllib3 で送る。v0.2。4.8)、`reading.py`(Reader が共有する読み取りの手順。`mget`(`fetch_documents`)と検索(`search_page`)で、`readonly_client`・`responses`・`failure` をつなぐ)、`responses.py`(応答の検証と素の値への変換。`timed_out`・`_shards.failed`・`mget` の文書ごとの `error` を部分的な失敗として扱う。C 3.2。AAA-P-39) |
| `infrastructure/crawler_client/` | `client.py`(インターフェースと返り値の型)、`http_client.py`(urllib3 の実装)、`routes.py`(固定 6 経路とエンコード。C 4.8)、`classification.py`(例外の分類。C 4.3)、`payloads.py`(リクエスト本文の組み立て)、`parsing.py`(応答の解釈・上限・期待のステータス)、`config_invalid.py`(`message` の分解。C 4.5)、`config.py` |
| `infrastructure/probes/` | `http_probe.py`(HTTP の `GET`(`crawler`・`indexer` は `/healthz`、`web` は `/admin/`、任意コンポーネントは設定された URL)・リダイレクト非追従・本文を読まない)、`classification.py`(urllib3 の例外 → `state`・`reason`。C 6.2)、`config.py`、`ports.py`(`HttpHealthCheck` の Protocol。`admin` が import するのはこれと `ProbeOutcome` だけ。R6) |

- パッケージ層・`main.py`・`config.py` は Crawler・Indexer と同じ作り(A 7章)。`apps/api/`(AAM-P-1)は基盤(PR #16)・admin・`infrastructure` とも実装済み。本書はコードを作らない。依存パッケージは AAM-P-22(`fastapi>=0.143.2`・`uvicorn`・`pydantic`・`pydantic-settings`・`opensearch-py`・`urllib3`・`anyio`。dev は `httpx2`・`pytest`・`ruff`)で、`pyproject.toml` にはこの 7 つがすべてある(`fastapi>=0.143.2,<1`)。一覧のほかに、`CRON_TIMEZONE` の検証用の `tzdata` と、dev の `certifi` がある。
- `search`・`mcp` を足すときは、`main` が作って `create_app` の `routers`・`mounts` に渡すだけでよい(`server` は機能パッケージを import しない。AAM-P-17・6章 R3)。
- `README.md`(`apps/api/README.md`。作成済み)は、起動・環境変数・テストの要点を持つ(Crawler の `README.md` の位置づけ)。C 7.2 の環境変数の一覧と既定値(`WEB_URL` を含み、`WEB_DIST_DIR` はない)を 5 章に記載済み。

---

## 4. モジュール詳細

各節に、責務・入口(公開する型・関数)・依存先・C と B の対応を書く。依存の許可は 6章の表が正本。

### 4.1 エントリ(`main.py`・`config.py`。AAM-P-14・P-15)

- **`config.py`**: `pydantic-settings` の `Settings`(`env_prefix="LORELEY_API_"`。C 7.1)。入口は `load_settings()`・`Settings`・`ConfigError`。違反は値を出さない `ConfigError`(環境変数名(フィールド名)と検証の種別だけ。`describe_settings_errors`。C 7.3)で、`main.py` は捕捉せず異常終了させる。`Settings` は C 7.1 の環境変数をすべて持つ(`HOST`(既定 `127.0.0.1`)・`PORT`(既定 8080。1〜65535)・`LOG_LEVEL`(既定 `INFO`。小文字も可)に加え、OpenSearch・Crawler・Indexer・`web` への接続、`ADMITTING_LOCK_GRACE_SECONDS`、`OPENAPI_ENABLED` ほか)。`WEB_URL` は必須で、`http` だけ・パスなし(`WEB_DIST_DIR` は作らなかった。4.12(b))。起動時検証(C 7.3。URL(`CRAWLER_URL`・`INDEXER_URL`・`WEB_URL` は `http` だけ)・IANA 名・範囲・索引名の重複)の後、検証済みの値を、各モジュールが定義する**自前の設定 dataclass**(`infrastructure/opensearch/config.py`・`crawler_client/config.py`・`probes/config.py`・`admin/settings.py`)に詰めて `ApiConfig` にする(AAM-P-14。入口は `load_config()`。詰め替えは `build_config`)。**各モジュールは `config.py` に依存せず**、値は `main.py` が渡す(Crawler・Indexer の流儀)。`config.py` が import するのは設定型を持つモジュールの入口だけ(内部には触れない)。`server` は設定の dataclass を持たない(`create_app` は引数で受ける)。URL の検証関数は `common/urls.py`(純粋)。
- **`main.py`**(Composition Root): 機能パッケージを生成・組み立てるのは `main.py` だけ(`server` は知らない。R3。`config.py` は、設定型を持つモジュールの入口だけを参照する。R12)。起動順は次のとおり(C 7.3・8.4)。手順 1〜6 はすべて実装済みで、3・4 と `create_admin_app` は `build_app(config)` の中にある。
  1. `load_config()`(内部で `load_settings()` を呼び、検証して `ApiConfig` にする。失敗なら終了)
  2. ログの設定: `configure_logging(level=…)`(ルートロガーのハンドラを置き換え、`uvicorn.access`・`opensearch`・`opensearchpy`・`opensearchpy.trace`・`opensearchpy.helpers`・`urllib3` の 6 つを ERROR 以上に。C 8.5)
  3. 各 `infrastructure` モジュールの生成関数を呼んで、クライアントを生成(**接続はしない**): OpenSearch の読み取り用・プローブ用、urllib3 のプール(Crawler 用・プローブ用)、EP-15 の中継の層(`OpenSearchRequestRelay(config, *, ca_certs=resolve_ca_certs(config))`。自前の urllib3 のプールを持つ。v0.2。実装で確定)
  4. Reader・Crawler クライアント・プローブ・`BlockingRunner`・`Clock` の組み立てと、`AdminDependencies`(`admin/dependencies.py` の組み立て関数)
  5. `build_app(config)`: `create_app(routers=[create_health_router()], mounts=[SubAppMount(ADMIN_API_PREFIX, create_admin_app(deps, openapi_enabled=…))], debug_access_log_paths={HEALTH_PATH}, lifespan=build_lifespan(closers))`(外側のアプリ。`ADMIN_API_PREFIX` は `/api/admin/v1`。`/healthz` は数秒おきに呼ばれるので、アクセスログを DEBUG にする)。静的配信はしない(Web UI の配信は `web` の Nginx。4.12(b))
  6. `uvicorn.run(app, host=…, port=…, log_config=None, access_log=False)`(ワーカー数は指定しない=単一プロセス。ホスト・ポートは設定)。ログの設定は 2 に任せ(`log_config=None`)、uvicorn のアクセスログは ID を含むパスを出すので無効にする(自前のアクセスログは `common/http/middleware.py`)。この 2 引数は Crawler・Indexer と同じ(A 5.5・C 8.5。AAM-P-15)。Crawler は加えて `lifespan="off"` と `timeout_graceful_shutdown` を指定するが、Indexer は指定しない(実物の `main.py` で確認)。本書は Indexer と同じ lifespan 方式とし、`timeout_graceful_shutdown` を指定するかは案(AAM-P-28)で、実装は指定していない(`main.py`)
- 停止: 外側のアプリの lifespan(`main.py` が `create_app(lifespan=…)` に渡す)の終了で、クライアントとプールを閉じる(1 つの `close()` の失敗が他を止めない。この閉じ方の流儀は Crawler の `close_clients` に倣うが、閉じる契機は Indexer と同じ lifespan の終了。AAM-P-28)。**マウントしたサブアプリ(`admin`)自身の lifespan は実行されない**(4.12(c))ので、閉じる処理は外側の lifespan に置く。`main.py` は `lifespan=build_lifespan(closers)` を渡し、終了時に `close_all` が各 `close()` を呼ぶ。
- OpenSearch・Crawler・Indexer・`web` が落ちていても起動する(C 8.4。組み立てで外部に接続しないことは `tests/test_main.py` で確かめている)。起動時の回復・整合性検査にあたる処理はない(Admin API は状態を持たない)。
- 生のクライアント(`OpenSearch`・`PoolManager`)は、各 `infrastructure` モジュールの生成関数(`connection.py`・`request_relay.py`・`http_client.py`・`http_probe.py`)が作る。`main.py` はそれらを呼んで Reader・クライアントに注入し、**`opensearchpy`・`urllib3` を自分では import しない**(6章 R5・R6)。`admin` は生成しない。

### 4.2 `server`・`health`(AAM-P-3・P-23。AAM-K-5)

- **`server` の責務**: 外側の `FastAPI`(`openapi_url`・`docs_url`・`redoc_url` を `None`、`redirect_slashes=False`。A 2.2・5.1・5.4)を作る**汎用の口**。機能パッケージ(`health`・`admin`)を import せず、`main` が渡したものを載せる。(1) `routers`: 外側に直接載せるルーター(`/healthz` など。`app.include_router`)、(2) `mounts`: サブアプリのマウント(Admin API は `/api/admin/v1`。BAPI-P-9)、(3) `common/http` の例外ハンドラ・middleware の設置(未定義のパスは JSON の 404。A 5.2)。**Web UI の静的配信はしない**: `/admin/` の配信と SPA のフォールバックは `web` コンテナの Nginx が担い、`api` は `app.frontend()` も使わない(A 9.4 の G4-1。BAPI-P-2。4.12(b))。`Cache-Control: no-store` は `/api/` の応答にだけ付け、`/healthz` を含むそれ以外には付けない(A 5.1。AAM-P-26。判定は `root_path` を除いた、アプリから見たパスで、サブアプリの処理の前に行う)。想定外の例外は 500 に変換して再送出しない(uvicorn のトレースバックのログを避ける。C 8.5)。
- **入口**: `create_app(*, routers=(), mounts=(), debug_access_log_paths=(), lifespan=None) -> FastAPI`、`SubAppMount(prefix, app)`(frozen dataclass。`prefix` は `/api/admin/v1` のように先頭が `/`・末尾は `/` なし)。`lifespan` は機能が持つ資源の開始・終了のために `main` が渡す。`debug_access_log_paths` はアクセスログを DEBUG にするルートのテンプレート(`HEALTH_PATH`)。`create_app` は各マウントについて、`mount.app.router.redirect_slashes` を `False` にし(副作用。サブアプリが既定でも末尾スラッシュをリダイレクトしない。A 5.1)、`install_common_http(mount.app, log_access=False)` を設置してからマウントし、最後に外側へ `install_common_http(app, debug_access_log_paths=…)` を設置する。
- **依存**: `common` だけ(`fastapi`・`starlette` は使ってよい)。機能パッケージを import しない(R3)。
- **`health` の責務**: 最初の機能パッケージ。`GET /healthz`(`async def`。何も呼ばず、`{"status": "ok"}`。A 6章。BAPI-P-13)。入口は `create_health_router() -> APIRouter` と `HEALTH_PATH`(`"/healthz"`)で、`main` が `create_app(routers=…)` に渡す。依存の許可は `common` だけ(現状の import は `fastapi` だけ)で、`server` を import しない。
- **CORS のミドルウェアを入れない**(同一オリジン。BAPI-K-2。6章 R10)。
- **ログと例外ハンドラ**(AAM-K-5。AAM-P-23): サブアプリは自分の例外ハンドラと最外殻の Starlette を持つので、外側の設置は届かない。そのため `create_app` がサブアプリにも `install_common_http(app, log_access=False)` を設置し、例外の吸収・統一エラー形式を担当させる。**`/api/` の `no-store` は外側の middleware が付ける**(サブアプリ側の middleware が判定に使うパスは、マウントの接頭辞を除いた `/items` などで `/api/` で始まらないため、サブアプリ側では付かない。2026-11-23 に実機で確認)。**アクセスログは外側の middleware だけが、サブアプリの処理が終わった後に 1 回出す**(メソッド・テンプレート・ステータス・所要時間)。サブアプリ側(admin の factory)では `install_common_http` を呼ばない(二重になる)。
  - テンプレートは、`scope["root_path"]` から `scope["app_root_path"]` を除いた部分(マウントの接頭辞)と `scope["route"].path` で組み立てる(`app_root_path` が `scope` にないときは `route.path`)。ルートに当たらなかったとき、または `route` が `methods` を持たない(Starlette の `Mount` など。接頭辞だけが当たり、終点のテンプレートを作れず、接頭辞が二重になる)ときは `-`(パスを出さない)。
  - **Starlette の実装挙動に依存する**: 外側の middleware がサブアプリの処理後に、同じ `scope` に入った `route`・`root_path` を読める。FastAPI 0.165.0・Starlette 1.10.0 で確認し、`tests/server/test_mounts.py` が固定している(更新時はこのテストで検知する)。サブアプリ内の `Mount` 配下と、外側アプリの `root_path`(プロキシ配下)はテストで固定済み。**サブアプリの中にサブアプリをマウントする入れ子は未検証**。`FastAPI(root_path=…)` をサブアプリに設定すると壊れうる(推測。実装タスクのレビューの指摘で、実験もテストもしていない。未検証。BAPI-U-2)。外側の 404 とサブアプリの 404 は同じ形(テストで固定)。
- **C との対応**: A 2.2・5.5・6章(C には規定なし。`api` 自身の `/healthz` は C 8.1 で「スレッドを使わない」)。

### 4.3 `admin/routers`(AAM-P-4・P-7)

- **責務**: EP の受け口。パスの ID・クエリ・本文の検証(B 2.12。未知のクエリ・未知の項目は 400。本文が空なら `Content-Type` を問わず `{}` として扱う。`page × items_per_page ≤ 10,000`)と、サービスの呼び出し、DTO の返却。**業務判断をしない**(導出・読み取り・写像は `services` 以降)。すべてのルート関数と依存関係(`Depends`)は `async def`(6章 R9)。
- **入口**: `create_admin_router(*, source_catalog, source_commands, crawl_commands, document_review, job_queries, cluster_overview, opensearch_request, dashboard, meta) -> APIRouter`(ファイルごとのルーターを束ねる。**`AdminDependencies` ではなく個別のサービスを受ける**: `routers` は `admin` 直下の `dependencies.py` を import できず(R4)、受けると admin → routers → admin の循環になるため。`admin/app.py` の `create_admin_app` が `deps` からサービスを取り出して渡す。実装で確定。4.12(b))。ルート関数は `<service>.<method>(...)` を `await` して返すだけにする。`operationId` は関数名で安定させ、エラー応答の共通スキーマを各操作に宣言する(A 5.4)。タグは B の領域に合わせる(`sources`・`jobs`・`documents`・`opensearch`・`dashboard`・`meta`。EP-06・08 は `sources`、EP-07 は `jobs`。B の「クロール操作」は領域の見出しで、タグにしない。AAM-P-4。A 5.4 の 6 タグに従う)。
- **EP との対応**:

  | ファイル | EP | サービス |
  | --- | --- | --- |
  | `sources.py` | EP-01〜05(EP-05 は任意クエリ `rerun_of` を受け、`rerun_of` 以外の未知のクエリは 400。v0.4) | `source_catalog`(EP-01・02)、`source_commands`(EP-03〜05) |
  | `crawl_operations.py` | EP-06〜08 | `crawl_commands` |
  | `jobs.py` | EP-09・10 | `job_queries` |
  | `documents.py` | EP-11 | `document_review` |
  | `opensearch.py` | EP-12・15 | `cluster_overview`(EP-12)、`opensearch_request`(EP-15) |
  | `dashboard.py` | EP-13 | `dashboard` |
  | `meta.py` | EP-14 | `meta` |

- **依存**: `services`・`schemas`・`base`・`common`。`infrastructure`・`derivation` を import しない。
- **`request_input.py`**: `source_id`(`^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$`)・`job_id`(空でなく 256 バイト以内・制御文字なし)・EP-05 の任意クエリ `rerun_of`(`read_rerun_of`。`job_id` と同じ規則。空文字列も 400 `invalid_request` の `format`。v0.4)・ページング(`page`・`items_per_page`・`sort`・窓)・本文の規約を、FastAPI の依存関係(`Depends`)として持つ。**依存関係はすべて `async def`** で書く(同期関数の依存関係は共通のスレッドプールで動き、C 8.1 の区分別の上限を迂回して枯渇の原因になるため。R9)。違反は `common/http` の形(A 5.2。`details.errors` の `field`・`reason`)の 400。FastAPI の標準の検証エラー(422)の変換(`pydantic` の `type` → `reason` の対応表)は `common/http/handlers.py`(AAM-U-3)。

### 4.4 `admin/schemas`(AAM-P-7)

- **責務**: B の DTO を型にする。正本は B で、本書は項目を複製しない。リクエストの本文は **strict**(型の変換をしない。未知の項目は 400。A 5.1・B 2.12)。応答は、項目を省略せず値がないときは `null`(A 5.1)。`unavailable` は常に存在するオブジェクトで、**単一の応答は最上位、一覧の EP(EP-01・09・11)は各行(`SourceListItem`・`JobListItem`・EP-11 の各タブの行)が持ち、最上位は行に属さない項目だけ**(B 2.2。AAPI-P-42。AAM-P-29)。`JobBrief` 自体は `unavailable` を持たない(`JobListItem` = `JobBrief` + `unavailable`。EP-01 の入れ子の `last_crawl`・`delete_job` では外側の行が持つ)。
- **ファイル**: 3 章の表のとおり。共通の部品(`SourceSettings`・`JobBrief`・`JobAccepted`・`ExistingJob`)は `common.py`(B 2.11)。
- **依存**: `base`(固定の上限・値の列挙)・`common`。`derivation` は `schemas` に依存しない(導出は素の値を返し、`services` が DTO に詰める。6章 R7)。
- **DTO の `null` を許す範囲**: Crawler・Indexer が書いた値が読めないときは項目を `null` にする(C 5.0。AAA-P-25)。B 2.11・EP-10 が `null` を許す型を定めた: `JobBrief` の `status`・`job_type`・`trigger`・`queued_at`(`status=null` なら `stalled=false`・`cancellable=false`)、EP-10 の `registration` の件数・`partial`・`phase`。`job_id`・`source_id` は `null` 不可。`schemas` はこれに従う。

### 4.5 `admin/services`(AAM-P-4・P-5)

- **責務**: EP ごとのユースケース。次を順に行う(C 8.6): (1) 主たる読み取りを先に実行(失敗なら `AdminApiError.unavailable`)、(2) 付随する読み取りを独立に実行(結果は `Ok`・`Failed`)、(3) `derivation` の純粋関数で導出、(4) DTO を組み立て、`Failed` の項目を `null` にして `unavailable`(`failures`)を載せる。単一の応答は最上位、一覧は**行ごとに失敗を帰属**させて各行の `unavailable` に載せる(読み取りの結果を行の ID で持ち、失敗した行だけにキーを付ける。1 回の読み取りの失敗は全行。C 5.8・8.6。AAM-P-29)。
- **実行モデル**: サービスのメソッドは `async def`。ブロッキングの呼び出し(Reader・Crawler クライアント・プローブ)は、**1 呼び出しごとに** `await runner.run("<区分>", fn, *args)` で渡す(区分は `opensearch`・`crawler`・`probe`・`opensearch_request`(EP-15 専用)。C 8.1)。1 つのユースケースが複数の区分をまたいでよい(例: EP-06 の `crawler` の呼び出しの後、409 の付随情報の読み取りを `opensearch` で行う)。サービスは `anyio` を直接使わず、並行が要る箇所(EP-13)は `runner.run_all(...)`(`common/concurrency.py`)を使う。
- **現在時刻**: 1 回のリクエストの先頭で `now = clock.now()` を取り、導出すべてに渡す(C 5.0)。
- **入口と対応**:

  | サービス | メソッド(目安) | EP | 主な読み取り単位・呼び出し | 主な導出 |
  | --- | --- | --- | --- | --- |
  | `source_catalog` | `list_sources`、`get_source` | EP-01・02 | R-1、R-2、R-3、R-4・R-5(`lock_view`・`stalled_check`)、R-9(件数) | `source_summary`・`stalled`・`lock_state`・`settings_view`・`units` |
  | `source_commands` | `register`、`update`、`start_delete`(EP-05。`source_id` と任意の `rerun_of` を受ける) | EP-03・04・05 | Crawler 3 経路。EP-05 の 409 で `lock_view`。**EP-05 は `rerun_of` を指定したときだけ、Crawler の前に R-2(`status` だけ)・R-3(最新の `source_delete`)**(v0.4。5.11) | `units`、`crawler_mapping`。**`rerun_of` 指定時は `delete_rerun`・`rerun.source_condition_of`・`job_view.read_job_brief`(最新の削除ジョブの ID と `status`。読めない値は `None`)** |
  | `crawl_commands` | `start_crawl`、`cancel`、`release_lock` | EP-06・07・08 | Crawler 3 経路。409 で `lock_view` | `crawler_mapping`(EP-07 の 404 写像) |
  | `job_queries` | `list_jobs`、`get_job` | EP-09・10 | R-6、R-4・R-5、R-5(EP-10)、R-7、R-2(状態)、R-8 | `stalled`・`rerun`・`job_view`・`deletion_view` |
  | `document_review` | `list_documents` | EP-11 | R-2(存在確認)、R-10、R-9、R-11 | `existence`(`job_view` の一部) |
  | `cluster_overview` | `get_cluster` | EP-12 | R-12 | `cluster_view` |
  | `opensearch_request` | `send`(目安) | EP-15 | 中継の層(`get`・`head`。`opensearch_request` の枠。読み取り単位ではない) | — |
  | `dashboard` | `check_components` | EP-13 | プローブ(`probe` の枠。`web` も `{WEB_URL}/admin/` への HTTP の確認) | `ProbeOutcome` の組み立て(固定の順・8 件) |
  | `meta` | `get_meta` | EP-14 | なし(設定だけ) | — |

- **共通の手順**: `lock_view`(ロック文書 → `lock.job_id` のジョブ記録 → `lock_state`。C 5.1。ロックから始める)と `stalled_check`(`running` 行のロック不一致の確認読み。C 5.2)は、複数のサービスで共有する手順なので独立のファイルにする(AAM-P-24)。**409 の付随情報**(C 4.6)は、`lock_view` を呼び、失敗しても `lock_state=unknown` にするだけでステータス・`existing_job` を変えない。
- **依存**: `derivation`・`crawler_mapping`・`failures`・`schemas`・`base`・`infrastructure`(Protocol と結果の型だけ)・`common`。`routers` を import しない。`source_commands` は、EP-05 の `rerun_of` の検証のために `SourcesReader`・`JobsReader`・`BlockingRunner` を受ける(`dependencies.py` が渡す。v0.4)。

### 4.6 `admin/derivation`(純粋関数。AAM-P-6)

- **責務**: 読み取りの結果(素の値)と `now` から、B の応答項目の元になる値を導出する(C 5章・3.4)。**I/O・時計・pydantic・`infrastructure` に依存せず**、入力は `Mapping`・`datetime` などの素の値、出力は素の値(`dataclass`・`Enum` 文字列)。単体テストを表と固定時刻だけで書ける。
- **ファイルと C の対応**:

  | ファイル | 導出 | C | B の応答項目 |
  | --- | --- | --- | --- |
  | `values.py` | 日時・整数・文字列・真偽値の読み方(読めなければ `None`) | 5.0 | — |
  | `lock_state.py` | `lock_state` の 10 行の判定、`lock.job`・`lock.acquired_at` | 5.1 | `lock.*`(EP-02)、`details.lock_state` |
  | `stalled.py` | `stalled`・`cancellable`(ロックと一致の判定。確認読みが要るかの判定) | 5.2 | `stalled`・`cancellable`・`lease_expires_at` |
  | `rerun.py` | `latest_for_source`・`rerunnable`・`rerun_blocked_reason`(`source_missing` を含む。AAPI-P-41)・`cancel_after_finish_notice` | 5.3 | EP-10 |
  | `job_view.py` | `JobBrief` の元、`registration`(`phase`)、`warnings`、`failure_detail` | 5.4 | `JobBrief`・`registration`・`warnings` |
  | `deletion_view.py` | `deletion.summary`・`confirmation`・`current`・`current_state`・`fetched_at`・`settings` | 5.4・5.7 | `deletion.*` |
  | `source_summary.py` | R-3 の結果から `last_crawl`・`last_completed_at`・`delete_job` | 5.5 | EP-01・02 |
  | `settings_view.py` | `SourceSettings` の元と `malformed` の判定 | 5.8・5.7 | `SourceSettings`(EP-02) |
  | `units.py` | `percent_to_ratio`・`ratio_to_percent`・TTL の変換と範囲 | 5.7 | `ttl_*`・`ratio_threshold_percent` |
  | `delete_rerun.py` | `is_rerunnable_delete_job`(EP-05 の `rerun_of`: 最新の削除ジョブの ID が一致し、保存上 `failed` のときだけ真)。`rerun.py` の `decide_rerun`(EP-10 の `rerunnable`)とは別で、そちらは変えない | 5.11 | — (409 `delete_rerun_not_allowed` の判定。応答の項目はない) |
  | `document_view.py` | EP-11 の各タブの行の元(`read_skipped`・`read_extract_failed`・`read_oversize`・`read_summary_pending`。読めない値は `None`) | 3.3 の R-10・5.0 | EP-11 の各タブの行 |
  | `cluster_view.py` | `cat.*` の文字列 → 整数・`null`、`prirep`・`state` の正規化、`relocating` の `node`、インデックスの補完・並び・切り詰め、形の異常の検出 | 3.4 | EP-12 |

  `existence`(C 5.6)は、ID の集合の照合だけなので `job_view.py` の関数にする(別ファイルにしない)。
- **依存**: `base`(定数・値の列挙)・`common`(日時の読み取り)だけ。

### 4.7 `admin/crawler_mapping`・`admin/failures`・`admin/base`(AAM-P-11)

- **`crawler_mapping`**: Crawler クライアントの返り値(`CrawlerSucceeded`・`CrawlerRejected`・`CrawlerTransportFailed`・`CrawlerContractViolation`。4.9)を、Admin API の成功の本文・`AdminApiError` に写す。
  - `table.py`: B 9.2 の API ごとの写像表を**データ**として持つ(`(API, ステータス, code, 項目) → Admin のエラー`)。API ごとの分岐を `if` で書かない(C 4.4)。B の表と 1 対 1 にして、表を B と並べて保守する。
  - `translate.py`: 表の適用。未知の組み合わせは 502 `crawler_error`。400 `invalid_request` の項目の分岐(写せる項目だけを Admin の名前で 400、それ以外だけなら 502)、`existing_job` の取り込み(`job_id`・`job_type`・`status`・`trigger`・`lease_expires_at` を型を確かめて)、`config_invalid`(分解結果の受け渡し)、**EP-07 の `job_id` 起因の 400・404 `not_found` を 404 `job_not_found` に写す**(AAPI-P-39)、`CrawlerTransportFailed` の 503 `crawler_unreachable`・504 `crawler_response_lost`(`outcome_unknown=true`)。
  - 依存: `base`・`infrastructure.crawler_client`(返り値の型)・`common`。
- **`failures`**: `reasons.py` は `Failed`(失敗の種別 `timeout` または `unavailable`、対象 `store` または `search_index`)から B の理由コード(`timeout`・`store_unavailable`・`search_index_unavailable`)を返す(**`timeout` 優先**。C 5.8)。`unavailable.py` は、理由コードから `unavailable` を組み立てる 1 か所で、**2 つの関数を区別する**(AAM-P-29): (a) 単一の応答の最上位用(キーは応答の項目の正式なパス。例 `index.document_count`、`deletion.current`)、(b) 一覧の行用(キーは行の中の相対パス。例 `last_crawl.stalled`・`document_count`・`existence`。失敗した行の ID ごとに組み立て、失敗がなければ `{}`)。一覧の最上位用には、行に属さない項目(EP-11 の `tab_counts.<タブ>`・`document_count`)だけを渡す。`items[].…` 形式のキーは作らない(C 5.8)。
- **`base`**: `codes.py`(B 2.3 の code・`reason` の値・理由コード・`lock_state`・`state` の値の定数)、`errors.py`(`AdminApiError(code, status, retryable, details)`。`common.http.errors.ApiError` の子。code ごとの生成関数)、`constants.py`(窓 10,000・`items_per_page` の選択肢・X1 の 100・O1 の 1,000・`loreley-sources` の 10,000・EP-15 のメソッド `OPENSEARCH_REQUEST_METHODS`。C 9章。**環境変数にしない**固定の上限。EP-15 の応答本文の上限 `RELAY_RESPONSE_MAX_BYTES`(1 MiB)は、中継の層だけが使うため `request_relay.py` に置く(実装で確定))。`base` は `common` にだけ依存する admin 内の葉。
- **Admin API 自身が返す code**(409 `delete_rerun_not_allowed`。v0.4): Crawler の応答ではないので `crawler_mapping` を通らず、サービス(`source_commands`)が `errors.py` の生成関数 `delete_rerun_not_allowed()` で直接返す(`retryable=false`・`details` なし。5.11)。

### 4.8 `infrastructure/opensearch`(AAM-P-8・P-9)

- **責務**: OpenSearch の**読み取りだけ**。構成は次の 3 層と、別経路の 1 ファイル(4。v0.2)。
  1. **`readonly_client.py`(許可リストのラッパー)**: 生の `opensearchpy.OpenSearch` を包み、公開メソッドを `search`・`msearch`・`mget`・`cluster_health`・`cat_indices`・`cat_shards`・`cat_nodes` の 7 つに固定する(C 2.3。AAA-P-1)。生のクライアントの呼び先は、最後の属性名だけでなく**名前空間つき**の `search`・`msearch`・`mget`・`cluster.health`・`cat.indices`・`cat.shards`・`cat.nodes` で数える。引数は明示のものだけを受け、`**kwargs`・`**params` を素通ししない(AAM-P-8)。書き込み・索引管理・`refresh`・`scroll`・PIT・スクリプトに当たるメソッドを**持たない**。生のクライアントを返すメソッドもない。
  2. **Reader**(読み取り単位ごと): クエリ本文は `queries.py`(純粋。C 3.3 の R-n の形)で組み立て、`readonly_client` を呼び、応答を素の値に戻す。**各メソッドは `Ok(値)` または `Failed(種別, 対象)` を返し、例外を呼び出し側へ漏らさない**(例外の分類は `failure.py`。C 5.8・6.2。AAM-P-9)。Reader は応答を使う前に、**部分的な失敗**(`mget` の `docs[i].error`・`found` が真偽値でない文書、`search`・`msearch` の `timed_out=true`・`_shards.failed>0`・形の異常)も `Failed` にする(C 3.2。AAA-P-39)。`mget` を使う Reader(`get_locks`・`get_jobs`・`get`・`get_result`)は、文書ごとに `Ok`(文書または「なし」)か `Failed` を返す(他の文書の結果は使える)。
  3. **`connection.py`**: 読み取り用・プローブ用クライアントの生成(C 3.7。`max_retries`・`retry_on_timeout=False`・`retry_on_status`・`pool_maxsize`・認証・TLS)。`main.py` だけが呼ぶ。
  4. **`request_relay.py`(EP-15 の中継の層。AAM-P-30。v0.2)**: 1〜3 とは別の経路で、**opensearch-py を使わず `urllib3` を直接使う**(理由と送信の指定は C 3.8)。`OpenSearchRequestRelay` を持つ。公開メソッドは `get(path, body)`・`head(path)`・`close()` だけで、メソッド・URL・ヘッダーを公開の引数で受けない。送信は private の `_send_once(method, …)` の 1 か所だけで、先頭で、`method` が `"GET"`・`"HEAD"` 以外、または `path` が「`/` で始まり、`//` で始まらず、制御文字(U+0000〜U+001F・U+007F)を含まない」条件に反するなら、送らず**専用の例外**にする(`@host`・`//host` 形式で連結後の authority が変わらないための二重の検査。入口の検証と同じ条件。C 2.3 (6)・3.8)。ガード違反は呼び出しの不具合なので、サービスは 503 に写さず 500 `internal_error` にする(実装で確定: 専用の例外 `RelayGuardViolationError`(`reason` は `method`・`path`)をミドルウェアが 500 にする。C の AAA-U-14)。条件の関数は `common/request_path.py` の `is_relayable_path` で、入口(サービス)と共有する。`get`・`head` が `_send_once` にリテラルを渡して呼ぶ。応答は上限(1 MiB。定数 `RELAY_RESPONSE_MAX_BYTES` は `request_relay.py`)+ 1 バイトまで読んで切る(切って読み止めたとき・読み取りに失敗したとき・HEAD は、`response.close()` してから `release_conn()` する。実装で確定。urllib3 2.8.0 で確認。C の AAA-U-15)。コンストラクタは `(config, *, ca_certs)`(`ca_certs` は `main` が `resolve_ca_certs` で決めて渡す。中継の層は `opensearchpy` を import しない)。送り先は設定の URL を `urlsplit` した `スキーム://ホスト` + パス部分 + `path`(クエリ・フラグメントは使わない)。読み取りのタイムアウトは 1 回の読み取りごとで、応答全体の期限は設けない(要否は C の AAA-U-7 で確認)。失敗は例外で返し(`Ok / Failed` を使わない。通信の例外は中継の層が `RelayUnavailableError` に包み、サービスが 503 に写す。ガード違反の専用例外は 500。実装で確定。C の AAA-U-14)、ログは固定の操作名・メソッド・ステータス・例外クラス名と、成功時の DEBUG の `truncated` の真偽、ガード違反時の `reason` だけ(R11)。`close()` は停止時に `main` が呼ぶ。Protocol は `ports.py` に置く。`readonly_client.py`・Reader・`queries.py` を使わず、7 つの許可リストの外にある(許可リストは変えない)。
- **Reader の入口(`ports.py` の Protocol)と読み取り単位**:

  | Reader | メソッド(目安) | 読み取り単位 | 備考 |
  | --- | --- | --- | --- |
  | `SourcesReader` | `list_all()`、`get(source_id, fields)` | R-1、R-2 | R-1 は上限 10,000 を超えたら `Failed`。`connector_config` を除く |
  | `JobsReader` | `latest_by_source(source_ids)`、`get_locks(source_ids)`、`get_jobs(job_ids, fields)`、`list_jobs(query)`、`latest_crawl_id(source_id)`、`list_skipped(...)`・`list_oversize(...)` | R-3、R-4、R-5、R-6、R-7、R-10(`loreley-jobs` 側のタブ) | `mget` は文書ごとに `Ok`・`Failed` を返し(ID をキーにした対応で返す。行への帰属に使う。AAM-P-29)、`record_type` を確かめる(`Failed` は「なし」と読まない)。`list_*` は窓を超えない |
  | `DeletionsReader` | `get_result(job_id)` | R-8 | `record_type=deletion_result` を確かめる |
  | `SearchIndexReader` | `count_by_source(source_ids)`、`list_extract_failed(...)`・`list_summary_pending(...)`、`existing_ids(ids)` | R-9(EP-01 の集計)、R-10(検索インデックス側のタブ)、R-11 | エイリアスだけ。`content`・`summary` を読まない(C 3.6) |
  | `CountsReader` | `tab_counts(source_id, tabs)` | R-9(`msearch`) | サブ要求ごとに `Ok`・`Failed` |
  | `ClusterReader` | `read()` | R-12 | 逐次で最初の失敗で打ち切る。値は文字列のまま返す(正規化は `derivation.cluster_view`) |
  | `OpenSearchHealthProbe` | `check()` | `cluster.health`(プローブ用クライアント) | `ProbeOutcome` を返す(C 6.2 の表) |

- **依存**: `common`(`Ok`・`Failed`・`ProbeOutcome`・日時)と `opensearchpy` だけ。加えて `failure.py`・`health_probe.py` は、OpenSearch の例外の分類のために `urllib3.exceptions` の型を import する(`ConnectionError.info` の型の判定。`PoolManager` などは import しない。R5・AAM-P-12)。**`fastapi`・`starlette` を import せず、`common.http` も import しない**(R5・R12)。他の `infrastructure` に依存しない。`opensearchpy` を import してよい唯一の層(6章 R5)。**`request_relay.py` だけは `opensearchpy` を import せず、`urllib3`(本体)を import してよい**(R5 のファイル単位の許可。AAM-P-31)。
- **`ProbeOutcome` の置き場**: `infrastructure.opensearch` と `infrastructure.probes` は互いに依存しないため、共有する結果の型は `common/probe_outcome.py` に置く(AAM-P-12)。

### 4.9 `infrastructure/crawler_client`(AAM-P-10)

- **責務**: Crawler の 6 API を**固定の経路**で呼ぶ urllib3 のクライアント(C 4章)。
- **入口(`client.py`)**: 6 つの操作のメソッドだけ(`register_source`・`update_source`・`start_delete_job`・`start_crawl`・`cancel_job`・`release_lock`。EP-03〜08 に 1 対 1)。**任意のパス・メソッドを受け取る汎用の入口を持たない**(C 2.3)。
- **返り値**(型の概形): `CrawlerSucceeded(status, body)`、`CrawlerRejected(status, code, details, config_invalid)`(`config_invalid` は `code=config_invalid` のときだけ、分解結果または `None`)、`CrawlerTransportFailed(phase, reason)`(`phase` は送る前 / 送った後)、`CrawlerContractViolation`(期待以外の 2xx・JSON でない本文・3xx・1 MiB 超。502 の元)。例外を呼び出し側へ漏らさない。
- **実装の内訳**:
  - `routes.py`: 6 経路のパスのテンプレートと、`quote(value, safe="")` の結果の `.` を `%2E` に置換する全文字エンコード(urllib3 がドットセグメントを除去するため。C 4.8)。**パスのリテラルを持つ唯一のファイル**(6章 R8)。
  - `http_client.py`: `PoolManager`、`Timeout(connect, read)`、`retries=False`、`redirect=False`、接続を使い回さない(`Connection: close`)、1 回だけ送る(C 4.1・4.2)。
  - `classification.py`: urllib3 の例外の分類(狭いほうから `NameResolutionError` → `NewConnectionError` → `ConnectTimeoutError` → `SSLError` → `ReadTimeoutError` → `ProtocolError` ほか。C 4.3)。
  - `parsing.py`: 成功のステータスの検査(API ごとの期待)、`error.code`・`details` の取り出し、本文 1 MiB の上限。
  - `config_invalid.py`: `message` の分解(`partition` + `fullmatch`・512 文字。C 4.5)。Crawler の `message` の形式への依存を、この層に閉じる(C 1章の原則 7)。
- **依存**: `common` と `urllib3`(`urllib3` を import してよい 2 層のうちの 1 つ。ほかに `urllib3.exceptions` の型だけ `infrastructure.opensearch` の 2 ファイルが import する。6章 R5)。`fastapi` を import しない。
- **テスト用の偽物**: `tests/fakes/` のローカル HTTP スタブ(7章)。

### 4.10 `infrastructure/probes`(AAM-P-12)

- **責務**: `crawler`・`indexer`・`web`・任意コンポーネントの HTTP の `GET`(`crawler`・`indexer` は `/healthz`、`web` は `/admin/`。C 6.1〜6.3)。`web` のファイルは確認しない(`WEB_DIST_DIR` は作らなかった。4.12(b))。
- **入口**: `HttpHealthProbe.check(url) -> ProbeOutcome`(`preload_content=False`・リダイレクト非追従・2xx だけで判定・本文を読まない。タイムアウトは生成時の `HttpProbeConfig` から `Timeout(total=…)` にする(実装で確定。4.12(b))。例外の分類は `classification.py`。Protocol は `ports.py` の `HttpHealthCheck`。AAM-P-27)。`web` も `crawler` と同じ `HttpHealthProbe` で確認し、`services.dashboard` が `probe` の枠(`BlockingRunner`)に渡す(R9 の例外はない。C 6.3)。`{WEB_URL}/admin/` は末尾の `/` が必須: `/admin`(スラッシュなし)は Nginx が 301 を返し、リダイレクトに従わないので常に `unexpected_status` になる(`dashboard.py` のコメント)。
- **確認先の URL**: 呼び出し側(`services.dashboard`)が、設定(環境変数)から得た値だけを渡す(リクエストから受け取らない。C 6.4)。プローブは**メソッド `GET` だけ**で、パスは `/healthz`(`crawler`・`indexer`)、`/admin/`(`web`)、または設定された完全な URL(任意コンポーネント)。
- **`opensearch` のプローブはここに置かない**(`opensearchpy` を import できないため。`infrastructure/opensearch/health_probe.py`。4.8)。`api` の確認は `services.dashboard` が常に `normal` として組み立てる。
- **依存**: `common` と `urllib3`。

### 4.11 `common`(AAM-P-13)

- **責務**: 全層から参照できる共通部品。**他のモジュールに依存しない葉**。複数のモジュールが共有する部品に限る。**すべて実装済み**: `logging_setup.py`・`http/`(`__init__.py`・`errors.py`・`handlers.py`・`middleware.py`・`body.py`)・`clock.py`・`timestamps.py`・`results.py`・`concurrency.py`・`urls.py`・`probe_outcome.py`(EP-15 の `request_path.py` は 3 章。4.12(a))。
  - `clock.py`: `Clock`(`now()`)・`SystemClock`。テストは固定時計を使う。
  - `timestamps.py`: 日時の読み取り(オフセット必須・UTC にして範囲外は読めない。C 5.0)と、UTC ミリ秒の整形。
  - `results.py`: `Ok[T]`・`Failed`(種別 `timeout` / `unavailable`・対象 `store` / `search_index`・ログ用の例外クラス名)。C 8.6 の結果型。
  - `concurrency.py`: `BlockingRunner`(区分ごとの `anyio.CapacityLimiter`。`run(category, fn, *args)` で `to_thread.run_sync(..., limiter=...)`、`run_all(category, calls, deadline)` で並行実行と全体の期限。期限を超えた呼び出しは結果なし(呼び出し側が `timeout` にする)。**期限を過ぎた呼び出しは `abandon_on_cancel=True` で放棄して戻る**(anyio 4.16.0 の既定 `False` では、キャンセルがスレッドの終了まで効かず、期限で応答できないため。放棄時にトークンは返るので、スレッドは枠の上限の外に残りうる。スレッドは中断できず、自身のタイムアウトまで走る。EP-13 は 30 秒間隔なので無害。C 6.1。AAM-P-27)。`run`(通常の呼び出し)は既定の `False`。API の細部は AAM-U-8)。**`anyio` を直接 import してよい唯一の場所**。
  - `urls.py`: URL の検証(scheme・ホスト・ユーザー情報なし・フラグメントなし。許可する scheme(`CRAWLER_URL`・`INDEXER_URL` は `http` だけ)とパスの規則は呼び出し側。C 7.3)。
  - `logging_setup.py`: `configure_logging(*, level, stream=None)`。ルートロガーのハンドラを置き換え(二重に出力しない)、水準を設定し、制限対象のロガー(`RESTRICTED_LOGGER_NAMES`)を ERROR 以上にする。対象は `uvicorn.access`・`opensearch`・`opensearchpy`・`opensearchpy.trace`・`opensearchpy.helpers`・`urllib3` の 6 つ(C 8.5)。ログに出してよい項目(例外のクラス名・送出元の位置だけ)の整形は `http/errors.py`。
  - `probe_outcome.py`: `ProbeOutcome(state, reason)`。
  - `http/`: A 5章の共通 HTTP 規約。入口は `install_common_http(app, *, debug_access_log_paths=(), log_access=True)`(例外ハンドラと middleware の設置。外側とサブアプリの両方に設置し、アクセスログは外側だけ。4.2)。`fastapi`・`starlette` に依存してよい(`infrastructure` は不可)。
    - `errors.py`: A 5.2 のエラー本文。`ApiError(status_code, code, message, *, retryable=False, details=None)`(`retryable`・`details` はキーワード専用。機能パッケージが統一エラー形式にしたい失敗を表す基底)、`error_response(status_code, code, message, *, retryable=False, details=None, headers=None)`(`headers` は 405 の `Allow` を残すため)、想定外の例外のログ用の診断(クラス名と最内フレームの送出元の位置だけ)。
    - `handlers.py`: `ApiError`・422(`RequestValidationError`)・`HTTPException`(未定義のパスは 404 `not_found`、405 は `method_not_allowed` で `Allow` を残す)を A 5.2 の形に変換する。422 は 400 `invalid_request` にし(本文が JSON として読めないときは `details` なし)、`pydantic` の `type` → `reason`(`required`・`unknown_field`・`type`・`range`・`unsupported`・`format`)を対応づける(AAM-U-3)。**422 の項目名の整形(孤立サロゲートの置換・制御文字のエスケープ・100 文字への切り詰め。Crawler の `display_text.py` 相当)は `handlers.py` 内に小さく実装した**(`common/` に独立の部品は作っていない)。本文の上限は `body.py`。
    - `middleware.py`: アクセスログ(メソッド・ルートのテンプレート・ステータス・所要時間(ミリ秒)だけ。A 5.5)・`Cache-Control: no-store`(`/api/` の応答にだけ。AAM-P-26)。**想定外の例外もここで捕捉**して 500 `internal_error` にし(クラス名・位置だけをログ)、**再送出しない**: Starlette の `Exception` ハンドラは応答の後に例外を再送出し、uvicorn が例外のメッセージを含むトレースバックを出すため。Crawler の `api/middleware.py` と同じ。保証の範囲は 4.12(c)。
    - `body.py`: 本文の読み取りと 1 MiB の上限(A 5.1。`MAX_REQUEST_BODY_BYTES`。超過は 400 `invalid_request`・`details` なし)。読み取りの途中でクライアントが切断したとき(`ClientDisconnect`)は、WARNING を 1 行だけ出して 400 `invalid_request` にする(4.12(c))。
- **依存**: なし(標準ライブラリ・`anyio`・`fastapi`・`starlette`・`pydantic` のみ)。

### 4.12 実装状況・作らなかったもの・実装上の注意(HO-51)

本書は実装(`apps/api`)に追従した構成を示す。ここに (a) 実装済みの範囲、(b) 作らなかったもの・形を変えたもの、(c) 実装上の注意を分けて書く。API 基盤は `20261123_implement_api_base`(PR #16)で、admin・`infrastructure` ほかはその後の実装で作った。v0.2 までは (b) を「admin 実装時に追加するもの」としていたが、実装済みになったので (a) に移し、実装しなかったものだけを (b) に残した。(a) のうち基盤の名前・署名・配置は 2026-11-23 に実装・テストを読んで確認した(FastAPI 0.165.0・Starlette 1.10.0。`uv run pytest` は 310 passed。当時の記録で、v0.3 では再実行していない)。v0.3(2026-12-05)では、(a) に挙げたファイル・関数・設定の実在を `ls`・`grep` で確かめた(テストの実行は含まない)。

**(a) 実装済み**

| 範囲 | 内容 |
| --- | --- |
| `main` | `build_app(config)`(外部に接続せず、クライアントの生成から `create_app(routers=[create_health_router()], mounts=[SubAppMount(ADMIN_API_PREFIX, create_admin_app(…))], debug_access_log_paths={HEALTH_PATH}, lifespan=build_lifespan(closers))` までを組み立てる)、`build_lifespan`・`close_all`、`main()`(`load_config()` → `configure_logging` → `build_app(config)` → `uvicorn.run(log_config=None, access_log=False)`。`timeout_graceful_shutdown` は指定しない(AAM-P-28)。4.1) |
| `config` | `Settings`(C 7章の全環境変数。`WEB_URL` は必須・`http` だけ)・`load_settings()`・`ConfigError`・`describe_settings_errors`、`ApiConfig`・`build_config`・`load_config()`(4.1) |
| `server` | `create_app(*, routers, mounts, debug_access_log_paths, lifespan)`・`SubAppMount(prefix, app)`(4.2) |
| `health` | `create_health_router()`・`HEALTH_PATH`(4.2) |
| `common` | `logging_setup.py`(`configure_logging`。制限対象は 6 つ)、`http/`(`install_common_http`・`ApiError`・`error_response`・例外ハンドラ・middleware・`body.py`)、`clock.py`・`timestamps.py`・`results.py`・`concurrency.py`(`BlockingRunner`)・`urls.py`・`probe_outcome.py`・`request_path.py`(3章・4.11) |
| `admin` | 直下の `app.py`(`create_admin_app(deps, *, openapi_enabled=False)`・`ADMIN_API_PREFIX`)・`dependencies.py`(`build_admin_dependencies`・`AdminDependencies`)・`settings.py`・`openapi_export.py`、`base/`・`schemas/`・`routers/`・`services/`・`derivation/`・`crawler_mapping/`・`failures/`(EP-01〜15。3章・4.3〜4.7) |
| `infrastructure` | `opensearch/`(許可リストのラッパー・Reader・`connection.py`・`health_probe.py`・EP-15 の `request_relay.py` ほか。4.8)、`crawler_client/`(4.9)、`probes/`(`http_probe.py`・`classification.py`・`config.py`・`ports.py`。`crawler`・`indexer`・`web`・任意コンポーネントの HTTP の `GET`。4.10) |
| 入力・エラーの規約 | 422 の `reason` の `exclusive` と Admin 固有の値 `config_invalid` は `admin/base/codes.py` の `Reason` にある(`common/http/handlers.py` の対応表には足さない。AAM-U-3)。パス・クエリ・本文の検証は `admin/routers/request_input.py` と `common/http/body.py`(項目ごとの実装までは本書の改訂では確認していない) |
| 設定・OpenAPI | C 7章の環境変数(`WEB_URL` を含み、`WEB_DIST_DIR` はない)と起動時検証、`OPENAPI_ENABLED`(`config.py`)、OpenAPI JSON の書き出し(`admin/openapi_export.py`。`python -m loreley_api.admin.openapi_export <出力パス>`。AAM-P-16) |
| ロガーの制限 | `RESTRICTED_LOGGER_NAMES` は `uvicorn.access`・`opensearch`・`opensearchpy`・`opensearchpy.trace`・`opensearchpy.helpers`・`urllib3` の 6 つ |
| 依存パッケージ | `opensearch-py`・`urllib3`・`anyio` ほか(`pyproject.toml`。3章・AAM-P-22) |
| `tests/` | `architecture/`(`dependency_rules.py`・`test_dependency_rules.py`・`test_http_rules.py`・`test_read_only_rules.py`・`test_derivation_purity_rules.py`)、`fakes/`、`contract/`、`common/`、`infrastructure/`(`opensearch`・`crawler_client`・`probes`)、`admin/`(`derivation`・`crawler_mapping`・`failures`・`services`・`routers` ほか)、`health/`、`server/`(`test_app.py`・`test_mounts.py`・`test_admin_openapi.py`・`test_blocking_isolation.py`・`dummy_features.py`)、`test_config.py`、`test_main.py`、`conftest.py`・`log_records.py`(共有の補助) |
| 自動の検査 | R1〜R3・R12 の import(許可表は `FEATURE_PACKAGES`(`health`・`admin`)から作る)、R4(`admin` の内部の一方向)・R6(`infrastructure` どうしの非依存)、R5 の外部ライブラリの所有者(`opensearchpy`・`urllib3`(`request_relay.py` はファイル単位の許可)・`urllib3.exceptions`・`anyio` に所有者を割り当て済み。所有者がないのは `requests`・`httpx`・`httpx2`・`aiohttp` だけ)、R7(`derivation` の純粋性)、R8(`test_read_only_rules.py`)、R9 のルート関数と `Depends` の関数の `async def` とプローブの `.check(...)` の直接呼び出しの禁止(例外なし。`DIRECT_CHECK_RECEIVERS` は空)、R10(`FastAPI(...)` の既定値の明示)、R11 のログ呼び出しの AST(`tests/common/test_logging_calls.py`。`extra`・`stack_info`・`exc_info` の指定と `.exception(...)` を禁止。対象メソッドは `debug`・`info`・`warning`・`warn`・`error`・`critical`・`fatal`・`exception`・`log`) |
| そのほか | `Dockerfile`・`README.md`(起動・環境変数・テスト)・`pyproject.toml`・`uv.lock` |

**(b) 作らなかったもの・形を変えたもの**(実装した結果、v0.2 までの記述と異なる点。いずれも実装で確定した事実で、ユーザーの確認ではない)

| 項目 | 内容 | 理由・参照 |
| --- | --- | --- |
| 静的配信 | `server/static_web.py`(`/admin/` の配信と SPA フォールバック)と、`app.frontend()` による配信は作らない。`api` は静的ファイルを配信しない | Web UI は `web`(Nginx)が配信する(A 9.4 の G4-1。HO-59・HO-65)。BAPI-U-1(`app.frontend()` の細部)は消滅(後継は Nginx 設定の確認。HO-58)。4.2 |
| `web` のファイル確認 | `infrastructure/probes/web_dist.py`・`WebDistProbe`・R9 の「`services.dashboard` が直接呼ぶ」例外は作らない。`web` は `HttpHealthProbe` で `{WEB_URL}/admin/` を `probe` の枠で並行に確認する(2xx で `normal`) | G4-4・HO-55。C 6.3。4.10・R9 |
| `WEB_DIST_DIR` | 環境変数 `WEB_DIST_DIR`(既定 `/app/web`。AAA-P-43)は作らない。`WEB_URL`(必須。`http` だけ・パスなし)に置き換えた | C 7.2(AAA-P-43 は C v0.5 で廃止)。4.1 |
| `create_admin_router` の形 | v0.2 まで: `create_admin_router(deps)`。実装: `AdminDependencies` ではなく、個別のサービスを受ける | R4 の循環の回避(`routers` は `admin/dependencies.py` を import できない)。4.3 |
| `HttpHealthProbe.check` の署名 | v0.2 まで: `check(url, timeout)`。実装: `check(url)`。タイムアウトは生成時の `HttpProbeConfig` で渡す | 4.10 |

**(c) 実装上の注意**(出典は A 9.2.10 の HO-51 の内訳と、実装・テスト)

- **サブアプリの lifespan は実行されない**: マウントしたサブアプリ自身の `lifespan` は Starlette では実行されない(`tests/server/test_mounts.py` で固定)。クライアントを閉じる処理は `create_app(lifespan=…)` に渡す(4.1)。
- **OpenAPI の生成元**: 外側の `app.openapi()` にサブアプリのスキーマは集約されない。Admin API の OpenAPI は `create_admin_app(...).openapi()` で生成する(型生成の入力。BAPI-P-9・BAPI-P-10。実装済み: `admin/openapi_export.py`)。外側のアプリは `openapi_url=None` のため、実行時に公開する場合はサブアプリ(`create_admin_app`)側の設定で行う(`OPENAPI_ENABLED`)。
- **サブアプリを素の `FastAPI(...)` で作ると `/openapi.json` が既定で公開される**: `docs_url`・`redoc_url`・`openapi_url` を明示する(A 5.4)。`tests/architecture/test_http_rules.py` が、すべての `FastAPI(...)` に `docs_url=None`・`redoc_url=None`・`redirect_slashes=False` と `openapi_url`(値は問わない)の明示を強制する(R10)。なお `create_app` は、サブアプリの作り方に関わらず `redirect_slashes` を `False` にする(4.2)。
- **OpenAPI の 422**: FastAPI は検証のある操作の OpenAPI に 422 の応答を既定で足す。基盤は `RequestValidationError` を 400 `invalid_request` に変えるので、Admin API の OpenAPI を生成するときは、400 の共通エラースキーマを宣言し、422 の宣言を除く(A 5.4。実際の応答と仕様を一致させる)。実装済み: `admin/app.py` の `_adjust_openapi` が 422 の宣言とスキーマを除く(テスト: `tests/admin/test_openapi.py`)。
- **想定外の例外を 500 にして再送出しない保証(A 5.5)の範囲**: レスポンスの開始前(ハンドラの中)に起きた例外だけ。`StreamingResponse` の本文の生成中や `BackgroundTask` の中の例外は、middleware(`BaseHTTPMiddleware`)が `call_next` の後で起きるため捕捉できず、送信を始めた応答は 500 に差し替えられない(uvicorn がメッセージを含むトレースバックを出しうる)。Admin API・基盤は JSON の応答だけを返す前提で、これらを使い始めるときは、純粋な ASGI middleware への置き換えなどを再検討する。
- **`ClientDisconnect`**(本文を読む POST・PUT で、クライアントが切断したとき): 実装済み。`common/http/body.py` の `read_limited_body` が `ClientDisconnect` を捕捉し、WARNING を 1 行(固定の文。値や例外の内容を含まない)出して 400 `invalid_request` にする。アクセスログは 400 になる。切断はサーバーの異常ではなく、想定外の例外のままにすると本物の異常と見分けがつかなくなるため(`body.py` の説明による)。テスト: `tests/common/http/test_body.py`。
- **孤立サロゲートを含む JSON のキー**: pydantic が `loc=("body",)` の `format` にする(項目名の置換までの端から端の確認は `body` の `format` まで。置換自体は `handlers.py` の単体テストで確認)。
- **ロガー制限の対象と外部ライブラリの所有者**: opensearch・urllib3 などのロガーの制限(`RESTRICTED_LOGGER_NAMES` の 6 つ)と、R5 の外部ライブラリの所有者は、ライブラリの導入時に足し、実装済み((a) の「ロガーの制限」「自動の検査」)。

---

## 5. 主要シナリオ別の呼び出しの流れ

読み方: 矢印は呼び出し。`->>` は応答を待つ呼び出し。ブロッキングの呼び出しは `runner`(`BlockingRunner`。区分は括弧)を経由するが、図が長くなるため省略する箇所がある。`router` は `admin/routers`、`service` は該当の `admin/services`。手順の中身(順序・条件・失敗の扱い)は C・B が正本で、図は「どのモジュールが呼ぶか」だけを示す。

EP とシナリオの対応:

| EP | シナリオ | EP | シナリオ |
| --- | --- | --- | --- |
| EP-01 | 5.8 | EP-08 | 5.1(差分) |
| EP-02 | 5.8(差分) | EP-09 | 5.8(差分) |
| EP-03 | 5.4(差分) | EP-10 | 5.3 |
| EP-04 | 5.4 | EP-11 | 5.7 |
| EP-05 | 5.1(差分)・5.11(`rerun_of`) | EP-12 | 5.6 |
| EP-06 | 5.1 | EP-13 | 5.5 |
| EP-07 | 5.2 | EP-14 | 5.5(設定だけ) |
| — | — | EP-15 | 5.10 |

### 5.1 クロールの起動と 409(EP-06。EP-05・08 は差分)

```mermaid
sequenceDiagram
    participant UI as Admin View
    participant router as routers/crawl_operations
    participant svc as services/crawl_commands
    participant client as crawler_client
    participant map as crawler_mapping
    participant lock as services/lock_view
    participant os as opensearch(Reader)

    UI->>router: POST /sources/{id}/crawl-jobs
    router->>router: ID・本文の検証(B 2.12)
    router->>svc: start_crawl(source_id, force_delete, rewrite_mode)
    svc->>client: start_crawl(crawler の枠。1 回だけ送る)
    alt 202
        client-->>svc: CrawlerSucceeded
        svc-->>router: JobAccepted
        router-->>UI: 202
    else 409 lock_held
        client-->>svc: CrawlerRejected(lock_held, existing_job)
        svc->>lock: lock_state を読む(opensearch の枠)
        lock->>os: get_locks → get_jobs(ロックから始める)
        os-->>lock: Ok または Failed
        lock-->>svc: lock_state(失敗は unknown)
        svc->>map: translate(rejected, lock_state, 要求した指定)
        map-->>svc: AdminApiError(409 lock_held, details)
        svc-->>router: 例外
        router-->>UI: 409(common/http が A 5.2 の形に)
    else 接続前の失敗・応答喪失
        client-->>svc: CrawlerTransportFailed
        svc->>map: translate
        map-->>svc: 503 crawler_unreachable または 504 crawler_response_lost
    end
```

- **EP-05**(削除ジョブの起動)と **EP-08**(ロック解放)は、呼ぶクライアントのメソッドと 409 の `code`(`lock_held`・`lock_in_use`)が違うだけで、同じ流れ。EP-05 の `lock_held` は `options_applied`・`requested` を付けない(B 2.7)。EP-08 は 404 を返さない(B 4.3)。
- 付随情報の読み取り(`lock_view`)の失敗は 409 のステータスを変えない(C 4.6)。再送しない(C 4.1)。
- EP-05 の `rerun_of`(削除の再実行)を指定したときは、Crawler を呼ぶ前の検証が入る(5.11)。
- 図の `svc` が行う `client` の呼び出し・`map` での写像・`lock` の読み取りは、実装では `services/crawler_relay.py`(EP-03〜08 の共通手順)がまとめて行い、各サービスは `relay.send(...)` を呼ぶ(v0.4。3 章)。図は、どのモジュールが呼ぶかを展開して示したもの。

### 5.2 ジョブの取消(EP-07。`job_id` 起因の 404 写像)

```mermaid
sequenceDiagram
    participant UI as Admin View
    participant router as routers/crawl_operations
    participant svc as services/crawl_commands
    participant client as crawler_client
    participant map as crawler_mapping

    UI->>router: POST /jobs/{job_id}/cancel
    router->>router: job_id の検証(空でない・256 バイト以内・制御文字なし)
    router->>svc: cancel(job_id)
    svc->>client: cancel_job(job_id)(routes.py が全文字をエンコードして 1 回送る)
    alt 200 または 202
        client-->>svc: CrawlerSucceeded
        svc-->>UI: 200 または 202(同じ本文)
    else 404 job_not_found・409 job_not_cancellable・409 job_already_finished
        client-->>svc: CrawlerRejected
        svc->>map: translate(同名で写す。409 の status を写す)
    else 400 invalid_request(job_id)・404 not_found
        client-->>svc: CrawlerRejected
        svc->>map: translate(EP-07 だけ 404 job_not_found に写す。AAPI-P-39)
    end
```

- `source_id` を使う EP では、同じ 400・404 `not_found` は 502 `crawler_error`(B 2.6)。表の差は `crawler_mapping/table.py` の EP 別の行で表す。
- 409 `job_already_finished` は成功に変換せず返す(AAPI-P-21)。

### 5.3 ジョブ詳細と `stalled` の確認読み(EP-10)

```mermaid
sequenceDiagram
    participant UI as Admin View
    participant router as routers/jobs
    participant svc as services/job_queries
    participant jobs as JobsReader
    participant chk as services/stalled_check
    participant d as derivation
    participant others as SourcesReader・DeletionsReader

    UI->>router: GET /jobs/{job_id}
    router->>svc: get_job(job_id)
    svc->>jobs: get_jobs([job_id])(mget。主たる読み取り)
    alt 記録なし(record_type が job でない)
        svc-->>UI: 404 job_not_found
    else 読み取りの失敗
        svc-->>UI: 503 unavailable
    else Ok
        opt status が running
            svc->>chk: stalled を判定(ジョブ → ロック → ジョブの順。ロックから始められないため)
            chk->>jobs: get_locks([source_id])
            chk->>d: stalled(行, ロック)
            opt ロックなし・別のジョブ
                chk->>jobs: get_locks → get_jobs(確認読み。ロック → ジョブの順)
            end
        end
        svc->>jobs: latest_crawl_id(source_id)(crawl だけ。付随)
        svc->>others: SourcesReader.get(状態)・DeletionsReader.get_result(queued は読まない)
        svc->>d: rerun・job_view・deletion_view で導出
        svc-->>UI: 200(unavailable に失敗した項目)
    end
```

- 導出の定義は C 5.2〜5.4。付随する読み取りの失敗は該当項目を `null` にして(単一の応答なので最上位の)`unavailable` に載せる(`stalled`・`lease_expires_at`・`latest_for_source`・`rerunnable`・`deletion.current`。C 5.8)。
- `rerun_blocked_reason` は C 5.3 の評価順(データソース設定がないときは `source_missing`。AAPI-P-41)。

### 5.4 設定の更新と `config_invalid`(EP-04。EP-03 は差分)

```mermaid
sequenceDiagram
    participant UI as Admin View
    participant router as routers/sources
    participant svc as services/source_commands
    participant units as derivation/units
    participant client as crawler_client
    participant cfg as crawler_client/config_invalid
    participant map as crawler_mapping

    UI->>router: PUT /sources/{id}
    router->>router: 本文の検証(型・必須・未知の項目。B 2.12・2.4)
    router->>svc: update(source_id, 本文)
    svc->>units: ttl_days or ttl_seconds → 秒、percent → 割合(範囲・桁の検証は Admin API だけ)
    alt 検証に違反
        units-->>svc: 違反(field・reason)
        svc-->>UI: 400 invalid_request(Crawler には送らない)
    else 検証に通る
        svc->>client: update_source(payload)(crawler の枠)
        alt 200
            client-->>svc: CrawlerSucceeded(保存した設定)
            svc->>units: 秒 → ttl_days(割り切れるときだけ)、割合 → percent
            svc-->>UI: 200 SourceSettings
        else 400 config_invalid
            client->>cfg: message を分解(最初の ": "・fullmatch・512 文字)
            cfg-->>client: 分解結果 または None
            client-->>svc: CrawlerRejected(config_invalid, 分解結果)
            svc->>map: translate
            map-->>svc: 400 config_invalid(errors と crawler_message。分解不能は errors が空)
        else 404・409 source_deleting・503・接続前の失敗・応答喪失
            client-->>svc: 各返り値
            svc->>map: translate(B 9.2.5 の表)
        end
    end
```

- **EP-03**(登録)は、呼ぶメソッドが `register_source` で、409 `source_already_exists`(`details.status`)があり、404・409 `source_deleting` がない点だけが違う(B 3.3)。成功は 201 または 200。
- `config_invalid` の分解は Crawler の `message` の形式に依存する。壊れても分解不能(`errors=[]`)に落ちるだけで、操作は止まらない(C 4.5)。

### 5.5 ダッシュボード(EP-13。EP-14 は設定だけ)

```mermaid
sequenceDiagram
    participant UI as Admin View
    participant router as routers/dashboard
    participant svc as services/dashboard
    participant runner as BlockingRunner
    participant http as probes/HttpHealthProbe
    participant ospr as opensearch/HealthProbe

    UI->>router: GET /dashboard
    router->>svc: check_components()
    svc->>runner: run_all(probe の枠, 確認の一覧, 期限 = 確認のタイムアウト + 1 秒)
    par crawler・indexer・web・設定された任意コンポーネント
        runner->>http: check(URL)(GET・非追従・本文を読まない。web は WEB_URL の /admin/)
        http-->>runner: ProbeOutcome
    and opensearch
        runner->>ospr: check()(cluster.health。プローブ用クライアント)
        ospr-->>runner: ProbeOutcome
    end
    runner-->>svc: 完了した結果(期限を過ぎた確認は結果なし)
    svc->>svc: api は normal、未設定の任意は not_configured、結果なしは undetermined(timeout)
    svc-->>UI: 200(固定の順・8 件・checked_at)
```

- 確認先の URL は、設定から得た値だけを渡す(リクエストから受け取らない。C 6.4)。`web` も `crawler` などと同じ `HttpHealthProbe` で `{WEB_URL}/admin/` を確認し(2xx で `normal`。C 6.3)、`probe` の枠を通る(枠を通さない例外はない)。確認ごとのタイムアウトは `HEALTH_PROBE_TIMEOUT_SECONDS`。通常の読み取りの枠(`opensearch`)は使わない(C 6.1)。
- **EP-14** は `services/meta` が設定(`cron_timezone`・`dashboards_url`)を返すだけで、`runner` も Reader も使わない(B 8.2)。

### 5.6 OpenSearch の状態(EP-12)

```mermaid
sequenceDiagram
    participant UI as Admin View
    participant router as routers/opensearch
    participant svc as services/cluster_overview
    participant rd as opensearch/ClusterReader
    participant view as derivation/cluster_view

    UI->>router: GET /opensearch/cluster
    router->>svc: get_cluster()
    svc->>rd: read()(opensearch の枠)
    rd->>rd: cluster.health → cat.indices → cat.shards → cat.nodes(逐次。最初の失敗で打ち切る)
    alt いずれかが Failed
        rd-->>svc: Failed
        svc-->>UI: 503 unavailable(1 カード分を 1 つの取得結果として扱う)
    else 全部 Ok(文字列のまま)
        rd-->>svc: Ok(raw)
        svc->>view: normalize(raw, now)(整数・null への変換、補完、並び、1,000 件で切り詰め)
        alt 形の異常
            view-->>svc: 異常
            svc-->>UI: 503 unavailable(ログにクラス名と理由名だけ)
        else 正常
            view-->>svc: cluster・nodes・indices・shards・truncated・total_indices
            svc-->>UI: 200
        end
    end
```

### 5.7 文書の確認(EP-11。`skipped` タブ)

```mermaid
sequenceDiagram
    participant UI as Admin View
    participant router as routers/documents
    participant svc as services/document_review
    participant src as SourcesReader
    participant jobs as JobsReader
    participant cnt as CountsReader
    participant idx as SearchIndexReader

    UI->>router: GET /sources/{id}/documents?tab=skipped&page=…
    router->>router: tab・page・items_per_page・sort の検証(窓 10,000)
    router->>svc: list_documents(source_id, tab, paging)
    svc->>src: get(source_id, 存在確認)
    alt 設定なし
        svc-->>UI: 404 source_config_not_found
    else 読み取りの失敗
        svc-->>UI: 503 unavailable(主たる読み取り)
    else 存在する
        svc->>jobs: list_skipped(paging)(主たる読み取り。失敗は 503)
        svc->>cnt: tab_counts(他の 3 タブと document_count。サブ要求ごとの失敗)
        svc->>idx: existing_ids(ページ内の document_id。最大 100 件)
        svc->>svc: 要求タブの件数は一覧の total。existence を組み立て。existence の Failed は全行 unknown + 全行の unavailable.existence。tab_counts・document_count の Failed は null + 最上位の unavailable
        svc-->>UI: 200(items(各行に unavailable)・total・tab_counts・document_count・unavailable(行に属さない項目だけ))
    end
```

- `extract_failed`・`summary_pending` タブは、一覧を `SearchIndexReader`(`list_extract_failed`・`list_summary_pending`)から取る。`oversize` は `JobsReader.list_oversize`。`existence` はスキップのタブだけ。
- 1 つのリクエスト内の読み取りは逐次(C 8.1)。

### 5.8 データソース一覧の部分失敗と `stalled` の確認読み(EP-01。EP-02・09・10 は差分)

```mermaid
sequenceDiagram
    participant UI as Admin View
    participant router as routers/sources
    participant svc as services/source_catalog
    participant src as SourcesReader
    participant jobs as JobsReader
    participant idx as SearchIndexReader
    participant chk as services/stalled_check
    participant d as derivation
    participant f as failures

    UI->>router: GET /sources
    router->>svc: list_sources()
    svc->>src: list_all()(主たる読み取り)
    alt Failed(上限超過を含む)
        svc-->>UI: 503 unavailable
    else Ok
        svc->>jobs: latest_by_source(source_ids)(R-3。付随)
        svc->>idx: count_by_source(source_ids)(付随)
        svc->>d: source_summary(R-3 の結果)→ last_crawl・last_completed_at・delete_job
        svc->>chk: running の行の stalled を判定
        chk->>jobs: get_locks(対象ソース)
        chk->>d: stalled(行, ロック)
        opt ロックなし・別ジョブの running 行がある
            chk->>jobs: get_locks → get_jobs(ロック → ジョブの順の確認読み)
            chk->>d: stalled(読み直した行, ロック)
        end
        svc->>f: Failed を行ごとに帰属(R-3・件数は全行、ロックの mget は文書単位)し、各行の unavailable に相対パスのキーと理由コード(timeout 優先)
        svc-->>UI: 200(items(各行に unavailable。成功なら {})・unavailable(常に {}))
    end
```

- **EP-02** は、`SourcesReader.get`(主たる読み取り。設定がなければ 404)、`lock_view`(ロック → ジョブ → `lock_state`。失敗は `lock=null`)、R-3(1 ソース分)、R-9 の件数。保存値は `derivation.settings_view` が `malformed` を判定し、`unavailable.<項目名>=malformed`(C 5.8)。
- **EP-09** は `JobsReader.list_jobs`(主たる読み取り)の後、そのページの `running` 行の `stalled` を `stalled_check` で判定する。ロック文書の `mget` の失敗は、失敗した文書のソースの行の `unavailable.stalled` だけに付け(`mget` 全体の失敗は `running` の全行)、最上位の `unavailable` は常に `{}`。
- **EP-01 の行の `unavailable`** は、5.8 の図の `failures` が組み立てる。未実行の行(`last_crawl=null`・キーなし)と、失敗した行(`last_crawl=null`+キーあり)を区別できる(B 2.2 の例)。
- **EP-10** は 5.3 の流れ(ジョブ → ロック → 確認読みのジョブ。ロックから始められないため。C 5.2)。
- 失敗の理由コードの付け方と、キーと理由の対応は C 5.8。

### 5.9 起動・停止(`main.py`。AAM-P-15)

手順はすべて実装済み(4.12)。図のうち `health` から `server` までの組み立ては `build_app(config)` の中で行い、`main()` は `load_config()`・`configure_logging`・`build_app`・`uvicorn.run` の順に呼ぶ(4.1)。

```mermaid
sequenceDiagram
    participant main as main.py
    participant cfg as config.py
    participant log as common/logging_setup
    participant health as health
    participant infra as infrastructure(生成だけ)
    participant admin as admin(組み立て)
    participant server as server
    participant uv as uvicorn

    main->>cfg: load_config()
    cfg-->>main: ApiConfig(Settings を検証して設定 dataclass に詰めたもの。違反は ConfigError。値を出さず異常終了)
    main->>log: configure_logging(level)(uvicorn.access・opensearch・opensearchpy(.trace・.helpers)・urllib3 の 6 つを ERROR 以上)
    main->>health: create_health_router()
    main->>infra: 各モジュールの生成関数を呼んでクライアント・プールを生成(接続しない)
    main->>admin: build_admin_dependencies(Reader・クライアント・プローブ・Runner・Clock)
    main->>admin: create_admin_app(deps)
    main->>server: create_app(routers=[health], mounts=[SubAppMount(/api/admin/v1, admin_app)], debug_access_log_paths={HEALTH_PATH}, lifespan)
    main->>uv: run(log_config=None, access_log=False。ワーカー数は指定しない)
    Note over uv: 停止: 外側の lifespan の終了でクライアント・プールを閉じる(サブアプリの lifespan は実行されない)
```

- 起動時に外部へ接続しない(C 8.4)。起動順の中で失敗しうるのは設定の検証だけ。`build_app()` は外部に接続しないことをテストで確認している(`tests/test_main.py`)。
- **OpenAPI の書き出し**(型生成の入力。BAPI-P-10。実装済み)は `admin/openapi_export.py`(`python -m loreley_api.admin.openapi_export <出力パス>`): 接続を持たない依存(未接続のスタブ)で `create_admin_app` を呼び、`create_admin_app(...).openapi()` の結果をファイルに書く(サーバー起動不要。外側の `app.openapi()` にはサブアプリのスキーマが集約されないので使わない。4.12(c)。E の型生成との整合は AAM-U-7)。**公開の既定は無効**でも、書き出しは常に可能(AAM-P-16)。

### 5.10 リクエストの中継(EP-15。AAM-P-30)

```mermaid
sequenceDiagram
    participant UI as Admin View
    participant router as routers/opensearch
    participant svc as services/opensearch_request
    participant relay as opensearch/OpenSearchRequestRelay
    participant os as OpenSearch

    UI->>router: POST /opensearch/request(method・path・body)
    router->>router: 形の検証(JSON のオブジェクト・全体 1 MiB・型・必須・未知の項目。B 2.12)
    alt 形の違反
        router-->>UI: 400 invalid_request
    else 形を通った
        router->>svc: send(本文のモデル)
        svc->>svc: 値の検証(method・path・body。違反はまとめて返す。B 7.2)
        alt 値の違反
            svc-->>UI: 400 invalid_request(details.errors)
        else 値を通った
            svc->>relay: get(path, body) または head(path)(opensearch_request の枠)
            relay->>relay: _send_once("GET" または "HEAD", …)(それ以外は送らず例外)
            relay->>os: GET・HEAD(設定の URL + path。再試行・リダイレクト追従なし)
            alt 応答あり(4xx・5xx を含む)
                os-->>relay: status・Content-Type・本文(上限 + 1 バイトまで読む)
                relay-->>svc: 応答(status・content_type・body・truncated)
                svc-->>router: 応答
                router-->>UI: 200
            else 接続不可・タイムアウト・読み取り中の切断
                relay-->>svc: RelayUnavailableError(中継の層が通信の例外を包む)
                svc-->>UI: 503 unavailable(AdminApiError。固定の message)
            else ガード違反(メソッド・path の実行時検査)
                relay-->>svc: RelayGuardViolationError
                svc-->>UI: 500 internal_error(サービスは変換せず、ミドルウェアが 500。C の AAA-U-14)
            end
        end
    end
```

- サービスは、`method` の値でメソッドを選んで `get`・`head` を呼ぶだけで、メソッドの文字列を中継の層へ渡さない(`_send_once` のメソッドは `get`・`head` のリテラル)。層は `Ok / Failed` を使わず例外で失敗を返し、通信の例外は層が `RelayUnavailableError` に包み、サービスが 503 に写す(Reader の流儀との違い。AAM-P-30)。ガード違反の専用の例外は 503 に写さず 500(実装で確定。C の AAA-U-14)。
- 手順の中身(検証の規則、応答の項目、上限、失敗の扱い)は B 7.2・C 3.8 が正本で、図は「どのモジュールが呼ぶか」だけを示す。

### 5.11 削除の再実行の検証(EP-05 の `rerun_of`。C 5.11・B 3.5)

```mermaid
sequenceDiagram
    participant UI as Admin View
    participant router as routers/sources
    participant svc as services/source_commands
    participant drv as derivation(rerun・job_view・delete_rerun)
    participant os as opensearch(Reader)
    participant client as crawler_client

    UI->>router: POST /sources/{id}/delete-jobs?rerun_of=削除ジョブの ID
    router->>router: ID・rerun_of の形式・未知のクエリの検証(read_rerun_of)
    alt 形式の違反
        router-->>UI: 400 invalid_request(rerun_of・format)または unknown_field
    else 検証を通った
        router->>svc: start_delete(source_id, rerun_of)
        svc->>os: sources.get(source_id, status だけ)(opensearch の枠。mget)
        os-->>svc: Ok または Failed
        alt 読み取りの失敗
            svc-->>UI: 503 unavailable(AdminApiError)
        else 設定がない
            svc-->>UI: 404 source_config_not_found
        else 設定がある
            svc->>drv: source_condition_of(設定の _source)
            alt deleting でない
                svc-->>UI: 409 delete_rerun_not_allowed(Crawler には送らない)
            else deleting
                svc->>os: jobs.latest_by_source(source_id だけ)(opensearch の枠。検索)
                os-->>svc: Ok または Failed
                alt 読み取りの失敗
                    svc-->>UI: 503 unavailable(AdminApiError)
                else 最新の削除ジョブがない
                    svc-->>UI: 409 delete_rerun_not_allowed(Crawler には送らない)
                else 最新の削除ジョブがある
                    svc->>drv: read_job_brief(最新の削除ジョブ)で ID・status を読む(読めない値は None)
                    svc->>drv: is_rerunnable_delete_job(rerun_of, ID, status)
                    alt 偽(ID の不一致・failed でない・読めない status)
                        svc-->>UI: 409 delete_rerun_not_allowed(Crawler には送らない)
                    else 真
                        svc->>client: start_delete_job(crawler の枠。5.1 と同じ流れ)
                        client-->>svc: 202(JobAccepted)または 409 lock_held ほかの拒否(5.1)
                        svc-->>UI: 202 または 5.1 の写像
                    end
                end
            end
        end
    end
```

- `rerun_of` なしの呼び出しは、図の検証を飛ばして 5.1 と同じ流れになる(設定もジョブも読まない)。
- `source_commands` は、検証のために `SourcesReader`・`JobsReader`・`BlockingRunner` を受ける(`dependencies.py` が渡す。Crawler への呼び出しは従来どおり `relay`)。事前読み取りは `opensearch` の枠、Crawler の呼び出しは `crawler` の枠で、順に使う(C 8.1)。
- 409 `delete_rerun_not_allowed` は、Crawler の応答ではないので `crawler_mapping` を通らず、`base/errors.py` の生成関数をサービスが直接返す(4.7)。最新の削除ジョブの ID と `status` は、`derivation/job_view.py` の `read_job_brief`(読めない値は `None`)で読む。`derivation/delete_rerun.py` は `rerun.py`(EP-10 の `decide_rerun`)とは別のファイルで、EP-10 の `rerunnable` の導出は変えない(C 5.3)。
- 手順の中身(順序・条件・失敗の扱い)は C 5.11・B 3.5 が正本で、図は「どのモジュールが呼ぶか」だけを示す。

---

## 6. 依存ルール

層と依存のルール(R1〜R4)、外部ライブラリと読み取り専用のルール(R5・R6・R8)、導出のルール(R7)、HTTP・並行のルール(R9・R10)、ログ(R11)、共通部品(R12)に分ける。すべて導出で、区分は案(AAM-P-18)。読み取り専用の検査は許可リスト方式(AAM-P-19)。**自動の検査**(`tests/architecture`。Crawler の `dependency_rules.py` に倣う許可表と検査器。7章)は、R1〜R5・R12(import)、R6 の import の部分、R7 の import の部分、R8(AST)、R9 のうち「ルート関数と `Depends` の関数が `async def`」と「プローブの `.check(...)` を直接呼ばない(例外なし)」(AST)、R10(AST)。**各機能のテスト**で確認するのは、R7 の「時刻を引数で受ける」、R9 のうちプローブ以外(Reader・クライアント)の「`runner` 経由」、R11(`caplog` と、ログ呼び出しの AST 検査 `tests/common/test_logging_calls.py`)。これらの検査は**すべて実装済み**(R5 の所有者の割り当て、R4・R6・R7・R8、R9 の `Depends` の関数、R11 のログ呼び出しの AST を含む。4.12(a))。**機械検査できない**のは、R6 の「型だけ import」(慣習。AAM-U-4)。

| # | ルール | 根拠 | 検査 |
| --- | --- | --- | --- |
| R1 | **呼び出しは上の層から下の層へだけ**。順序は エントリ(`main`・`config`)→ `server` → 機能パッケージ(`health`・`admin`)→ `infrastructure` → `common`。**組み立ては `main` だけが行い、`server` は `common` だけに依存する**(R3)。循環させない。`common` は層の外で R12 による | A 7章 | import(許可表) |
| R2 | **機能パッケージどうしは依存しない**: `health`・`admin` と将来の `search`・`mcp` は互いに import しない(許可表に行がなければ違反)。共通のものは `common` か `infrastructure` に置く | A 7章 | import(許可表) |
| R3 | **`server` は機能パッケージ(`health`・`admin` ほか)を import しない**(`common` だけ。機能は `main` が `create_app` の `routers`・`mounts` に渡す)。機能パッケージを足すときは、`main` の組み立てと `tests/architecture/dependency_rules.py` の `FEATURE_PACKAGES` を足す(許可表に行ができ、`main` だけがその入口を import できる。許可表・読み取りの置き場の再検討は AAM-U-6) | AAM-P-3・P-17 | import |
| R4 | `admin` の内部は一方向: `routers` → `services`・`schemas`・`base`。`services` → `derivation`・`crawler_mapping`・`failures`・`schemas`・`base`。`crawler_mapping` → `base`。`failures` → `base`。`derivation` → `base`。`schemas` → `base`。`base` → `common` だけ。**`routers` は `infrastructure`・`derivation` を import しない**。`derivation` は `schemas`・`services`・`infrastructure` を import しない(純粋) | AAM-P-4・P-6 | import |
| R5 | **外部システム用ライブラリの所有者**: `opensearchpy` は `infrastructure.opensearch` だけ、`urllib3` は `infrastructure.crawler_client` と `infrastructure.probes` だけ(**v0.2: ファイル単位の例外として、`infrastructure/opensearch/request_relay.py` の 1 ファイルを加える**。EP-15 の中継。AAM-P-31)、`anyio` は `common`(`concurrency.py`)だけ。**例外: `urllib3.exceptions` の型は、これらに加えて `infrastructure.opensearch` の `failure.py`・`health_probe.py` だけが import してよい**(OpenSearch の例外の分類で `ConnectionError.info` の型を見る。`PoolManager` などは import しない。C 5.8。AAM-P-12。**検査器は最長一致で所有者を決めるので、`request_relay.py` が `urllib3.exceptions` を import する場合は、`urllib3.exceptions` の所有者にもこのファイルを加える**。AAM-U-10。**実装で確定**: `request_relay.py` は `urllib3.exceptions` を import せず、`urllib3.exceptions.HTTPError` を属性アクセスで参照するので、`urllib3.exceptions` の所有者は変えず、`urllib3` の `files` に `request_relay.py` だけを足した)。`requests`・`httpx`・`aiohttp` はどこも import しない。`httpx2` はテストだけ(検査の対象は `src` だけ)。**`fastapi`・`starlette` は `infrastructure` が import しない**(`common.http` 経由の間接 import も禁じる。R12)。`server`・`health`・`common` は `fastapi`・`starlette` を使ってよい(基盤は制限しない。この規則は `infrastructure` についてだけ)。`tests/architecture/dependency_rules.py` の `EXTERNAL_LIBRARY_OWNERS` には、上記の所有者(`opensearchpy`・`urllib3`・`urllib3.exceptions`・`anyio`)を割り当て済みで、所有者が空なのは import を禁じる `requests`・`httpx`・`httpx2`・`aiohttp` だけ(4.12(a)) | A 3章、C 2.3 | import(`urllib3` の所有者をファイル単位の例外つきで判定できる(検査器の `LibraryOwners.files`。実装済み。I-110)) |
| R6 | **`infrastructure` の 3 モジュールは互いに依存しない**(共有する型は `common`)。`admin` が `infrastructure` から import するのは Protocol・結果の型・返り値の型だけ。**生のクライアント(`OpenSearch`・`PoolManager`)を作るのは `infrastructure` の `connection.py`・`http_client.py`・`http_probe.py`・`request_relay.py`(v0.2。`OpenSearchRequestRelay` の生成関数)の生成関数だけで、それを呼ぶのは `main` だけ**(`main` が Reader・クライアントに注入する。`admin` は作らない。`main` は `opensearchpy`・`urllib3` を import しない) | C 2.3 | import は自動。「型だけ」は慣習(限界) |
| R7 | **`derivation` は純粋**: 時計・I/O・乱数・環境変数・pydantic を使わない。時刻は引数 `now` | C 5章冒頭 | import(R4)と単体テスト |
| R8 | **読み取り専用**(C 2.3): (a) 生の OpenSearch クライアントを呼ぶ場所は `readonly_client.py` だけで、呼んでよい属性チェーンは**名前空間つきで** `search`・`msearch`・`mget`・`cluster.health`・`cat.indices`・`cat.shards`・`cat.nodes` の 7 つ(最後の属性名だけで判定しない。`indices.get` が `get` で通らないように)。(b) ラッパーの公開メソッドの集合が固定(7 つ)で、引数は明示のものだけ(`**kwargs`・`**params` の素通しを書かない)。(c) Reader の Protocol に書き込みを表すメソッド名がない。(d) Crawler クライアントの公開操作は 6 つだけで、パスのリテラル(`/sources`・`/jobs`)は `routes.py` だけ。(e) プローブの HTTP メソッドは `GET` だけ。**(f)(v0.2。EP-15 の中継の層。AAM-P-31)** `infrastructure/opensearch` で送信の呼び出し(`SEND_METHOD_NAMES` の名前)があるのは `request_relay.py` の `_send_once` の 1 か所だけで、その method 引数は `_send_once` の引数 `method` そのもの。`_send_once` の呼び出しは第 1 引数がリテラル `"GET"`・`"HEAD"` のどちらか。`OpenSearchRequestRelay` の公開メソッドは `get`・`head`・`close` だけで、`method`・`url`・`headers` を受ける公開の引数がない。送信の指定は `retries=False`・`redirect=False`・`preload_content=False`。`**kwargs` を素通ししない。検出器は負例の自己テスト(合成ソース)を持つ(送信が 2 か所・リテラルが `"POST"`・変数のメソッド・公開メソッドの追加・`retries` の指定違い・`**kwargs`)。既存の (a)〜(e) は変えない(ただし (a) が `request_relay.py` の送信呼び出しを誤検出しないことを実装時に確かめる。AAM-U-11)。**実装で確定**: 検出器は `find_relay_sends_outside_the_exchange`・`find_relay_exchange_without_exactly_one_send`(クラスの `_send_once` 内の送信がちょうど 1 個)ほか(`test_read_only_rules.py`)。負例の自己テストに、送信が 2 か所・送信なし・公開メソッドの追加・`import urllib3, urllib3.exceptions` の見逃しなどを含む | C 2.3 (6)・11章 8 | AST |
| R9 | **すべてのルート関数(`routers` と `health/`)と、`Depends` に渡す依存関係は `async def`**(同期の依存関係は共通のスレッドプールで動き、区分別の上限を迂回するため)。ブロッキングの呼び出しは `BlockingRunner` 経由(Reader・クライアント・プローブを `services` が直接ではなく `runner.run` で呼ぶ)。`GET /healthz` は何も呼ばない。**例外はない**(`web` の確認も、他のコンポーネントと同じ `HttpHealthProbe` を `services.dashboard` が `probe` の枠(`runner`)で呼ぶ。4.10) | C 8.1 | AST(ルート関数と `Depends` の関数の `async def`、admin のプローブ利用ファイルでの `.check(...)` の直接呼び出しの禁止。例外なし。`tests/architecture/test_http_rules.py`。実装済み。AAM-U-9)。Reader・クライアントの runner 経由は各機能のテスト |
| R10 | **CORS を許可しない**: `fastapi.middleware.cors`・`starlette.middleware.cors` を import しない。すべての `FastAPI(...)` に `redirect_slashes=False`・`docs_url=None`・`redoc_url=None` を明示し、`openapi_url` も書く(値は問わない。外側は `None`。サブアプリを素の `FastAPI(...)` で作ると `/openapi.json` が既定で公開されるため。4.12(c)) | BAPI-K-2、C 11章 11 | AST |
| R11 | **ログ**: 要求の本文・`connector_config`・Crawler の `message`・`crawler_message`・ID を含むパス・OpenSearch の例外の文字列・`OPENSEARCH_PASSWORD` を出さない。出すのは、ルートのテンプレート・ステータス・所要時間・結果の区分・例外のクラス名・送出元の位置。想定外の例外を変換するときは元の例外を連鎖に残さない(`from None`)。500 に変換して再送出しない | A 5.5、C 8.5 | `caplog` のテスト(import の検査の対象外)。ログ呼び出しの AST 検査(`extra`・`stack_info`・`exc_info` と `.exception(...)` を禁止。4.12(a)) |
| R12 | **`common` は他のモジュールに依存しない**(葉)。置くのは複数のモジュールが共有する部品に限る。`config` は設定型を持つモジュールの入口だけを import し、どのモジュールも `config` に依存しない。**`infrastructure` は `common.http` を import しない**(`fastapi`・`starlette` を間接的に引くため。R5。`common` の他の部品(`results`・`clock` など)は import してよい) | A 7章 | import |

**許可表(R1〜R4・R6・R12 の具体)**。モジュールが import してよい他のモジュール(自分自身と `common` は常に許可)。表にない import・分類できないファイル・循環は違反。

| モジュール | import してよい |
| --- | --- |
| `main` | `config`、`server`、`health`、`admin`(入口)、`infrastructure.*`(生成の入口)、`common` |
| `config` | `admin`(設定型)、`infrastructure.*`(設定型)、`common` |
| `server` | `common` だけ(機能パッケージは不可。R3) |
| `health` | `common` だけ |
| `admin`(直下: `app.py`・`dependencies.py`・`settings.py`・`openapi_export.py`) | `admin.routers`、`admin.services`、`admin.schemas`、`admin.base`、`infrastructure.*`(Protocol と型だけ)、`common` |
| `admin.routers` | `admin.services`、`admin.schemas`、`admin.base`、`common` |
| `admin.services` | `admin.derivation`、`admin.crawler_mapping`、`admin.failures`、`admin.schemas`、`admin.base`、`infrastructure.*`(Protocol と型だけ)、`common` |
| `admin.crawler_mapping` | `admin.base`、`infrastructure.crawler_client`(返り値の型)、`common` |
| `admin.failures`・`admin.derivation`・`admin.schemas` | `admin.base`、`common` |
| `admin.base` | `common` |
| `infrastructure.opensearch`・`.crawler_client`・`.probes` | `common` だけ(互いに依存しない。`common.http` は不可。外部ライブラリは R5) |
| `common` | なし |

- `tests/` は許可表の対象外(`src` の構成に合わせて任意に import する)。
- **限界**(AAM-U-4): AST の検査は、動的な import(`importlib`・`__import__`・文字列から組み立てた名前)、動的な呼び出し(`getattr(client, name)(...)`)、`client` を含まない名前へ代入し直したクライアント、`transport.perform_request` のような低水準の呼び出しを検出できない(Indexer の `test_write_rules.py` と同じ限界)。R6 の「型だけ」は機械検査できない。R8 の (f) も同じ限界を持つ(別名・動的な呼び出し)。補うのは、`_send_once` の実行時の検査(GET・HEAD 以外のメソッドと、条件に反する `path` は送らず例外)と、偽の OpenSearch(ローカルの HTTP サーバー)で GET・HEAD 以外のメソッドと `@host`・`//host` 形式・制御文字を含む `path` が届かないことを確かめるテスト(7.1)、R5 による `urllib3` の import の 1 ファイルへの限定。

---

## 7. テスト構成

方針は C 11章に従い、実 OpenSearch・実 Crawler なしで確かめる(AAM-P-20)。実機での確認は結合テストで行う(C 12.4 の AAA-U)。テストは**すべて実装済み**(4.12(a))。

### 7.1 ディレクトリ

```text
apps/api/tests/
├── architecture/
│   ├── dependency_rules.py        # 許可表(`FEATURE_PACKAGES` から作る)と AST の検査器(R1〜R6・R12・R5 の外部ライブラリの所有者(`urllib3` のファイル単位の例外つき))
│   ├── test_dependency_rules.py   # 実ソースの検査と、合成ソースでの検査器の自己テスト。許可表の全辺の固定。分類できないファイル・循環・許可外の import
│   ├── test_derivation_purity_rules.py # R7: `admin/derivation` が時計・I/O・乱数・環境変数・pydantic を使わないこと(import 文と呼び出しの名前の AST。合成ソースでの検出器の自己テストつき)
│   ├── test_read_only_rules.py    # R8: 名前空間つきの許可リスト・ラッパーの公開メソッドと `**kwargs` の素通しがないこと・Crawler クライアントの 6 操作・パスのリテラル・プローブは GET。(v0.2)(f): 中継の層の送信 1 か所・リテラルのメソッド・公開メソッド・送信の指定と、検出器の負例の自己テスト
│   └── test_http_rules.py         # R9・R10: ルート関数が async def、CORS の import 禁止、`FastAPI(...)` の `docs_url`・`redoc_url`・`redirect_slashes` の既定値と `openapi_url` の明示、`Depends` に渡す関数が `async def` であること、プローブの `.check(...)` の直接呼び出しの禁止(例外なし)
├── fakes/                         # 偽物(基盤の `server/` のテストは `server/dummy_features.py` の機能の代役を使う)
│   ├── fake_opensearch_client.py  # 生のクライアントの偽物(台本どおりの応答・例外。受けたメソッド名と本文を記録)
│   ├── in_memory_readers.py       # Reader の偽物(Protocol を実装。障害注入・検索の古いスナップショット)
│   ├── fake_crawler_client.py     # services 向けの Crawler クライアントの偽物(台本の返り値。呼び出しを記録)
│   ├── local_http_server.py       # ローカルの HTTP スタブ(状態・本文・遅延・切断・リダイレクト。受けたパス・ヘッダ・回数を記録)
│   ├── fake_probes.py             # プローブの偽物
│   ├── inline_runner.py           # BlockingRunner の偽物(同じスレッドで実行。区分を記録)
│   ├── clock.py                   # 固定時計・進める時計
│   ├── behavior.py                # 障害注入(失敗する・タイムアウトする・特定の呼び出しだけ失敗する)
│   ├── fake_request_relay.py      # EP-15 の中継の層の偽物(7.2)
│   ├── protocol_conformance.py    # 偽物が本物の Protocol と同じ形であることを `inspect` で確かめる共通の補助(7.2。型検査器は使わない)
│   ├── self_signed_certificate.py # TLS の検証のテスト用の自己署名証明書(`openssl` コマンドで作る)
│   └── test_*_protocol*.py        # 偽の Crawler クライアント・プローブ・中継・`InMemoryReaders` が Protocol を実装していること(4 ファイル)
├── contract/
│   └── test_schema_contract.py    # infra/opensearch/schema/*.json との契約(C 3.5)
├── common/                        # http(errors・handlers・middleware・body)・logging_setup・clock・timestamps・results・concurrency・urls・request_path・ログ呼び出しの AST 検査(`test_logging_calls.py`)
├── infrastructure/
│   ├── opensearch/                # queries(本文の形)・各 Reader(偽の生クライアント。部分的な失敗の応答を含む)・failure(例外の分類)・health_probe・(v0.2)`test_request_relay.py`(ローカルの HTTP サーバー。C 11章 17)・`test_request_relay_tls.py`(自己署名証明書の HTTPS サーバー。`openssl` コマンドがないと skip)・`test_connection.py` の `resolve_ca_certs`(実装済み。`tests/fakes/self_signed_certificate.py` が証明書を作る)・`test_responses.py`(部分的な失敗を成功と読まないこと。C 11章 6)・`test_readonly_client_transport.py`(本物のクライアントの下を差し替えて、許可リストの 7 メソッドの HTTP の要求を確かめる)・`test_secret_output.py`(失敗した読み取りがログに ID・パスワード・パスを出さないこと)・共有の `sample_responses.py`・`conftest.py`。**`common/test_request_path.py`**(`is_relayable_path` の直接のテスト。実装済み)
│   ├── crawler_client/            # ローカル HTTP スタブ: 例外分類・再送しない・非追従・エンコード・config_invalid・応答の上限・`test_secret_output.py`(ID・`connector_config`・`message` をログと返り値に出さない)
│   └── probes/                    # ローカル HTTP スタブ: state・reason・非追従・本文を読まない。`web` の確認は `admin/services/` と `admin/routers/` のテスト(`test_dashboard.py`・`test_dashboard_over_http.py`)で確かめる
├── admin/
│   ├── base/                      # `test_constants.py`(`admin.base` と `infrastructure.opensearch` が別々に持つ同じ意味の上限の一致)・`test_errors.py`(code・`reason`・固定の `message`・エラー応答の形。409 `delete_rerun_not_allowed` を含む)
│   ├── derivation/                # 表駆動(固定時刻)。`test_delete_rerun.py`(`is_rerunnable_delete_job`。EP-05 の `rerun_of`)を含む
│   ├── crawler_mapping/           # B 9.2 の表に対する表駆動。補助の `mapping_rows.py`(B 9.2 の API ごとの写像表の行。`test_translate.py` と `routers/` の EP 経由のテストが同じ表を使う)
│   ├── failures/                  # 理由コード・unavailable のキー
│   ├── services/                  # Reader・クライアントの偽物 + inline runner。`test_source_commands.py` は EP-05 の `rerun_of` の検証(Crawler に送らないこと)も確かめる
│   ├── routers/                   # TestClient(httpx2)でアプリ全体: 入力の検証・A 5.2 の形・秘密を出さない。`test_source_commands.py` は `rerun_of` の 400・404・409・503 と、指定なしで Reader を読まないことも確かめる
│   ├── test_app.py・test_openapi.py・test_openapi_export.py # `create_admin_app` の組み立て(ドキュメント・OpenAPI・リダイレクトの既定)、OpenAPI の内容(15 操作・エラー応答・`requestBody`・422 がないこと)、`openapi_export.py`(外部に接続しないこと。AAM-U-7)
│   └── conftest.py・factories.py・write_requests.py # 共有の補助(偽の Reader・固定時計・`InlineRunner` での組み立て、書き込み系 EP のリクエスト・Crawler の応答・ロックの用意)
├── health/                        # `GET /healthz`(実装済み。`create_health_router()` を素の FastAPI に載せても動く・`async def`・GET だけ・`no-store` なし・末尾スラッシュは 404・アクセスログは DEBUG)
├── server/                        # `create_app` の口(実装済み: ルーター・マウント・lifespan・共通ハンドラ・アクセスログ・`no-store`・OpenAPI と docs が既定で 404・CORS ヘッダなし。`test_app.py`・`test_mounts.py`・機能の代役 `dummy_features.py`。`OPENAPI_ENABLED` は `test_admin_openapi.py`、枠の分離は `test_blocking_isolation.py`)。静的配信は作らなかったのでテストもない(`web` の Nginx。4.12(b))
├── test_config.py                 # 設定の検証(値を出さない。C 7章の環境変数。`WEB_URL` を含む)
├── test_main.py                   # 組み立て・起動(外部に接続しない。`uvicorn.run` の引数)
└── conftest.py・api_config.py・log_records.py・openapi_structure.py・secret_assertions.py・timing.py # 共有の補助(ログ設定を戻す・固定時計・`InlineRunner` のフィクスチャ、テスト用の `ApiConfig`、ログ記録の検査、OpenAPI の構造検査、秘密値が出ていないことのアサーション、時間の上限のテストの余裕)
```

結合テスト(実 OpenSearch・実 Crawler・実 `web` に対する)は、上の `apps/api/tests/` の外、リポジトリ直下の `tests/integration/api/`(`compose.test.yaml`・`conftest.py`・`support.py`・`test_01_startup.py`〜`test_90_component_failures.py`。実行は `scripts/run-api-integration-test.sh`)にある(7.4)。

### 7.2 偽物の方針(AAM-P-21)

偽物は `tests/fakes/` に作成済み(基盤の `server/` のテストは、`server/dummy_features.py` の機能の代役を `create_app` の `routers`・`mounts` に載せて確かめる)。

| 偽物 | 水準 | 用途 | 限界 |
| --- | --- | --- | --- |
| `FakeOpenSearchClient` | 生のクライアント(`readonly_client` の下) | Reader の単体テスト: **発行したクエリ本文・メソッド名の確認**(許可リスト外なら失敗)と、台本の応答・例外(`mget` の `docs[i].error`・`_shards.failed`・`timed_out` を含む)から素の値・`Failed` への変換の確認 | クエリの**意味**(フィルタ・集計・並べ替え)は実行しない。実 OpenSearch での確認は結合テスト(AAA-U-1〜3。AAM-U-5) |
| `InMemoryReaders` | Reader(Protocol) | `services`・`routers` のテスト: 障害注入(索引単位・サブ要求単位・タイムアウト)、**検索は古いスナップショット・`mget` はリアルタイムを再現**(C 11章 16。`stalled` の偽陽性が出ないこと) | Reader 自体の中身(クエリ)は別のテスト |
| `FakeCrawlerClient` | Crawler クライアント(Protocol) | `services` のテスト: 台本の返り値(`CrawlerSucceeded`・`CrawlerRejected`・`CrawlerTransportFailed`・`CrawlerContractViolation`)と呼び出しの記録 | HTTP の層は別のテスト |
| ローカル HTTP スタブ | 実 HTTP | `crawler_client`・`probes` のテスト: 受けた**生のリクエスト行のパス(`%2E` を含むエンコード。ドットセグメントが除去されないこと)・回数(再送しない)・ヘッダ**、リダイレクト、遅延(読み取りのタイムアウト)、切断、本文の大きさ。接続拒否は閉じたポート、名前解決の失敗は `.invalid` のホスト | 実 Crawler の `job_id` の特殊文字の扱い(AAA-U-4。実機) |
| 偽の中継(v0.2。`tests/fakes/fake_request_relay.py`。実装済み) | EP-15 の中継の層(Protocol) | `services`・`routers` のテスト: 台本の応答(4xx・5xx・切り詰め)・例外と、呼び出しの記録。Protocol を実装していることを `inspect` による検査(`test_fake_request_relay_protocol.py`。型検査器は使わない)で確かめる | HTTP の層(送信のメソッド・本文・ヘッダー・再試行・上限・TLS)は `request_relay` のテスト(ローカルの HTTP サーバー。HEAD・`keep_alive`・切断の抑制・TLS・チャンク転送に対応させた `tests/fakes/local_http_server.py`) |
| `InlineRunner` | `BlockingRunner` | `services` のテスト(スレッドなし。呼ばれた区分を記録) | 実際の上限・並行は `common/concurrency` のテストで実物を使う |
| 時計 | `Clock` | 導出・猶予の境界 | — |

- `fakes/` の自己テストは不要(挙動は上のテストに出る)。ただし `InMemoryReaders` が Protocol の全メソッドを実装していることは、`tests/fakes/protocol_conformance.py` の補助と `test_in_memory_readers_protocols.py` で確かめている(`inspect` による検査で、型検査器は使わない)。

### 7.3 C 11章の観点と配置の対応(AAM-P-20)

C 11章の 17 観点(17 は v0.2 で追加)が、次のテストのどこで確かめられるかを示す。`tests/architecture` の検査項目は、C 11章の 8・11 と R8〜R10 が一致する(9 は `contract/`)。

| C 11章 | 観点 | 配置 |
| --- | --- | --- |
| 1 | Crawler 写像表(B 9.2・2.6) | `admin/crawler_mapping/`(表駆動)、`admin/services/`(偽のクライアントで EP ごと) |
| 2 | Crawler の障害別挙動・再送しない・非追従 | `infrastructure/crawler_client/`(ローカル HTTP スタブ)、`admin/services/` |
| 3 | パスのエンコードと EP-07 の 404 写像 | `infrastructure/crawler_client/`(スタブが受けたパス)、`admin/crawler_mapping/`(EP-07 の行)、`admin/routers/` |
| 4 | `config_invalid` の分解 | `infrastructure/crawler_client/test_config_invalid`(ベクタ表)、`admin/crawler_mapping/` |
| 5 | 導出(`lock_state`・`stalled`・`rerunnable` ほか・変換。v0.4: EP-05 の `rerun_of` の検証) | `admin/derivation/`(表駆動・固定時刻。`test_delete_rerun.py`)、`admin/services/`(確認読みの流れ。`test_source_commands.py` は `rerun_of` の検証、`test_job_queries.py` は `source_delete` の `rerunnable` が変わらないこと)、`admin/routers/`(`test_source_commands.py`) |
| 6 | 部分失敗・障害別・`malformed` | `admin/services/`(障害注入)、`admin/failures/`、`admin/routers/`(応答の形)、`infrastructure/opensearch/`(`mget` の `docs[i].error`・`_shards.failed`・`timed_out` の台本)。**行ごとの成否の区別**(未実行の行と失敗した行、文書単位の失敗は該当の行だけ、一括の失敗は全行、最上位は行に属さない項目だけ)は `admin/services/` と `admin/failures/` |
| 7 | ページングの窓・`total`・同順位 | `admin/routers/`(窓 10,000 の境界)、`infrastructure/opensearch/`(クエリ本文の `from`・`size`・`track_total_hits`・並べ替え + ID) |
| 8 | 読み取り専用(AST・許可リスト・6 経路。v0.2: EP-15 の中継の検査 (f)) | **`architecture/test_read_only_rules.py`**(R8)。偽の生クライアントが許可リスト外で失敗(`infrastructure/opensearch/`)。中継の層は、ローカルの HTTP サーバーに GET・HEAD 以外のメソッドと、`@host`・`//host` 形式・制御文字を含む `path` が届かない(`infrastructure/opensearch/test_request_relay.py`) |
| 9 | 契約テスト(スキーマ) | **`contract/test_schema_contract.py`**(`queries.py` のフィルタ・並べ替え・集計の項目と、スキーマ JSON の型) |
| 10 | 死活 | `infrastructure/probes/`・`infrastructure/opensearch/test_health_probe`(例外ごとの `state`・`reason`)、`admin/services/`(`web`・`not_configured`・遅い確認が他を待たせない・期限) |
| 11 | CORS を許可しない | **`architecture/test_http_rules.py`**(R10。AST。実装済み)、`server/test_app.py`(`Origin` 付きと preflight の応答に `Access-Control-*` がない。実装済み)。本文なし POST の現状の記録は `admin/routers/test_crawl_operations.py` |
| 12 | 入力値・秘密を出さない | `admin/routers/`(応答本文)、`common/`(`caplog`。ログ) |
| 13 | 設定 | `test_config.py` |
| 14 | 並行性 | `common/test_concurrency.py`(実物の上限・枠の分離)、`server/test_blocking_isolation.py`(Crawler を遅延させても他が応答する)、`health/`(`/healthz` は何も呼ばない `async def`。実装済み) |
| 15 | OpenAPI の既定 | `server/test_app.py`(外側は `/docs`・`/redoc`・`/openapi.json` が JSON の 404。実装済み)、`server/test_admin_openapi.py`(サブアプリ側は `OPENAPI_ENABLED=true` で JSON だけ) |
| 16 | `mget` と検索の使い分け | `admin/services/`(`InMemoryReaders` の古いスナップショット) |
| 17 | EP-15 の中継(v0.2) | `infrastructure/opensearch/test_request_relay.py`(ローカルの HTTP サーバー)、`admin/services/`(偽の中継。`RelayUnavailableError` → 503、ガード違反の例外 → 500。実装済み)、`admin/routers/`(検証の全行・1 MiB 超・`configure_logging` 適用後の状態で、ログに `path`・`body` が出ない) |

### 7.4 配置の規則

- テストは `src` の構成に合わせて置く。モジュールごとにディレクトリを持ち、`conftest.py` に共有のフィクスチャを置く(`tests/conftest.py`: ログ設定を戻す `restore_logging`、固定時計 `fixed_clock`、`InlineRunner` の `inline_runner`)。
- アプリ全体のテストは `server/`・`health/` と `admin/routers/` が担い、`TestClient`(`httpx2`。dev 依存)を使う。
- 結合テスト(実 OpenSearch・実 Crawler)は、`apps/api/tests/` の外、リポジトリ直下の `tests/integration/api/` に作った(7.1。`README.md` と結果文書がある)。本書の範囲外。C 12.4 の AAA-U の実機確認の一部は、そちらのテストが扱う(例: `test_30_queries.py` が AAA-U-1)。各行の状態は C が持ち、本改訂では変えていない。

---

## 8. 確認状況

### 8.1 確認した事実(2026-11-22。R2 の根拠の確認と R4 の指摘への確認を含む。基盤の実装への追従で 2026-11-23 に追加)

- A・B・C を通読した。作業記録 0010〜0019 で R1 の修正を、C 本文の「(D)」の注を確認した。R2(0027)の指摘の根拠は、`apps/crawler/.venv` の urllib3 2.8.0・opensearch-py 3.2.0・anyio 4.16.0 と、`infra/opensearch/init-indices.sh`・`apps/indexer`・`apps/crawler` の `main.py`・`tests/architecture/dependency_rules.py` で確認した(詳細は C 12.1)。
- 書式・構成の手本: `crawler-module-structure-v0.5.md`(1〜7章の形式、依存ルールの表、確認状況)、`indexer-module-structure-v0.4.md`(章立て)。
- 実装の作り方: `apps/crawler/` の `pyproject.toml`(依存・ruff・pytest 設定)、`config.py`(`Settings`・設定 dataclass への詰め替え・`describe_settings_errors`)、`tests/architecture/dependency_rules.py`(許可表・外部ライブラリの所有者・`main`・`config` の扱い)、`tests/fakes/`(ファイル名の構成)、`infrastructure/opensearch/connection.py`・`indexer_client/http_client.py`、`apps/indexer/tests/architecture/test_write_rules.py`(書き込み検査。拒否リスト方式)。
- 現状(2026-11-22 の設計時): `apps/api/`・`apps/web/` は存在しない(新規)。コード・設定ファイルは作っていない。
- **v0.2 の改訂(2026-12-03)で確認した事実**: `apps/api` の `tests/architecture/dependency_rules.py`(`LibraryOwners` が `modules` と `files` を持つこと、`urllib3.exceptions` が長く一致した所有者になること)、`test_read_only_rules.py`(`SEND_METHOD_NAMES`・`EXCHANGE_METHOD`(`_send_once`)の存在)、`src/loreley_api/infrastructure/opensearch/` のファイル構成を読んだ。**コードは変えていない**。この段落の時点では EP-15 の中継の層は未実装で、記述は 0002 の設計による(実装後の反映は改訂履歴の「実装結果の反映」)。
- **基盤の実装への追従で確認した事実(2026-11-23)**: `apps/api/src/loreley_api/`(`main.py`・`config.py`・`server/app.py`・`health/router.py`・`common/http/*`・`common/logging_setup.py`)、`apps/api/tests/`(`architecture/`・`server/`・`health/`・`common/`・`test_main.py`・`test_config.py`)、`apps/api/README.md`・`pyproject.toml`・`uv.lock` を読んだ。FastAPI 0.165.0・Starlette 1.10.0・anyio 4.16.0・uvicorn 0.54.0(`uv.lock`)。`uv run pytest` は 310 passed。`apps/web/` は存在しない。admin・`infrastructure` は未実装。実装時の判断は `agent_tasks/20261123_implement_api_base/`(0004・0009)。
- **v0.4 の改訂(2026-12-06。Issue #39 のタスク)で確認した事実**: `find apps/api/src/loreley_api -type f` で実在のファイルを列挙して 3 章のファイル表と、`find apps/api/tests`・`find tests/integration/api` で 7.1 のテストの木と突き合わせた(3 章は 9 ファイルが載っていなかった。7.1 の足した行・直した行は改訂履歴(v0.4)の一覧)。EP-05 の `rerun_of`(HO-70)の実装(`admin/services/source_commands.py:89-139`・`admin/derivation/delete_rerun.py:11-21`・`admin/routers/request_input.py:88-92`・`admin/routers/sources.py:34-35,106-123`・`admin/base/errors.py:24,90-92`・`admin/dependencies.py:102-108`)と、AAM-U-1・7・8・9 の根拠(`common/concurrency.py`・`admin/openapi_export.py`・`admin/services/dashboard.py:84`・`apps/web/scripts/gen-api.sh`・`tests/architecture/test_http_rules.py`・`tests/common/test_concurrency.py`)を読んだ。**コード・テストは変えておらず、テストは再実行していない**。

**確認していないこと**: `anyio` の `CapacityLimiter`・`abandon_on_cancel` の他の版での挙動(AAM-U-1。4.16.0 は確認済み)、FastAPI の 422 を A 5.2 の形に変換する実装の網羅(AAM-U-3。基盤の対応は 4.11)、サブアプリの中にサブアプリをマウントする入れ子、サブアプリへの `FastAPI(root_path=…)`(4.2。BAPI-U-2。サブアプリのマウントでの OpenAPI の `servers`・`paths` は確認済み: `admin/app.py:167-168` で `servers` を固定し `root_path_in_servers=False`。`tests/admin/test_openapi.py`・`tests/server/test_admin_openapi.py`)。サブアプリのマウントでのログ・例外ハンドラの適用範囲(BAPI-U-2 の一部。旧 AAM-U-2)は、基盤の実装とテストで確認して確定した(AAM-K-5)。

### 8.2 確定(AAM-K)

確定にしたのは、ユーザーの明示回答と、確定として書かれた既承認文書の引用だけ。

| ID | 内容 | 出典 |
| --- | --- | --- |
| AAM-K-1 | Admin API は `api` コンテナ内の admin パッケージ。Search API・MCP は設計対象外。Web UI は `web` コンテナ(Nginx)が配信し、`/api/` を `api` に中継するので、ブラウザから同一オリジンになる(CORS 不要) | ユーザー回答(2026-11-22。0001 Q2)。配信担当の変更はユーザー指示(2026-11-26。タスク `20261126_create_admin_ui_system_design` の 0003。HO-2・HO-59)。v0.2 までの内容は「Web UI は同一オリジンで静的配信する」(`api` が配信)。BAPI-K-1・K-2・AAA-K-8 |
| AAM-K-2 | Admin API は Store 層・検索インデックスに書かない。書き込みは Crawler の HTTP だけ | CAPI-K-5・CA-K-2(確定)。AAA-K-1 |
| AAM-K-3 | Admin API が Crawler に中継する操作は、6 つの固定の経路だけ | CAPI-K-1・CA-K-19(確定)。AAA-K-7 |
| AAM-K-4 | API の技術スタックは Indexer・Crawler と揃える(個別の選定は導出) | 要件 0000(ユーザー記載)。BAPI-K-3 |
| AAM-K-5 | サブアプリのマウント下の共通ハンドラとアクセスログ: **アクセスログは外側のアプリの middleware だけが、サブアプリの処理後に 1 回出す**(テンプレートは `scope["root_path"]` から `scope["app_root_path"]` を除いた部分と `scope["route"].path`。`methods` を持たない route は `-`)。サブアプリには `install_common_http(app, log_access=False)` で例外の吸収(統一エラー形式)だけを担当させる(`/api/` の `no-store` は外側が付ける。4.2。`create_app` が設置し、サブアプリ側では呼ばない)。ゲート3で承認した AAM-P-23(外側はサブアプリ担当のパスを除き、サブアプリ側がログを出す)の分担を逆にして確定した(詳細は 4.2) | ユーザー回答(2026-11-23)。`agent_tasks/20261123_update_api_design_after_base_impl/0001-work-plan.md` の 0 節(タスク完了後は `agent_tasks/_archive/` 配下。プランの承認は同タスクの 0002 に記録)。実装と固定するテスト: `apps/api/src/loreley_api/server/app.py`・`common/http/middleware.py`・`tests/server/test_mounts.py`(実装時の判断は `agent_tasks/20261123_implement_api_base/` の 0004) |

### 8.3 案・承認済みの案(AAM-P)

区分欄の「承認済みの案」は、B・A・C のゲート1・2で承認された事項の引用(出典の ID を書く)。「実装形はゲート3で承認(2026-11-23)」は、本書が足した実装の具体。確定にはしていない。

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| AAM-P-1 | 実装ディレクトリ `apps/api/`、パッケージ `loreley_api` | 承認済みの案(BAPI-P-11。ゲート2) | 3 |
| AAM-P-2 | 層と並び: エントリ(`main`・`config`)→ `server` → 機能パッケージ(`health`・`admin`。将来 `search`・`mcp`)→ `infrastructure` → `common`。組み立ては `main` だけが行い、`server` は機能パッケージを import しない | 承認済みの案を実装に合わせて変更(HO-51。2026-11-23)。元の区分: 承認済みの案(ゲート3。2026-11-23。A 7章の具体化。BAPI-P-18 に依存)。基盤の実装で `health` を足し、`server` が機能を import しない形にした(HO-51。2026-11-23) | 1・2.1 |
| AAM-P-3 | `server`: 外側のアプリ(汎用の口。ルーターの取り込み・サブアプリのマウント・共通ハンドラ。静的配信はしない)。機能パッケージを import せず、`main` が `create_app` の `routers`・`mounts` に渡す。`/healthz` は機能パッケージ `health` | 承認済みの案を実装に合わせて変更(HO-51。2026-11-23)。元の区分: 承認済みの案(マウント: BAPI-P-9、フォールバック: BAPI-P-2。ゲート1・2)。実装形はゲート3で承認(2026-11-23)。基盤の実装で、`/healthz` を `health` に分け、`server` が `admin` を import する形から汎用の口に改めた(HO-51。2026-11-23。実装タスクの `agent_tasks/20261123_implement_api_base/0002-work-plan.md` に記録された、ヘルスチェックを独立した機能モジュールにするというユーザーの意図)。**注(v0.3)**: 元の区分の「フォールバック: BAPI-P-2」の対象だった SPA のフォールバック(静的配信)は `web` の Nginx に移り、`server` は行わない(G4-1。HO-59)。区分は変えていない | 4.2 |
| AAM-P-4 | `admin` の内部分け(`base`・`schemas`・`routers`・`services`・`derivation`・`crawler_mapping`・`failures`)と、タグを B の領域(6 種)に合わせること | 承認済みの案(ゲート3。2026-11-23) | 3・4.3〜4.7 |
| AAM-P-5 | 実行モデル: ルート・依存関係(`Depends`)・サービスは `async def`、`infrastructure` は同期、ブロッキングは `BlockingRunner`(区分別の上限)経由。`anyio` は `common` だけ | 承認済みの案(ゲート3。2026-11-23。C の AAA-P-33 の実装形)。**注(v0.3)**: 元の内容にあった「`web` のファイル確認だけはハンドラから直接呼ぶ(R9 の明示の例外。C 6.3)」は、G4-4 で `web` も他のコンポーネントと同じ HTTP の確認になり `probe` の枠を通る形に変わったので外した。事実に合わせた訂正であり、再承認ではない(区分は変えていない) | 2.2・4.5・4.11 |
| AAM-P-6 | `derivation` は純粋関数(時計・I/O・pydantic・`infrastructure` に依存しない。`now` は引数) | 承認済みの案(ゲート3。2026-11-23。C 5章に依存) | 4.6 |
| AAM-P-7 | `schemas` は B の DTO(strict)。`routers` は検証と受け渡しだけ。422 は A 5.2 の形に変換 | 承認済みの案(ゲート3。2026-11-23。DTO・入力規約は B。AAPI-P-24・P-25 に依存)。行の `unavailable` を持つ DTO への修正は AAM-P-29 | 4.3・4.4 |
| AAM-P-8 | OpenSearch: 許可リストのラッパー(公開メソッド 7 つ。許可リストは `名前空間.メソッド` で定義し、引数は明示のものだけ=`**kwargs` を素通ししない)と読み取り単位ごとの Reader。書き込みメソッドを持たない | 承認済みの案(ゲート3。2026-11-23。C の AAA-P-1・P-3 の実装形) | 4.8 |
| AAM-P-9 | Reader の戻り値は `Ok / Failed`(`mget` は文書ごと)。失敗の分類(例外 → 種別)と部分的な失敗(`docs[i].error`・`_shards.failed`・`timed_out`)の判定は `infrastructure` に閉じる | 承認済みの案(ゲート3。2026-11-23。C の AAA-P-25 の実装形) | 4.8・4.11 |
| AAM-P-10 | Crawler クライアント: 6 操作だけ、返り値 4 種、`config_invalid` の分解・例外分類をこの層に閉じる | 承認済みの案(ゲート3。2026-11-23。C の AAA-P-10〜14 の実装形) | 4.9 |
| AAM-P-11 | `crawler_mapping`: B 9.2 の表をデータとして持ち、`translate` で適用(EP-07 の 404 写像を含む) | 承認済みの案(ゲート3。2026-11-23。C の AAA-P-12・P-14。AAPI-P-39 に依存) | 4.7 |
| AAM-P-12 | プローブの置き場: urllib3 の `GET`(`crawler`・`indexer` の `/healthz`、`web` の `/admin/`、任意コンポーネント)は `infrastructure/probes`、opensearch の `cluster.health` は `infrastructure/opensearch`(`opensearchpy` の所有者を 1 つに保つ)。共有の `ProbeOutcome` は `common`。`urllib3.exceptions` の型だけは `infrastructure.opensearch` の `failure.py`・`health_probe.py` が import する(R5) | 承認済みの案(ゲート3。2026-11-23。C の AAA-P-26〜28・P-40 の実装形。A 3章の import 場所と BAPI-P-22 に従う) | 4.8・4.10 |
| AAM-P-13 | `common` の中身(時計・日時・`Ok / Failed`・`BlockingRunner`・URL 検証・ログ・`ProbeOutcome`・HTTP の共通規約) | 承認済みの案(ゲート3。2026-11-23) | 4.11 |
| AAM-P-14 | 設定の流儀: `config.py` が `Settings` を読み、各モジュール(`infrastructure.*`・`admin`)の設定 dataclass に詰めて `ApiConfig` にする(入口は `load_config()`。実装済み)。モジュールは `config.py` に依存しない。`server` の設定 dataclass は作らない | 承認済みの案を実装に合わせて変更(HO-51。2026-11-23)。元の区分: 承認済みの案(ゲート3。2026-11-23。Crawler・Indexer の流儀。環境変数は C 7章)。`server` の設定を外した(HO-51。2026-11-23) | 4.1 |
| AAM-P-15 | `main.py` の起動順・停止順(外部へ接続しない。生のクライアントは `infrastructure` の生成関数が作り、`main` が呼ぶ)。uvicorn は `log_config=None`・`access_log=False`、ワーカー数は指定しない | 承認済みの案(ゲート3。2026-11-23。C 8.4 の実装形) | 4.1・5.9 |
| AAM-P-16 | OpenAPI JSON の書き出しの入口 `admin/openapi_export.py`(接続を持たない依存で `app.openapi()`。公開の既定は無効のままでも書き出せる) | 承認済みの案(ゲート3。2026-11-23。方針は承認済みの案: BAPI-P-10。ゲート2) | 5.9 |
| AAM-P-17 | Search API・MCP との同居の境界: `search/`・`mcp/` は `admin/` と並ぶ兄弟。`infrastructure`・`common` を共有。機能パッケージどうしは依存しない。足すのは `main` の組み立て(`create_app` の `routers`・`mounts`)と許可表の行(`FEATURE_PACKAGES`) | 承認済みの案を実装に合わせて変更(HO-51。2026-11-23)。元の区分: 承認済みの案(ゲート3。2026-11-23。A 7章。境界だけで設計はしない)。足す先を `server` のマウントから `main` の組み立てに改めた(HO-51。2026-11-23) | 3・6 |
| AAM-P-18 | 依存ルール R1〜R12 と許可表(`infrastructure` は `common.http` を import しない) | 承認済みの案(ゲート3。2026-11-23) | 6 |
| AAM-P-19 | 読み取り専用の検査は**許可リスト方式**(Indexer の `test_write_rules.py` は拒否リスト方式。名前が許可リストの外なら失敗) | 承認済みの案(ゲート3。2026-11-23。C 2.3(3)・11章 8 に従う) | 6・7 |
| AAM-P-20 | テスト構成(`architecture`・`fakes`・`contract`・モジュール別)と、C 11章の 16 観点の配置 | 承認済みの案(ゲート3。2026-11-23。C 11章に依存) | 7.1・7.3・7.4 |
| AAM-P-21 | 偽物の水準: 生のクライアント(台本)・Reader・Crawler クライアント・ローカル HTTP スタブ・`InlineRunner`・時計 | 承認済みの案(ゲート3。2026-11-23) | 7.2 |
| AAM-P-22 | 依存パッケージ(`pyproject.toml`): `fastapi>=0.143.2`・`uvicorn`・`pydantic`・`pydantic-settings`・`opensearch-py`・`urllib3`(直接 import するので明記)・`anyio`(同)。dev: `httpx2`・`pytest`・`ruff`。パッケージ管理は uv・hatchling | 承認済みの案(ゲート3。2026-11-23。`fastapi` の下限は BAPI-P-8。他は `apps/crawler` に揃える。BAPI-P-11・P-21 に依存) | 3 |
| AAM-P-23 | サブアプリのマウント下の共通ハンドラ・アクセスログの設置: `create_app` がサブアプリにも `install_common_http(app, log_access=False)` を設置し(例外の吸収・統一エラー形式。`no-store` は外側が付ける)、**アクセスログは外側の middleware だけが、サブアプリの処理後に 1 回出す**(AAM-K-5) | **確定(AAM-K-5 に移した。ゲート3の承認済みの案からユーザー回答で変更。2026-11-23)**。確定した方式は AAM-K-5。**ゲート3で承認した分担(外側とサブアプリの両方に設置し、外側はサブアプリ担当のパスを除く。サブアプリ側がログを出す)を、ユーザー回答(2026-11-23)で逆にして確定した**(BAPI-P-9 の帰結。旧 AAM-U-2 を確定。出典は AAM-K-5 の欄) | 4.2 |
| AAM-P-24 | `services/lock_view`・`stalled_check` を共通手順として独立させる(EP-02・09・10 と 409 の付随情報で共有) | 承認済みの案(ゲート3。2026-11-23。C 4.6・5.1・5.2 の実装形) | 4.5 |
| AAM-P-25 | ファイル名は目安。追加・改名に改版は要らない(境界・入口・依存の変更は要る) | 承認済みの案(ゲート3。2026-11-23。Crawler の流儀) | 1・3 |
| AAM-P-26 | `Cache-Control: no-store` は `/api/` の応答にだけ付ける(静的アセット・`/healthz` は対象外) | 承認済みの案(ゲート3。2026-11-23。A 5.1 の BAPI-P-16 の実装形) | 4.2・4.11 |
| AAM-P-27 | `BlockingRunner.run_all` は、期限を過ぎた呼び出しを `abandon_on_cancel=True` で放棄して戻る(スレッドは枠の外に残りうる)。HTTP のプローブは `Timeout(total=…)` | 承認済みの案(ゲート3。2026-11-23。C の AAA-P-42 の実装形) | 4.10・4.11 |
| AAM-P-28 | uvicorn の停止の流儀: 閉じる契機は Indexer と同じ lifespan の終了(Crawler は `lifespan="off"` で `close_clients` を呼ぶ型)。`timeout_graceful_shutdown`(Crawler は指定、Indexer は未指定)は、指定する場合は compose の `stop_grace_period`(既定 10 秒)より短い値にする。既定は未指定(Indexer と同じ)で、実装は指定していない(`main.py`) | 承認済みの案(ゲート3。2026-11-23。R4 S-3。実物: `apps/crawler/src/loreley_crawler/main.py` の `http_server_options`、`apps/indexer/src/loreley_indexer/main.py`) | 4.1・5.9 |
| AAM-P-29 | 一覧の EP の `unavailable` は行単位: `SourceListItem`・`JobListItem`・EP-11 の各行の DTO が行の `unavailable` を持ち、`failures/unavailable.py` は単一応答の最上位用と一覧の行用の 2 関数に区別する。`services` は読み取りの結果を行の ID で持ち、行ごとに失敗を帰属させる(1 回の読み取りの失敗は全行) | 承認済みの案(ゲート3。2026-11-23)の修正(PR #10 のレビュー指摘への対応。B の AAPI-P-42・C の AAA-P-45 の実装形。AAM-P-4・P-7 の修正) | 4.4・4.5・4.7・5.8 |
| AAM-P-30 | **EP-15 の中継の層**: `infrastructure/opensearch/request_relay.py` に `OpenSearchRequestRelay`(公開は `get`・`head`・`close`。送信は private の `_send_once` の 1 か所)と Protocol(`ports.py`)を置き、サービス `admin/services/opensearch_request.py` が呼ぶ。失敗は `Ok / Failed` ではなく例外で返し、通信の例外(接続・タイムアウト・読み取り中の切断など)は中継の層が `RelayUnavailableError` に包み、サービスが 503 に写す(ガード違反の専用例外は 500 `internal_error`。C の AAA-U-14)。Reader・`readonly_client.py`・7 つの許可リストは変えない | 案(0002 で決めた内容。ユーザーの個別確認はしていない)。C の AAA-P-47 の実装形。**実装で確定(2026-12-03。ユーザーの確認ではない)**: 通信の例外の包み方(当初案は「そのまま送出」)、ガード違反の 500、`common/request_path.py`、`RELAY_RESPONSE_MAX_BYTES` の置き場所 | 3・4.5・4.8・5.10 |
| AAM-P-31 | **R5 と R8 の改訂**: `urllib3` の import を `request_relay.py` の 1 ファイルに限って許す(`LibraryOwners.files`。他の `infrastructure/opensearch` のファイルは拒否)。R8 に検査 (f) を足す(既存の (a)〜(e) は変えない。内容は R8) | 案(0002)。C の AAA-P-48 の実装形。**実装で確定**: R5 は属性アクセスの参照で所有者の追加を避けた。R8 (f) の検出器の名前と範囲は R8 の行 | 6章 R5・R8 |

### 8.4 未決・実装時確認(AAM-U)

| ID | 内容 | 決める場所 |
| --- | --- | --- |
| AAM-U-1 | `anyio` の版と、`CapacityLimiter`・`to_thread.run_sync` の `abandon_on_cancel`(または旧 `cancellable`)の挙動(4.16.0 は既定 `False`、`True` で取消時にトークンが返ることを確認済み)。放棄後に残るスレッドの数と時間(C 6.1・AAA-U-10)。**確認済み(2026-12-06。Issue #39 のタスクで実装とテストを読んだ。テストは再実行していない)**: `uv.lock` は anyio 4.16.0(`pyproject.toml` は `anyio>=4.16,<5`)。`BlockingRunner.run` は既定(`abandon_on_cancel=False`)で、キャンセルされてもスレッドの終了まで戻らない(`common/concurrency.py:51-53`。`tests/common/test_concurrency.py:200`)。`run_all` は `abandon_on_cancel=True` で、放棄した呼び出しの枠は放棄の時点で返り、スレッドは自身の終了まで走る(`concurrency.py:55-82`。`test_concurrency.py:248・271`)。放棄後に残るスレッドの数と時間は、C の AAA-U-10(閉じた。C 6.1)。**他の版での挙動は未確認**(8.1) | 確認済み(4.16.0 のみ。範囲 `>=4.16,<5` の他の版は未確認) |
| AAM-U-2 | **確定(AAM-K-5 に移した。2026-11-23)**。元の内容: サブアプリのマウント下で、アクセスログのルートのテンプレートを 1 回だけ出す方法、例外ハンドラの適用範囲、外側の 404 とサブアプリの 404 の形の一致(BAPI-U-2 の一部) | 基盤の実装・テストで確定(`tests/server/test_mounts.py`)。残る未検証(入れ子のマウント・サブアプリへの `FastAPI(root_path=…)`)は 4.2 に書き、BAPI-U-2(A 10.4)に引き継いだ。BAPI-U-2 のうち、サブアプリのマウントでの OpenAPI の `servers`・`paths` は確認済み(`admin/app.py:167-168` で `servers` を固定し `root_path_in_servers=False`。`tests/admin/test_openapi.py`・`tests/server/test_admin_openapi.py`)。入れ子のマウントとサブアプリへの `FastAPI(root_path=…)` は未検証のまま(A 10.4 の BAPI-U-2 は未決) |
| AAM-U-3 | FastAPI の 422(`RequestValidationError`)を A 5.2 の `details.errors`(`field`・`reason`)に変換する対応表(`pydantic` の `type` → `required`・`type`・`format`・`range`・`unknown_field`・`unsupported`・`exclusive`)の網羅 | 実装時 |
| AAM-U-4 | AST 検査の限界(動的な import・呼び出し・代入し直したクライアント・低水準の呼び出し)と、R6 の「型だけ import」の機械検査できなさ。許可リストの対象を `readonly_client.py` に限る妥当性 | 実装時。必要なら Reader 単位の追加検査 |
| AAM-U-5 | `FakeOpenSearchClient` はクエリの意味を実行しない。クエリの正しさは結合テストが頼り(C の AAA-U-1〜3)。(結合テストは実装済み。C の AAA-U の状態は本改訂で変えないため、状態は据え置き。7.4) | 結合テストの設計 |
| AAM-U-6 | Search API・MCP を足すときの、`infrastructure/opensearch` の許可リスト・Reader の置き場所(共有か機能別か)・`main` の組み立て(`create_app` の `routers`・`mounts`)・ミドルウェアの共有の再検討(BAPI-U-3・U-4) | 別タスク |
| AAM-U-7 | `openapi_export.py` が外部へ接続せずに書き出せること、E の型生成手順(ビルド前に実行・生成物のコミット)との整合。**確認済み(2026-12-06。Issue #39 のタスクで実装とテストを読んだ。テストは再実行していない)**: `admin/openapi_export.py` は、どこにもつながらない代役の依存で `create_admin_app` を組み立て、環境変数の設定なし・外部への接続なしで書き出す(`openapi_export.py:1-12,44-80`)。`tests/admin/test_openapi_export.py` が、ネットワークを禁止しても成功すること・出力が安定していることを確かめる。E の型生成との整合: `apps/web/scripts/gen-api.sh:13` が `python -m loreley_api.admin.openapi_export` で `apps/web/openapi/admin-v1.json`(コミット済み)を書き出し、`openapi-ts` で生成する。**ビルドの前に自動では実行しない**(`npm run build` は `gen:api` を呼ばない。API の定義が変わったら手で `npm run gen:api` を実行する)。最新であることは、CI の `gen:api:check`(`apps/web/scripts/gen-api-check.sh`。`.github/workflows/ci.yml:160`)が確かめる(E v0.6 の 5.2・11.2) | 確認済み(実装。E v0.6 と整合) |
| AAM-U-8 | `BlockingRunner.run_all` の API(期限・結果の型)と、`services.dashboard` が `run` を並行に呼ぶ代案との比較。**一部確認(API は確認済み。代案との比較の記録はない)(2026-12-06。Issue #39 のタスクで実装とテストを読んだ。テストは再実行していない)**: 採用した形は `run_all(category, calls, deadline_seconds) -> list[T | Abandoned]`(`common/concurrency.py:55-82`)。結果は `calls` と同じ順で、期限までに終わらなかった呼び出し(枠待ちを含む)は `Abandoned`、呼び出しが例外を出したときは、他が終わった(または期限が来た)後に最初の例外をそのまま送出する(`tests/common/test_concurrency.py:216-352` の `test_run_all_*`)。`services.dashboard` は `runner.run_all` を 1 回呼ぶ(`admin/services/dashboard.py:84`)。実装時の決定は実装タスク `20261123_implement_admin_api` の 0004。**代案との比較を書いた記録は見つからなかった**(採用した形が実装済みで、テストが固定していることだけを確認した。比較は未確認のまま残る) | 一部確認(API は確認済み。代案との比較の記録はない) |
| AAM-U-9 | R9 の AST 検査で、`Depends` に渡す関数を追う方法と限界(`Depends(...)` の引数が名前でない書き方、別名での登録)。ルート関数の `async def` の検査と `Depends` の検査は、どちらも `tests/architecture/test_http_rules.py` に実装済み(検出できない書き方は、そのファイルの説明に書いてある)。**確認済み(2026-12-06。Issue #39 のタスクで実装を読んだ。テストは再実行していない)**: `Depends` に渡す関数を名前で定義に結び付けて `async def` を検査し、クラスを渡した依存関係・名前でない式・別名での登録は検出できないことを、ファイル冒頭に書いてある(`tests/architecture/test_http_rules.py:1-19`。検査は `:307` の `test_dependencies_passed_to_depends_are_all_async`) | 確認済み(実装。`test_http_rules.py`) |
| AAM-U-10 | R5 の最長一致: `request_relay.py` が `urllib3.exceptions` を import する場合、`urllib3.exceptions` の所有者にも `files` を足す必要がある(検査器は長く一致したキーだけを見る。要確認)。**確認済み(2026-12-03。実装)**: `request_relay.py` が `urllib3.exceptions` を import せず属性アクセスで参照するため、所有者の設定は不要だった | 確認済み |
| AAM-U-11 | R8 の既存の (a)(送信の呼び出しの検出)が `request_relay.py` の送信呼び出しを誤検出しないこと、(f) の検出器の細部(`SEND_METHOD_NAMES` の扱い、`_send_once` の引数の位置)。**確認済み(2026-12-03。実装)**: (a) は `request_relay.py` を誤検出せず、(f) は `EXCHANGE_METHOD`(`_send_once`)と `SEND_METHOD_NAMES` を使う | 確認済み |

### 8.5 C・B への対応

**C 本文中の「(D)」の注**(C に書かれた、D に委ねた事項)の割り当て:

| C 本文中の「(D)」の注(C の章) | 本書 |
| --- | --- |
| C 0・10: モジュール・ディレクトリ・依存規則・パッケージ構成は D が正本 | 3(ディレクトリ)、4(各モジュール)、6(依存ルール) |
| C 1 の原則 7: 外部の仕様への依存を読み取りの層・Crawler クライアントの層に閉じ、導出は純粋な関数にする | 4.6・4.8・4.9、R7(6章) |
| C 2.3(2): Reader は書き込みのメソッドを持たない(型で書けない構成) | 4.8(ラッパー・Reader の Protocol)、R8 |
| C 2.3(3): クライアント由来の呼び出しの名前の機械検査(AST。限界つき) | R8(6章)、7.1(`test_read_only_rules.py`)、AAM-U-4 |
| C 2.3(6)(v0.3): EP-15 の中継の層の保証(送信 1 か所・リテラルのメソッド・R5 の許可・限界) | 4.8(4)、R5・R6・R8 (f)(6章)、7.1・7.3 |
| C 4.4: Crawler 写像は B 9.2 と 1 対 1 の表(データ)で保守する | 4.7(`crawler_mapping/table.py`) |
| C 5 冒頭・5.0: 導出は純粋な関数。`now` は引数。テストでは差し替える | 4.6、R7(6章)、4.11(`clock.py`)、7.2(時計) |
| C 8.6: `Ok(値)` / `Failed(理由コード)` で持ち、例外を呼び出し側に漏らさない | 4.8(Reader)、4.11(`results.py`)、4.7(`failures`) |
| C 11: 偽物(`tests/fakes/`)の置き方 | 7.1・7.2 |
| C 7.2: `WEB_URL`(`web` の確認先。環境変数の名前は HO-55 で決めた。`WEB_DIST_DIR` の既定を決めた AAA-P-43 は C v0.5 で廃止。A 9.3 の G3-16 は v0.4 までの確認記録) | C 7.2 の `WEB_URL`(必須。`http` だけ・パスなし。確認先は `{WEB_URL}/admin/`)を、本書は 4.1(`config.py`)・4.10 で使う |

**C の各章と本書(参考)**:

| C の章 | 本書 |
| --- | --- |
| 2.3 読み取り専用の保証 5 層 | R8(6章)、4.8(ラッパー)、4.9(6 操作)、7.3 |
| 3.8 EP-15 の中継(v0.3) | 4.8(4)、4.5(`opensearch_request`)、5.10 |
| 3 データアクセス(R-1〜R-12、3.4、3.5、3.6、3.7) | 4.8(Reader・`queries.py`・`connection.py`)、4.6(`cluster_view`)、7.3(契約テスト) |
| 4 Crawler 連携(4.1〜4.8) | 4.9(クライアント)、4.7(写像)、5.1・5.2・5.4 |
| 5 導出(5.0〜5.11) | 4.6(ファイルと B の応答項目の対応)、4.5(`lock_view`・`stalled_check`)、5.11(EP-05 の `rerun_of`。v0.4) |
| 6 死活判定 | 4.10・4.8(`health_probe`)、4.5(`dashboard`)、5.5 |
| 7 設定 | 4.1(`config.py`)、3(各モジュールの `config.py`) |
| 8 エラー処理・並行性(8.1〜8.6) | 2.2、4.5、4.11(`concurrency`・`http`)、4.2(`/healthz`) |
| 9 仮値・固定の上限 | 4.7(`admin/base/constants.py`)。可変の値は 4.1 の設定 |
| 11 テスト観点 | 7.3(16 観点の配置) |

**B の EP とモジュール**: EP-01〜15 は 4.3 の表(ルーター・サービス)と 4.5 の表(読み取り単位・導出)に割り当て済みで、5章の冒頭の表でシナリオに対応する。

### 8.6 既存設計との不整合(I-n)と、A・B・C への修正依頼

| ID | 内容 | 本書での扱い |
| --- | --- | --- |
| I-110 | Crawler の `tests/architecture/dependency_rules.py`(`EXTERNAL_LIBRARY_OWNERS`)は、`urllib3` の所有者を `infrastructure.indexer_client` だけとし(モジュール単位・トップレベル名で判定)、`opensearch` に `urllib3` を使わせない前提(C の I-92) | 本書は `urllib3.exceptions` の型だけを `infrastructure.opensearch` の 2 ファイルに許す(R5)。検査器は、サブモジュール名とファイル単位の例外を扱えるよう拡張する(Crawler の検査器をそのまま写すだけでは足りない。実装済み: `LibraryOwners.files`。I-111) |
| I-111 | I-110 の検査器の拡張(`urllib3.exceptions` のファイル単位)に加え、EP-15 の中継の層は `urllib3` の本体を使う | `request_relay.py` の 1 ファイルに限り許す(R5。AAM-P-31。A v0.2 の HO-39。C の I-94)。**実装で確定**: `LibraryOwners.files` に `request_relay.py` を追加した |

D の作成で出た A・B・C への整合の修正依頼(「状態」は、R2 の対応時点の A・B・C を読んで確認したもの。依頼の内容は R2 の指摘(作業記録 0027 I-9)による):

| # | 依頼先 | 内容 | 理由 | 状態 |
| --- | --- | --- | --- | --- |
| 1 | A 3章・7章 | `urllib3` を import してよい場所を「Crawler クライアントと HTTP のヘルスプローブ」に限り、`cluster.health` のプローブは opensearchpy(`infrastructure.opensearch`)で行うと区別して書く。`urllib3.exceptions` の型だけ `infrastructure.opensearch` に許す | AAM-P-12・R5。R2 I-3・I-9 | A 3・7 に反映済み(BAPI-P-22) |
| 2 | A 5.4 | タグは 6 種で、EP-06・08 は `sources`、EP-07 は `jobs`。B の領域「クロール操作」は章立ての区分でタグではない | AAM-P-4。R2 I-9 | A 5.4 に反映済み(BAPI-P-23) |
| 3 | A 7章 | 「Repository」を Reader(許可リストのラッパー)に | 本書の語。R2 I-9 | A 7 に反映済み |
| 4 | A 4・8 | 索引名の渡し方(検索エイリアスは init の `SEARCH_INDEX_ALIAS` と Indexer の変数と同じ。init の `SEARCH_INDEX_NAME` は実体名で別物) | C の I-90・I-93。R2 I-7 | A 4・8 に反映済み |
| 5 | A 4 | `CRAWLER_URL`・`INDEXER_URL` は MVP では `http` 限定 | C の AAA-P-41。R2 S-1 | A 4 に反映済み(BAPI-P-24) |
| 6 | A 4 | `WEB_DIST_DIR` の既定は C 7.2(`/app/web`) | C の AAA-P-43。R2 S-8 | A 4 は「既定 `/app/web`(C 7.2。AAA-P-43)」に更新済み(R4 I-3)(v0.3 の注: A v0.5 で `WEB_URL` に置き換わり、AAA-P-43 は廃止) |
| 7 | A 5.1 | `Cache-Control: no-store` は `/api/` の応答だけで、静的アセットは対象外 | AAM-P-26。R2 S-12 | A 5.1 に反映済み |
| 8 | A 5.5 | uvicorn は `log_config=None`・`access_log=False` で起動すると 1 文足す(任意) | 4.1。R2 I-4 | A 5.5 に反映済み(uvicorn は `log_config=None`・`access_log=False` で起動し、自前でアクセスログを出す) |
| 9 | A 5.6 | `retry_on_status` は `(429, 500, 502, 503, 504)` の 5 値で、「429・5xx」より狭いと書く | C の AAA-P-8。R2 I-8 | A 5.6 に反映済み(再試行するステータスは 5 値で「5xx すべて」より狭いと明記) |
| 10 | B 2.12・9.1 | パス ID の符号化は `quote(safe="")` の後に `.` を `%2E` に置換 | 4.9(`routes.py`)。R2 I-1 | B に反映済み(AAPI-P-24) |
| 11 | C 2.3(2)・6.2 | 「Repository」を Reader に。`opensearch` のプローブの置き場は `infrastructure/opensearch`(`health_probe.py`) | 本書 4.8・4.10。R2 I-9 | C に反映済み(R2 の対応) |
| 12 | A 9章 HO-39 | `urllib3` をファイル単位で許す対象に `request_relay.py` を加える(検査器の拡張の範囲) | AAM-P-31・I-111 | A v0.2 に反映済み(v0.2 の改訂) |
| 13 | A 9章 HO-7 | 中継 EP(EP-15)の追記 | B 7.2・C 2.3 (6) | A v0.2 に反映済み(v0.2 の改訂) |

C からの依頼(`null` を許す型、`source_missing` ほか)は、A・B に反映済み(作業記録 0020)。

### 8.7 ゲート3(2026-11-23)で承認した案

AAM-P のうち(v0.1 の ID に限る。v0.2 の新規 ID(AAM-P-30・P-31、AAM-U-10・U-11、I-111)は案のまま)、区分が「案」だったもの(実装形が案を含むものを含む)は、すべてゲート3(2026-11-23)で現案どおり承認され、「承認済みの案(ゲート3。2026-11-23)」になった(A 9.3 の G3-22 に重点案、G3-23 に残りの ID の列挙と回答がある)。特に確認した点:

| ID | 確認の要点 |
| --- | --- |
| AAM-P-2・P-17 | 層の並びと、`search`・`mcp` が兄弟として並ぶこと(足すのは許可表の行と、`main` の組み立て。ゲート3の時点では `server` のマウントだった。2026-11-23 の基盤の実装で `main` の組み立てに改めた。HO-51) |
| AAM-P-5 | `async def` + `BlockingRunner`(区分別の上限)。`anyio` を `common` に閉じること。`Depends` も `async def` にすること。`web` の確認だけ枠に渡さない例外(R9)(ゲート3の時点の確認事項。v0.3 の注: G4-4 で `web` も `probe` の枠を通る形に変わり、例外はなくなった。AAM-P-5) |
| AAM-P-8・P-19 | 許可リスト方式のラッパーと検査(Indexer の拒否リスト方式からの変更) |
| AAM-P-12 | opensearch のプローブを `infrastructure/opensearch` に置くこと(`opensearchpy` の所有者を 1 つに保つ)。`urllib3.exceptions` の import を `infrastructure.opensearch` の 2 ファイルに限って許すこと(R5。I-110。C の AAA-P-40・A の BAPI-P-22 と同じ) |
| AAM-P-10・P-11 | `config_invalid` の分解・例外分類を Crawler クライアントに、Admin 固有の写像を `crawler_mapping` に分けること |
| AAM-P-15 | uvicorn の起動引数(`log_config=None`・`access_log=False`)と、想定外の例外を再送出しないこと(ID・例外メッセージをログに出さないため) |
| AAM-P-16 | OpenAPI JSON の書き出し(`openapi_export.py`。方針は承認済みの案 BAPI-P-10 で、実装形を確認) |
| AAM-P-4 | `admin.routers` のタグを 6 種にすること(EP-06・08 は `sources`、EP-07 は `jobs`。A の BAPI-P-23 と同じ) |
| AAM-P-22 | 依存パッケージ(`anyio`・`urllib3` を直接 import として明記すること) |
| AAM-P-23 | サブアプリのマウント下の共通ハンドラ・アクセスログの設置。ゲート3では「外側と `admin` の両方に設置し、外側は担当のパスを除く」を承認したが、**2026-11-23 のユーザー回答で、アクセスログは外側だけが出す方式に変更して確定した**(AAM-K-5。サブアプリには `log_access=False` で設置) |
| AAM-P-29 | 一覧の `unavailable` を行単位にする DTO と、組み立ての 2 関数の区別(PR #10 のレビュー指摘への対応。AAPI-P-42) |
| AAM-P-26・P-27 | `no-store` を `/api/` の応答にだけ付けること、EP-13 の期限後に確認のスレッドを放棄すること(枠の外に残る) |
| AAM-P-28 | uvicorn の停止(lifespan 方式)と、`timeout_graceful_shutdown` を指定するか(既定は未指定) |
| AAM-P-21 | 偽物を 2 水準(生のクライアントは台本、Reader は障害注入)にし、クエリの意味は結合テストに任せること |

### 8.8 この文書が決めないこと

- 各ファイルの関数・クラスの詳細な署名(実装で決める)。
- EP・DTO・code・Crawler 写像(B)、導出の定義・クエリ形・環境変数・仮値(C)、エラー形式・共通 code(A)。
- Search API・MCP のモジュール構成。
- 結合テスト(実 OpenSearch・実 Crawler)の構成。
