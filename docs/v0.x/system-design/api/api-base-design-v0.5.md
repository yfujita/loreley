# api 共通基本設計 v0.5

- 版: v0.5(v0.4 に残っていた Web UI の配信担当(`api` が静的配信する)・`api` の publish・`WEB_DIST_DIR`・`app.frontend()` などの古い記述を、実装済みの現状に合わせて訂正した差分改訂。**設計の変更ではない**。Web UI は `web` コンテナ(Nginx)が配信して `/api/` を `api` へプロキシし、`api` は静的配信も publish もしない。`web` の死活は `{WEB_URL}/admin/` の HTTP 確認(2xx で normal)。9 章の HO-53〜57・HO-59・HO-65 は対応済みにした。ID・節番号・設計の値(fastapi の下限 `>=0.143.2` ほか)は変えていない。決定の区分と、変更した節・変えていないものは改訂履歴(v0.5)。HO-34・36・37・40・41 は実装済みだが状態が古く、本版の更新範囲外のため状態を変えていない)
- 版(v0.4): 以下は v0.4 の記述(当時の記録で、変えていない)。v0.4(v0.3 に、タイムアウト・リトライ・猶予の値の見直し(Issue #13)の結果を反映した差分改訂。**値は変えていない**(「値を変えない」ことの承認と、各値の妥当性の確認は別。項目ごとの区分は改訂履歴(v0.4)の「確定の区分」)。5.6 に実測・計算の根拠を足し、BAPI-U-6 を閉じ、HO-9 の U-10・HO-45・HO-47・HO-48 のタイムアウト関連を更新し、他文書への追従を HO-71 に追加した。共通の規約・エラー形式・環境変数の命名は変えていない)。以下は v0.3 の記述: v0.3(v0.2 に、削除の再実行の検証(Issue #38。EP-05 の任意クエリ `rerun_of`)への追従を加えた差分改訂。EP-05 の `rerun_of` は 2026-12-04 に実装済みで、実装・結合テスト・Web UI の実機の確認結果を HO-70 に反映済み(「実装で確定」は実装または実機で確認した事実で、ユーザーの確認ではない)。共通の規約・エラー形式・環境変数の命名は変えていない)。以下は v0.2 の記述: v0.2(v0.1 に、EP-15(OpenSearch へのリクエスト中継)への追従を加えた差分改訂。EP-15 は 2026-12-03 に実装済み(実装・実機の確認結果を反映済み)。以下は v0.1 の記述: ドラフト。ゲート3(2026-11-23)の承認を反映済み。API 基盤(`apps/api`)は実装済み(PR #16)で、設計書は HO-51 により実装に追従した。Admin API(EP-01〜14)も実装済み(PR #18。結合テストは PR #19。確認 2026-11-26)だが、実装への追従改訂(本書の本文・B・C・D)は未実施で、9 章の申し送り(HO-52〜HO-68 ほか)として残っている。実装時確認事項も残る)
- 更新日: 2026-12-05
- 前版: [api-base-design-v0.4.md](./api-base-design-v0.4.md)(変更していない。v0.3 は [api-base-design-v0.3.md](./api-base-design-v0.3.md)、v0.2 は [api-base-design-v0.2.md](./api-base-design-v0.2.md)、v0.1 は [api-base-design-v0.1.md](./api-base-design-v0.1.md))
- 位置づけ: `api` コンテナ(Admin API・将来の Search API・MCP Server が同居する)の**共通の土台**を定める。コンテナ・プロセス構成、URL の名前空間、技術スタック、設定(環境変数)の命名、共通の HTTP 規約(**エラー応答の統一形式と共通 code**、時刻、OpenAPI の方針)、ヘルスチェックの位置づけ、構成の共通方針、compose への要求を書く。Admin API のエンドポイント・DTO・Admin 固有のエラー code・Crawler への写像は `admin/admin-api-v0.5.md`(以下 B)が正本。Search API・MCP Server の設計は本書の対象外(境界だけを書く)。
- 本書は **Admin 画面の詳細設計タスク(`20261122_create_admin_system_design`)の成果物**で、SD・PD・crawler / indexer 設計を変更しない。既存設計と食い違う点・追従改訂が要る点は 9章(申し送り一覧 HO-1〜HO-71。ゲート3の確認事項と回答 G3-1〜G3-23)に集約し、本書の他の章は該当する HO 番号で参照する。
- 改訂履歴(v0.5。2026-12-05): **Web UI の配信担当と `api` の publish に関する古い記述の訂正**(GitHub Issue #54。出典: タスク `20261205_fix_stale_design_doc_descriptions` の作業記録 0001〜0006、ユーザー回答 Q1(2026-12-05。HO-59・HO-65 の全体を #54 で直す)と、作業プランの P-6(HO-53〜57 を、ファイルで確認できた範囲で「対応済み」に更新する。プラン承認時 2026-12-05))。**設計の変更ではなく、実装済みの現状への訂正**。v0.4 までの本書の本文は、v0.1 のとおり「`api` が Web UI を静的配信し(`app.frontend()`)、`api` を `127.0.0.1` に publish し、`WEB_DIST_DIR` を持つ」と書いていた(9 章の HO-59 が、配信が `web` に変わった(ゲート4。G4-1・G4-2)ことへの追従改訂を申し送っていた)。実装は、`web`(Nginx。`apps/web/nginx/default.conf`・`apps/web/Dockerfile`)が `/admin/` を配信して `/api/` を `api` へプロキシし、`api` は静的配信も publish もせず(`deploy/compose/compose.yaml`)、`web` の死活は `{WEB_URL}/admin/` の HTTP 確認(2xx で normal)である。本版はこの現状に本文と 9 章を合わせた。ID・節番号・設計の値(fastapi の下限 `>=0.143.2`、BAPI-U-4 の未決)は変えていない。
  - **決定の区分**: (a) 「実装で確定」は、実装・ファイル(`ls`・`grep`・該当ファイルの読解)で確かめた事実で、ユーザーの確認ではない。`web` の Nginx の設定(`/admin/` の `try_files`、`/admin/assets/` の欠落は 404、`/admin/assets/` 以外の欠落は `index.html` の 200(許容)、`/admin` の 301、`/` の 302(暫定)、`/api/` のプロキシ)、`api` は `ports` を持たず `web` だけ `127.0.0.1:${WEB_HOST_PORT:-8090}:80`、`LORELEY_API_WEB_URL: http://web:80`、`web_url` は必須で `http` だけ(`config.py`)、確認先 `{WEB_URL}/admin/` を 2xx で normal・リダイレクトに従わず他と同じ `probe` の枠で確認(`dashboard.py`・`http_probe.py`)、`api` のイメージが Web を含まないこと、`apps/api` に `WEB_DIST_DIR`・`web_dist`・`static_web`・`app.frontend()` が 0 件であること、`servers` の固定と `paths` が相対であること(`admin/app.py`)、`no-store` が `/api/` の応答だけであること。(b) ユーザー決定は 2 つ: Q1(HO-59・HO-65 の全体を #54 で直す)、P-6(HO-53〜57 の状態を更新する。範囲はユーザー承認済み)。**HO-53〜57 の「対応済み」は、根拠のファイル(状態欄に確認日 2026-12-05 と path:行を書いた)を読んだ確認で、ユーザーの確認ではない**。(c) BAPI-K-2 は、内容を「`web`(Nginx)が配信」にし、区分を確定(ユーザー指示 2026-11-26。0003)に更新した(HO-2・HO-59 の方針どおり。再確認ではない)。BAPI-P-2・P-14・P-19 は区分を承認済みの案のまま、内容を G4-1・G4-2 と実装に合わせて訂正した(再承認ではない)。BAPI-P-8 は値も区分も変えず、理由の欄に「当初の理由は `app.frontend()`。配信が `web` に移った後も値は変えていない」と書いた。BAPI-U-1 は ID を残して「消滅(後継 HO-58)」とした(HO-48 の v0.2 の記述と HO-59 の方針)。BAPI-U-2 は状態を未決のまま、内容の欄と「決める場所」を、確認済みの範囲(`servers`・`paths`)と未検証の範囲(入れ子のマウント・サブアプリへの `FastAPI(root_path=…)`)に合わせて直した(根拠は作業記録 0003 の 8 章)。(d) **BAPI-P-2 の「静的ファイルの欠落は返さない」は、実装と食い違うので訂正した**(実装は `/admin/assets/` の欠落だけ 404 で、それ以外の欠落ファイルは `index.html` の 200 になり、これを許容する。設計の変更ではなく、実装・E 3.3 に合わせた訂正)。
  - **変更した節**: 冒頭の版・前版・関連文書の表(C=v0.5、D=v0.3、F=v0.6。B・E は v0.5 のまま)、1 章(範囲)、2.1(図に `web` の経路と `api` → `web` の確認を足した。BAPI-K-2)、2.2(`/admin/…` の行と `/` の行・BAPI-P-2・BAPI-U-1 の記述。BAPI-U-4 の未決は保った)、2.3(BAPI-P-14 の公開範囲)、3 章(BAPI-P-8 の理由の欄、配信の記述)、4 章(BAPI-P-24 に `WEB_URL`、`WEB_DIST_DIR` の行を `WEB_URL` の行に)、5.1(`no-store` と静的アセットの `Cache-Control`)、5.4(BAPI-U-2 の確認結果)、8 章(`api` のイメージ・publish・`LORELEY_API_WEB_URL`・`depends_on`)、9.1(読み方・状態の付け方・#54 の 1 行)、9.2.11(冒頭、HO-53〜57・59・65 の状態)、9.2.14(HO-71 の状態欄に (7) の C 6.3 の解消)、9.3(G3-16 の関連列)、10.1(注のみ)、10.2(BAPI-K-2)、10.3(BAPI-P-2・8・14・19)、10.4(BAPI-U-1・U-2)。PR #79 のレビューの指摘で、2.3・8 章・BAPI-P-14 の「ホストへ公開するのは `web` だけ」を「Admin API・Admin View のホスト側の入口は `web` だけ(OpenSearch・Indexer は別に 127.0.0.1 へ公開している)」に直し(compose の OpenSearch 9200・Indexer 8000 の公開と合わせた)、HO-55 の状態欄を「対応済み(実装部分。`ComponentId` の説明文の更新は HO-60 に移管)」にした。9.2.11 の HO-54 の依頼文(当時の記録)の「ホストへ公開するのは `web` だけ」は変えていない。レビュー(document-reviewer)の指摘で、8 章の環境変数の箇条の索引名の渡し方の文(HO-35 対応済みなので「現在の compose は…渡していない」を現状に。C v0.5 と合わせた)と、3 章・7 章の「HTTP のヘルスプローブ」の列挙(`web` の `/admin/` の確認を足した。D の AAM-P-12 に合わせた)も直した。
  - **変えていないもの**: 各版の改訂履歴(v0.1〜v0.4)と版(v0.4)の行(当時の記録)、HO-2・HO-52・HO-58・HO-60・HO-66・HO-70 の状態、HO-47・HO-48・HO-51 の内訳など当時の記録(HO-51 の内訳の「`/admin/` の静的配信と `WEB_DIST_DIR`」「`Depends` の検査は未実装」「`ClientDisconnect` は admin 実装時に検討」を含む)、9.3・9.4 のゲートの記録(G3-16 は回答の列を変えず、関連列だけ)、10.1 の日付つきの確認記録(本文は変えず、注だけ)、8 章冒頭の「要求」としての書き方、ID・節番号・設計の値。
  - **状態を変えなかった HO**: HO-34・36・37・40・41 は、実装済みの部分があるのに状態が古い(HO-34 は `ports` を外したこと、HO-36・37 は `apps/web/Dockerfile` に Node のビルドを置いたこと、HO-40・41 は `web` への適用)。本版の更新範囲(Q1・P-6)の外のため、状態を変えていない。別 Issue の候補。
- 改訂履歴(v0.4。2026-12-05): **タイムアウト・リトライ・猶予の値の見直し**(GitHub Issue #13「全体のタイムアウト設計を見直す」。出典: タスク `20261202_review_timeout_design`)。全体の値(Web・Nginx・api・Crawler・Indexer・OpenSearch の約 58 項目)を棚卸しし、計算と実測で整合を調べた。**結論は、すべての値を変えない(現行の仮値のまま維持する)**。実測または計算で妥当性を確認できた項目は確定とし、構造的な問題が残る項目は暫定維持とした(下の「確定の区分」)。この版は、(a) 根拠(実測・計算と余裕の倍率)を書く、(b) 誤った記述を訂正する、(c) 値では直らない問題を別 Issue の対応方針として書く、ことだけを行う。共通の規約・共通 code・環境変数は変えていない。
  - **ユーザー承認 2026-12-05**: 値の変更なし(「値を変えない」ことの承認で、各値の妥当性の確認とは別。区分は次の「確定の区分」)。(1)クロール中の Indexer の再起動でジョブが失敗する問題は、値を変えず、運用の注意を書き、別 Issue(#71)で扱う。(2)`just_acquired` の猶予 60 秒は変えず、別 Issue(#70)で受付の窓を縮める。(3)別 Issue #70・#71・#72 を起票する。
  - **確定の区分**(PR #73 のレビューを受けて統一。出典: 作業記録 0014 の 3 章): 棚卸しした 58 項目(T-01〜T-58)の値は、すべて変えない(ユーザー承認)。「値を変えない」という決定と「値の妥当性が確認された」という判断は別で、項目は次の 4 つに分かれる。
    - **確定**: 実測または計算で妥当性を確認でき、根拠(余裕の倍率など)を書いた項目。
    - **暫定維持・別 Issue**: 構造的な問題が残る項目。値は維持するが、保証はない。Crawler の受付の期限(#70。`just_acquired` の猶予 60 秒、`api` → Crawler の応答 60 秒、`crawler` 区分のトークン待ち)、Crawler → Indexer の再試行(#71。共通の再試行 3 回・待ち 1 秒 → 2 秒)、全体の期限がない 3 箇所(#72。EP-15 の応答全体、uvicorn の graceful 停止、`api` の複数読み取りの EP)。
    - **未確認・現行値維持**: Web のクエリの既定(T-20)、Scheduler の判定周期 30 秒(T-48)、要約のタイムアウト・再試行(T-57)。測定も計算もしていない(追加の実測は求めない)。
    - **対象外**: 名前フィルタのデバウンス 250 ms(T-23。UI の入力補助)、skip・oversize の ID 件数の上限 10000(T-10。時間の値ではない)。
  - **計算値の位置づけ**: 本書と関連文書に出る、受付の窓 約 216 秒(30 + 93 + 93)、Store 層の 1 操作 約 93 秒・5 操作 約 465 秒、EP-05 `rerun_of` の約 83 秒、EP-02 の 80 秒、Crawler → Indexer のソース削除の 5,760 秒などは、**読み取りタイムアウト型(または接続タイムアウト型)の障害を仮定した条件付きの計算値**で、保証された上限ではない。読み取りタイムアウトは処理全体の期限ではなく、応答が少しずつ届けば延びる。ロック作成後に応答が失われた場合なども計算に含めていない。#70・#72 の設計で期限を設けるまで、これらを保証された上限として扱わない。すべての経路の上限を計算し直してはいない。
  - **変更した節**: 冒頭の版・前版・関連文書の表・ID 体系、5.6(実測の根拠と Crawler の応答 60 秒の結論)、9.1(読み方)、9.2.3 の HO-9(U-10)、9.2.9 の HO-45(起動時の回復の記述の訂正)、9.2.10 の HO-47・HO-48(タイムアウト関連)、9.2.14(新設。HO-71)、10.4(BAPI-U-6 を閉じる)。他の節・ID は v0.3 のまま。
  - **PR #73 の外部レビューへの対応(2026-12-05。値は変えない)**: (1)「確定」の言い方を上の「確定の区分」に統一した(5.6・HO-9・BAPI-U-6)。(2)計算値の位置づけを書いた(上の「計算値の位置づけ」)。(3)「使うスレッドの合計 32 ≦ スレッドプール 40」を、根拠がないので撤回した(AnyIO の既定 40 は、区分別の `CapacityLimiter` を使う本設計では全スレッドの共通の上限として効かない。C 8.1)。(4)関連文書の表の F を v0.5 にした。(5)HO-71 の残りを更新した(crawler-module-structure v0.7)。
  - **測定の限界**: 実測は 1 台の開発用 Mac(Docker VM は CPU 2・メモリ約 3.8 GiB、OpenSearch 3.9.0)での測定で、**通常時の桁の確認**である(各項目 5 回程度、障害は 1 回。統計的な保証でも負荷試験でもない)。測れなかったもの(接続タイムアウト型の障害、DNS の遅延、EP-05 `rerun_of` の約 83 秒(計算値)、受付の窓の途中の `orphan` 表示、ブラウザ側のタイムアウト、並行する複数ユーザーの負荷)は**実機未確認**で、本書では計算による値として書く。
- 改訂履歴(v0.3。2026-12-04): 削除ジョブの**再実行の検証**(GitHub Issue #38)への追従。失敗した古い削除ジョブから「削除を再実行」すると、同じ `source_id` で再登録されたデータソースを削除できてしまう問題を、Admin API の EP-05 `POST /sources/{source_id}/delete-jobs` の任意クエリ `rerun_of`(削除ジョブ ID)と 409 `delete_rerun_not_allowed` で防ぐ(出典: タスク `20261202_validate_delete_rerun_in_admin_api` の 0001・0002。B v0.4 の 3.5)。**本書の変更は HO-70 の新設に伴う範囲(下の「変更した節」)に限り、他の節・ID は v0.2 のまま**。共通の規約・共通 code・環境変数は変えていない。
  - **ユーザー回答 2026-12-04**(0001 の Q1〜Q3。0002 の U1〜U6 はすべて推奨案どおり承認): (Q1) 再実行の指定は EP-05 の任意クエリ `rerun_of`(削除ジョブ ID)。指定時だけ、対象が `deleting`・最新の削除ジョブの ID が指定と一致・そのジョブが `failed` であることを検証し、満たさなければ 409。指定なし(初回削除)は従来どおり。EP-05 が本文を読まない規約は維持し、再実行の専用 EP は作らない(G3-1 維持)。(Q2) 新しいエラー code を 1 つだけ(`details` なし)。対象のデータソースがなければ従来どおり 404 `source_config_not_found`。(Q3) EP-10 の `rerunnable` の導出は広げない(`source_delete` は `not_crawl` のまま。検証は EP-05 だけ)。(U1〜U6) 0002 の 3 章の推奨案を承認(U1=パラメータ名と形式不正の扱い、U2=code 名、U3=改版の範囲、U4=409 の UI 文面、U5=結合テストを足す、U6=前提 P4〜P10)。U3 により、改版は A(本書)と B だけとし、他の文書への追従は HO-70 に「未対応」として記録して Issue #39 に回す。
  - **案/実装で決めた内容**(0002 で決めた内容。ユーザーの個別確認は U1〜U6 の承認による。確定(`-K-`)にしていない): パラメータ名 `rerun_of`、形式不正は 400 `invalid_request`(`field=rerun_of`・`reason=format`)、code 名 `delete_rerun_not_allowed`(409。`retryable=false`)、検証の順序(B 3.5)、再実行できるのは削除ジョブが `failed` のときだけ(リース切れ=保存上 `running` は対象外)、検証から中継までの隙間は Crawler を変えずに受け入れること、`rerun_of` なしで API を直接呼ぶ場合は検証されない残存リスク(認証は Issue #12 の範囲。B 2.10)。新しい ID は B の AAPI-P-48(11.3)と、本書の HO-70(9.2.13)。
  - **実装結果の反映(2026-12-04。出典: タスク `20261202_validate_delete_rerun_in_admin_api` の 0005〜0008、実機の確認)**: 実装の後に、HO-70 の内容と状態を更新した。承認済みの仕様(0002 の 2・3 章)と、共通の規約・共通 code・環境変数は変えていない。**実装で確定**(実装または実機で確認した事実。ユーザーの確認ではない): 409 `delete_rerun_not_allowed` の `message` の固定文(B 3.5)、判定の純関数 `is_rerunnable_delete_job`、設定の読み取りを `status` に絞ること、結合テスト 41 件の通過と Web UI の実機の確認(いずれも B の改訂履歴(v0.4)と HO-70)。
    - **変更した節(実装結果の反映)**: 冒頭の版、9.2.13(HO-70 の内容と状態)。
  - **変更した節**: 冒頭の版・関連文書の表、0章の ID 体系、9.1(読み方)、9章の冒頭、9.2.13(新設。HO-70)。他の節・ID は v0.2 のまま。C・D・E・F・画面仕様・機能設計への追従は HO-70 に集約する(本改訂は変えない)。
- 改訂履歴(v0.2。2026-12-03): Admin API の EP-15 `POST /opensearch/request`(OpenSearch へ GET・HEAD だけを中継する。B v0.3 の 7.2)の追加に追従した(GitHub Issue #36。出典: タスク `20261202_add_opensearch_request_tab` の 0001・0002)。共通の規約・エラー形式・環境変数の命名・BAPI-K-* は変えていない。
  - **ユーザー回答 2026-12-03**: 送れるメソッドは GET・HEAD のみで、パスは任意(0001)。**設計レビュー後の確認(同日)**: 副作用のある GET(P1)を許容する。読める範囲は、認証なし・ローカルホストの信頼環境(PD §6.1)の範囲内として扱い、許可パスの絞り込みはしない(2.3・BAPI-U-8。DNS rebinding で読める範囲が EP-15 により任意のパスの GET・HEAD に広がることを含む)。
  - **案/実装で決めた内容**(ユーザーの個別確認はしていない。確定にしていない): `urllib3` の import をファイル単位で `request_relay.py` に許すこと(BAPI-P-25)。
  - **変更した節**: 冒頭の版・関連文書の表、1章(BAPI-K-8 の読み方の注)、2.3、3章・7章の外部ライブラリの所有、9章(HO-7・HO-39 の改訂、HO-69 の新設と状態の更新。9.2.12)、10.3(BAPI-P-25)・10.4(BAPI-U-7・U-8)。**他の節・ID は v0.1 のまま**。PD・SD・画面仕様・E・F への追従は HO-69 に集約する(PD は別タスク。本改訂は変えない)。v0.1 の本文の実装済み・未実装の記述(特に静的配信の担当。HO-59・65)は本改訂では直さない。
  - **実装結果の反映(2026-12-03。出典: タスク `20261202_add_opensearch_request_tab` の 0010〜0013 と、フェーズ 6 の実機確認)**: EP-15 と O1 のリクエスト送信タブの実装後に、本書の関連箇所を更新した。新しい `-K-` は作っていない。
    - **ユーザー回答 2026-12-03(実装レビュー後)**: 設定の URL にパスのプレフィックスがある場合、`path` の `..` で送り先がプレフィックスの外(同じホストの別のパス)に出られることは、単一ホストの信頼環境の範囲として受け入れ、設計に明記する(コードは変えない。B 7.2・AAPI-U-15)。
    - **実装で確定**(実装・実機で確認した事実。ユーザーの確認ではない): `urllib3` の本体の import は `request_relay.py` の 1 ファイルだけ(`LibraryOwners.files`。BAPI-P-25)。`GET /_flush`・`_refresh`・`?scroll=` は OpenSearch 3.9.0 の実機で受け付けられた(B の AAPI-U-14)。
    - **PR #55 のレビュー後の追記(2026-12-04。作業記録 0017)**: EP-15 専用の同時実行区分(上限 4)を足した(C の AAA-P-50。BAPI-U-6 の区分別の上限の記述に反映。案。メインエージェントの判断。ユーザー未確認)。
    - **変更した節(実装結果の反映)**: 2.3、9章(HO-39・HO-69 の状態と内容)、10.4(BAPI-U-7・U-8)。
- 改訂履歴(v0.1): v0.1 は初版。フェーズ1(A→B 骨子)で作成した。ゲート1(2026-11-22。ユーザー承認)で承認された方針は「承認済みの案」とした(確定にしていない)。具体値・名前はゲート2(2026-11-22。B 11.7)で承認された(確定にはしていない)。再実行の専用エンドポイントと書き込み系の `Origin` 検査の2件は、ゲート2の回答で採用が選ばれなかったため、**不採用として扱った(当初は解釈。ゲート3(2026-11-23)で「不採用のままでよい」と明示回答を得た)**。`Origin` 検査を採用しなかったことに伴い、2.3 に未対応のリスクを明記し、BAPI-U-8 に登録した。R1(document-reviewer)の指摘を反映した(`-K-` の出典と区分の見直し、`job_id` のエンコード、`Content-Type` の扱いほか)。フェーズ5の統合(2026-11-23)で、9章に申し送り(HO-1〜HO-50)とゲート3の確認事項(G3-1〜G3-23)を集約し、本文中の申し送りへの参照を実番号に置き換えた。6 文書の参照・ID・表の整合を機械チェックし、更新日を統一した。R4 指摘の反映(2026-11-23): 9.3 の G3-23 を C・D の案の ID の列挙に拡張(G3-3 に FARC-P-38、G3-22 に AAM-P-28)、9.1 に状態の付け方と「タスク内の引き継ぎは申し送りでない」、2.3 に PD §2 の引用、4 の `WEB_DIST_DIR` の既定を `/app/web` に、5.6 のプローブの時間、3・7 の `anyio`、10.3 の BAPI-P の並び、HO-5 の注記、レビュー記号の削除。ゲート3の承認(2026-11-23)の反映: 9.3 に回答の列を足して G3-1〜G3-23 の承認を記録し(G3-1=不採用のまま、G3-2=リスクは受け入れ・README に注意書き、G3-13=画面設計に任せる)、案の区分を承認済みの案(ゲート3。2026-11-23)に、HO の状態「ゲート3待ち」を「未対応」に、BAPI-P-15・BAPI-U-8・2.3 の記述をゲート3の明示回答に更新した(設計の内容は変更なし。リスクは受け入れた未対応のリスクとして残る)。API 基盤の実装タスク(`20261123_implement_api_base`。2026-11-23)で、9章に HO-51(D の追従改訂の前提条件。実装が D と異なる点と実装上の注意)を追記した(設計の本文は変更していない)。HO-51 に対応する追従改訂(`20261123_update_api_design_after_base_impl`。2026-11-23): 7章の層に `server` と `health` を加え、5.4 に OpenAPI の生成元・422・`openapi_url` の明示を、5.5 に 500 変換の保証の範囲を足した(詳細は D 4.12)。10.1 と 10.4 の BAPI-U-2 を、サブアプリへの `FastAPI(root_path=…)`・入れ子のマウント・OpenAPI の `servers`・`paths` に絞り(外側アプリの `root_path`・例外ハンドラ・アクセスログの適用範囲は D の AAM-K-5 で確定)、HO-48 の AAM-U-2 を確定にし、HO-51 を対応済みにした(AAM-P-23 の分担の変更はユーザー確認済み。2026-11-23)。Admin View フロントエンド設計 v0.2(`20261126_create_admin_ui_system_design`。2026-11-26)の追従(9章のみ): ユーザー指示(静的配信は `web` コンテナ(Nginx)が担い、`api` は配信しない)とゲート4(2026-11-26。G4-1〜G4-7。G4-2 で `api` は publish せず `web` 経由に一本化)を受け、9.2.11 に HO-52〜HO-68(前提タスク A・B+C、Nginx の実装時確認、A・B・C・D・画面仕様・DS の追従改訂の申し送り)を追加し、既存の HO-2・24・34〜38・40〜49 の内容・状態を更新し、9.4 にゲート4の確認事項と回答を追加した。本書の 9 章以外の設計の本文(2・5・8 章、BAPI-K・P・U など)は変更していない(追従改訂は HO-59 で申し送る)。冒頭の版・更新日・ID 体系・0 章の「読み方」・9.1 の状態の説明は、9 章の更新(HO-52〜68・9.4)と実装済みの現状に合わせて直した(レビュー対応。2026-11-26。ゲート5 の確認事項と回答 G5-1〜G5-3 を 9.4 に追記)。

## 0. この文書について

- 対象: `api` コンテナの共通事項(Admin API・Search API・MCP が同じく従う規約)。
- 範囲外: Admin API の個別仕様(B)、導出ロジック・死活判定・データアクセスの詳細・環境変数の個別一覧(C)、モジュール構成(D)、フロントエンド(E・F)、Search API・MCP の設計。
- 読み方: 1〜2章で範囲と構成、3〜4章で技術スタックと設定、5章で共通の HTTP 規約(エラー形式はここが正本)、6〜8章でヘルスチェック・構成方針・compose への要求、9章に申し送り一覧とゲート3・4・5 の確認事項・回答(9.3・9.4)、10章に確認状況(ID 付きの判断一覧)を置く。

区分の凡例(`crawler-api-v0.4.md` に合わせる):

| 区分 | 意味 |
| --- | --- |
| 確定 | ユーザーが明示的に回答・確定した事項(出典を書く)、または既承認文書(PD・SD・機能設計・DS・crawler / indexer 設計)の引用 |
| 案 | ユーザーが承認していない提案。確定(`-K-`)にしない。本書の案は、ゲート3(2026-11-23)ですべて承認され、承認済みの案(ゲート3)になった(本文中で「案」と書いた判断は、ID の区分欄が正で、承認済みの案に読み替える) |
| 承認済みの案 | ゲート1(2026-11-22。ユーザー承認)で**方針**、ゲート2(2026-11-22。ユーザー承認)で**具体値・名前**、またはゲート3(2026-11-23。ユーザー承認)で本タスクの案・導出・解釈の扱いが承認されたもの。設計として承認済みだが確定ではない。**既承認文書(画面仕様・CA-P など)の「承認済みの案」を引用したものも、確定にせずこの区分とし、出典を区分欄に書く**。区分欄に承認したゲートを書く。ID は `-P-` のまま。ゲート2の回答で採用が選ばれなかった案は「不採用として扱った(解釈)」とし、ID は欠番として残す(ゲート3(2026-11-23)で不採用のままでよいと確認済み) |
| 未決 | 決めていない |
| 推測 | 根拠が弱い想定 |
| 導出 | 他の記述から導いた事項 |

ID 体系: 確定・案(承認済みの案を含む)・未決は `BAPI-K-n` / `BAPI-P-n` / `BAPI-U-n`。既存設計との不整合は `I-n`(本書の予約範囲は I-60〜69。既存設計は I-1〜52 を使用)。申し送りは `HO-1`〜`HO-71`(9章が唯一の置き場)、ゲート3の確認事項と回答は `G3-1`〜`G3-23`(9.3)、ゲート4・5 の確認事項と回答は `G4-1`〜`G4-7`・`G5-1`〜`G5-3`(9.4)。B の ID は `AAPI-*`。他文書の ID は `CAPI-*`(crawler-api)、`CA-*`(crawler-architecture)、`IA K n`(indexer-architecture)、`AF-*`(機能設計)のように引用する。

関連文書(いずれも `docs/v0.x/` 配下):

| 略称 | 文書 | 本書との関係 |
| --- | --- | --- |
| B | `system-design/api/admin/admin-api-v0.5.md`(v0.5。作成済み) | Admin API の仕様。エンドポイント・DTO・Admin 固有 code・Crawler 写像の正本 |
| C・D | `system-design/api/admin/admin-api-architecture-v0.5.md`(v0.5)、`admin-api-module-structure-v0.3.md`(v0.3)(いずれも作成済み) | 導出ロジック・環境変数の個別一覧(C)、モジュール構成(D) |
| E・F | `system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.5.md`(v0.5)、`ui-admin-frontend-module-structure-v0.6.md`(v0.6)(いずれも作成済み) | Web UI の構成。型生成・配信の詳細は E |
| 機能設計 | `system-design/ui-admin/ui-admin-functions-v0.3.md` | AF-1〜20(AF-17 のリクエスト送信は UC-21) |
| 画面仕様 | `ui-design/admin-view-v0.2.md`(O1 の 2 タブ化の差分版。記載のない節は `admin-view-v0.1.md` のとおり)、`admin/*.md`(O1 は `admin/opensearch-v0.2.md`)、`design-system-v0.1.md` | 10.4(Admin API への申し送り)、各画面のデータ項目 |
| crawler-api | `system-design/crawler/crawler-api-v0.6.md` | Admin API が呼ぶ Crawler の 6 API と `/healthz`(契約外) |
| indexer-api | `system-design/indexer/indexer-api-v0.10.md` | Indexer の `/healthz`(契約外) |
| SD | `system-design/system-design-v0.8.md`(補助) | §6.3・§7.2・§7.3・§14 |
| PD | `product-design/product-design-v0.19.md` | §6.1(アクセス制御と運用前提) |

---

## 1. 位置づけと範囲

- `api` は、検索・管理操作の窓口となるコンテナで、将来は Search API・MCP Server・Admin API を同じプロセスで動かす(SD §7.2)。本タスクの範囲は **Admin API** だけで、Search API・MCP は設計しない。Web UI の配信は `web` コンテナ(Nginx)が担い、`api` は配信しない(2.1。構成は E が正本)。Search API・MCP を足すときに、本書の規約(URL の名前空間、エラー形式、設定の命名、依存ルール)をそのまま使えるようにすることが、本書を別文書にした目的(導出)。
- Admin API は、`crawler` への操作(6 API の中継)と、OpenSearch(Store 層・検索インデックス・クラスタ情報)・`crawler`・`indexer` の**読み取り**だけを行い、**Store 層・検索インデックスには何も書かない**(BAPI-K-8。メンテナンスフラグも書かない)。BAPI-K-8 の「書かない」はデータ(文書・設定など)を変える書き込みを指す。EP-15(OpenSearch への GET・HEAD の中継)が送れる GET の副作用(P1。`GET /_refresh` など)はデータを変えないものとして例外的に許容する(2.3。B 7.2)。
- MVP の前提は、単一ホスト・単一 Crawler・単一 Indexer・直列実行・認証なし(PD §6.1。CAPI-K-7)。

## 2. コンテナ・プロセス構成

### 2.1 構成

```text
ブラウザ ─HTTP─▶ web(Nginx。ホストに公開するのは web だけ。8章)
                   ├ /admin/…            Web UI(Vite のビルド成果物を配信。同一オリジン。CORS 不要)
                   └ /api/…              api へプロキシ(api:8080)
web ─HTTP(/api/ のプロキシ)─▶ api(1 コンテナ・1 プロセス。uvicorn 単一プロセス。ホストには公開しない)
                   ├ /api/admin/v1/…     Admin API(admin パッケージ。B)
                   ├ /healthz            api 自身のヘルスチェック(契約外。6章。web は中継しない)
                   └ (将来)Search API・MCP(本書の対象外)
api ─読み取りのみ(opensearch-py。同期)─▶ opensearch
        loreley-sources / loreley-jobs / loreley-deletions、検索インデックス、クラスタ情報
api ─HTTP(操作 6 API。冪等でないものは自動再送しない)─▶ crawler
api ─GET /healthz(2xx かどうかだけを見る)─▶ crawler・indexer(任意コンポーネントは設定時のみ)
api ─GET /admin/(2xx かどうかだけを見る。リダイレクトに従わない)─▶ web
```

- Admin API は `api` コンテナ内の **admin パッケージ**(BAPI-K-1。ユーザー確定 2026-11-22。0001 Q2)。**Web UI は `web` コンテナ(Nginx)が配信し、`/api/` を `api` へプロキシする。`api` は Web UI のファイルを配信しない**(ブラウザから見て同一オリジンで CORS は要らない。BAPI-K-2。確定(ユーザー指示 2026-11-26。0003)。v0.4 までは「`web` は独立コンテナではなく、`api` が静的ファイルを配信する」(ユーザー回答 2026-11-22)としていたが、配信担当の変更に追従して更新した。HO-2・HO-59。G4-1)。SD §7.2 は `web` を「API と同居してもよい」とするが、同居せず独立コンテナにした(HO-2)。`web` の Nginx の設定は `apps/web/nginx/default.conf`、イメージは `apps/web/Dockerfile`(E 3.3・3.5)。
- 単一プロセス(uvicorn のワーカー 1)。状態をプロセス内に持たない(D1 の「最終取得成功日時」はクライアントが持つ。AAPI-P-8)ため、将来ワーカーを増やしても動作は変わらない(導出)。同期関数(`def`)のエンドポイントは共通のスレッドプール(既定 40)で動き、Crawler への呼び出しが長いと枯渇して他の EP も止まりうるため、**ハンドラは `async def` とし、ブロッキングの処理を区分ごとの上限つきでスレッドに渡す**(C 8.1 の承認済みの案(ゲート3)。AAA-P-33。`api` 自身の `/healthz` はスレッドを使わない。BAPI-U-6)。

### 2.2 URL の名前空間

| パス | 内容 | 備考 |
| --- | --- | --- |
| `/api/admin/v1/…` | Admin API | 承認済みの案(BAPI-P-1。ゲート1)。`v1` は互換を壊す変更のときに上げる(導出) |
| `/admin/…` | Admin View(Web UI)。**`web`(Nginx)が配信する(`api` は配信しない)** | 承認済みの案(BAPI-P-2。ゲート1。配信方式は G4-1)。history モード。**`/admin/` 配下の未知のパスは `index.html` を返す**(SPA フォールバック。Nginx の `try_files $uri /admin/index.html`。200・`Cache-Control: no-cache`)。`/admin/assets/` 配下の欠落(ハッシュ付きの JS・CSS など)は 404(`try_files $uri =404`。長期キャッシュ)。**`/admin/assets/` 以外の欠落ファイルも `index.html`(200)になる(許容する)**。`/admin`(末尾スラッシュなし)は 301 で `/admin/` へ。`/api/` は `api` へのプロキシ(2.1 の図・8 章) |
| `/` | (ルート) | `web` が 302 で `/admin/` へ(**Search View の置き場が決まるまでの暫定**。BAPI-U-4 は未決のまま) |
| `/healthz` | `api` 自身のヘルスチェック | 契約外(6章) |
| `/api/` のその他 | 将来の Search API など | 本書では決めない。未知のパスは JSON の 404(5.2) |
| 上記以外 | `api` へ届いたものは JSON の 404。`web` で `/`・`/admin/`・`/api/` のどれにも当たらないパスは、Nginx の 404(`location / { return 404; }`) | `/`(ルート)と Search View の配置は未決(BAPI-U-4。現状は上の `/` の 302 が暫定) |

- 上の `/admin/…`・`/` の行と、下の実装の説明は、v0.4 までの記述(実装は `app.frontend()` を第一候補とする。`/admin/` 配下でも静的ファイルの欠落(JS・CSS など)は返さない)を、`apps/web/nginx/default.conf` の実際の設定に合わせて訂正したもの(**設計の変更ではない**。E 3.3 の方針どおり)。「静的ファイルの欠落は返さない」は、実装では `/admin/assets/` の欠落だけが 404 で、それ以外の欠落ファイルは `index.html` の 200 になる(許容する)ため、実装に合わせて直した。
- フォールバックの範囲を `/admin/` 配下に限るのは、ゲート1の「`/api/` 以外の未知パスは `index.html` へ」を、Admin View の配置(`/admin/` 配下)に合わせて読んだため(解釈。ゲート2で承認 2026-11-22。B 11.7)。実装(Nginx)は、`/admin/` 配下のうち `/admin/assets/` 以外の欠落ファイルも `index.html`(200)にする(許容する。assets の欠落は 404 で、HTML が JS として読まれる紛らわしい失敗を避ける)。Search View の配置は Search View の設計時に決める(BAPI-U-4。未決のまま)。
- 実装は、**Nginx の `try_files`**(`apps/web/nginx/default.conf`。承認済みの案(ゲート4。G4-1)。BAPI-P-2)。**FastAPI の `app.frontend()` は使わない**(`api` は静的ファイルを配信しない。v0.4 までは `app.frontend()`(0.138.0 で追加)を第一候補とし、出典は 0004 の tech-advisor 報告だった)。`app.frontend("/admin", …)` の細部(BAPI-U-1)は配信が `web` に移って**消滅した**(後継は Nginx の設定の確認。HO-58)。`api` のパス操作(`/api/…`、`/healthz`)と `/admin/` の優先は、`web` が `/api/` と `/admin/` を別の location で扱うため、問題にならない。

### 2.3 公開範囲と認証なし(安全性。BAPI-K-4)

- **認証がない**(MVP。PD §6.1。CAPI-K-7)。到達できる人は、`api` を通して次の**破壊的・影響の大きい操作**を実行できる: 強制削除モードでのクロール起動(`force_delete`)、データソース削除ジョブの起動(そのソースの全文書・記録・設定が消える。取り消せない)、ロック解放、クロールの取消、データソース設定の登録・更新。Admin API 自体には確認や二重送信の防止がなく、誤操作の防止は Admin View の確認ダイアログ(画面仕様の危険度の段階)に委ねる(crawler-api 4.6 と同じ前提)。
- **OpenSearch の任意のパスを GET・HEAD で読める**(EP-15。v0.2): 認証なし・ローカルホストの信頼環境(PD §6.1)の範囲内として、到達できる人(DNS rebinding の場合は悪意あるウェブページを含む)は、`loreley-*` を含む全インデックスに加え、クラスタ・ノード・スナップショットの情報など、`api` 用の OpenSearch ユーザーに許された範囲の GET・HEAD のすべてを `api` 経由で読める(ユーザー回答 2026-12-03。許可パスの絞り込みはしない)。既存の EP-12・検索の読み取りより広い範囲だが、同じ信頼環境の範囲内として扱う。データは変えられない。GET でも副作用のあるもの(`GET /_refresh`、`GET /{index}/_refresh`、スクロールを作る `GET _search?scroll=`)は送れる(ユーザー回答 2026-12-03。設計レビュー後に、副作用のある GET を明示的に許容すると確認。例は既知のものに限り、プラグインの API など他の GET の副作用は網羅していない。`GET /_flush`・`_refresh`・`?scroll=` は OpenSearch 3.9.0 の実機で受け付けられた。B 7.2・C 2.3 (6)。パスの許可リスト・拒否リストは置かない)。EP-15 は POST で `Content-Type: application/json` を要する(B 2.12)ため、下の BAPI-U-8 の「単純なリクエストで届く EP」には加わらない(クロスサイトでは preflight が要り、CORS を許可しないため届かない。DNS rebinding なら全 EP が対象という既存の整理に含まれる。**ただし EP-15 により、DNS rebinding で読める範囲は任意のパスの GET・HEAD(上)に広がる。これを認証なし・ローカルホストの信頼環境の範囲内として扱う(ユーザー回答 2026-12-03)**)。
- **`connector_config` の `root` に、Crawler のコンテナから見える任意のパスを指定できる**(PD §6.1「任意のローカルパスを登録できる」)。Admin API はこの値を検証せず Crawler に中継する(検証は Connector。B)。読めるパスは、Crawler にだけ `:ro` でマウントしたディレクトリに限られる(SD §6.4。compose の定義)。
- **既定の公開範囲は localhost のみ**(PD §6.1「既定では localhost だけで待ち受ける。社内ネットワークへ公開するには、バインド先を設定で明示的に変更する」。SD §6.3)。`api` はホストへ publish せず(`ports` なし。内部ネットワークのサービス名 `api:8080` だけで到達できる)、Admin API・Admin View のホスト側の入口は `web` だけで(OpenSearch・Indexer は別に 127.0.0.1 へ公開している。compose の「公開範囲」の注意)、`web` の publish は 127.0.0.1 に限る(`127.0.0.1:${WEB_HOST_PORT:-8090}:80`。8章。BAPI-P-14。G4-2)。認証なしの破壊的操作の入口は `web` の 1 つになる(`web` が `/api/` を `api` へ中継するため)。社内ネットワークへ公開すると、到達できる全員に上の操作が開かれる。これは README と導入手順で明示する(HO-40。9章)。
- **エラー応答・ログに、入力値・認証情報・原本のパスを出さない**(5.2、5.5)。
- OpenAPI の定義も同じ公開範囲に載るため、**実行時の公開は既定で無効**にする(5.4)。
- Search API・MCP が将来この `api` に同居したときに、Admin API の破壊的操作が Search API と同じ公開範囲になる問題は、本タスクでは決めない(BAPI-U-3。認証の追加が前提)。
- **受け入れた未対応のリスク(BAPI-U-8。ゲート3(2026-11-23)で受け入れを確認済み。リスクは残る)**: 認証なしで localhost に公開される `api` には、**悪意あるウェブページが、ユーザーのブラウザを経由して書き込み要求を送る攻撃**(本文のない POST、DNS rebinding など。導出)への保護がない。
  - ブラウザの単純なリクエスト(CORS 上の単純なリクエストは GET・HEAD・POST だけ)で届くのは、`Content-Type` を要しない本文なしの POST の **EP-05(ソース削除ジョブ。そのソースの全文書の削除)、EP-06(`force_delete` は既定 `false` で、`true` にするには JSON の本文が要る)、EP-07(取消)**。EP-03(POST)・EP-04(PUT)は本文に `Content-Type: application/json` を要するため単純なリクエストでは書き込めない(B 2.12)。EP-04(PUT)・EP-08(DELETE。ロック解放)は、クロスサイトでは preflight が要り、CORS を許可していないため届かない。**EP-08 は DNS rebinding でのみ到達しうる。DNS rebinding なら、全 EP(読み取りを含む)が対象**になる。
  - SD §6.1・§6.2 が MCP に定める `Origin` 検査に倣う案を検討したが、**ゲート2の回答で採用が選ばれなかったため、不採用として扱った**(当初は解釈で、ゲート2の時点ではユーザーがリスクを受け入れたわけではなかった。ゲート3(2026-11-23)で「不採用のままでよい」と明示回答を得た)。全 POST での `Content-Type` 必須化などの軽い緩和は、要件にない追加のため足していない。
  - 判断材料(PD v0.19 §2 のリスク表): 「Admin View を保護しない」を許容する制約として載せ、信頼できる利用者だけの検証環境向けで認証は将来の版とする。一方、MCP の DNS rebinding(悪意あるウェブページからの呼び出し)には Origin 検証を MVP に含める(§6.1)。Admin API の同種のリスクに `Origin` 検査を含めていない点が、MCP との差になる。
  - **ゲート3(2026-11-23)で、リスクは受け入れ、README に注意書きを置く(HO-41)、軽い緩和は足さない、と明示回答があった**。リスクがなくなったわけではなく、受け入れた未対応のリスクとして残る。MVP の運用前提(信頼できる利用者だけの検証環境。PD §6.1)は変わらない。将来の認証の導入時に、保護を再検討する(BAPI-U-3 と合わせる)。

## 3. 技術スタック

API の技術スタックは Indexer・Crawler に揃える(`apps/crawler/pyproject.toml`・`apps/indexer/pyproject.toml` で確認)。

| 項目 | 採用 | 区分 |
| --- | --- | --- |
| 言語 | Python 3.12(`>=3.12,<3.13`) | 導出(BAPI-P-21。出典: `apps/crawler/pyproject.toml`・`apps/indexer/pyproject.toml`)。「Indexer・Crawler と揃える」ことは確定(BAPI-K-3) |
| Web フレームワーク・サーバー | FastAPI、uvicorn(単一プロセス) | 導出(BAPI-P-21)。「単一プロセス」は Crawler・Indexer も単一プロセスであることによる導出 |
| モデル・設定 | pydantic(`>=2.9,<3`)、pydantic-settings(`>=2.6,<3`) | 導出(BAPI-P-21) |
| OpenSearch クライアント | opensearch-py(`>=3.2,<4`。同期。3.2.0 で確認済み。0004) | 導出(BAPI-P-21) |
| Crawler への HTTP | urllib3(`>=2.2,<3`)。`DELETE`・各 API のタイムアウトを扱え、opensearch-py が依存済みで追加の依存が増えないため(CM-P-29 に倣う) | 承認済みの案(ゲート3。2026-11-23。BAPI-P-7) |
| fastapi の下限 | `>=0.143.2`(**値は変えていない**。当初の理由は、`app.frontend()`(0.138.0〜)とその修正を含むため(0004)。配信が `web` に移り `api` が `app.frontend()` を使わなくなった後も、下限の値は変えていない(変えるかどうかは本書では決めない。HO-59)。現在の下限は `apps/api/pyproject.toml` の `fastapi>=0.143.2,<1`) | 承認済みの案(ゲート3。2026-11-23。BAPI-P-8) |
| パッケージ管理・テスト・静的解析 | uv(`uv.lock`)、hatchling、pytest、ruff。既存の `apps/crawler`・`apps/indexer` と同じ | 承認済みの案(ゲート3。2026-11-23。BAPI-P-11) |
| 環境変数の接頭辞 | `LORELEY_API_`(Crawler の `LORELEY_CRAWLER_`、Indexer の `LORELEY_INDEXER_` に倣う) | 承認済みの案(ゲート3。2026-11-23。BAPI-P-6) |
| 実装ディレクトリ・パッケージ | `apps/api/`(パッケージ `loreley_api`)、`apps/web/`(Web UI) | 承認済みの案(ゲート3。2026-11-23。BAPI-P-11。作業プラン P-1) |

- **Web UI の技術スタック**(Vue 3、Vuetify 4.3.4 など)は E が正本。Web UI のビルド成果物の配信は `web` コンテナ(Nginx)が担う(E 3.3・3.5)ので、**本書は配信を定めない**(`api` は静的ファイルを配信しない。v0.4 までは「`api` がビルド成果物を静的に配信することだけを定める」と書いていた)。
- **外部ライブラリを import してよい場所**(7章。機械検査。D): `urllib3` は `infrastructure` の Crawler クライアントと、**HTTP のヘルスプローブ**(Crawler・Indexer・任意コンポーネントの `/healthz` と、`web` の `/admin/`)だけ(**v0.2: ファイル単位の例外として、`infrastructure/opensearch/request_relay.py` の 1 ファイルを加える。EP-15 の中継。BAPI-P-25**)。`opensearchpy` は OpenSearch アクセス(**`cluster.health` のプローブを含む**。これは opensearchpy で行い、urllib3 の HTTP プローブとは別)だけ。`anyio`(スレッドへの受け渡し)は `common` の並行の部品(`concurrency.py`)だけ(D R5)。**例外として、OpenSearch の例外の分類(接続のタイムアウトと接続拒否の区別など)に `urllib3.exceptions` の型が要るため、`urllib3.exceptions` の import を `infrastructure.opensearch`(`failure.py`・`health_probe.py`)に限って許す**(承認済みの案(ゲート3。2026-11-23)。BAPI-P-22。C・D の案(AAM-P-12)と同じ)。

## 4. 設定

- 設定は環境変数で与える。`pydantic-settings` の `BaseSettings`(`env_prefix="LORELEY_API_"`)で読み、フィールド名の大文字が環境変数名になる(例 `LORELEY_API_OPENSEARCH_URL`)。命名は Crawler・Indexer と同じ規則(承認済みの案(ゲート3)。BAPI-P-6)。
- **`CRAWLER_URL`・`INDEXER_URL` は MVP では `http` 限定**(内部ネットワーク前提。TLS の検証設定は持たない。承認済みの案(ゲート3。2026-11-23)。BAPI-P-24。C・D の案と同じ)。**`WEB_URL` も `http` 限定**で、`CRAWLER_URL`・`INDEXER_URL` と同じ検証をする(実装で確定。`apps/api/src/loreley_api/config.py` の `crawler_url`・`indexer_url`・`web_url` の共通の検証器。C 7.3。ユーザーの確認ではない)。
- 必須の設定が欠けている、または値が不正(URL として解釈できない、IANA 名でないタイムゾーンなど)のときは、**起動時に失敗**する(fail fast。ログに出すのは環境変数名・項目名だけで、値は出さない)。
- 秘密情報は、**OpenSearch の接続情報だけ**を任意で持つ(`OPENSEARCH_USERNAME`・`OPENSEARCH_PASSWORD`・`OPENSEARCH_VERIFY_CERTS`・`OPENSEARCH_CA_CERTS_PATH`。セキュリティを有効にした OpenSearch に接続するとき。Crawler・Indexer と同じ。C 7.2 の承認済みの案(ゲート3)。AAA-P-30)。パスワードはログ・エラー本文に出さない。認証なしの `api` 自身には認証情報がなく、PD §4.8 に従い Connector の認証情報は `api` が扱わない。
- `api` が共通で持つ設定(承認済みの案(ゲート3)。BAPI-P-6。Admin API 固有の設定の名前は B 11.7(ゲート2)、個別の一覧・既定・検証は C 7.2 が正本):

| 環境変数(`LORELEY_API_` を除く) | 意味 | 既定 |
| --- | --- | --- |
| `OPENSEARCH_URL` | OpenSearch の接続先(必須) | なし |
| `OPENSEARCH_USERNAME`・`OPENSEARCH_PASSWORD`・`OPENSEARCH_VERIFY_CERTS`・`OPENSEARCH_CA_CERTS_PATH` | OpenSearch の認証・TLS(任意。C の案 AAA-P-30) | なし(`VERIFY_CERTS` は `true`) |
| `SOURCES_INDEX_NAME`・`JOBS_INDEX_NAME`・`DELETIONS_INDEX_NAME`・`SEARCH_INDEX_NAME` | 索引名(`SEARCH_INDEX_NAME` は検索インデックスの**エイリアス**で、`opensearch-init` の実体名の変数とは別。C の案 AAA-P-30) | `loreley-sources`・`loreley-jobs`・`loreley-deletions`・`loreley-documents` |
| `ADMITTING_LOCK_GRACE_SECONDS` | `just_acquired` の猶予(秒)。Crawler の `LORELEY_CRAWLER_ADMITTING_LOCK_GRACE_SECONDS` と同じ値(C の案 AAA-P-24) | `60` |
| `HOST` / `PORT` | 待ち受けのアドレス・ポート | `127.0.0.1`(コンテナでは `0.0.0.0`)/ `8080` |
| `LOG_LEVEL` | ログの水準 | `INFO` |
| `OPENAPI_ENABLED` | OpenAPI JSON の実行時公開(5.4) | `false` |
| `WEB_URL` | `web`(Nginx)の確認先(必須。`http` 限定。パスは空か `/` のみ・クエリ不可で、末尾の `/` は除く)。`api` は `{WEB_URL}/admin/` を HTTP で確認し(EP-13。2xx で normal。リダイレクトに従わない)、`web` の死活を判定する(C 6.3・7.2。実装で確定。名前は HO-55 で決めた) | なし(必須)。compose は `http://web:80` を渡す(8章) |

- 索引名の**渡し方**(8章。作業記録 0027 の指摘): `sources`・`jobs` の索引名は Crawler と同じ変数から、`deletions` は Indexer と同じ変数から、**検索インデックスのエイリアス**は `opensearch-init` の `SEARCH_INDEX_ALIAS` と Indexer の `LORELEY_INDEXER_SEARCH_INDEX_NAME`(エイリアス)と同じ値にする。**`opensearch-init` の `SEARCH_INDEX_NAME` は実体名(既定 `loreley-documents-000001`)で別物**であり、`api` の `SEARCH_INDEX_NAME`(エイリアス)に渡してはならない(再インデックスの後に古い索引を読むため)。既定は `infra/opensearch/init-indices.sh` の既定(`loreley-sources`、`loreley-jobs`、`loreley-deletions`、検索エイリアス `loreley-documents`)に合わせる(確認済み)。

## 5. 共通 HTTP 規約

### 5.1 基本

- リクエスト・レスポンスは UTF-8 の JSON(`Content-Type: application/json`)。項目名は `snake_case`。項目は省略せず、値がないときは `null` を返す(承認済みの案(ゲート3)。BAPI-P-16)。
- **時刻は UTC の ISO 8601・ミリ秒精度**(例 `2026-11-22T01:02:03.456Z`)。リクエストに時刻はない。画面がブラウザのローカル時刻に変換する(DS 4.9)。承認済みの案(BAPI-P-20。既承認文書の引用: CA-P-38(承認済みの案)・admin-view 10.4。ユーザー確認済み(ゲート3。2026-11-23))。
- 末尾スラッシュ付きのパスはリダイレクトせず 404 にする(`redirect_slashes` を無効にする。案。Crawler の 307 の挙動に合わせない)。
- API の応答に `Cache-Control: no-store` を付ける(状態は常に最新を返す。案)。**対象は API の応答(`/api/…`)だけ**(`api` の middleware。実装で確定。D の AAM-P-26)。静的アセット(`/admin/…`)は `api` の応答ではなく、`web`(Nginx)が `Cache-Control` を付ける(`/admin/` は `no-cache`、`/admin/assets/` のハッシュ付きファイルは `public, max-age=31536000, immutable`。2.2。`/api/` は Nginx が `api` の `no-store` をそのまま通す)。
- リクエスト本文の上限は 1 MiB(仮値。超過は 400 `invalid_request`・`details` なし。案。Crawler の 10 MiB より小さい。Admin API の本文は設定 1 件分だけのため。導出)。
- JSON は厳密に扱う(型の変換をしない。未知の項目は 400)。Crawler の CAPI-P-14 と同じ方針(承認済みの案(ゲート3)。BAPI-P-16)。

### 5.2 エラー応答の統一形式と共通 code(正本。承認済みの案。BAPI-P-5)

形式は Crawler・Indexer と同じ(crawler-api 3.3 に合わせ、`details` を持つ)。

```json
{
  "error": {
    "code": "invalid_request",
    "message": "the request is invalid",
    "retryable": false,
    "details": { "errors": [ { "field": "ttl_days", "reason": "range" } ] }
  }
}
```

- `code`: 小文字の `snake_case`。画面の文言は `code`(と `details`)から E が決める。`message` は**固定の英語文(診断用)**で、入力値・パス・認証情報・例外メッセージを含めない。
- `retryable`: 同じ要求の再試行で成功しうるとき `true`(503 の `unavailable` など)。操作の結果が不明な場合は `false` で、`details.outcome_unknown=true` を付ける(B 2.3)。
- `details`: 任意。入力の違反は `errors`(`field`・`reason` の配列。必要なら `detail`)。項目名は `connector_config.include_patterns[2]` のようにドット区切り・添字つきで書く。**値は載せない**。未知の項目名は、孤立サロゲートの置換・制御文字のエスケープ・100 文字への切り詰めをして載せる(CAPI-P-22 と同じ)。
- 部分失敗を表す応答の項目 `unavailable`(取得できなかった項目と理由)は、下の 503 の code `unavailable` とは別のもので、**形とキーの規則は B 2.2 が正本**(本書は定めない。一覧の EP は各行に持ち、単一の応答は最上位に持つ。B AAPI-P-42)。
- 共通 code(Admin API 固有の code は B 2.3 が正本。名前は承認済みの案(ゲート2。2026-11-22)):

| HTTP | `code` | `retryable` | 意味 |
| --- | --- | --- | --- |
| 400 | `invalid_request` | false | 形式・型・範囲の違反、JSON として読めない本文、本文が上限超過。`details.errors` に項目と理由 |
| 404 | `not_found` | false | 未定義のパス(リソースの不在は、各 API の固有 code) |
| 405 | `method_not_allowed` | false | 未定義のメソッド |
| 上記以外の 4xx・5xx | `http_error` | false | 上記以外の HTTP 例外(HTTP ステータスはそのまま) |
| 500 | `internal_error` | false | 想定外の異常。`message` は固定文。例外の内容はログにも出さない(5.5) |
| 503 | `unavailable` | true | OpenSearch の読み取りが、再試行しても失敗した |

- `details.errors[].reason` の共通の値(案。Crawler の `reason`(crawler-api 3.3)に `range`・`exclusive` を加え、Admin API が使わない `read_only` を除いた。B は Admin 固有の値(`config_invalid`)を追加できる): `required`(必須の項目がない)、`type`(型が違う)、`format`(形式の違反)、`range`(範囲外)、`exclusive`(同時に指定できない項目を併記した)、`unknown_field`(定義にない項目)、`unsupported`(対応していない値)。
- 想定外の例外は 500 `internal_error` にして握りつぶさず、ログにはクラス名・送出元の位置だけを出す(5.5)。FastAPI の標準の検証エラー(422)・`HTTPException` の本文は使わず、すべて上の形式に変換する(案)。

### 5.3 検証の方針

- 入力は FastAPI(pydantic)のモデルで検証する。**Admin API が検証するのは、Admin API 自身の責務の範囲だけ**とし、Crawler・Connector が持つ検証規則(`connector_config` の中身、`schedule_cron` の書式)は複製しない(BAPI-P-16。AAPI-K-5)。
- パスの ID は、`source_id`(半角英数字で始まり、半角英数字・`.`・`_`・`-` だけ、256 バイト以内。CAPI-K-6・CAPI-P-15)と `job_id`(空でない、256 バイト以内、制御文字なし。CAPI-P-18)を、Crawler に渡す前に検証する(同じ規則で 400 `invalid_request`)。`job_id` は `%`・`?`・`#`・`.` などの記号を含みうるため、**Crawler の URL に埋めるときは `quote(value, safe="")` の後に `.` を `%2E` に置換する**(`.`・`..` は urllib3 のドットセグメント除去で崩れるため。`source_id` の文字種は符号化で変わらない。B 2.12・9.1。承認済みの案(ゲート3。2026-11-23)。作業記録 0010・0027 の指摘)。
- 検証の順序は、パス → クエリ → 本文の形式 → 範囲 → Crawler・OpenSearch の呼び出し(案)。

### 5.4 OpenAPI・型生成・Admin API の構成

- **OpenAPI は内部向けに用意し、フロントエンドの型生成に使う**(承認済みの案。BAPI-P-3。ゲート1)。実行時の公開は環境変数で制御し、認証なしの `api` に公開範囲を広げないため、**既定は無効**とする(承認済みの案(ゲート2。2026-11-22)。BAPI-P-4。tech-advisor の推奨。0004)。
  - パス: `/api/admin/v1/openapi.json`(承認済みの案(ゲート2))。有効化は `LORELEY_API_OPENAPI_ENABLED=true`(承認済みの案(ゲート2))。
  - 対話型のドキュメント(Swagger UI・ReDoc)は**常に無効**にする(`docs_url`・`redoc_url` を `None`)。標準の UI が外部の CDN から JS を読み、外部通信を必須としない方針(SD §7。PD)に反するため(承認済みの案(ゲート2。2026-11-22)。導出)。
  - **型生成は実行時の公開に依存しない**: `app.openapi()` で OpenAPI の JSON をファイルに書き出して入力にする(サーバー起動不要・CI で再現可。承認済みの案(ゲート3)。BAPI-P-10)。
- **型生成ツールは Hey API(`@hey-api/openapi-ts`。exact pin)を推奨**する(承認済みの案(ゲート2。2026-11-22)。BAPI-P-10)。理由: TanStack Vue Query 向けの `queryOptions` / `mutationOptions` を公式プラグインで生成でき、TypeScript 6 に対応する。0.x のため、更新のたびに移行を確認する。詳細(生成コードのコミット方針、`throwOnError` と stale 表示の接続)は E が正本(BAPI-U-5)。代替の `openapi-typescript` は TypeScript 6 の対応が未整備、`openapi-react-query` は React 専用で採らない(出典: 0004)。
- **Admin API の構成は、サブアプリのマウントを推奨**する(承認済みの案(ゲート2。2026-11-22)。BAPI-P-9): Admin API を独立した `FastAPI` アプリとして `/api/admin/v1` にマウントする。理由: (1) Admin 専用の OpenAPI を独立に出せ、型生成の入力が Search API・MCP の追加で混ざらない、(2) 例外ハンドラ・ミドルウェアを Admin API ごとに持てる、(3) Search API・MCP を別のマウントとして足せる。代替は、1 つの `FastAPI` アプリに `APIRouter` を足す方式(単純だが OpenAPI が 1 つに混ざる)。外側アプリの `root_path`(プロキシ配下)・例外ハンドラ・アクセスログの適用範囲は基盤の実装で確定した(D の AAM-K-5)。サブアプリのマウントでの OpenAPI の `servers`・`paths` は確認済み(`servers` は `/api/admin/v1` に固定し、`paths` は相対。実装で確定。`apps/api/src/loreley_api/admin/app.py`)。**サブアプリへの `FastAPI(root_path=…)`・入れ子のマウント(サブアプリの中にサブアプリをマウントする)は未検証で、使うときに実装で確認する**(BAPI-U-2。`api` はどちらも使っていない)。サブアプリの OpenAPI は `create_admin_app(...).openapi()` で生成する(外側の `app.openapi()` には集約されない)。FastAPI は検証のある操作に 422 の応答を既定で足すが、基盤は検証エラーを 400 `invalid_request` に変えるため、422 の宣言を除いて 400 の共通エラースキーマを宣言する。サブアプリを素の `FastAPI(...)` で作ると `/openapi.json` が既定で公開されるため、`docs_url`・`redoc_url`・`openapi_url` を明示する(D 4.12)。どちらでも URL・エラー形式は変わらない。
- OpenAPI の `operationId` は安定した名前(関数名)にし、生成物の名前が版で揺れないようにする。エラー応答の共通スキーマ(5.2)を各操作に宣言する。タグは **6 種**(sources・jobs・documents・opensearch・dashboard・meta)で、**操作の対象のリソースで決める**: EP-06(クロール起動)・EP-08(ロック解放)は `sources`(ソースに対する操作)、EP-07(取消)は `jobs`(ジョブに対する操作)。B 1.1 の「領域」列の「クロール操作」は章立ての区分で、タグではない(承認済みの案(ゲート3。2026-11-23)。BAPI-P-23。D の AAM-P-4 と同じ)。

### 5.5 アクセスログ

- 出すのは**メソッド・ルートのテンプレート・ステータス・所要時間(ミリ秒)だけ**。ID を含む実際のパス・クエリ・本文・ヘッダーは出さない(CAPI-P-27 と同じ。承認済みの案(ゲート3)。BAPI-P-17)。ルートに当たらないリクエストはパスの代わりに `-`。水準は INFO(`GET /healthz` は DEBUG)。**uvicorn は `log_config=None`・`access_log=False` で起動し、標準のアクセスログ(ID を含むパスを出す)は使わず、アクセスログは自前で出す**(Crawler・Indexer と同じ。D 4.1、C 8.5 の承認済みの案(ゲート3)。AAA-P-38)。
- 想定外の例外は、ログにクラス名・理由名・送出元の位置(ファイル:行・関数名)だけを出し、メッセージ・入力値は出さない。**想定外の例外は middleware が 500 `internal_error` に変換し、再送出しない**(再送出すると uvicorn が例外のメッセージを含むトレースバックを出すため。C 8.5 の承認済みの案(ゲート3)。AAA-P-38)。この保証は、**応答の開始前(ハンドラの中)に起きた例外に限る**。`StreamingResponse` の本文の生成中や `BackgroundTask` の中の例外は対象外(基盤・Admin API は JSON の応答だけを返す前提。D 4.12)。

### 5.6 タイムアウト・リトライの共通方針(承認済みの案。BAPI-P-12)

| 通信先 | 方針 | 仮値(設定可能。環境変数名は C が正本) |
| --- | --- | --- |
| OpenSearch(読み取り) | 1 リクエストのタイムアウトを設ける。**接続エラー(接続のタイムアウトを含む)と、HTTP ステータス 429・500・502・503・504 は少数回(2 回)再試行し、読み取りのタイムアウトは再試行しない**(遅いのか止まっているのかを区別するため。再試行するステータスは 5 値で、「5xx すべて」より狭い(例 501・505 は再試行しない)。C 3.7 の `retry_on_status`。承認済みの案(ゲート3)。AAA-P-8)。尽きたら 503 `unavailable` | 10 秒(接続・読み取りそれぞれ) |
| Crawler(操作 6 API) | **自動再送しない**(冪等でない API を含むため。P-5。crawler-api 3.4)。接続前の失敗と、送信後の応答喪失を区別して返す(B 2.3、2.6) | 接続 3 秒・応答 60 秒 |
| `/healthz` のプローブ・EP-13 の `opensearch` の確認(`cluster.health`) | 再試行しない(上の OpenSearch の既定の例外。**EP-13 の `opensearch` の確認は 3 秒・再試行なし**)。`/healthz` は 2xx かどうかだけを判定し、本文を解釈しない(P-5。応答形が契約外のため) | 確認ごとに 3 秒(B 11.7。承認済みの案(ゲート2))。HTTP のプローブは合計 3 秒、`cluster.health` は接続・読み取りそれぞれに適用され最大約 6 秒。EP-13 全体の期限は確認のタイムアウト + 1 秒(4 秒)で、超えた確認は判定不能として応答する(C 6.1) |

- **v0.4(Issue #13)**: 上の表の値は**変えない**(ユーザー承認)。OpenSearch・EP-13 の確認・接続 3 秒は、実測と計算で妥当性を確認して**確定**した。応答 60 秒は、通常時の余裕を実測で確認したが、受付に期限がない問題が残るので**暫定維持**(#70)とする(区分は改訂履歴(v0.4)の「確定の区分」。根拠は下の「実測・計算の根拠」)。
- Crawler の応答 60 秒について。Crawler の Store 層の 1 操作は、再試行を含め、読み取りタイムアウト型の障害を仮定した計算値で約 90 秒(crawler-architecture 10章の「最大約 90 秒」「約 93 秒」の記述と、11章の値(クライアントのタイムアウト 30 秒・最大試行 3 回)からの導出)で、受付は複数の読み書きを行う(導出)。応答 60 秒はこれより短く、これを超える受付は 504 になりうる(構造の保証はない)。

  **結論(v0.4。Issue #13): 60 秒のまま維持する(暫定維持。受付の期限がないという構造的な問題が残る)。受付が 60 秒を超えたときは、結果不明の 504 `crawler_response_lost`(`outcome_unknown=true`)で受ける設計とし、`crawler` 区分(C 8.1)の待ちも含め、受付の期限は別 Issue #70 で扱う**(CAPI-U-10・BAPI-U-6 はこれで閉じる)。理由: (1) 通常の受付は 100 ms 未満(下の実測)で、60 秒に対し 700 倍以上の余裕がある。(2) 値で解消するには、応答を Crawler の受付の計算値(直列 5 操作で約 465 秒。読み取りタイムアウト型の障害を仮定した条件付きの値で、保証された上限ではない)に合わせて延ばす必要があり、Web・Nginx の 90 秒も延びて現実的でない。(3) 結果不明の 504 は、画面が EP-01・02・09・10 で結果を確認できる設計(B 9.1)。実測では、OpenSearch を 60 秒停滞させて EP-06 を送ると 504 を 59.954 秒で返し、Crawler の受付はその直後(60.3 秒)に成功してジョブが作られた(結果不明の 504 が実は成功だった)。**別 Issue #70 の案**(案。未承認の設計ではない): Crawler の受付全体に 60 秒未満の期限を設け、超えたら受付前の状態に戻して 503 を返す。`crawler` 区分のトークン待ちにも上限を設ける(AAA-U-7)。受付の窓を `just_acquired` の猶予(60 秒。C 5.9)の内側に収める。

- **実測・計算の根拠(v0.4。Issue #13。2026-12-05)**。**条件**: 1 台の開発用 Mac(Docker VM は CPU 2・メモリ約 3.8 GiB、OpenSearch 3.9.0)での測定で、通常時の桁の確認(各項目 5 回程度。障害は 1 回)。Web 経由(Nginx → `api`)で測った所要時間で、負荷試験ではない。倍率は「タイムアウト ÷ 観測した最大」。

  | 項目 | 設定値 | 実測(通常時) | 余裕の倍率 | 障害時の実測 |
  | --- | --- | --- | --- | --- |
  | OpenSearch の読み取り 1 回 | 10 秒(接続・読み取りそれぞれ) | 1 回は数 ms。EP-02(最大 8 回の直列読み取り)は最大 184 ms | — | 無応答(`docker pause`)では、EP-01・02・09・12 が 503 `unavailable` を **10.008〜10.014 秒**で返す(読み取りのタイムアウトは再試行しない)。停止(接続拒否・名前解決失敗)では 31〜106 ms で 503 |
  | Web の読み取り 45 秒に対する `api` の読み取り EP | 45 秒 | 最大 907 ms(クロール中の EP-01)。ジョブ記録を 10,001 件にしても EP-01・02・09・10 は基準とほぼ同じ(EP-09 の最大 85 ms) | 約 50 倍以上 | — |
  | Crawler への書き込みの受付(EP-03〜08) | 応答 60 秒 | 最大 83 ms(EP-05)。通常は 100 ms 未満 | 700 倍以上 | Crawler を停止: 18 ms で 503 `crawler_unreachable`。無応答(`docker pause`): **60.006 秒**で 504 `crawler_response_lost`(Nginx・Web の 90 秒より先)。OpenSearch の 60 秒の停滞中の EP-06: 504 を 59.954 秒で返し、受付は 60.3 秒で成功(上) |
  | Crawler の起動時の回復 | (C 4.7) | 最小構成では回復が約 0.1 秒で終わり、受付の再開は`docker restart` のコマンドが返ってから約 3 秒後(開始からは約 4〜5 秒)(EP-06 が初めて 202 になった時刻の実測。コマンドは 1.3〜1.6 秒で返る) | — | OpenSearch が停滞していると、回復の最初の操作が約 93 秒で失敗してプロセスが終了し、再起動を約 100 秒周期で繰り返す(設計どおり) |
  | EP-13 の確認(3 秒)・全体の期限(4 秒) | 3 秒・4 秒 | 20〜52 ms | — | OpenSearch または Crawler を無応答にすると **3.0 秒(3.012〜3.025 秒)**で、その確認は `undetermined(timeout)`、他は正常。期限 4 秒の内側。`api` のスレッド数は 5 で安定し、放棄されたスレッドは見えなかった(C 6.1) |

  - **実機未確認**(測れなかった): 接続タイムアウト型の障害(SYN が落ちる障害。Docker の `stop` は名前解決の失敗、`pause` は接続後の無応答になり、再現できない。読み取りで最大約 61 秒になる計算値は未検証)、DNS の遅延(Docker の内部 DNS は停止したコンテナを即座に解決失敗にする)、EP-05 の `rerun_of` の約 83 秒(事前読み取り 2 回 + Crawler の計算値)、受付の窓の途中でロックが `orphan` に見える時間(停滞中は EP-02 も 503 になり観察できない)、ブラウザ側のタイムアウト(測ったのは `curl` で、ブラウザの `fetch` ではない)、並行する複数ユーザーの負荷。
  - 値の整合は、構造として内側の計算値を外側が包含するものと、通常時の余裕で成り立つものがある。**構造保証があるのは**、Web・Nginx の 90 秒 ≧ `api` の Crawler 呼び出し(接続 3 + 応答 60 = 63 秒)、EP-13 の期限 4 秒 ≧ 確認 3 秒。**構造保証がなく、通常時の余裕で成り立つのは**、Web の読み取り 45 秒 ≧ 複数の読み取り EP、`api` の 63 秒 ≧ Crawler の受付(上)。後者が超えたときの挙動は、結果不明の 504(書き込み)と、部分結果・503(読み取り)の設計で受ける。

## 6. ヘルスチェック

- **`api` 自身**: `GET /healthz`(契約外の運用上の API。承認済みの案(ゲート3)。BAPI-P-13)。アプリケーションが作られ、受付を始めていれば 200・`{"status": "ok"}`(Indexer・Crawler と同形)。OpenSearch・Crawler・Indexer への到達性は見ない(内部情報は返さない)。コンテナの `HEALTHCHECK` に使う。
- **他コンテナの `/healthz`**: Admin API は Crawler・Indexer の `GET /healthz` を直接読む(確定。BAPI-K-5。ユーザー回答 2026-11-22。0001 Q1')。これは、
  - SD §7.3「`api` は `indexer` に接続しない」(起動順や稼働確認の方法は実装時に決めるとも書く。§12.5)の緩和を前提とし(I-60。HO-1)、
  - crawler-api の「`/healthz` は Admin API の契約外」(CAPI-P-19、§4.7)と indexer-api の同様の記述(§1。IA K67)に食い違う(I-61。HO-8・HO-14)。
  - 両者の `/healthz` は契約外のため、**2xx かどうかだけを判定し、本文は解釈しない**(承認済みの案。BAPI-P-13。作業プラン P-5)。応答形が変わっても Admin API は壊れない。Indexer は起動時の整理の完了まで接続拒否に見え(indexer-api §1)、Crawler は起動時の回復が終わるまで接続できない(crawler-api §3.1)ので、起動直後は「異常」に見える(B 8.1)。
- **確認先の URL は環境変数だけで決め、リクエストからは受け取らない**。確認のプローブは**リダイレクトに従わず、3xx は 2xx 以外として扱う**(B 8.1 の `unexpected_status`)。確認先を外から変えられる経路や、内部ネットワークの別のサービスへ誘導されうる経路を作らないため(導出)。
- 判定の詳細(異常と判定不能の境界、`web`・任意コンポーネントの判定)は B 8章(結果)と C(導出ロジック)。

## 7. 構成の共通方針(承認済みの案(ゲート3)。BAPI-P-18)

具体的なディレクトリ・モジュールは D が正本。本書は、Search API・MCP を足しても崩れない共通の規則だけを定める(Crawler・Indexer の構成に倣う)。

- **層**: エントリ(`main`・設定の読み込み)→ `server`(外側のアプリの汎用の口。機能パッケージを import しない)→ 機能パッケージ(`health`・`admin`。将来 `search`・`mcp`)→ `infrastructure`(外部システムへのアクセス)→ `common`(共通部品。葉で、誰にも依存しない)。機能パッケージを組み立てて `server` に渡すのは `main` だけ(D 4.1・4.2)。`health`(`GET /healthz`)は最初の機能パッケージで、`common` だけに依存する。
- **機能パッケージどうしは依存しない**(`admin` は `search`・`mcp` を import しない)。共通のものは `common` か `infrastructure` に置く。
- **外部システムへのアクセスは `infrastructure` だけ**: `opensearchpy` は OpenSearch アクセス(`cluster.health` のプローブを含む)、`urllib3` は Crawler クライアントと HTTP のヘルスプローブ(`web` の `/admin/` の確認を含む)だけ(v0.2: ファイル単位で `infrastructure/opensearch/request_relay.py` も。BAPI-P-25)、`anyio` は `common` の並行の部品だけが import する(D R5)。例外として `urllib3.exceptions` は、OpenSearch の例外の分類のため `infrastructure.opensearch`(`failure.py`・`health_probe.py`)に限って import してよい(3章。BAPI-P-22)。
- **Store 層へは読み取りだけ**: OpenSearch アクセスの Reader(許可リストのラッパー。D の語)は、書き込みのメソッドを**持たない**(型で書けない構成にする)。書き込みの経路は Crawler の HTTP クライアントだけ。
- 依存規則は AST(import 文)で機械検査し(`tests/architecture/`。Crawler・Indexer と同じ流儀)、外部アクセスの偽物は `tests/fakes/` に置く(D)。

## 8. コンテナ・compose への要求(承認済みの案(ゲート3)。BAPI-P-19)

本タスクは compose・Dockerfile を作らない。`api` サービスを足す infra の前提作業への要求を書く(9章)。

- サービス名 `api`。ビルドは `apps/api`。**`api` のイメージは Web UI を含まない**(Web UI のビルド(Node でビルド → Nginx に配置)は `web` サービスの `apps/web/Dockerfile` が担い、Node の版は E が指定する。v0.4 までは「Web UI のビルド成果物を含むマルチステージ」と書いていた。HO-36・37 の読み替え)。ベースイメージ・uv は Indexer の Dockerfile に倣い固定する。
- **`api` はホストへ publish しない**(`ports` を持たない。内部ネットワークのサービス名 `api:8080` だけで到達できる。コンテナ内のポートは固定の 8080(案)。Indexer の 8000・Crawler の 8001 と重ならない。G4-2)。**Admin API・Admin View のホスト側の入口は `web` だけ**で(OpenSearch・Indexer は別に 127.0.0.1 へ公開している)、`127.0.0.1:${WEB_HOST_PORT:-8090}:80`(コンテナ内は 80 固定で、ホスト側だけ `WEB_HOST_PORT` で変えられる。既定 8090 は 8080・8000・8001・9200 と重ならない)。`0.0.0.0` を省いた書き方はしない(既存の compose の「公開範囲」の注意と同じ)。`API_HOST_PORT` は本番用の `compose.yaml` では使わず、結合テストの上書き(`tests/integration/api/compose.test.yaml`)が、テストが `web` を経由せず `api` を直接呼ぶために `api` を `127.0.0.1:${API_HOST_PORT:-8080}:8080` で publish するときだけ使う(診断用。実装で確定)。v0.4 までは「`api` を `127.0.0.1:${API_HOST_PORT:-8080}:8080` で publish する」と書いていた(HO-54・HO-59)。
- 環境変数: `LORELEY_API_OPENSEARCH_URL`、`LORELEY_API_CRAWLER_URL`(`http://crawler:8001`)、`LORELEY_API_INDEXER_URL`(`http://indexer:8000`)、**`LORELEY_API_WEB_URL`(`http://web:80`。`api` が `{WEB_URL}/admin/` を確認して `web` の死活を判定する。4章。C 6.3・7.2)**など(B 11.7 の名前。C の一覧)。索引名は次のように渡す(作業記録 0027 の指摘。実物 `infra/opensearch/init-indices.sh`・`deploy/compose/compose.yaml`・Indexer・Crawler の `config.py` で確認): **`sources`・`jobs` の索引名は Crawler と同じ変数から、`deletions` は Indexer と同じ変数から、検索インデックスのエイリアス(`api` の `SEARCH_INDEX_NAME`)は `opensearch-init` の `SEARCH_INDEX_ALIAS`(既定 `loreley-documents`)と Indexer の `LORELEY_INDEXER_SEARCH_INDEX_NAME`(エイリアス)と同じ変数から渡す。`opensearch-init` の `SEARCH_INDEX_NAME` は実体名(既定 `loreley-documents-000001`)で別物なので、`api` に渡さない**。compose は、これらの変数をすでに揃えている(Indexer に検索・削除記録の索引名を渡し、`api` にも索引名 4 変数を渡す。HO-35 対応済み。v0.4 までは「現在の compose は Indexer に検索・削除記録の索引名を渡していない」と書いていた)。OpenSearch の認証・TLS(`OPENSEARCH_USERNAME`・`PASSWORD`・`VERIFY_CERTS`・`CA_CERTS_PATH`)を使うときは、Crawler・Indexer と同じ変数から渡す(C の案 AAA-P-30)。**`just_acquired` の猶予は、Crawler の `LORELEY_CRAWLER_ADMITTING_LOCK_GRACE_SECONDS` と Admin API の `LORELEY_API_ADMITTING_LOCK_GRACE_SECONDS` に同じ値を渡す**(1 つの変数から両方へ。ずれると画面の表示と Crawler の拒否がずれる。データは壊れない。C 5.9 の承認済みの案(ゲート3)。AAA-P-24)。**cron のタイムゾーンは、Crawler の `LORELEY_CRAWLER_TIMEZONE` と Admin API の変数に同じ値を渡す**(1 つの変数から両方へ。ずれると画面の表示と実際の実行時刻がずれる。運用前提。AAPI-P-11)。
- `depends_on`: `opensearch`(`service_healthy`)と `opensearch-init`(`service_completed_successfully`)。**`crawler`・`indexer`・`web` は待たない**(落ちていてもダッシュボードで異常を表示するため。BAPI-P-19)。逆に `web` は `api` の `service_healthy` を待つ(起動直後の `/api/` が 502 にならないため。`api` は `web` を待たない。実装で確定)。
- `healthcheck`: `GET /healthz`。再起動ポリシー `unless-stopped`。`stop_grace_period` は既定で足りる(処理中のリクエストの完了を待つ程度。仮)。
- `api` に検索対象のディレクトリはマウントしない(`:ro` のマウントは `crawler` だけ。SD §6.4)。

## 9. 申し送り(追従改訂)一覧

本タスクの 6 文書(A〜F)が、本タスクの範囲の外にある文書・ファイルに求める変更と、運用・実装時に引き継ぐ事項を、**この章だけ**に集める(他の 5 文書は申し送りを持たず、該当する HO 番号を参照する)。9.2 が申し送りの一覧(`HO-1`〜`HO-71`)、9.3 がゲート3(2026-11-23)の確認事項と回答(`G3-1`〜`G3-23`)、9.4 がゲート4(2026-11-26)の確認事項と回答(`G4-1`〜`G4-7`)。

### 9.1 読み方

- 本タスクは SD・PD・crawler / indexer 設計・機能設計・画面仕様・DS・compose・Dockerfile・README を**変更していない**。変更が要るものは、すべて 9.2 に書き、各文書の担当(別タスク)が反映する。状態は、ゲート3(2026-11-23)の承認後は、原則「未対応」(承認済みで、改訂・実施は別タスク。実装中に確認するものは「実装時確認」)。実施を確認できたものだけ「対応済み」「一部対応」にした(HO-51 と、v0.2 の更新(2026-11-26)で確認した HO-34・35・40・41・43〜45、**v0.5(2026-12-05)で確認した HO-53〜57・59・65**。下の「状態の付け方」)。
- SD は補助文書で、crawler-api v0.4 の I-20 は「SD は廃止予定のため修正しない」とする。SD への申し送り(HO-1〜HO-5)は、SD を改訂する場合(v0.9 想定)、または同じ記述を持つ後継の文書への反映として読む。本タスクはどちらも決めない。
- 種別: **既存設計の改訂要求**(既存設計の記述と食い違う、または前提を変える)/ **追記**(食い違いはなく、決まったことの追加・更新。追加作業を含む)/ **運用前提**(README・運用手順・compose の値で守る前提)/ **実装時確認**(実装・結合テストで確かめる)/ **将来課題**(本タスクの範囲外で再検討)。
- 緊急度: **高**=`api` の実装・infra 作業に着手する前、または初回リリース前に反映・合意が要る / **中**=実装期間中に反映 / **低**=記述の整理で、いつでもよい。
- **HO-51 だけは、設計タスクの後に API 基盤の実装タスク(`20261123_implement_api_base`)が追加した**(他の HO-1〜HO-50 は設計タスクが出した。内訳は 9.2.10 の表の直後)。
- **HO-52〜HO-68 は、Admin View フロントエンド設計 v0.2 のタスク(`20261126_create_admin_ui_system_design`。2026-11-26)が追加した**(内訳は 9.2.11。ゲート4の確認事項と回答は 9.4)。**あわせて、同タスクが既存の HO の内容・状態を更新した**: 内容を変更・追記したもの=HO-2(配信担当の変更。ユーザー指示)・HO-36・37(`web` の Dockerfile・compose への読み替え)・HO-42・46・47・48・49、状態を更新したもの=HO-24・34・35・38・40・41・43・44・45(根拠は各行の状態欄。多くは 0004 の X-BD8 と、2026-11-26 に `deploy/compose/` を読んだ確認)。本書の 9 章以外の本文(2・5・8 章、BAPI-K・P・U など)は変えていない。追従改訂は HO(HO-59・60・65)で申し送る。
- **HO-69 は、`20261202_add_opensearch_request_tab`(2026-12-03)が追加した**(9.2.12)。同タスクが HO-7・HO-39 の内容も更新した(EP-15 への追従)。
- **HO-70 は、`20261202_validate_delete_rerun_in_admin_api`(2026-12-04)が追加した**(9.2.13)。既存の HO は変えていない(HO-66 との関係は HO-70 に書いた)。
- **HO-71 は、`20261202_review_timeout_design`(Issue #13。2026-12-05)が追加した**(9.2.14)。同タスクは HO-9(U-10)・HO-45・HO-47・HO-48 のタイムアウト関連の内容と状態も更新した(値は変えていない)。
- **HO-59・HO-65 は、`20261205_fix_stale_design_doc_descriptions`(Issue #54。2026-12-05)が対応した**(HO-59=本書 v0.5、HO-65=C v0.5・D v0.3)。同タスクは、前提タスク B+C の HO-53〜57 も、ファイルで実施を確認して「対応済み」にした(9.2.11。確認日と根拠のファイルは各行の状態欄)。HO-71 (7) のうち C 6.3 も解消した(B 8.1 は Issue #39)。**HO-34・36・37・40・41 は、実装済みだが状態が古い(例: HO-36・37 は `apps/web/Dockerfile` に実装済み、HO-40・41 は `deploy/compose/README.md` に `web` の公開範囲の記述がある。ただし HO-40・41 の注意書きの中身は本版では照合していない)。本版の更新範囲外のため状態を変えていない**(別 Issue の候補)。
- 「出典」は本タスクの文書の ID(`I-n` は各文書の表。A は I-60〜、B は I-70〜、C は I-90〜、D は I-110〜、E は I-80〜89・I-120〜、F は I-100〜)。既存設計の ID(`CAPI-*`・`IA K n`・`AF-U-n`)は引用。
- 本タスク内の引き継ぎ(B 11.10 の C への引き継ぎ、E 12.6 の F への引き継ぎ、D 8.6 の A・B・C への修正依頼)は、6 文書の間で完結する作業の記録で、申し送りではない(HO には入れない)。
- 状態の付け方(HO-70 は、A・B は反映済みで他は未対応のため「一部対応」): ゲート3の承認後は、承認を待つものはなく、「未対応」(別タスクでの改訂・実施待ち)と「実装時確認」を使う。HO-50(0000 のパス記載の差)はユーザー判断待ち。**HO-51 だけは、追従改訂を終えたので「対応済み」(2026-11-23)**。v0.2 の更新(2026-11-26)で、実装済みと確認した HO-34・35・43・44 は「対応済み」、HO-40・41 は `api` について「対応済み」(`web` への適用が残る)、HO-45 は「一部対応」とした。**v0.5(2026-12-05)**: 実施をファイルで確認できた HO-53〜57 は、確認日と根拠のファイルを状態欄に書いて「対応済み」にした(確認は、ファイルを読んだ事実で、ユーザーの確認ではない)。HO-59 は本書(A v0.5)、HO-65 は C v0.5・D v0.3 の改訂で「対応済み」にした。状態を確認していない HO(HO-34・36・37・40・41 を含む)は変えていない。
- 申し送りにしなかったもの: SD §6.1・§6.2 の `Origin` 検査(ゲート2で不採用として扱った。BAPI-P-15。リスクは HO-41 と G3-2)、機能設計の「AF-5 は専用再実行 EP」(不採用のため。読み替えを HO-19 に書いた)、admin-view 10.4 の `web` と `api` の同居の扱い(I-72。画面は返された `state` を表示するだけで更新不要)。

### 9.2 申し送り一覧

#### 9.2.1 システム設計(SD。system-design-v0.8)

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-1 | SD §7.3 | 「`api` は `indexer` に接続しない」を緩和する。Admin API が Indexer の `GET /healthz` を直接読む(2xx かどうかだけ。本文は解釈しない)。`api`→`indexer` の通信経路が増える。起動順・稼働確認の方法(§12.5)は本設計(A 6章)に従う | BAPI-K-5・I-60・AAA-K-2。ユーザー回答(0001 Q1') | 既存設計の改訂要求 | 高 | 未対応 |
| HO-2 | SD §7.2 | **v0.2 で内容を変更(確定(ユーザー指示 2026-11-26。0003)。FARC-K-4)**: `web` は独立コンテナ(Nginx)とし、`/admin/` の静的配信と `/api/` のリバースプロキシを `web` が担う(ブラウザから見て同一オリジンのままで、CORS は要らない)。`api` は静的ファイルを配信しない。「Admin API もここに置く想定(案)」を `api` 内の admin パッケージで確定する点は変わらない。A 本文の追従は HO-59・60・65。(旧: `web` は独立コンテナにせず、`api` が Web UI を `/admin/` 配下に同一オリジンで静的配信すると書く) | BAPI-K-1・K-2・P-2、FARC-K-4・P-2・P-20(E v0.2)、0003 | 追記 | 中 | 未対応(**内容を変更**。ゲート4。2026-11-26。ユーザー指示による配信担当の変更) |
| HO-3 | SD §7.5、§12.1 #5 | Web UI の技術スタック「未決定」を、E 2章の構成(Vue 3・Vuetify 4.3.4・Vite・TypeScript 6.x ほか)で更新する。API 側は Crawler・Indexer と揃える(A 3章) | FARC-K-1・FARC-P-30・BAPI-K-3 | 追記 | 低 | 未対応 |
| HO-4 | SD §14.4 | 重複起動の 409 `lock_held` を Admin API が通常は成功として扱う案は採らない。成功扱いにせず 409 で、既存ジョブと「指定は反映されていない」(`options_applied=false`)を返す(ゲート1で承認)。リース切れ・失効ロックの警告は `lock_state` で表示する。画面仕様 7.7 の「SD §14.4 の案になる場合も…」は、この設計で足りる | I-62・I-70・AAPI-P-35 | 既存設計の改訂要求 | 中 | 未対応 |
| HO-5 | SD §14.2 | 「Admin API が Crawler に中継する操作」の行に、ソース削除ジョブの起動とデータソース設定の登録・更新を加える(固定の 6 経路。crawler-api の I-20 と同じ指摘)。同じ行の「突合の起動」は MVP にない(crawler-architecture I-2)ので、あわせて整理する | B 1.1・AAA-K-7、crawler-api I-20 | 追記 | 低 | 未対応 |

#### 9.2.2 プロダクト設計(PD。product-design-v0.19)

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-6 | PD §4.6・§6.2・§9.2 #13 | 機能設計 6.1 の追記 4 点のうち 1・3・4 を追記する: OpenSearch 最小ビュー(AF-17。EP-12)、Loreley ダッシュボード(AF-18。EP-13)、`rewrite_mode` の画面指定(AF-3。EP-06)。いずれも機能設計でユーザー確認済み(UC-12・UC-16)。2 点目は HO-7 | 機能設計 6.1・AF-U-2、B 1.2 | 既存設計の改訂要求 | 低 | 未対応 |
| HO-7 | PD §3・§4 | Admin API の読み取り範囲を「Store 層」に限る書き方を広げる。検索インデックス(IA K53)と OpenSearch のクラスタ情報(`cluster.health`・`cat.*`)も読み取り専用で読む。書き込みはしない(BAPI-K-8)。**v0.2: さらに、OpenSearch への GET・HEAD のリクエストを任意のパスで中継する EP-15 も読み取りの範囲に含める**(EP は POST だが、OpenSearch へ送るのは GET・HEAD だけで、データを変える書き込みではない。`loreley-*` を含む全インデックスに加え、クラスタ・ノード・スナップショットの情報など `api` 用ユーザーに許された範囲の GET・HEAD のすべてを読め、データを変えない副作用のある GET(`_refresh` など。既知の例に限る)は送れる。認証なし・ローカルホストの信頼環境の範囲内として扱う(ユーザー回答 2026-12-03)。B 7.2・C 2.3 (6)。PD への追記は別タスク。HO-69) | I-63・機能設計 6.1 の 2・AAA-K-6・AAA-P-1・B 7.2・AAA-P-47〜49 | 既存設計の改訂要求 | 低 | 未対応 |

#### 9.2.3 crawler 設計(crawler-api-v0.4・crawler-architecture-v0.4)

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-8 | crawler-api §4.7・CAPI-P-19 | `/healthz` は「Admin API の契約外」のまま、Admin API が 2xx かどうかだけを読んで死活の判定に使うと追記する(応答形は契約外のまま。変わっても Admin API は壊れない) | I-61・BAPI-P-13・BAPI-K-5 | 追記 | 中 | 未対応 |
| HO-9 | crawler-api CAPI-U-1・U-3・U-5・U-6・U-10 | 本設計での扱いを反映し、解消または一部解消とする。U-1: Admin API 設計(B・C)ができた(409 の扱いは AAPI-P-35)。U-3: 単位変換(日→秒、%→割合)と範囲検証は Admin API(AAPI-P-7・P-14)、既定値の補完は画面(AAPI-P-20)。U-5: `lock_held` は成功扱いにせず、409 で既存ジョブ・「指定は反映されていない」・`lock_state` を返す(AAPI-P-35)。U-6: `cancel_after_finish_notice`(EP-10)で「取消は削除を止めていない」を示し、取消の完了は J2 の `status` の自動更新で確認する。U-10: Crawler への接続 3 秒・応答 60 秒は、接続 3 秒は実測と計算で確認して**確定**、応答 60 秒は値を変えず**暫定維持**(v0.4。Issue #13。5.6。通常時の余裕は実測で確認したが、受付の期限がなく、結果不明の 504 で受ける設計。受付の期限は別 Issue #70)。CAPI-U-10 の追従は HO-71 | B 11.6・A 5.6 | 追記 | 低 | 未対応(U-10 は v0.4 で解消。他は v0.3 のまま) |
| HO-10 | crawler-api 4.4.3「順序の帰結」 | 文言を直す。設定があり保存済みの `connector_type` が読めるときだけ先に検証する。設定がなければ検証せず 404、種別が読めなければ 500(手順 3・4 が正)。`config_invalid` が先に返りうるのは 409 `source_deleting` に対してだけ。現行の文言は 404 についても先に検証されるように読めて曖昧 | B 3.4(EP-04)・9.2.5(作業記録 0010・0011 の指摘) | 追記 | 低 | 未対応 |
| HO-11 | crawler-api 3.3・4.4、connector-file-system(`config_invalid` の `message`) | Admin API は `config_invalid` の `message`(「項目名(配列は添字): 違反の種類」)と、Connector が定める日本語の固定文(`detail`)を、分解・完全一致で照合して項目別エラーにする(ユーザー回答で方式を承認。Connector の検証規則は複製しない)。`message` の形式や固定文を変えるときは、B 2.5・C 4.5・画面の対応表も更新する。Crawler が項目別の構造を返せば分解は不要になる | AAPI-U-2・AAA-K-4(0004) | 追記 | 中 | 未対応 |
| HO-12 | crawler-api 4.1 | `existing_job.lease_expires_at` が日時として読めないときだけ番兵値 `0001-01-01T00:00:00.000Z` を返す(他は `null`)。Admin API はそのまま通し、画面は「期限切れ」として扱う。この番兵値を契約として維持する | I-73・B 2.11・FARC-P-24 | 追記 | 低 | 未対応 |
| HO-13 | crawler-architecture 11章、crawler-api 4.3 | 受付の途中のロックとみなす `acquired_at` の猶予(60 秒。仮値)の環境変数名 `LORELEY_CRAWLER_ADMITTING_LOCK_GRACE_SECONDS`(既定 60。実装にはある)を書く。Admin API が同じ値を持つ必要があるため | I-91・AAA-P-24 | 追記 | 中 | 未対応 |

#### 9.2.4 indexer 設計(indexer-api-v0.10・indexer-architecture-v0.10)・検索インデックス設計

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-14 | indexer-api §1、IA K67 | `/healthz` は契約外のまま、Admin API が 2xx かどうかだけを読んで死活の判定に使うと追記する。Indexer は起動時の整理が終わるまで接続拒否に見える(§1) | I-61・BAPI-P-13 | 追記 | 中 | 未対応 |
| HO-15 | indexer-architecture U-30(K53) | Admin API の検索インデックスの読み取り条件への回答を反映し、U-30 を解消する。エイリアスだけを読む、`search`・`msearch` だけ(書き込み・`scroll`・PIT・スクリプトは呼ばない)、本文・要約は読まない、1 回に最大 100 件 | AAA-P-5(C 3.6) | 追記 | 中 | 未対応 |
| HO-16 | `opensearch/schema/search-index-v0.10.md` 4.1 | 「エイリアス名・実インデックス名は未決」を、エイリアス `loreley-documents`・実体 `loreley-documents-000001`(`init-indices.sh` と Indexer の既定)に確定する | I-90 | 追記 | 低 | 未対応 |

#### 9.2.5 機能設計(ui-admin-functions-v0.1)

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-17 | AF-17(3.7) | O1 にインデックスの絞り込み(画面仕様 opensearch の #37 で追加された絞り込みフォーム)を追記する。絞り込み・並べ替え・ページ分けは画面側で、EP-12 にパラメータはない | AAPI-P-6・画面仕様 opensearch 0章・admin-view 10.3 | 追記 | 低 | 未対応 |
| HO-18 | AF-U-1・3・5・6・7・9・10・13 | 解消を反映する(状態は B 11.6 の表)。U-1: 死活は `/healthz` の直接取得(HO-1)。U-3: 通知は 409 の `options_applied=false`・`requested`、ダッシュボードの更新間隔は 30 秒、「停止中」表示は将来拡張。U-5: 原本サイズ超過は専用タブ、「既存/新規」は検索インデックスの `document_id` の有無、本文の切り詰めの表示先は後続。U-6: `stalled`・登録文書数・取消の確認。U-7: Admin API が検証・変換(`ttl` 下限 1 は案)。U-9: 最終クロール完了日時は成功・一部成功の `finished_at` の最大値。U-10: 形は EP-10 の `registration`、数え方・保持は後続。U-13: cron のタイムゾーンは Admin API の環境変数を EP-14 で返す(次回実行予定日時は MVP に含めない) | B 11.6 | 追記 | 低 | 未対応 |
| HO-19 | AF-5(再実行) | 「元ジョブの両指定(`force_delete`・`rewrite_mode`)を Admin API が読んで起動の指定に渡す」(導出)を、「専用の再実行 EP を採用しなかったため、Admin View が EP-10 の応答(`force_delete`・`rewrite_mode`・`rerunnable`)をもとに EP-06 を呼ぶ」に読み替える | I-75・BAPI-P-15・AAPI-P-15(ゲート2 #19。ゲート3 G3-1 で不採用のままでよいと確認済み) | 追記 | 中 | 未対応 |
| HO-20 | AF-18・AF-20 | ダッシュボードの更新間隔 30 秒と Dashboards への外部リンクの出典は、機能設計(AF-U-3(c)・AF-U-11 で後続に委ねていた)ではなく、画面仕様 dashboard 4.1(#26。ゲート C)と admin-view 3章(ゲート B)と書く | AAPI-P-40(作業記録 0010 の指摘) | 追記 | 低 | 未対応 |

#### 9.2.6 画面仕様・デザインシステム(admin-view・DS・画面仕様 5 本)

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-21 | admin-view 10.4 | (1) `config_invalid` の項目別表示は案(a)(Admin API が Crawler の `message` を分解)に決まったと書く(推奨は案(b)だった。ユーザー回答で変更)。(2) 取得設定の上限値(100・1,024)と要約の有効 / 無効は API が返さない(画面が既定値・条件付き文言で表示し、最終判定はサーバー)と回答する | I-71・AAPI-K-5・AAPI-P-9・AAPI-P-20 | 追記 | 低 | 未対応 |
| HO-22 | admin-view 4.2 | route の `path`(`/`・`/sources` …)は `/admin/` からの相対(Router の `base: '/admin/'`)と注記する | I-81・FARC-P-2 | 追記 | 低 | 未対応 |
| HO-23 | DS 10.1 | TypeScript 7 の「`vue-tsc` が動かない報告がある」を「公式未対応(コミュニティの橋渡しで動く例はある)」に直す。結論(TypeScript 6.x 固定)は同じ | I-80(0004) | 追記 | 低 | 未対応 |
| HO-24 | DS 10.1 | 案として残る記述を更新する。Hey API の採用(exact pin。ゲート2)、「API の型は別タスク」は本タスクで決まった(E 5.2)、技術スタックの構成要素(Vue 3・Vite・Vue Router・TanStack Vue Query・Vitest・`vite-plugin-vuetify`・ESLint / Prettier・Playwright)はゲート1で承認済み | FARC-P-1・FARC-P-30(0013) | 追記 | 低 | 未対応(v0.2 の版・構成の更新分は HO-68 に追加) |
| HO-25 | DS 5.3 | `meta.title` は「文字列」だけでなく、`string` または `(route) => string`(S2・J2 の識別子・ジョブ ID を入れる動的な title)を許すと補足する | I-83・FMOD-U-10 | 追記 | 低 | 未対応 |
| HO-26 | DS 5.3 | `featureFlag` と外部リンクの扱い。本設計は、ナビ(`SideNav`・外部リンク領域)だけで評価しルートは隠さない。外部リンク項目は route を持たないため、route `meta` でなく定義表(`shell/externalLinks.ts`)で持つ。DS 5.3 の「ナビとルートを隠す」「定義は route `meta` にだけ」との差を、DS を直すか本設計を直すかで解消する | I-89・FARC-P-18・FMOD-P-29 | 既存設計の改訂要求 | 中 | 未対応 |
| HO-27 | DS 4章・6章 | 部品名・節を足す。`PageHeader`(DS 6.1 の「ページ見出し領域」)、注記ブロック(アイコン+文。`role` なし)、確認ダイアログ(本設計の `ConfirmDialog`・`ConfirmCheck`・`TypeToConfirm`)、`ShardMatrix` の部品群(DS 4.15 に独立した節・部品名の一覧がない) | I-100〜I-103 | 追記 | 低 | 未対応 |
| HO-28 | sources 2.4 | `reason` → 文言の表に、B の `range`・`exclusive`・`config_invalid` を追記する | I-84・E 6.4 | 追記 | 中 | 未対応 |
| HO-29 | 画面仕様(opensearch・documents・sources・jobs) | B の応答から必要になる状態を追記する。O1 の `truncated=true`、X1 の `source` が存在しないとき、S2・S4 で設定項目が読めない(`malformed`)とき、J2 の `stalled`・`rerunnable` が `null` のとき、S4 で保存値のしきい値が小数第 3 位以下を持つとき(丸め注意)、S2 のロック状態が `unknown` のとき。暫定の扱いは E 6.7・7.6・7.7・5.10 | I-87・FARC-P-27〜29・FARC-P-34 | 追記 | 中 | 未対応 |
| HO-30 | jobs 2.3、画面仕様の全般 | (1) 値の読めない `null`(`status=null` のジョブ、`registration` の件数・`partial`・`phase`)の表示を定義する(本設計の案は「—」+視覚的に隠した「読み取れません」。`status=null` はタグ・操作なし)。(2) `rerun_blocked_reason=source_missing` の理由文言を足す(削除中・削除済みの文言もない。本設計の案は「再実行」を出さない) | I-120・I-121・FARC-P-36・P-37・AAPI-P-41 | 追記 | 中 | 未対応 |
| HO-31 | admin-view 7.7、sources 1.5 | 孤児ロック・取得直後の `lock_held`(`existing_job.status=null`)では J2(EP-10)が 404 になりうる。本設計の案は「ジョブを表示」を出さず、S2 のロック状態カードへ導く(孤児ロックの解放の入口は S2 だけ)。J2 へ導く 7.7 の記述との差を直す | I-88・FARC-P-35 | 既存設計の改訂要求 | 中 | 未対応 |
| HO-32 | dashboard 3.3 | 判定不能の理由に「結果が古い」を挙げるが、Admin API は毎回確認するためこの理由を返さない(古さはクライアントが前回データを降格して表す。同 4.3)。画面側で足りるため更新は不要。理由コードの一覧は B 8.1 | I-74 | 追記(任意) | 低 | 未対応 |
| HO-33 | DS 4.9・14章 | ブラウザと Crawler(`cron_timezone`)のタイムゾーンが異なるときの日時の表示は未決。本設計はローカル時刻の表示(FARC-P-33)のままで、決めない | FARC-U-19、ゲート3 G3-13(決めず画面設計に任せる) | 将来課題 | 低 | 未対応 |

#### 9.2.7 compose・Dockerfile・CI・検査器(infra の前提作業)

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-34 | `deploy/compose/compose.yaml` | `api` サービスを足す。ビルドは `apps/api`、ホストの publish は `127.0.0.1:${API_HOST_PORT:-8080}:8080`(`0.0.0.0` を省いた書き方はしない)、`depends_on` は `opensearch`(`service_healthy`)と `opensearch-init`(`service_completed_successfully`)だけで `crawler`・`indexer` は待たない(落ちていても異常を表示するため)、`healthcheck` は `GET /healthz`、再起動は `unless-stopped`。`api` に検索対象のディレクトリはマウントしない | A 8・BAPI-P-14・P-19 | 追記 | 高 | **対応済み**(`deploy/compose/compose.yaml` の `api` に実装済み。確認 2026-11-26。0004 の X-BD8)。ただし `ports`(`127.0.0.1:${API_HOST_PORT:-8080}:8080`)は、ゲート4(G4-2)で本番用の `compose.yaml` から外すことになった(HO-54) |
| HO-35 | compose の環境変数 | `api` に次を渡す。(1) `ADMITTING_LOCK_GRACE_SECONDS` は Crawler の `LORELEY_CRAWLER_ADMITTING_LOCK_GRACE_SECONDS` と同じ変数から。(2) 索引名: `sources`・`jobs` は Crawler と、`deletions` は Indexer と同じ変数から。検索エイリアス(`api` の `SEARCH_INDEX_NAME`)は `opensearch-init` の `SEARCH_INDEX_ALIAS` と Indexer の `LORELEY_INDEXER_SEARCH_INDEX_NAME` と同じ値にし、init の `SEARCH_INDEX_NAME`(実体名)は渡さない。現在の compose は Indexer に検索・削除記録の索引名を渡していないため、変数を揃える。(3) OpenSearch の認証・TLS(使うとき)は Crawler・Indexer と同じ変数から。(4) cron のタイムゾーンは Crawler の `LORELEY_CRAWLER_TIMEZONE` と同じ変数から(HO-43) | A 4・8、I-90・I-93、AAA-P-24・P-30、AAPI-P-11 | 追記 | 高 | **対応済み**(compose に実装済み。確認 2026-11-26。0004 の X-BD8)。(1)(2)(4) は `api` の環境変数と `compose.yaml` 冒頭の同値定義で確認した。(3) は「使うとき」の条件で、現行の compose はどのサービスにも認証・TLS の変数を渡していない(OpenSearch のセキュリティは無効) |
| HO-36 | `apps/api` の Dockerfile → **`apps/web/Dockerfile`**(v0.2 で読み替え) | Node のビルドステージを足す(Node 24 LTS。タグ+ダイジェスト固定、`npm ci`。型生成はビルドステージで行わない)。成果物 `dist/` を `api` イメージの `/app/web`(`LORELEY_API_WEB_DIST_DIR` の既定)にコピーする | FARC-P-3・P-20、AAA-P-43、E 3.5 | 追記 | 高 | 未対応(**読み替え**。ゲート4・ユーザー指示 0003: Node のビルドステージは `api` でなく `web` の Dockerfile に置き(Node 24 でビルド → Nginx イメージの `/usr/share/nginx/html/admin` に `dist/` をコピー)、`api` イメージは Web に依存しない。`/app/web`・`LORELEY_API_WEB_DIST_DIR` は撤去(HO-55)。前提タスク B+C。HO-53) |
| HO-37 | compose・Dockerfile のビルドコンテキスト | 既存の compose は `build: ../../apps/<名前>`(コンテキスト=アプリのディレクトリ)で、`apps/api` を文脈にすると `apps/web` が見えない。コンテキストをリポジトリの `apps` 以上にするか、compose の `additional_contexts`(対応する Compose の版は推測で未確認)で足す。A 8 の「ビルドは `apps/api`」はこれに合わせて追従する | I-82・FARC-U-11 | 追記 | 高 | 未対応(**読み替え**。ゲート4・ユーザー指示 0003: `web` が自前の Dockerfile を持ち、compose は `build: ../../apps/web`(コンテキスト=アプリのディレクトリ)になるため、`apps/api` を文脈にする問題は消える。FARC-U-11 は解消。Node ベースイメージのタグ・ダイジェストは前提タスク B+C で決める。HO-53) |
| HO-38 | CI | 書き出した OpenAPI JSON と Hey API の生成コードをコミットし、CI で再生成の差分を検査する。静的解析・テストの実行順は E 10・11章 | FARC-P-6・P-23・BAPI-P-10 | 追記 | 中 | 未対応(コミット方針は **FARC-P-6 を維持(承認。ゲート4・G4-3)**。生成は決定的で 17 ファイル。確認 2026-11-26。0005。CI の再生成は Node(`openapi-ts`)と Python(`openapi_export`)の両方の環境が要る(E 11.2)。`openapi_export.py` の docstring の修正は前提タスク A。HO-52) |
| HO-39 | `apps/api` の `tests/architecture/`(Crawler の `dependency_rules.py` を流用) | Crawler の検査器は `urllib3` の所有者をモジュール単位で `indexer_client` だけとし、`opensearch` に使わせない前提。`urllib3.exceptions` をファイル単位(`infrastructure.opensearch` の `failure.py`・`health_probe.py`)で許す拡張が要る。読み取り専用の検査は許可リスト方式(Indexer の拒否リスト方式からの変更)。**v0.2: EP-15 の中継の層のため、`urllib3` の本体の import も `infrastructure/opensearch/request_relay.py` の 1 ファイルに限ってファイル単位で許す**(他の `infrastructure/opensearch` のファイルでは拒否されること、`request_relay.py` が `urllib3.exceptions` を import するなら、最長一致のためその所有者にも加えることを確認する。D の R5・AAM-U-10)。`failure.py`・`health_probe.py` の分は、`apps/api` の `dependency_rules.py`(`LibraryOwners.files`)で実装済みであることを 2026-12-03 に確認した。**`request_relay.py` の分も実装済み**(2026-12-03。`urllib3` の `files` に `request_relay.py` だけを追加。`request_relay.py` は `urllib3.exceptions` を import せず属性アクセスで参照するので、`urllib3.exceptions` の所有者は変えていない。D の AAM-U-10 は確認済み) | I-92・I-94(C)・I-110・I-111(D)・AAM-P-12・P-19・P-31・BAPI-P-25 | 実装時確認 | 中 | 対応済み(2026-12-03。`urllib3.exceptions` の分と `request_relay.py` の分のどちらも実装済み) |

#### 9.2.8 README・導入手順

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-40 | README・導入手順(PD §6.1 に対応) | `api` は認証がなく、既定は localhost だけで待ち受ける(ホストへの publish は 127.0.0.1)。社内ネットワークへ公開すると、到達できる全員が破壊的操作(強制削除モードのクロール、データソース削除ジョブ、ロック解放、取消、設定の登録・更新)を実行できる。`connector_config` の `root` に Crawler のコンテナから見える任意のパスを指定できる(読めるのは `:ro` のマウントだけ)。これらを明示する | A 2.3・BAPI-K-4・PD §6.1 | 運用前提 | 高 | **対応済み**(`api` について。`deploy/compose/README.md` に追記済み。確認 2026-11-26。0004 の X-BD8)。**`web` への適用が残る**(ゲート4・G4-2: `/api/` を proxy する `web` が認証なしの破壊的操作の入口になる。README の更新は前提タスク B+C。HO-54) |
| HO-41 | README・導入手順 | ブラウザ経由の書き込み要求への保護がないことを注意書きにする。悪意あるウェブページが、ユーザーのブラウザから本文なしの POST(EP-05・06・07)を送る攻撃で、DNS rebinding なら全 EP が対象。将来の認証設計に引き継ぐ(BAPI-U-3 と合わせる)。ゲート3(G3-2。2026-11-23)でリスクの受け入れと README の注意書きが承認済み。注意書きは未対応 | BAPI-U-8・A 2.3 | 運用前提 | 高 | **対応済み**(`api` について。`deploy/compose/README.md` に追記済み。確認 2026-11-26。0004 の X-BD8)。**`web` への適用が残る**(同上。HO-54) |
| HO-42 | README・導入手順(`apps/web`) | Node の版(**v0.2: `^22.22.2 \|\| ^24.15.0 \|\| >=26`**(jsdom 31 の engines。ゲート4・G4-3)。推奨 24 LTS。`.nvmrc`・`engines`・`engine-strict=true` で固定し、Node 25(EOL)は対象外。E 2.2。旧: 22.18 以上の 22 系・24 系・26 以上)、型生成の手順(`gen:api` は 2 段: `uv run python -m loreley_api.admin.openapi_export <出力>` で OpenAPI JSON を書き出し(`apps/api` の Python 環境が要る)、Hey API(`openapi-ts`)で生成して、生成物と JSON をコミットする。E 5.2)、OpenAPI の実行時公開は既定で無効(`LORELEY_API_OPENAPI_ENABLED`)で型生成には不要、を書く | FARC-P-3・P-6・U-5、BAPI-P-4・P-10 | 追記 | 中 | 未対応(v0.2: Node の版・型生成の手順は E v0.2 の 2・5.2 に従う) |

#### 9.2.9 運用前提

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-43 | 運用手順・compose | cron のタイムゾーンは、Crawler の `LORELEY_CRAWLER_TIMEZONE` と Admin API の `LORELEY_API_CRON_TIMEZONE` に同じ値を渡す(compose の共通変数)。ずれると、画面の表示と実際の実行時刻がずれる | AAPI-P-11・BAPI-K-7・BAPI-P-19 | 運用前提 | 中 | **対応済み**(compose に実装済み。確認 2026-11-26。`LORELEY_CRAWLER_TIMEZONE` と `LORELEY_API_CRON_TIMEZONE` が同じ変数 `LORELEY_CRON_TIMEZONE` から渡る。0004 の X-BD8) |
| HO-44 | 運用手順・compose | 受付途中の猶予(60 秒)は、Crawler の `LORELEY_CRAWLER_ADMITTING_LOCK_GRACE_SECONDS` と Admin API の `LORELEY_API_ADMITTING_LOCK_GRACE_SECONDS` に同じ値を渡す。Crawler の値を Admin API が読む手段はない。ずれると、ロック状態の表示と操作の可否がずれる(データは壊れない) | AAA-P-24・AAA-U-6・AAPI-U-6 | 運用前提 | 中 | **対応済み**(compose に実装済み。確認 2026-11-26。Crawler と `api` の猶予が同じ変数 `LORELEY_ADMITTING_LOCK_GRACE_SECONDS` から渡る。0004 の X-BD8) |
| HO-45 | 運用手順 | 起動直後はダッシュボードが「異常」、Crawler への操作が 503 に見える。Indexer は起動時の整理が終わるまで接続拒否に見え、Crawler は起動時の回復が終わるまで接続できない(**v0.4 で訂正(Issue #13。実測)**: 「最大約 3 分」は誤り。回復は操作数で決まり、何もない最小構成(2 操作)では約 0.1 秒で終わり、受付の再開は`docker restart` のコマンドが返ってから約 3 秒後(開始からは約 4〜5 秒)(EP-06 が初めて 202 になった時刻の実測。コマンドは 1.3〜1.6 秒で返る)。前回クラッシュの典型は 5 操作。Dockerfile の `--start-period` 180 秒は、通常時には十分。**OpenSearch が停滞していると、回復の最初の操作が約 93 秒で失敗してプロセスが終了し、再起動を約 100 秒周期で繰り返す**(設計どおり。起動時の回復が失敗したら終了して再起動に任せる)。Docker の healthy 表示は、実際に受け付けられるようになってから最大 15 秒遅れる(`interval` 15 秒)。測定は 1 台の開発用 Mac での通常時の桁の確認)。Indexer の再起動では、ダッシュボードの確認で `abnormal` だった観測の長さが約 3〜4 秒で、受付の再開は再起動の開始から約 4〜5 秒後だった(確認の間隔のため、3〜6 秒の範囲でしか分からない)。回復後は自動で応じる。Crawler・Indexer の停止中も、読み取りの EP は OpenSearch だけで応答する | A 6、B 8.1・9.1・10章、AAPI-U-1 | 運用前提 | 低 | **一部対応**(`deploy/compose/README.md` の「起動直後の見え方」に記載済み。ただし README 自身が実機未確認と明記しており、実機確認は一部。0004 の X-BD8。確認 2026-11-26。**v0.4: 本書の内容(回復の長さ・OpenSearch 停滞時の挙動)は実測(Issue #13)で更新した。README の実測での更新は同タスクの別の作業**) |

#### 9.2.10 実装時確認事項・将来課題・その他

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-46 | crawler-api 3.3「パスの扱い」(実機確認) | `job_id`(`%`・`?`・`#`・`.`・`%2F` など)を全文字符号化(`quote(safe="")` の後に `.` を `%2E` に置換)して送ったときの Crawler の挙動を、実 uvicorn で確認する(現在の記述は TestClient の実測)。400・404 が返れば EP-07 では 404 `job_not_found` に写す。生成 SDK がパスの値をどうエンコードするかも確認する。**v0.2(確認 2026-11-26。0005 の 3)**: SDK 側は確認済み。`encodeURIComponent` で `%`・`?`・`#`・`/`・日本語は符号化されるが、`.`・`..`・空文字は URL が壊れる(一覧 EP や 1 階層上を叩く)ため、フロントが送信前に検証して拒否する(FMOD-P-4・FARC-P-44。`source_id`・`job_id` とも)。`api` 側は `.`・`..`・`%2E`・`?`・`#` を 404 `job_not_found`、`%2F` を 404 `not_found` で返す(0004 の 2.5)。**残り**: Crawler の実 uvicorn での挙動(上。本タスクでは確認していない)と、Nginx 越しの `%2F`・`%2E` の保持(FARC-U-21。HO-58) | AAPI-U-12・AAA-U-4・FARC-U-18・FMOD-U-2・FARC-U-21 | 実装時確認 | 中 | 一部確認(SDK 側は確認済み。符号化の方式は G3-6)。残りは実装時確認 |
| HO-47 | E・F(フロントエンド) | 実装時に確認する(**v0.2 で解消したものは外した**)。Vuetify 4.3.4(`VDataTableServer` の挙動 FARC-U-2・FMOD-U-4、DS が「実機で要確認」とする挙動 FARC-U-14)、`@mdi/js`(Apache-2.0)の社内ポリシー(FARC-U-3)、Playwright の `baseURL`・時計操作(FARC-U-8)、jsdom 31 での Vuetify 部品・相対 `baseUrl`(FARC-U-9)、Vue Query v5 の `isLoading` の意味(推測として本文に明記した点のひとつ)ほか。**新規(v0.2)**: `vite-plugin-vuetify` 2.1.3 に Vite 8 の明示対応がない(FARC-U-20)、Nginx 越しの `%2F`・`%2E`(FARC-U-21。HO-58)、API クライアントの設定の実機確認(FARC-U-22・FMOD-U-12)、EP-01 の反映遅れ(FARC-U-23)、`stalled=true` の経路(FARC-U-24)、EP-11 の行型ごとの `expectedFields`(FMOD-U-13)、依存全体の `npm ci`・`npm audit`(FARC-U-25)、Docker マルチステージ・EP-09 の複数ページ・S1 の `status=null` の実データ・Vue Query v5 の `isLoading`(FARC-U-26)。**解消して外したもの**: Node の要件(FARC-U-10)、Hey API の `throwOnError`・生成コードのコミット方針(FARC-U-4・5。コミット維持はゲート4・G4-3)、`app.frontend("/admin")` の細部(FARC-U-6 は Nginx の設定の確認に読み替え。HO-58)、`vite-plugin-vuetify` と Vite 8 の組み合わせ(FARC-U-1 は解消。明示対応なしは FARC-U-20)。生成型は B の `null` 許容(`registration.partial` ほか)をそのまま反映する。**一覧(状態つき)は E 12.4(FARC-U-1〜26)・F 8.4(FMOD-U-1〜13)を正とする**。**v0.4(Issue #13。2026-12-05)**: FARC-U-16(API クライアントのタイムアウト 読み 45 秒・書き 90 秒の実測。BAPI-U-6)は、通常時の余裕(読み取り EP の最大 907 ms で約 50 倍、書き込みの受付の最大 83 ms)と、`api` が書き込みの 504 を 60 秒で返し 90 秒の手前で受けることを実測で確認し、値を変えず確定した(E v0.5 で解消。HO-71)。**ブラウザの `fetch` 側のタイムアウトの挙動は実機未確認**(測ったのは `curl`)で、FARC-U-22 に残す。HO-47 は一部解消 | FARC-U・FMOD-U・B 2.2 | 実装時確認 | 中 | 実装時確認(v0.2 で一覧を更新。**FARC-U-16 は E v0.5 で解消(ブラウザ側のタイムアウトの挙動は FARC-U-22 に残す)**) |
| HO-48 | A・B・C・D(API) | 実装・結合テストで確認する。A 10.4(BAPI-U-1〜7)、B 11.4(AAPI-U-1〜12。上流の状態名・理由コードの確定時の再確認 U-3、要約未生成タブの実データでの検証 U-8 を含む)、C 12.4(AAA-U-1〜10。`cluster.health`・`cat.*`・`mget`・`msearch` の応答の形、`Connection: close` の挙動、実行中でロックなしの `stalled`、同時実行の上限と所要時間の実測、最小権限、EP-13 の期限後に残るスレッド)、D 8.4(AAM-U-1・3〜9。AAM-U-2 は基盤の実装とユーザー回答で確定した。AAM-K-5。HO-51)。A 10.4 の BAPI-U-2 は、サブアプリへの `FastAPI(root_path=…)`・入れ子のマウント・OpenAPI の `servers`・`paths` に絞って残る。**v0.2 の状態変化(0004 の 3 章。確認 2026-11-26)**: BAPI-U-1(`app.frontend()` の細部)は配信が `web` に移って消滅(後継は Nginx 設定の確認。HO-58)。BAPI-U-2 は `servers` 固定・`paths` 相対を確認済みで部分解消(入れ子のマウント・`FastAPI(root_path=…)` は未検証。Nginx がパスを変えなければ `root_path` は不要)。AAPI-U-11 は確認済み(接続拒否・名前解決失敗。タイムアウト・HTTP エラーは未検証)。AAPI-U-1・2・4・7 は一部確認、AAPI-U-5・8・9・AAA-U-7・10 は未検証のまま(`stalled=true` の経路は推測のまま)。**v0.4 の状態変化(Issue #13。2026-12-05。1 台の開発用 Mac での通常時の桁の確認)**: BAPI-U-6(区分別の上限は計算で妥当。Crawler・OpenSearch のタイムアウトは実測で確認。5.6)、AAPI-U-5(EP-01・09 の負荷。ジョブ記録 10,001 件でも EP-01 は最大 87 ms、EP-09 は最大 85 ms。B 11.4)、AAA-U-6(猶予は Crawler と `api` で共通の変数から渡り同値。60 秒のまま暫定維持。受付の窓を縮めるのは別 Issue #70)、AAA-U-7(同時実行の上限は、単一管理者の通常利用を前提に妥当と判断(通常時の区分別の上限の合計は 32。EP-13 の期限後に放棄されたスレッドはこの上限の外に残りうる)。**EP-15 の応答全体の期限は別 Issue #72、`crawler` 区分のトークン待ちの上限は別 Issue #70**。負荷試験はしていない)、AAA-U-10(EP-13 の期限後に残るスレッド: 通常は残らない。接続・読み取りのタイムアウトを使い切る障害を仮定した計算値は、HTTP の確認で最大 3 秒、OpenSearch の確認で接続 3 + 読み取り 3 = 最大 6 秒で、再試行はない)を閉じた(C 12.4)。残る AAA-U-7 の「R-3・R-6 の所要時間(ジョブ記録が 10 万件規模のとき)」は未測定 | BAPI-U・AAPI-U・AAA-U・AAM-U | 実装時確認 | 中 | 実装時確認(**v0.4 でタイムアウト関連は一部解消**) |
| HO-49 | Search API・MCP の設計時 | 再検討する。Admin API の破壊的操作が Search API と同じ公開範囲になる問題(認証の追加が前提。BAPI-U-3)、`/`(ルート)と Search View の配置・`/admin/` 以外のフォールバック(BAPI-U-4)、`search`・`mcp` を `admin` の兄弟に置く構成(AAM-U-6)、`shared/` の範囲と Search View と同じビルドにするか(FMOD-U-7・FARC-U-17)。**v0.2**: `web` が `/` を 302 `/admin/` にする暫定の扱い(FARC-P-40。Search View の置き場が決まるまで。BAPI-U-4 は未決のまま)。同じ `web` が将来 Search View も配信しうる(E 1.3) | BAPI-U-3・U-4、AAM-U-6、FMOD-U-7、FARC-U-17 | 将来課題 | 低 | 未対応 |
| HO-50 | 要件 0000(`agent_tasks/20261122_create_admin_system_design/`) | 成果物パスの記載(`ui-admins/api/ui-admin-api-*`)が、ユーザー確認済みの構成(`docs/v0.x/system-design/api/` と `ui-admin/frontend/`)と異なる(0001 Q3)。0000 はユーザー記載のため、本タスクでは修正していない | 0001 Q3 | 追記 | 低 | 未対応(ユーザー判断) |
| HO-51 | D(`admin/admin-api-module-structure-v0.1.md`)・A 7章(admin 実装前) | **admin の実装(Admin API のタスク)の前に、D を追従改訂する**(前提条件)。API 基盤の実装(`apps/api`)で、ヘルスチェックを独立した機能パッケージ `health/` にしたため、D と構成が異なる。D の章別の改訂内容・実装上の注意は、この表の直後の「HO-51 の内訳」に書く。承認済みの案(AAM-P-23)の一部を変える点を含むため、D の改訂時にユーザー確認を取る(**確認済み。2026-11-23**)。 | 作業記録 `agent_tasks/20261123_implement_api_base/`(完了後は `agent_tasks/_archive/` 配下)の 0002 2.2・0003・0004・0005・0006(確定内容は内訳に書いたので、作業記録は参考)。AAM-P-23 の承認は D 8.7。AAM-P-23・AAM-U-2、BAPI-P-9・BAPI-P-10 | 既存設計の改訂要求 | 高 | **対応済み**(`20261123_update_api_design_after_base_impl`。2026-11-23。D・A・B・C を改訂した) |

**HO-51 の内訳**(設計タスクの後に、API 基盤の実装タスクが追加した申し送り。9.2.1〜9.2.10 の他の HO は設計タスクが出したもの)

> 以下は申し送り当時の記述(2026-11-23 に対応済み。反映先は D の改訂履歴と 4.12)。「改める」「更新する」は未来形のまま残し、旧名称(`server/health.py`・`create_app(settings, admin_app)` など)も経緯の記録として残している。

- **D の改訂(章別)**
  - D 3章・4.2: `server/health.py` は `health/` パッケージ(`create_health_router()`・`HEALTH_PATH`)になった。`server` は機能パッケージを import しない汎用の口で、入口は `create_app(settings, admin_app)` ではなく `create_app(*, routers, mounts, debug_access_log_paths, lifespan)`(`SubAppMount(prefix, app)`)。組み立ては `main` が行い、admin は `main` で `SubAppMount("/api/admin/v1", create_admin_app(...))` を渡すだけ。`server` 専用の設定 dataclass(D 4.1)は作っていない。`README` は `apps/api/README.md` として作った(D 3章の「README は本タスクでは作らない」は設計タスクの記述)。
  - D 6章 R3・許可表: `server` は機能パッケージを import しない(許可表より厳しい)。`main` の行に `health` を足し、`health` の行(import は `common` だけ)を足した。許可表は `FEATURE_PACKAGES` から作る。基盤は `starlette` を制限せず、`server` が `fastapi`・`starlette` を使う(D R5 は `infrastructure` についてのみ記述)。
  - D 6章 R9: ルート関数を `async def` にする対象が `server/health.py` から `health/` に移った。`Depends` に渡す関数の `async def` 検査は未実装(基盤に `Depends` がないため。admin 実装時に足す)。
  - D 7.1: health のテストは `tests/server/` から `tests/health/` に移った。
  - **D 全体の洗い出し**: `server` が `admin` を import する記述、`server/health.py`、`create_app(settings, admin_app)` を D 全体で grep して改める。少なくとも次を含む: 2.1(`server` の行・図・「`server` が import するのは `admin` の入口だけ」の記述)、4.1 手順5、5.9、6章 R1、8.3 の AAM-P-2・AAM-P-3、7.3(`/healthz` のテスト配置)。旧構成の記述を残すと D 内で矛盾する。
  - D 4.2「ログと例外ハンドラ」・8.3 AAM-P-23・8.4 AAM-U-2: 「AAM-U-2 の確定」の項に合わせて改める。A 10.4 の BAPI-U-2 と HO-48 の AAM-U-2 の扱い(実装時確認)も更新する。
  - D 4.11: `ApiError(status_code, code, message, *, retryable=False, details=None)` は `retryable`・`details` がキーワード専用。`error_response` は `headers` 引数を持つ(405 の `Allow` のため)。422 の項目名の整形(孤立サロゲートの置換・制御文字のエスケープ・100 文字への切り詰め。Crawler の `display_text.py` 相当)は `common/http/handlers.py` 内に小さく実装した(`common/` に独立の部品は作っていない)。ログ AST 検査の対象メソッドは `debug`・`info`・`warning`・`warn`・`error`・`critical`・`fatal`・`exception`・`log`。
- **A の改訂**: A 7章の層の記述(エントリ → 機能パッケージ(`admin`。将来 `search`・`mcp`)→ …)に、`server`(汎用の口。機能を import しない)と `health`(最初の機能パッケージ)を加える。A 2.1 は `/healthz` を `api` の URL として列挙するだけで、`health` の導入による変更は不要(`health` のルーターは外側のアプリに載せている)。
- **AAM-U-2 の確定**: アクセスログは**外側のアプリの middleware だけが、サブアプリの処理後に 1 回出す**。サブアプリには `install_common_http(app, log_access=False)` で例外の吸収と `no-store` だけを設置する(**2026-11-23 の訂正**: サブアプリ側は例外の吸収を担当し、`/api/` の `no-store` は外側が付ける。D 4.2・AAM-K-5)。D の「外側はサブアプリ担当パスを除き、サブアプリ側が出す」(**AAM-P-23 は承認済みの案(ゲート3)であり、その分担を逆にする変更のため、D の改訂時にユーザー確認を取る。確認済み(2026-11-23。D の AAM-K-5)**)とは逆の分担になる。テンプレートは `scope["root_path"]` から `scope["app_root_path"]` を除いた部分と `scope["route"].path` で組み立てる。`route` が `methods` を持たない(Starlette の `Mount` など)ときは `-`(接頭辞が二重になるため)。同じ `scope` が共有される Starlette の挙動に依存する(FastAPI 0.165.0・Starlette 1.10.0 で確認。`tests/server/test_mounts.py` が固定し、更新時に検知する)。`FastAPI(root_path=...)` をサブアプリに設定すると壊れうる(2026-11-23 の対応で、推測・未検証と整理した。BAPI-U-2)。サブアプリ内の `Mount` 配下と外側アプリの `root_path`(プロキシ配下)はテストで固定済み。サブアプリの中にサブアプリをマウントする入れ子は未検証。`create_app` は `redirect_slashes=False` をサブアプリにも強制する。サブアプリ側(admin の factory)では `install_common_http` を呼ばない(二重になる)。
- **実装上の注意(admin 実装時)**
  - マウントしたサブアプリ自身の lifespan は実行されない(クライアントを閉じる処理は `create_app(lifespan=...)` に渡す)。
  - OpenAPI: 外側の `app.openapi()` にサブアプリのスキーマは集約されない。Admin API の OpenAPI は `create_admin_app(...).openapi()` で生成する(型生成の入力。BAPI-P-9・BAPI-P-10)。外側アプリは `openapi_url=None` のため、実行時に公開する場合はサブアプリ側(`create_admin_app`)の設定で行う。サブアプリを素の `FastAPI(...)` で作ると `/openapi.json` が既定で公開されるため、`docs_url`・`redoc_url`・`openapi_url` を明示すること(A 5.4)。
  - **想定外の例外を 500 にして再送出しない保証(A 5.5)の範囲**: レスポンスの開始前(ハンドラの中)に起きた例外だけ。`StreamingResponse` の本文の生成中や `BackgroundTask` の中の例外は、middleware(`BaseHTTPMiddleware`)が `call_next` の後で起きるため捕捉できず、送信を始めた応答は 500 に差し替えられない(uvicorn がメッセージを含むトレースバックを出しうる)。Admin API・基盤は JSON の応答だけを返す前提で、これらを使い始めるときは、純粋な ASGI middleware への置き換えなどを再検討する。
  - **OpenAPI の 422**: FastAPI は検証のある操作の OpenAPI に 422 の応答を既定で足す。基盤は `RequestValidationError` を 400 `invalid_request` に変えるため、Admin API の OpenAPI を生成するときは、400 の共通エラースキーマを宣言し、422 の宣言を除く(A 5.4。実際の応答と仕様を一致させる)。
  - `ClientDisconnect`(本文を読む POST・PUT で、クライアントが切断したとき)は、現状は想定外の例外として ERROR ログ・500 のアクセスログになる。admin 実装時に別扱い(ログ水準を下げるなど)を検討する。
  - 孤立サロゲートを含む JSON のキーは、pydantic が `loc=("body",)` の `format` にする。
  - ロガー制限の対象(opensearch・urllib3 など)と外部ライブラリの所有者(D R5)は、ライブラリの導入時に足す。
- **基盤が未実装のもの(admin 実装時に追加)**: 本文上限 1 MiB(超過は 400 `invalid_request`・`details` なし。D 3章の `common/http/body.py`)、厳密 JSON(型変換なし・未知項目は 400。A 5.1)、422 の reason `exclusive` と Admin 固有の値(`config_invalid` など)、`BlockingRunner`(`anyio`)、`/admin/` の静的配信と `WEB_DIST_DIR`、OpenAPI の書き出しと実行時公開の有効化(`OPENAPI_ENABLED`)、`infrastructure`、OpenSearch・Crawler 関連の設定(`ADMITTING_LOCK_GRACE_SECONDS` を含む。A 4章の表のうち実装済みは `HOST`・`PORT`・`LOG_LEVEL` だけ)。
- **他文書の表記**: B・D・`admin-api-architecture` の「HO-1〜HO-50」と、D 冒頭の「本書に関わるものは HO-39」は、D の追従改訂時に HO-51 を含めて更新した(2026-11-23。B・C・D は「HO-1〜HO-51」、D の関連 HO は HO-39・HO-48・HO-49・HO-51)。

#### 9.2.11 Admin View フロントエンド設計 v0.2 が追加した申し送り(HO-52〜HO-68)

`20261126_create_admin_ui_system_design`(2026-11-26)が追加した。出典は E・F の v0.2(`ui-admin-frontend-architecture-v0.2.md` の 12.5・12.7・12.8、`ui-admin-frontend-module-structure-v0.2.md` の 8.5・8.7・8.9)と、作業記録 0003〜0007(0004=実 OpenAPI との照合、0005=技術検証、0007=ゲート4の承認)。「前提タスク A」「前提タスク B+C」はゲート4(G4-4)で承認された 2 本で、本タスクは起票しない。HO-59 以降の追従改訂は、A・B・C・D・画面仕様・DS を**改訂せず**、HO で申し送る。状態はすべて「未対応」(HO-58 だけ「実装時確認」)。**v0.5(2026-12-05)で、HO-53〜57・59・65 は対応済み**(#54。確認日と根拠は各行の状態欄)。HO-52・58・60・61〜64・66〜68 の状態は変えていない(HO-60 は Issue #39)。

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-52 | 前提タスク A(`apps/api` のみ) | OpenAPI の型を直す。`ttl_days`・`ttl_seconds` を「任意かつ非 null」にする(現状は `integer \| null`。実行時は明示的な null を 400 `type` で拒否し、「どちらか一方が必須」も OpenAPI に出ない)。`openapi_export.py` の docstring(「リポジトリにコミットしない」)を、コミットする方針(FARC-P-6。HO-38)に合わせる。任意: jobs の `sort` の列挙化、`warnings[].code` の型(J-O2・O4)。`ErrorBody.code` の列挙化は行わない(`implement_admin_api` の 0017 の判断。将来の code で型生成が壊れる)。フロントの型生成の前に終わっていることが望ましい(A の前でも、フロントは `ttl_*` の null を送らずキーを省くので動く。必須ではない) | E 12.8・12.7 の S-D1・X-ED2、FARC-P-6、G4-3・G4-4 | 追記 | 高 | 未対応 |
| HO-53 | 前提タスク B+C(B): `web` コンテナの追加(`apps/web`・`deploy/compose/`) | `apps/web/Dockerfile`(Node 24 でビルド → Nginx。ベースはタグ+ダイジェスト固定、`npm ci`、型生成はしない。`dist/` を `/usr/share/nginx/html/admin` にコピー)と `apps/web/nginx/default.conf`(E 3.3 の方針。`/admin/` は `try_files`+`no-cache`、`/admin/assets/` は `=404`+長期キャッシュ、`/admin` は 301、`/` は 302 `/admin/`、`/api/` は変数+`resolver 127.0.0.11` で `api:8080` へプロキシ)を作る。compose に `web` サービス(`build: ../../apps/web`、`127.0.0.1:${WEB_HOST_PORT}` に publish、`depends_on: api`(`service_healthy`))を足す。**順序**: `web` イメージのビルドは、`apps/web` に `package.json` と `vite build` が通る最小の構成があること(フロントの最初のスキャフォールド)が前提で、その後に着手する。初回リリースは B+C の完了後(A は望ましいが必須ではない。HO-52) | E 3.3・3.5・3.6・12.8、FARC-P-20・40・41、G4-1・G4-4。HO-36・37 の読み替え | 追記 | 高 | **対応済み**(確認 2026-12-05。ファイルを読んで確認した。ユーザーの確認ではない)。根拠: `apps/web/Dockerfile`(ベースはタグ+ダイジェスト固定 L18-19、`npm ci` L30、型生成はしない L9、`dist/` を `/usr/share/nginx/html/admin` へコピー L47、`HEALTHCHECK` L62-63)、`apps/web/nginx/default.conf`(`/admin/` の `try_files`+`no-cache` L39-42、`/admin/assets/` の `=404`+長期キャッシュ L48-56、`/admin` の 301 L31-33、`/` の 302 L27-29、`/api/` は `resolver 127.0.0.11`+変数で `api:8080` へ L59-87)、`deploy/compose/compose.yaml:252-265`(`web` サービス。`build: ../../apps/web`、`127.0.0.1:${WEB_HOST_PORT:-8090}:80`、`depends_on: api`(`service_healthy`)) |
| HO-54 | 前提タスク B+C(B): `api` の公開範囲の一本化(G4-2。`deploy/compose/`・README) | `compose.yaml` の `api` から `ports`(`127.0.0.1:${API_HOST_PORT:-8080}:8080`)を外し、`api` は内部ネットワークのサービス名(`api:8080`)だけで到達できるようにする(ホストへ公開するのは `web` だけ)。`API_HOST_PORT` は本番用では不要になる。`WEB_HOST_PORT` を新設する(既定値は 8080・8000・8001・9200 と重ならない値。実装時に決める。バインドは常に `127.0.0.1`)。`compose.yaml` 冒頭の「公開範囲」の注意書きと、`deploy/compose/README.md`・`apps/api/README.md` を更新する。HO-40・41 の注意書きは `web` に対して適用する(`/api/` をプロキシするため、`web` の公開範囲に認証なしの破壊的操作が出る)。**運用の確認方法を README に書く**: `api` はホストに公開しないため、`docker compose ps`・`docker compose logs web api` で確認し、`api` の `/healthz` を直接確認するときは `docker compose exec` でコンテナ内から行う(E 3.3 の (4)。PR #21 のレビュー指摘への対応) | FARC-P-42、0007 の 2 章(G4-2)、E 3.6・12.8。HO-34・40・41、BAPI-P-14・P-19 | 追記 | 高 | **対応済み**(確認 2026-12-05。ファイルを読んで確認した。ユーザーの確認ではない)。根拠: `deploy/compose/compose.yaml`(`api` に `ports` なし L246、`web` だけ `127.0.0.1:${WEB_HOST_PORT:-8090}:80` L254-257、冒頭の「公開範囲」の注意書き L20-34)、`deploy/compose/.env.example:14`(`WEB_HOST_PORT=8090`)、`deploy/compose/README.md`(L53・121・127・183)・`apps/api/README.md`(L20・100。`docker compose ps`・`docker compose logs web api`・`docker compose exec api` での確認方法を含む)。`API_HOST_PORT` は結合テストの上書きだけが使う(`tests/integration/api/compose.test.yaml:62-63`)。なお HO-40・41 の `web` への適用は、本版の更新範囲外で状態を変えていない |
| HO-55 | 前提タスク B+C(C): EP-13 の `web` 判定の置換(`apps/api`) | EP-13(D1)の `web` を、`LORELEY_API_WEB_DIST_DIR/index.html` が読めるかの判定から、`HttpHealthCheck` で `web` の URL(0004 の例は `LORELEY_API_WEB_URL`。名前・確認先は前提タスク C で決める)を確認する方式に置き換える(`ComponentId`・`reason` の OpenAPI は不変)。撤去・変更の範囲(0004 の X-C1。パスは `apps/api/src/loreley_api/` からの相対。実装で確認 2026-11-26): `infrastructure/probes/web_dist.py`・`infrastructure/probes/__init__.py`・`infrastructure/probes/ports.py`(`WebDistCheck`)、`admin/dependencies.py`・`admin/services/dashboard.py`・`admin/settings.py`・`config.py`・`main.py`・`admin/openapi_export.py` の `web_dist_dir`・`web_probe` の配線、`LORELEY_API_WEB_DIST_DIR`(既定 `/app/web`)、`ComponentId` の docstring、README、`apps/api/Dockerfile` の古いコメント、`deploy/compose/README.md`・`compose.yaml` のコメント、テスト 11 ファイル。`api` は `/admin/` の静的配信を実装しない(HO-51 の内訳の「基盤が未実装のもの」の `/admin/` の静的配信と `WEB_DIST_DIR` は不要になった)。**B と同時に完了させる**(B だけでは、D1 の `web` が全環境で `missing` の異常になる。B の公開前に必須) | 0004 の X-C1・J-E2・2.1、G4-4(案 (a))、E 3.6・12.8・I-126 | 追記 | 高 | **対応済み(実装部分。`ComponentId` の説明文の更新は HO-60 に移管)**(確認 2026-12-05。ファイルを読んで確認した。ユーザーの確認ではない)。根拠: `apps/api/src/loreley_api/config.py`(`web_url` は必須 L104。`http` だけ・パス・クエリなしの検証 L132-139)、`admin/services/dashboard.py`(確認先 `{WEB_URL}/admin/` L33-35・L74)、`infrastructure/probes/` に `web_dist.py` がなく、`apps/api` の src・tests・README・Dockerfile に `WEB_DIST`・`web_dist`・`static_web`・`WebDistProbe` が 0 件(`ls`・`grep`)。**ただし `ComponentId` の説明文(`admin/base/codes.py:71-76`。「`web` は…`api` が配信する Web UI」。OpenAPI の `description`・生成物にも出る)は未更新**(コード側のコメントが「OpenAPI を変えないため直していない」と明記)。**説明文は HO-60 で**直す |
| HO-56 | 前提タスク B+C: 結合テストの追従(`tests/integration/api/`) | 結合テスト用の上書き `tests/integration/api/compose.test.yaml` が `api` を `127.0.0.1:8080` に publish する(Crawler と同じ診断・テスト用の上書き。本番用の `compose.yaml` には書かない)。`support.py`・`scripts/run-api-integration-test.sh` が `127.0.0.1:8080` を直接呼ぶ前提は維持される。`/app/web` の mount(`compose.test.yaml` の `web` の項)と `fixtures/web/index.html` は不要になり、`test_01_startup.py`・`test_90_component_failures.py` の `web` の扱いを新しい判定方式に合わせる | 0004 の X-C1・X-C2、0007 の 2 章、G4-2 | 追記 | 高 | **対応済み**(確認 2026-12-05。ファイルを読んで確認した。ユーザーの確認ではない)。根拠: リポジトリ直下の `tests/integration/api/compose.test.yaml`(`api` を `127.0.0.1:${API_HOST_PORT:-8080}:8080` で publish する L62-63。`web` は実物を使い、`/app/web` の mount と `fixtures/web` は使わないと注記 L15-17・L68-72。`fixtures/` ディレクトリもない)、`test_01_startup.py`(L57-78。`web` が `normal`)、`test_90_component_failures.py`(AIT-93。`web` 停止で EP-13 の `web` だけが `abnormal`) |
| HO-57 | 開発サーバーの `/api` の転送先(`apps/web` の `vite.config.ts`) | dev サーバーの `/api` の転送先は、compose で起動した `web` の公開ポート(`http://127.0.0.1:<WEB_HOST_PORT>`)を既定にする(`api` は publish しないため直接つながらない。FARC-P-19 の変更)。dev 専用の環境変数で上書きできるようにする(名前は実装で決める)。前提タスク B+C の前や `web` を起動しないときは、`api` を自分で publish する compose の上書きなどに転送先を変えて着手できる | FARC-P-19、0007 の 2 章、E 3.4 | 追記 | 中 | **対応済み**(確認 2026-12-05。ファイルを読んで確認した。ユーザーの確認ではない)。根拠: `apps/web/vite.config.ts`(dev の `/api` の転送先は既定 `http://127.0.0.1:8090`、`LORELEY_DEV_API_TARGET` で上書き L7-11・L27-31)、`apps/web/README.md:183` |
| HO-58 | 前提タスク B+C: Nginx の実装時確認(`apps/web/nginx/default.conf`・compose) | 数値の最終値(`proxy_read_timeout` は 90 秒以上、`proxy_connect_timeout`、`proxy_send_timeout`、`client_max_body_size`(`api` の 1 MiB より少し大きく。その値で `api` の JSON 400 が返ること)、gzip の対象と `gzip_min_length`)、`Host` を `$host` か `$http_host` にするか、**`%2F`・`%2E` を含む `job_id` が Nginx 越しで保持されること**(FARC-U-21。HO-46 の追従)、`web` のヘルスチェックの手段(`curl`・`wget` の有無か、専用の `/healthz` の location)、`add_header ... always` とセキュリティヘッダー(CSP など。location ごとに書く)、404 の `Cache-Control`、`/` の扱い(BAPI-U-4)、ブラウザの暗黙の `/favicon.ico`、実際の `api` との結合。設定案は `nginx -t` と短時間のコンテナ(ダミーの upstream)で確認済み(確認 2026-11-26。0005) | E 3.3・3.6、FARC-U-6・21、FARC-P-40・41 | 実装時確認 | 中 | 実装時確認 |
| HO-59 | A(本書)の本文: 1 章(範囲の記述)、2.1・2.2・2.3・3・4・8 章、10 章(10.1 の「確認していないこと」と技術事実の記述、10.2 の BAPI-K-2、10.3 の BAPI-P-2・P-8・P-14・P-19、10.4 の BAPI-U-1)、G3-16 | **配信担当の変更に追従して直す**(本書の設計の本文は 9 章以外を変えていない)。2.1: 「`web` は独立コンテナではなく、`api` が静的配信する」(BAPI-K-2。確定を、確定(ユーザー指示 2026-11-26。0003)で更新)を、「`web` コンテナ(Nginx)が配信し、`/api/` を `api` へプロキシする(同一オリジン・CORS 不要は維持)」に。構成図の `/admin/…` と、「範囲は Admin API と Web UI の静的配信」の記述も。2.2: `/admin/` の `app.frontend()` による配信・SPA フォールバック(BAPI-P-2)は Nginx の `try_files` に。BAPI-U-1 は消滅(後継は HO-58)。2.3・8: `api` のホストへの publish(BAPI-P-14・P-19)を、`api` は publish せず `web` だけを `127.0.0.1` に publish に。3: BAPI-P-8(fastapi の下限の理由に `app.frontend()` を挙げる。下限の値を変えるかは本申し送りでは決めない)と、「`api` がビルド成果物を静的に配信する」の記述。4: `WEB_DIST_DIR`(既定 `/app/web`。G3-16)を撤去し、`web` の URL の環境変数(HO-55)を足す。1 章: 「本タスクの範囲は Admin API と Web UI の静的配信だけ」の記述。10 章: 10.1 の「確認していないこと」(`app.frontend()` の細部)と技術事実、10.2 の BAPI-K-2(区分は確定(ユーザー指示 2026-11-26。0003)で更新)、10.3 の BAPI-P-2・P-8・P-14・P-19、10.4 の BAPI-U-1(消滅。後継は HO-58)も同じ方針で直す | FARC-K-4・P-2・P-20・P-42、E の I-125、F の I-134、0003、G4-1・G4-2 | 既存設計の改訂要求 | 高 | **対応済み**(#54。A v0.5。2026-12-05。本書の 1 章・2.1・2.2・2.3・3・4・5.1・5.4・8 章と 10 章を実装済みの現状に合わせて直した。fastapi の下限の値 `>=0.143.2` は変えていない(BAPI-P-8)。BAPI-U-1 は消滅(後継は HO-58)) |
| HO-60 | B(`admin/admin-api-v0.1.md`)8.1・10.2・11.7 の #10・#17・11.9、I-72、AAPI-P-8 | `web` の判定を、「`LORELEY_API_WEB_DIST_DIR` 直下の `index.html` が読めること」(「`web` は compose のサービスではなく `api` が配信する」)から、「`api` が `web` の URL を `HttpHealthCheck` で確認する」に直す(HO-55)。11.7 の #17(Web UI の配置・フォールバックの範囲。`app.frontend()` が第一候補)は `web` の Nginx に。画面は返された `state` を表示するだけで更新不要。OpenAPI の `ComponentId` の説明文は、前提タスク C が実装と同時に直す | 0004 の J-B6・S-N1・X-C1、E の I-126、F の I-134 | 既存設計の改訂要求 | 中 | 未対応(前提タスク C の後) |
| HO-61 | B 1.4・2.11・3.1・6 章・7.1 | 実装・OpenAPI との差を直す(実装・OpenAPI が正)。(1) `SourceSettings` は EP-02(各項目が null 許容の `SourceDetailResponse`)と EP-03・04(厳格な `SourceSettings`)の 2 種類で、2.11 の「共通」と合わない。(2) EP-01 の `status`・`connector_type`、EP-02 の設定項目・`updated_at` は、保存値が読めないとき null になる(3.1)。(3) EP-11 の行は、B が null と書く項目以外も null 許容(非 null は `SkippedDocument.existence` と、`ExtractFailedDocument`・`SummaryPendingDocument` の `document_id`。6 章)。(4) EP-12 の `cluster.status`・`indices[].status`・`shards[].role`・`shards[].state` は列挙でなく string(7.1)。(5) 1.4 は S1 が `last_completed_at`・`connector_type`(EP-01)を使うとするが、画面仕様に使う項目がない(AF-U-9 は未決。フロントは使わない) | 0004 の S-D2・S-D3・X-BD1〜BD3・S-E6(E 12.7)、E の I-127、F の I-130・I-131・I-136 | 既存設計の改訂要求 | 中 | 未対応 |
| HO-62 | B 2.2・8.1・8.2 | (1) 単一の応答で最上位の `unavailable` を持つのは EP-02・10・11 だけで、EP-12・13・14 は持たない(2.2 は EP-12・13・14 にも想定する)。(2) EP-12・13・14 は query を一切受けず、未知のクエリは 400 `unknown_field`(8.1・8.2 は「エラーなし」と書く) | 0004 の J-E1・X-BD4・J-B1、E の I-128、F の I-132 | 既存設計の改訂要求 | 中 | 未対応 |
| HO-63 | B 2.4・2.12 | (1) 本文の違反は 2 段階(形 → 範囲・桁・排他)で返り、最初の 1 群だけを返す(2.12 は「すべて返す」。EP-09 も依存関係ごとに最初の 1 群)。(2) `ttl_days`・`ttl_seconds` の排他・必須の `field` は両方 `ttl_days` 固定(2.4 は区別する)。(3) 軽微: `connector_config` 内の NaN・Infinity は 400 だが、B に記載がない | 0004 の S-D4・S-D5・S-D6・J-B5、E の I-129、F の I-133 | 既存設計の改訂要求 | 低 | 未対応 |
| HO-64 | B の EP-10(J2)の `deletion`(5.2) | EP-10 の `deletion` は、`job_type` が読めないときも null になる。`deletion.fetched_at` は `queued` 以外で、読み取りに失敗したときも「読もうとした時刻」を入れる(取得時刻ではない。フロントは失敗時に取得時刻として出さない) | 0004 の J-B3・J-B4・J-E10、F の I-137 | 追記 | 低 | 未対応 |
| HO-65 | C(`admin/admin-api-architecture-v0.1.md`)の 6.3・7.2・10 章・AAA-K-8・AAA-P-43・構成図、D(`admin/admin-api-module-structure-v0.1.md`)の 1 章・2.1・3 章・4.2・4.10・AAM-K-1・AAM-P-3 | 配信担当の変更(HO-59)と `web` プローブの置換(HO-55)に追従する(前提タスク C の後)。C: 6.3 の `web` の判定(`WEB_DIST_DIR` の `index.html`)、7.2 の `WEB_DIST_DIR`(既定 `/app/web`。AAA-P-43)と `web` の URL の環境変数、10 章、AAA-K-8(「Web UI は `api` が静的配信する」)、プローブ・環境変数を示す構成図。D: 1 章・AAM-K-1(同旨)、2.1・3 章・4.2 の `server/static_web.py`(静的配信と SPA フォールバック。admin 実装時)、4.10 の `probes/web_dist.py` と dashboard の `web_dist`、AAM-P-3(`server` の静的配信)、`tests/` の probes の `web_dist` の項。節の指定は grep で見つけた箇所(確認 2026-11-26)で、網羅は改訂時に確かめる | 0004 の X-C1、0003、E の I-125・I-126 | 既存設計の改訂要求 | 中 | **対応済み**(#54。C v0.5・D v0.3。2026-12-05。C は 6.3・7.2・10 章・AAA-K-8・AAA-P-43・構成図ほか、D は 1 章・2.1・3 章・4.2・4.10・4.12・AAM-K-1・AAM-P-3 ほかを直した。`server/static_web.py`・`probes/web_dist.py` は作っていない(`ls`・`grep` で確認)) |
| HO-66 | 画面仕様 admin-view 7.8、jobs 1.5 | (1) admin-view 7.8(と v0.1 の E・F の同旨)の「S1 の行は『削除中』になり」は、EP-05 の 202 の直後には成り立たない。受付の時点で設定の `status` は `active` のままで、`deleting` になるのは削除ジョブの開始後。S2 のロック状態カードは即時に `held_delete`(確認 2026-11-26。IT の AIT-60)。(2) jobs 1.5(J1 の状態フィルタ)に、`status=failed` の絞り込みにリース切れ(保存上は `running`)は含まれず、「失敗(リース切れ)」の行は `active`(または `running`)でしか出ない旨を足す | 0004 の S-E1・J-E7、E の I-122・I-123、F の I-135 | 追記 | 中 | 未対応 |
| HO-67 | 画面仕様(sources・jobs・admin-view)。HO-29・30 に加える | 実装・OpenAPI から必要になる状態を追記する。(1) S1 の `status=null` の行(「削除中」の判定も操作も出さない)。(2) DLG-4(再実行)で J2 の `force_delete`・`rewrite_mode` が null のとき: false として送り、読み取り専用で「記録なし(なしとして実行)」と表示する(G4-6。FARC-P-46)。(3) DLG-5 で EP-08 が 200 `released=false` のとき: 「解放するロックがありませんでした」の info(成功文言にしない)。(4) `stalled=true` かつ `lease_expires_at=null` のとき: 「期限を確認できません(期限切れ)」(未検証の経路で、推測を含む。FARC-U-24) | 0004 の S-D2・J-E5・J-E6・J-E8、E の I-124、FARC-P-46、G4-6 | 追記 | 中 | 未対応 |
| HO-68 | DS 10.1(HO-23・24 に加える) | 版・構成の記述を v0.2 に合わせる。Vue Router は 5.5.1(minor 固定 `~5.5`。表は「Vue Router: 案」)。テストは Vitest+jsdom 31 で、jsdom 31 の engines が Node の下限 `^22.22.2 \|\| ^24.15.0 \|\| >=26` を決める(推奨は 24。DS 10.1 に Node の記述は現状ない)。`main.ts` で `vuetify/styles` を import し、`styles.configFile` を使うので `sass` が必須(0005 の 2.1) | FARC-P-3・4・21・30(v0.2)、G4-3 | 追記 | 低 | 未対応 |

#### 9.2.12 OpenSearch 画面のリクエスト送信(EP-15)が追加した申し送り(HO-69)

`20261202_add_opensearch_request_tab`(2026-12-03)が追加した。出典は B v0.3 の 7.2(AAPI-P-45〜47)、C v0.3 の 2.3 (6)(AAA-P-47〜49)、D v0.2 の AAM-P-30・P-31、機能設計 v0.3 の UC-21。HO-7・HO-39 の内容も同タスクが更新した。

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-69 | PD(§3・§4・§6.1)、SD §14、画面仕様(`ui-design/admin/opensearch`、`admin-view`)、E・F(`ui-admin-frontend-architecture`・`ui-admin-frontend-module-structure`) | OpenSearch 画面(O1)の読み取りのリクエスト送信(EP-15)に追従する。(1) **PD**: Admin API が OpenSearch へ GET・HEAD のリクエストを任意のパスで中継できること(書き込みはしない)と、`web` に到達できる人が、`loreley-*` を含む全インデックスに加え、クラスタ・ノード・スナップショットの情報など `api` 用ユーザーに許された範囲の GET・HEAD のすべてを読めること、データを変えない副作用のある GET(P1)を許容することを追記する(HO-6・7 と同じ PD の改訂に含める。**別タスク**。本タスクは PD を変えない。機能設計 v0.3 の 6.1・AF-U-2)。(2) **SD §14**: 読み取り範囲・中継の記述(HO-5・7 と同じ扱い)。(3) **画面仕様**: `ui-design/admin/opensearch-v0.2.md`・`admin-view-v0.2.md`(差分版)を本タスクで作成した(2026-12-03。反映済み。実装後に、実装・実機で確認した事実だけを追記した)。(4) **E・F**: `ui-admin-frontend-architecture-v0.4.md`・`ui-admin-frontend-module-structure-v0.4.md` に、O1 のタブの URL(`tab`)・EP 対応表・EP-15 の mutation・エラー扱いを反映した(2026-12-03。反映済み)。**実装後(フェーズ 7。2026-12-03)に、生成名・ファイル名・`responseShapes` の項目を実装の値に確定し、実装で追加した整形ガード(8 MiB)と、2 MiB 超の本文の既知の制約を記載した**。(5) **API 側の文書**(B・C・D・本書)も、実装結果(通信例外の包み方・ガード違反の 500・TLS の CA・実機の確認結果ほか)で更新した(2026-12-03) | 機能設計 v0.3 UC-21、B v0.3 の EP-15、C v0.3 の AAA-P-47〜49 | 既存設計の改訂要求 | 中 | 一部対応(画面仕様・E・F・B・C・D・本書は、実装結果を反映済み(2026-12-03)。残るのは PD・SD の追従改訂で、別タスク) |

#### 9.2.13 削除の再実行の検証(Issue #38)が追加した申し送り(HO-70)

`20261202_validate_delete_rerun_in_admin_api`(2026-12-04)が追加した。出典は、同タスクの 0001(要件確認。ユーザー回答 Q1〜Q3)・0002(作業プラン。U1〜U6 の承認)・0005〜0008(実装・確認の記録)と、B v0.4 の 3.5・2.3・2.10・11.3(AAPI-P-48)。既存の HO は変えていない。

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-70 | C(`admin/admin-api-architecture-v0.3.md`。2.4(EP と呼び先の表。EP-05 の行)・3.3(R-2・R-3 の読み取り単位に EP-05 を追加)・4.6・5.1(EP-05 の差分))、D(`admin/admin-api-module-structure-v0.2.md`。4.5 ほか(5.x の EP-05 の流れも対象になりうる))、E・F(`ui-admin-frontend-architecture-v0.4.md`・`ui-admin-frontend-module-structure-v0.4.md`)、画面仕様(`ui-design/admin-view-v0.1.md` 7.7(拒否の通知。v0.2 は差分版でこの節を持たない)、`admin/jobs-v0.1.md` 2.3・2.10(削除の再実行のダイアログ)、`admin/sources-v0.1.md`(S1・S2。`sources-v0.2.md` は差分版))、機能設計(`ui-admin/ui-admin-functions-v0.3.md` 3.6 の AF-16) | 削除ジョブの**再実行の検証**(Issue #38)に追従する。**内容(B v0.4 の 3.5)**: 失敗した古い削除ジョブから「削除を再実行」すると、同じ `source_id` で再登録されたデータソースを削除できてしまう。これを、EP-05 に任意のクエリ `rerun_of`(削除ジョブ ID)を足して防ぐ。`rerun_of` を指定したときだけ、Crawler へ中継する前に、対象が `deleting`・最新の削除ジョブの ID が指定と一致・そのジョブが `failed` であることを確かめ、満たさなければ 409 `delete_rerun_not_allowed`(新しい code。`details` なし)で拒否する。`rerun_of` なし(DLG-2 の初回削除)の動作は変えない。検証のための読み取りに失敗したときは 503 `unavailable`(中継しない)。**追従の内容**: (1) C・D: EP-05 の呼び出しの流れと `source_commands.start_delete` の入力・依存(データソース設定と最新ジョブの読み取り)、新しい code の 409(**EP-10 の `rerunnable` の導出は変えない**。Q3。`source_delete` は `not_crawl` のまま)。(2) E・F: 削除の再実行(S1・S2・J2)が削除ジョブ ID を `rerun_of` で送ること、新しい code の扱い(エラー表・文面)。(3) 画面仕様・機能設計: 再実行のダイアログ(admin-view 7.7)・jobs・sources に、「状態が変わったため再実行できない」場合の表示と、再読み込みへの誘導を足す。**U4 でユーザーが承認した文面**(0002 の 3 章 U4): 見出し「削除を受け付けられませんでした: 状態が変わっています」、本文「データソースの状態が変わったため、この削除ジョブは再実行できません。再読み込みして、最新の状態を確認してください。」「削除は実行されていません。」。操作は「再読み込み」のみ(再試行なし。`canRetry=false`)。AF-16 に、再実行は `rerun_of` つきの EP-05 であることを足す。**HO-66 との関係**: HO-66(admin-view 7.8 の「削除中」の表示のタイミング、jobs 1.5 のリース切れの絞り込み)は、削除の再実行の可否とは別件で、本項は HO-66 を変えない(HO-70 から HO-66 を参照するだけ)。**実装結果(実装で確定。実装・実機で確認した事実で、ユーザーの確認ではない。2026-12-04)**: (a) Admin API: 409 の `message` は固定文 `"the delete job cannot be rerun in the current state"`(入力値を含まない。`details` なし。`retryable=false`)。可否の判定は `derivation/delete_rerun.py` の `is_rerunnable_delete_job`、`deleting` の確認は既存の `source_condition_of`、設定の読み取りは `fields=["status"]` に絞る(C・D の追従で反映する内容。B 3.5 に反映済み)。(b) Web UI: 削除の再実行の入口(S1・S2・J2)が削除ジョブ ID を `rerun_of` で送る。409 の表示は U4 の文面で、操作は「再読み込み」だけ。**注意点**: 409 のあとに「再読み込み」を押しても、ダイアログは開いたまま 409 のアラートが残る(既存の `reload` アクションと同じ挙動。背景の画面は更新される)。この挙動の見直しは E・F・画面仕様の改訂(Issue #39)で扱う。また、409 のあとも本文の「削除ジョブが失敗しました。削除を最初から再開します。」は残る(precheck と同じ既存の作り)。(c) 確認: 結合テスト(`scripts/run-api-integration-test.sh`)は全 41 件 passed(AIT-61 新規: 削除完了 → 同じ `source_id` で再登録 → 古い削除ジョブ ID で 409。データソースは `active` のまま残り、`source_delete` のジョブ記録は増えない。AIT-91 変更: `deleting` のまま、誤った ID で 409、正しい ID で 202 で再実行)。Web UI は web-ui-reviewer が実機で確認した(競合の 409 の表示、S1・J2 の再実行の 202、J2 の precheck)。専用の compose スタック(web → 実 api → 実 Crawler)で、誤った ID の 409、空の `rerun_of` の 400、未知のクエリの 400 も確認した。確認日 2026-12-04。**状態**: A(本書)と B(v0.4)には、実装結果まで反映した(2026-12-04)。C・D・E・F・画面仕様・機能設計の追従は未対応で、Issue #39(設計書の追従改訂全般)で扱う(ユーザー承認 U3。2026-12-04)。節の指定は、v0.2・v0.3 の文書を読んで挙げた箇所で、網羅は改訂時に確かめる | 0001(Q1〜Q3)・0002(2・3 章、U1〜U6。U4 の承認文面は 0002 の 3 章 U4)、0005〜0008、B v0.4 の 3.5・2.3・2.10・11.3(AAPI-P-48)、HO-66 | 既存設計の改訂要求 | 中 | 一部対応(A・B は実装結果まで反映済み(2026-12-04)。実装・実機で確認済み。C・D・E・F・画面仕様・機能設計は未対応。Issue #39) |

#### 9.2.14 タイムアウト・リトライ・猶予の値の見直し(Issue #13)が追加した申し送り(HO-71)

`20261202_review_timeout_design`(2026-12-05)が追加した。出典は、同タスクの確定値の表(全項目「値は変えない」。ユーザー承認 2026-12-05。これは「値を変えない」ことの承認で、項目ごとの区分は改訂履歴(v0.4)の「確定の区分」)と、実測・計算の記録。**値は変えていない**ので、コード・設定・テストの期待値の変更はない(コメント・説明の訂正は同タスクの別の作業で行う)。

| ID | 対象 | 内容 | 出典 | 種別 | 緊急度 | 状態 |
| --- | --- | --- | --- | --- | --- | --- |
| HO-71 | crawler-api(`crawler/crawler-api-v0.6.md`)、crawler-architecture(`crawler/crawler-architecture-v0.6.md`)、crawler-module-structure(`crawler/crawler-module-structure-v0.7.md`)、indexer-architecture(`indexer/indexer-architecture-v0.11.md`)、E(`ui-admin/frontend/ui-admin-frontend-architecture-v0.5.md`)、D(`admin/admin-api-module-structure-v0.2.md`)、README・compose・Dockerfile のコメント、別 Issue #70・#71・#72 | Issue #13 の結果への追従。(1) **crawler-api**: CAPI-U-10(`api` の 63 秒 ⊉ Crawler の受付。受付に期限がない)を閉じる。結果不明の 504 で受ける設計で、受付の期限は #70(5.6)。(2) **crawler-architecture**: 5・6.1・10・11 章に実測と根拠(Store 層の 1 操作の計算値 約 93 秒、競合の読み直し・書き込み再試行の回数、Indexer クライアントの接続 10 秒、scan 要請 60 秒)を足し、**起動時の回復の見積もり(「最大約 3 分」)を訂正する**(HO-45)。**運用の注意**(ユーザー承認 2026-12-05): クロールの最中に Indexer を再起動(または停止)すると、Crawler の Indexer 呼び出しの再試行の待ち(合計 約 3 秒)が Indexer の再起動(約 4〜5 秒)より短く、約 3〜5 秒後にジョブが `failed(indexer_unavailable)` になる(実測)。クロールの最中に Indexer を再起動・停止しない。失敗したら、Indexer が healthy になってからクロールを再実行する。値は変えず、再試行を Indexer の再起動に耐える長さにするのは #71。(3) **indexer-architecture**: Indexer の OpenSearch のタイムアウト 30 秒・再試行 2 回(読み取りのタイムアウトも再試行する通常クライアントと、`delete_by_query`(600 秒。読み取りのタイムアウトは再試行しない)の違い)・削除ワーカーの値と理由、`stop_grace_period` 30 秒の根拠(処理中の HTTP リクエストの完了待ちを含める)、`HEALTHCHECK` を足す。(4) **E**: 3.3(Nginx)・5.3(クライアントのタイムアウト)に実測を足し、FARC-U-16 を閉じる。**EP-05 の `rerun_of` は事前読み取り 2 回 + Crawler で約 83 秒(読み取りタイムアウト型を仮定した条件付きの計算値。実機未確認)で、この計算の上では Nginx の 90 秒の内側(余裕 7 秒)**。(5) **D**: AAM-P-27(EP-13 の期限後に残るスレッド)は、C 6.1 の訂正(HTTP の確認は最大 3 秒、`opensearch` の確認は接続 3 + 読み取り 3 = 最大 6 秒で再試行なし)と矛盾しないため改訂しない。AAM-P-28(uvicorn の停止の設定)は変えない(graceful の指定は #72)。(6) **README・compose・Dockerfile のコメント**: 「実機未確認」の記述を実測で更新する(起動 89〜99 秒、Docker の healthy 表示が実際の準備完了から最大 15 秒遅れること、停止 1.3〜6.1 秒、OpenSearch の healthcheck の許容 最大 180 秒に対し実測 74〜83 秒(`up -d` が返るまでの時間。OpenSearch 単独の healthy の時刻は未測定))。(7) **EP-13 の `web` の判定**: B 8.1・C 6.3 は `WEB_DIST_DIR` のままで、HO-55 とコードは `{web_url}/admin/` の確認。設計書内の不一致は Issue #39 の範囲(本件では直さない)。(8) **crawler-module-structure**: v0.7 で CM-U-6(仮値のまま、実測は未決)を「一部解消」にした。時間・回数の値のうち、タイムアウト・ハートビート・Indexer API 別のタイムアウトなどは確定し、リトライと猶予は暫定維持(#70・#71)、件数・容量の上限と Scheduler の判定周期(未確認・現行値維持)は仮値のまま残る。(9) **別 Issue**(いずれも案。設計の決定ではない): **#70**(Crawler の受付に全体の期限を設け、結果不明の 504 を減らす。`just_acquired` の猶予 60 秒を超えうる受付の窓を縮める。窓は、読み取りタイムアウト型の障害を仮定した計算値で約 216 秒(保証された上限ではない)。`crawler` 区分のトークン待ちの上限)、**#71**(Crawler → Indexer の再試行を、Indexer の再起動に耐える長さにする。Indexer 専用の再試行設定)、**#72**(全体の期限がない 3 箇所: EP-15 の応答全体、Indexer・`api` の uvicorn の `timeout_graceful_shutdown`、`api` の複数読み取りの EP) | Issue #13、確定値の表(T-01〜T-58)、B v0.5 の 9.1、C v0.4 の 3.7・3.8・5.9・6.1・8章・12.4 | 追記 | 中 | 一部対応(A・B・C・E・crawler-api・crawler-architecture・indexer-architecture は 2026-12-05 に新版で反映済み(api-base-design v0.4・admin-api v0.5・admin-api-architecture v0.4・ui-admin-frontend-architecture v0.5・crawler-api v0.6・crawler-architecture v0.6・indexer-architecture v0.11)。crawler-module-structure は v0.7 で CM-U-6 を一部解消し、E 12.7 の S-N2 行と A・B 行は E v0.5 の中で直した。`apps/crawler/README.md` の「仮値」の記述は同じ PR で更新する。残り: 別 Issue #70・#71・#72(未着手)。ui-admin-frontend-module-structure(F)v0.5 の 313 行(タイムアウト付き fetch の「仮値。FARC-U-16」)・1000 行(「Nginx 設定の最終値は前提タスク」)は、E v0.5 の確定と食い違って古い。次の F の改訂で追従する。**(7) のうち C 6.3 は #54 で解消した(C v0.5。2026-12-05)。B 8.1 は Issue #39(HO-60)**) |

### 9.3 ゲート3の確認事項と回答(2026-11-23)

**ゲート3(2026-11-23)で、ユーザーは G3-1〜G3-23 のすべてを現案(推奨)どおり承認した**(回答は右端の列)。決定の承認が必要な案のうち、ユーザーの判断が分かれうるものを抜き出した表で、推奨は各文書の現案、選択肢は各文書の記述から整理した。B 11.9・C 12.6・D 8.7・A 10.3 の表と、E 12.3・F 8.3 の ID 一覧は、ID 単位の全件の表として残してあり、ここはその要点。上記のどの行にも挙げていない案は、G3-23 に ID を列挙した。承認の結果は、各文書の区分(承認済みの案(ゲート3。2026-11-23))に反映済み。

| ID | 確認する事項 | 推奨(現案) | 選択肢 | 関連 ID・申し送り | 回答(2026-11-23) |
| --- | --- | --- | --- | --- | --- |
| G3-1 | 再実行の専用 EP と書き込み系の `Origin` 検査を「不採用として扱った」解釈(ゲート2の複数選択で `/meta` だけが選ばれたため) | 不採用のまま(再実行は画面が EP-06 を呼ぶ) | (a) 不採用でよい (b) 再実行の専用 EP を採用(EP を足し、HO-19 を変える) (c) `Origin` 検査を採用(SD §6.1・§6.2 の MCP 向け検査に倣う。G3-2 の緩和になる) | BAPI-P-15・AAPI-P-15、B 11.7 #19・#23、HO-19 | 承認(現案)。不採用のままでよい(再実行は画面が EP-06 を呼ぶ。`Origin` 検査は入れない) |
| G3-2 | 未対応のリスク(ブラウザ経由の書き込み要求への保護がない)を受け入れるか、軽い緩和を足すか | 受け入れる(MVP の運用前提=信頼できる利用者・localhost。軽い緩和は要件外のため足していない)。判断材料: PD v0.19 §2 のリスク表は「Admin View を保護しない」を許容する制約として載せ(信頼できる利用者だけの検証環境向け)、MCP の DNS rebinding には Origin 検証を MVP に含める(§6.1) | (a) 受け入れ、README に注意書き (b) 全 POST で `Content-Type` 必須などの軽い緩和を足す(要件の追加。現案では本文なしの POST の EP-05・06・07 が保護されない) (c) `Origin` 検査(G3-1(c)) | BAPI-U-8、A 2.3(PD §2 の引用)、HO-41 | 承認(現案)。リスクは受け入れ、README に注意書き(HO-41)。軽い緩和は足さない。リスクは残る |
| G3-3 | 区分の確認: 既承認文書の「承認済みの案」の引用(時刻の UTC ISO 8601、更新間隔 30 秒・外部リンク、DS・画面仕様のゲート B・C の承認事項)と、導出・解釈の扱い(個別の技術選定、EP 一覧をゲート2の承認として扱った解釈、FARC-P-30 を確定から承認済みの案に変えたこと) | そのまま承認(区分欄を「承認済みの案(ゲート3)」に) | (a) 承認 (b) 個別に変更(内容を指定) | BAPI-P-20・P-21、AAPI-P-3・P-40、FARC-P-30〜33・38、FMOD-P-26、AAPI-P-35・36(ゲート1承認済みの区分訂正のみで判断不要) | 承認(現案) |
| G3-4 | `ttl` の下限を 1 にする(ゲート1の「非負」からの変更。画面仕様 sources 2.3 の「1 以上の整数」に合わせた) | 1 以上 | (a) 1 以上 (b) 0 以上(ゲート1どおり。画面仕様との調整が要る) | AAPI-P-37 | 承認(現案) |
| G3-5 | 保存済みのしきい値が小数第 3 位以下を持つとき(Crawler の API 直接登録など)、応答は厳密変換し、再保存は 400 `format` になる。画面が注意を出し丸めさせる(S4 は丸めた値を入力欄に入れる。四捨五入が案) | 現案 | (a) 現案 (b) 別の逃げ道(秒指定など)を足す(要件の追加) | AAPI-P-38、FARC-P-29 | 承認(現案) |
| G3-6 | `job_id` に含まれる `.` の扱い | `.` を `%2E` に置換して送る(検証規則は変えない) | (a) `%2E` に置換 (b) `.`・`..` だけの `job_id` を B 2.12 の検証で拒否(AAPI-P-24 の変更) | AAPI-P-24・U-12、AAA-P-14、HO-46 | 承認(現案) |
| G3-7 | 取消(EP-07)で、`job_id` を理由とする Crawler の 400 `invalid_request`・404 `not_found` の写像 | 404 `job_not_found` | (a) 404 `job_not_found` (b) 502(Crawler の応答不整合として扱う) | AAPI-P-39 | 承認(現案) |
| G3-8 | `rerun_blocked_reason` の新値 `source_missing`(設定がない=削除済み)と、「再実行」を出さない扱い | 専用値。「再実行」は出さず、専用の文言は確認後に画面仕様へ | (a) 専用値 `source_missing` (b) `source_deleting` に寄せる(削除済みのソースを「削除中」と誤表示するため非推奨) | AAPI-P-41、FARC-P-37、FMOD-P-32、I-121、HO-30 | 承認(現案) |
| G3-9 | 値の読めない `null`(`status=null` のジョブなど。取得失敗とは別)の表示 | 「—」+視覚的に隠した「読み取れません」。`status=null` のジョブはタグ・操作なし | (a) 現案 (b) 画面仕様で別の表示を決める(HO-30 で追記) | FARC-P-36、I-120、HO-30 | 承認(現案) |
| G3-10 | 孤児ロック・取得直後の `lock_held` の導線(ジョブ記録がなく J2 が 404 になりうる) | 「ジョブを表示」を出さず S2 のロック状態カードへ導く(admin-view 7.7 を追従改訂) | (a) 現案 (b) 7.7 のとおり J2 へ導き、ジョブ記録がないときの J2 の表示を足す(追加の設計が要る) | FARC-P-35、I-88、HO-31 | 承認(現案) |
| G3-11 | `featureFlag` はナビ(`SideNav`・外部リンク領域)だけで評価し、外部リンク項目を route `meta` でなく定義表(`shell/externalLinks.ts`)に持つ(DS 5.3 との差) | 現案(DS 5.3 を追従改訂) | (a) 現案 (b) DS 5.3 のとおり route `meta` に持つ(外部リンクを route として扱う必要があり、admin-view 4.2 と合わない) | I-89、FARC-P-18、FMOD-P-29、HO-26 | 承認(現案) |
| G3-12 | ルートを遅延読み込みしない(ビルドサイズの実測前の判断) | しない(実装後に実測して再判断) | (a) しない (b) 最初から遅延読み込み(`router.onError` を足す) | FMOD-P-17・U-11 | 承認(現案) |
| G3-13 | ブラウザと Crawler のタイムゾーンが異なるときの日時の表示(DS 4.9・14章で未決) | 本タスクでは決めない(ローカル時刻の表示のまま) | (a) 決めずに画面設計へ (b) 不一致時の注意などを今決める(画面設計が要る) | FARC-U-19・P-33、HO-33 | 承認(現案)。決めず画面設計に任せる(FARC-U-19 は未決のまま持ち越し) |
| G3-14 | OpenSearch の再試行の条件: `retry_on_timeout=False`、接続エラーの再試行、`retry_on_status=(429, 500, 502, 503, 504)`(A 5.6 の「5xx」より狭い) | 現案 | (a) 現案(5 値) (b) 5xx をすべて再試行 | AAA-P-8、BAPI-P-12 | 承認(現案) |
| G3-15 | Crawler・Indexer への接続を MVP では `http` に限る(TLS の検証設定を持たない。`SSLError` は 503 `crawler_unreachable`) | `http` 限定 | (a) `http` 限定 (b) TLS 検証(CA)の設定を持つ(AAA-U-9) | BAPI-P-24、AAA-P-41 | 承認(現案) |
| G3-16 | `WEB_DIST_DIR` の既定を `/app/web`(Dockerfile が `dist/` をコピーする固定パス) | `/app/web` | (a) `/app/web` (b) 別の固定パス (c) 既定なし(必須の設定) | AAA-P-43、HO-36、HO-59(v0.5 で撤去。G4-1) | 承認(現案) |
| G3-17 | 検索インデックスの読み取り条件(indexer-architecture U-30 への回答): エイリアスだけ、`search`・`msearch` だけ、本文・要約を読まない、最大 100 件 | 現案(Indexer 設計へ反映=HO-15) | (a) 承認 (b) 条件を変更(内容を指定) | AAA-P-5、HO-15 | 承認(現案) |
| G3-18 | `just_acquired` の猶予(60 秒)の同期方法 | 環境変数+compose の同値定義(Crawler の値を Admin API が読む手段はない) | (a) 現案 (b) Crawler に読み取りの手段を足す(Crawler 設計の変更) | AAA-P-24・U-6、I-91、HO-13・35・44 | 承認(現案) |
| G3-19 | 索引名の渡し方: 検索エイリアスは init の `SEARCH_INDEX_ALIAS` と Indexer の `LORELEY_INDEXER_SEARCH_INDEX_NAME` と同じ値。init の `SEARCH_INDEX_NAME`(実体名)は `api` に渡さない | 現案(infra の前提作業) | (a) 現案 (b) compose では渡さず、`api` の既定値 `loreley-documents` に頼る | I-90・I-93、HO-35 | 承認(現案) |
| G3-20 | `urllib3.exceptions` の import を `infrastructure.opensearch`(`failure.py`・`health_probe.py`)に限って許すこと(検査器の拡張が要る)と、OpenAPI のタグを 6 種にすること(EP-06・08 は `sources`、EP-07 は `jobs`) | 現案 | (a) 承認 (b) 例外分類をクラス名・MRO の文字列比較にして許可しない(理由を書く) (c) タグを別の割り当てにする | BAPI-P-22・P-23、AAA-P-40、AAM-P-4・P-12、I-92・I-110、HO-39 | 承認(現案) |
| G3-21 | C の重点案(実装形はゲート3で承認のもの) | 承認 | 個別に外す・変更する ID を指定。P-1〜3(読み取りの許可リストと `mget`)、P-18・19・25(`stalled`・`rerunnable`・読めない値の `null`)、P-30(足した環境変数)、P-33・42(`async def` と区分別の上限、EP-13 の期限後の放棄)、P-39(部分的な失敗を成功と読まない)、P-44(`JobBrief` の各項目の規則)。P-5・24・40・41・43 は G3-17・18・20・15・16 でも確認 | AAA-P | 承認(現案。一括) |
| G3-22 | D の重点案 | 承認 | 個別に外す・変更する ID を指定。P-2・17(層の並びと兄弟)、P-4(タグ)、P-5(`async def`+`BlockingRunner`、`web` の例外)、P-8・19(許可リスト方式)、P-10〜12(Crawler クライアント・`crawler_mapping`・プローブの置き場)、P-15(uvicorn の起動引数)、P-16(OpenAPI の書き出し)、P-18(依存ルール)、P-21〜23(偽物の水準、依存パッケージ、サブアプリ下のハンドラ)、P-26・27(`no-store`、期限後の放棄)、P-28(uvicorn の停止と `timeout_graceful_shutdown`) | AAM-P | 承認(現案。一括) |
| G3-23 | G3-1〜22 に挙げていない案の一括承認 | 承認 | 個別に外す・変更する ID を指定。A: BAPI-P-6〜8・11(一部)・13(一部)・16〜19。B: AAPI-P-16〜18・24〜34(P-24 の `.` は G3-6)。C: AAA-P-4・6・7・9〜13・15〜17・20〜23・26〜29・31・32・34〜38(P-4・13 は承認済みの案で、実装形のみの確認)。D: AAM-P-1・3・6・7・9・13・14・20・24・25(P-1・3 は承認済みの案で、実装形のみの確認)。E: FARC-P(案)全件(P-18 は G3-11、P-35 は G3-10、P-36 は G3-9、P-37 は G3-8 でも確認)。F: FMOD-P(案)全件(P-17 は G3-12、P-29 は G3-11、P-32 は G3-8 でも確認)。AAPI-P-35・36 はゲート1承認済みの区分訂正のみで判断不要 | 各文書の表 | 承認(現案。一括) |

### 9.4 ゲート4・5 の確認事項と回答(2026-11-26)

**ゲート4(2026-11-26。`20261126_create_admin_ui_system_design`)で、ユーザーは G4-1〜G4-7 に回答した**(`AskUserQuestion` で 2 回)。**G4-2 だけは推奨(現案)と異なる選択**(`api` を publish し続けるのでなく `web` 経由に一本化)。それ以外は現案(推奨)どおり承認した。以降、v0.2 の新規の判断は「承認済みの案(ゲート4。2026-11-26)」、ユーザー指示の反映は「確定(ユーザー指示 2026-11-26。0003)」と書く。承認の範囲は、変更点(1.1〜1.4)・新規案・前提タスク・章立て・FARC-U / FMOD-U の状態。本書(A)の本文の区分(BAPI-K-2・BAPI-P-2・BAPI-P-14 など)は更新していない(HO-59 で申し送る)。

| ID | 確認する事項 | 推奨(現案) | 関連 ID・申し送り | 回答(2026-11-26) |
| --- | --- | --- | --- | --- |
| G4-1 | 配信方式の変更(Web UI は `web` コンテナ(Nginx)が配信し、`/api/` を `api` へプロキシする)と Nginx の方針(FARC-P-40〜42)を承認済みの案にする | 承認 | FARC-K-4(確定を更新)・P-2・P-20・P-40〜42、BAPI-K-2・P-2、HO-2・36・37・53・59・60・65 | **承認** |
| G4-2 | `api` のホストへの publish(`127.0.0.1:8080`)を、開発(Vite の `/api` プロキシ)と結合テストのために残すか、`web` 経由に一本化するか | 残す(結合テストの変更が不要。`web` と `api` の両方が `127.0.0.1` のみ) | FARC-P-42・19、BAPI-P-14・P-19、HO-34・40・41・54・56・57 | **`web` 経由に一本化**(推奨とは異なる選択)。影響は下の表 |
| G4-3 | Vue Router 5.5.1、Node の下限 `^22.22.2 \|\| ^24.15.0 \|\| >=26`、jsdom 31、OpenAPI JSON・生成コードのコミット維持(FARC-P-6) | 承認 | FARC-P-3・4・6・21・30、HO-38・42・68 | **承認** |
| G4-4 | 前提タスクの切り方(A と B+C の 2 本)と、EP-13 の `web` 判定を `HttpHealthCheck` による HTTP 確認にする案 (a) | 承認 | HO-52〜56 | **承認** |
| G4-5 | Nginx 由来の失敗(FARC-P-43): 書き込みの 502・504・通信断は結果不明扱い、読み取りは 1 回だけ再試行。1 MiB 超の 413 は `client_max_body_size` を `api` の上限より少し大きくして `api` の JSON 400 を出させる。Nginx の `error_page` で JSON は返さない | 承認 | FARC-P-43、HO-58 | **承認** |
| G4-6 | DLG-4(再実行)の `force_delete`・`rewrite_mode` が null のときは false として送り、「記録なし(なしとして実行)」と表示する(FARC-P-46) | 承認 | FARC-P-46、HO-67 | **承認** |
| G4-7 | 事実の訂正・拡張(0006 の 1.4)と、その他の新規案(FARC-P-44・45、FMOD-P-34・35)の一括承認 | 一括承認 | FARC-P-44・45、FMOD-P-34・35、HO-61〜67 | **一括承認** |

**G4-2(`web` 経由に一本化)で、承認前の案から変わる点**(`api` は compose でホストに publish せず、ブラウザ・開発・結合テストのすべてが `web`(Nginx)経由、または自前の上書きで接続する)。実施は前提タスク B+C(HO-54・56・57)。

| 対象 | 承認前の案 | 回答後 |
| --- | --- | --- |
| 公開範囲(FARC-P-42) | `web` と `api` の両方を `127.0.0.1` のみ publish | **`web` だけを `127.0.0.1` に publish する。`api` は compose の `ports` を持たず、内部ネットワークのサービス名(`api:8080`)だけで到達できる**。認証なしの破壊的操作の入口が 1 つになる(HO-40・41 の注意書きは `web` に対して適用) |
| 開発の `/api` プロキシ(FARC-P-19) | `api` の `127.0.0.1:8080` へ(維持) | dev サーバーの転送先は、compose で起動した `web` の公開ポート(`http://127.0.0.1:<WEB_HOST_PORT>`)が既定。dev 専用の環境変数で上書きできる |
| 結合テスト(`tests/integration/api/support.py`・`scripts/run-api-integration-test.sh`・`compose.test.yaml`) | `api` の publish を残すので変更不要 | 結合テスト用の上書き `compose.test.yaml` が `api` を `127.0.0.1:8080` に publish する(本番用の `compose.yaml` には書かない)。`/app/web` の fixtures の mount は C で不要になる |
| `API_HOST_PORT`・`WEB_HOST_PORT` | `API_HOST_PORT` を維持 | `API_HOST_PORT` は本番用の `compose.yaml` では不要(結合テストの上書きだけが使う)。`WEB_HOST_PORT` を新設(既定値は 8080・8000・8001・9200 と重ならない値。実装時に決める) |
| `web` の起動順 | `depends_on: api`(`service_healthy`) | 同じ(`web` のヘルスチェックの手段は実装時確認。HO-58) |

**ゲート5(2026-11-26。`20261126_create_admin_ui_system_design`)**: P7 のレビュー(作業記録 0011)で、E・F の区分(承認済みの案(ゲート4))が承認範囲より広いと指摘された事項について、ユーザーが `AskUserQuestion` で回答した(作業記録 0012)。以降、これらの区分は「承認済みの案(ゲート5。2026-11-26)」と書く。

| ID | 確認事項 | 回答(2026-11-26) |
| --- | --- | --- |
| G5-1 | E・F の執筆中に決めた設計の詳細(正規化は `interceptors.error` に 1 つ登録し request interceptor でパス値を検証(不正は合成した 400 `invalid_request`)、`main.ts` で `configureApiClient()` を 1 回呼ぶ、`baseUrl` は設定せず生成物の `servers` から持つ、タイムアウトは自前の `AbortController` 付き fetch(`AbortSignal.any` は使わない)、`withKey`、生成物の置き場 `src/admin/api/generated/`、S2 の `status=null` は S1 と同様に削除中判定・操作なし、書き込みの `invalid_response` は `status` を問わず結果不明)を承認するか | **承認**。区分は「承認済みの案(ゲート5。2026-11-26)」。実機確認の残り(FARC-U-22)は実装時確認 |
| G5-2 | 軽微な導出と誤記訂正(FARC-P-43 の書き込み EP は EP-03〜08(0006 の「EP-04〜08」は誤記)、EP-01 の反映遅れの注記、`last_completed_at`・`connector_type` は使わない、しきい値の小数桁判定は `Number(n.toFixed(2)) !== n`、O1 は API の並びをそのまま使う、`warnings` の `code` は型ガード、tests に適用する R3 は `fetch` の呼び出しと `@hey-api/*` の import 禁止だけに絞る)を追認するか | **追認**。区分は「承認済みの案(ゲート5。2026-11-26)」 |
| G5-3 | レビュー指摘への対応で新しく足した 3 つの設計案を承認するか: (1) `configureApiClient()` を冪等にする(2 回目以降は何もしない。単体テストに「2 回呼んでも二重にならない」を追加)、(2) 依存ルール R17 を追加(`admin/api` は `admin/` 内の他モジュールを import しない。`shared/api` と自分の `generated/` のみ可)、(3) R9・R16 の例外を削除し `admin/api/errors/` を直接 import せず公開口 `@/admin/api` に統一 | **3 つとも承認**(P7 の再レビュー後。2026-11-26)。区分は「承認済みの案(ゲート5。G5-3)」 |

## 10. 確認状況

### 10.1 確認した事実(2026-11-22)

> 以下は 2026-11-22 時点の確認の記録で、書き換えていない。v0.5(2026-12-05)で足した注は「v0.5 の注」と書いた。

- PD v0.19 §6.1(認証なし、任意のローカルパス、既定は localhost)、SD v0.8 §6.1〜6.4(Origin 検査は MCP 向け、バインド先、`:ro`)・§7.2・§7.3(`api` は `indexer` に接続しない)・§14.2・§14.4(`lock_held` の冪等成功の案)を読んだ。PD v0.19 §2(主要リスクと許容する制約。リスク表の「Admin View を保護しない」「MCP の公開(認証なし)」。145・153 行)も読んだ(R4 の指摘で追加)。
- crawler-api v0.4: 1章(6 API)、3.1(内部のみ・認証なし・回復中は接続エラー)、3.3(エラー形式)、3.6(アクセスログ)、4.7(`/healthz` は契約外)、CAPI-P-19・CAPI-U-1・5・10 を読んだ。indexer-api v0.10 の 1章(`/healthz` は契約外。起動前は接続拒否に見える)を読んだ。
- `apps/crawler/pyproject.toml`・`apps/indexer/pyproject.toml`(Python・FastAPI・uvicorn・pydantic・opensearch-py・urllib3 の版)、`apps/crawler/tests/architecture/dependency_rules.py`(AST の依存検査)、`deploy/compose/compose.yaml`(ホストの publish は 127.0.0.1、Crawler は publish なし、Indexer 8000・Crawler 8001、索引名の同値定義)、`infra/opensearch/init-indices.sh`(既定の索引名・エイリアス)を確認した。`apps/api/`・`apps/web/` は存在しない(新規)。(v0.5 の注: 現在は `apps/api/`・`apps/web/` とも実装済みで存在する。)
- 技術事実(FastAPI の `app.frontend()`、OpenAPI の無効化、Hey API、opensearch-py 3.2.0)は、フェーズ0の tech-advisor の報告(0004。調査日 2026-11-22)による。本書の作成者は再確認していない。(v0.5 の注: `app.frontend()` は使わない。Web UI の配信は `web`(Nginx)が担う。HO-59。)

確認していないこと: `app.frontend("/admin", …)` の細部(BAPI-U-1)、サブアプリへの `FastAPI(root_path=…)`・入れ子のマウント・サブアプリのマウントでの OpenAPI の `servers`・`paths`(BAPI-U-2。外側アプリの `root_path`(プロキシ配下)・例外ハンドラ・アクセスログの適用範囲は確定済み。D の AAM-K-5)、Hey API の生成物と `app.openapi()` の組み合わせ、セキュリティ有効時の OpenSearch の最小権限(BAPI-U-7)。(v0.5 の注: BAPI-U-1 は消滅した(`app.frontend()` を使わない。後継は Nginx 設定の確認。HO-58)。BAPI-U-2 は、サブアプリのマウントでの OpenAPI の `servers`・`paths` を確認済みで、入れ子のマウントとサブアプリへの `FastAPI(root_path=…)` が未検証として残る(10.4)。)

### 10.2 確定(BAPI-K)

確定にしたのは、ユーザー回答と、確定として書かれている既承認文書の引用だけ。承認済みの案を引用したものは確定にしない。ゲート1の承認は、案を確定に付け替えるものではない(10.3)。

| ID | 内容 | 出典 |
| --- | --- | --- |
| BAPI-K-1 | Admin API は `api` コンテナ内の admin パッケージ。Search API・MCP は設計対象外 | ユーザー回答(2026-11-22。0001 Q2) |
| BAPI-K-2 | Web UI は `web` コンテナ(Nginx)が配信し、`/api/` を `api` へプロキシする(同一オリジン。CORS 不要)。`api` は Web UI を配信しない | **確定(ユーザー指示 2026-11-26。0003)**。v0.4 までの内容は「Web UI は `api` が静的配信する」(ユーザー回答 2026-11-22。0001 Q2)で、配信担当の変更に追従して更新した(HO-2・HO-59。G4-1) |
| BAPI-K-3 | API の技術スタックは Indexer・Crawler と揃える。個別の選定(Python 3.12・FastAPI・uvicorn・pydantic・pydantic-settings・opensearch-py)は導出で、BAPI-P-21 | 要件 0000「APIの技術スタックはindexerやcrawlerと揃える」(ユーザー記載) |
| BAPI-K-4 | MVP は認証なしで、任意のローカルパスを登録できる。既定は localhost だけで待ち受ける | PD §6.1、CAPI-K-7(引用) |
| BAPI-K-5 | Indexer・Crawler の死活は、Admin API が各 `/healthz` を直接読む。SD §7.3 の緩和が前提(SD は改訂せず申し送る) | ユーザー回答(2026-11-22。0001 Q1') |
| BAPI-K-6 | (欠番。確定ではなく承認済みの案(既承認文書の引用)のため BAPI-P-20 に移した。作業記録 0010 の指摘) | — |
| BAPI-K-7 | cron のタイムゾーンは Admin API の環境変数で持つ(名前は AAPI-P-11) | ユーザー回答(2026-11-22。0001 Q1) |
| BAPI-K-8 | Admin API は Store 層・検索インデックスに書かない(読み取りのみ。メンテナンスフラグも書かない) | CAPI-K-5(確定。`loreley-jobs` に書くのは Crawler だけ)、SD §14.2・§14.4(引用)。メンテナンスフラグの書き込み手段(運用者の手動手順)は承認済みの案(CA-U-3) |

### 10.3 案・承認済みの案(BAPI-P)

「0002 4章」列は、作業プラン 4章の事項番号。区分欄に承認したゲート(ゲート1=方針、ゲート2=具体値・名前。いずれも 2026-11-22)を書いた。確定(`-K-`)にはしていない。

| ID | 内容 | 区分 | 0002 4章 | 章 |
| --- | --- | --- | --- | --- |
| BAPI-P-1 | API の URL は `/api/admin/v1/...` | 承認済みの案(ゲート1。2026-11-22) | 12 | 2.2 |
| BAPI-P-2 | Admin View は `/admin/` 配下・history モード。`/admin/` 配下の未知パスは `index.html`(`/admin/assets/` の欠落は 404。それ以外の欠落ファイルも `index.html` の 200 になるのを許容する)。**実装は `web`(Nginx)の `try_files`。`app.frontend()` は使わない** | 承認済みの案(配置・フォールバックの方針はゲート1。フォールバックの範囲の解釈はゲート2。2026-11-22。**配信方式は Nginx の `try_files` で、ゲート4(G4-1。2026-11-26)の承認済みの案**。v0.4 までの「`app.frontend()` を第一候補」(ゲート2)は G4-1 で置き換わった。assets 以外の欠落が 200 であることは実装で確定した事実で、ユーザーの確認ではない) | 14 | 2.2 |
| BAPI-P-3 | OpenAPI は内部向けに用意し、型生成に使う。公開の既定と無効化は環境変数 | 承認済みの案(ゲート1。2026-11-22) | 12 | 5.4 |
| BAPI-P-4 | OpenAPI の具体値: パス `/api/admin/v1/openapi.json`、既定は無効、`LORELEY_API_OPENAPI_ENABLED`、対話型ドキュメントは常に無効 | 承認済みの案(ゲート2。2026-11-22) | 12 | 5.4 |
| BAPI-P-5 | エラー応答の統一形式(`error.code`・`message`・`retryable`・`details.errors`)と共通 code。code 名はゲート2で承認 | 承認済みの案(形式はゲート1、code 名はゲート2。2026-11-22) | 2 | 5.2 |
| BAPI-P-6 | 環境変数の接頭辞 `LORELEY_API_` と命名規則、共通の設定項目(OpenSearch の認証・TLS、索引名 4 つ、`ADMITTING_LOCK_GRACE_SECONDS` を含む。C の案 AAA-P-30・P-24) | 承認済みの案(ゲート3。2026-11-23) | — | 4 |
| BAPI-P-7 | Crawler への HTTP は urllib3 | 承認済みの案(ゲート3。2026-11-23) | — | 3 |
| BAPI-P-8 | fastapi の下限 `>=0.143.2`(**値は変えていない**。当初の理由は `app.frontend()`。配信が `web` に移った後も値は変えていない。3 章) | 承認済みの案(ゲート3。2026-11-23) | — | 3 |
| BAPI-P-9 | Admin API はサブアプリのマウントで構成する(代替: `APIRouter`) | 承認済みの案(ゲート2。2026-11-22) | — | 5.4 |
| BAPI-P-10 | 型生成は Hey API(exact pin)。入力は `app.openapi()` の書き出し | 承認済みの案(ゲート2。2026-11-22) | — | 5.4 |
| BAPI-P-11 | 実装ディレクトリ `apps/api/`(パッケージ `loreley_api`)・`apps/web/`。パッケージ管理・テストは既存に揃える | 承認済みの案(ゲート2。2026-11-22。パッケージ管理・テストの揃えは承認済みの案(ゲート3。2026-11-23)) | — | 3 |
| BAPI-P-12 | タイムアウト・リトライの共通方針(Crawler への書き込みは自動再送しない。読み取りは少数回の再試行。再試行は接続エラーと 429・500・502・503・504 で、読み取りのタイムアウトは再試行しない) | 承認済みの案(自動再送しない方針はゲート1・作業プラン P-5、仮値はゲート2。2026-11-22)。再試行条件の明確化は承認済みの案(ゲート3。2026-11-23。C 3.7 の AAA-P-8) | 2 | 5.6 |
| BAPI-P-13 | `api` 自身の `GET /healthz`(契約外)。他コンテナの `/healthz` は 2xx だけを判定する | 承認済みの案(2xx だけを判定する方針はゲート1・作業プラン P-5)。`api` 自身の `/healthz` は承認済みの案(ゲート3。2026-11-23) | 9 | 6 |
| BAPI-P-14 | 公開範囲: `api` はホストへ publish しない(`api:8080` は内部ネットワークだけ)。Admin API・Admin View のためにホストへ publish するのは `web` だけで、127.0.0.1 のみ(`127.0.0.1:${WEB_HOST_PORT:-8090}:80`。OpenSearch・Indexer は別に 127.0.0.1 へ公開している)。コンテナ内のポートは `api` が 8080 | 承認済みの案(ゲート2。2026-11-22。`api` は publish せず `web` だけにする変更は、ゲート4の G4-2(2026-11-26)の承認済みの案。v0.4 までは「ホストの publish は 127.0.0.1 のみ」(`api` を `127.0.0.1:${API_HOST_PORT:-8080}:8080`)) | — | 2.3、8 |
| BAPI-P-15 | (不採用)書き込み系の `Origin` 検査。要件にない追加の提案として挙げたが、ゲート2の回答で採用が選ばれなかった。代わりに 2.3 に未対応のリスクを書き、BAPI-U-8 に登録した | 不採用として扱った(ゲート2の回答で採用が選ばれなかったため。解釈。ゲート3(2026-11-23)で「不採用のままでよい」と明示回答)。ID は欠番として残す | — | 2.3 |
| BAPI-P-16 | 共通の HTTP 規約の細部(`snake_case`、`null` の明示、厳密な JSON、本文の上限 1 MiB、末尾スラッシュは 404、`no-store`、検証の範囲) | 承認済みの案(ゲート3。2026-11-23) | 2 | 5.1、5.3 |
| BAPI-P-17 | アクセスログは メソッド・ルートのテンプレート・ステータス・所要時間だけ。uvicorn は `log_config=None`・`access_log=False` で起動し自前で出す。想定外の例外は middleware が 500 に変換して再送出しない | 承認済みの案(ゲート3。2026-11-23) | — | 5.5 |
| BAPI-P-18 | 構成の共通方針(層、機能パッケージどうしは依存しない、外部アクセスは `infrastructure`、読み取り専用の Reader、AST 検査) | 承認済みの案(ゲート3。2026-11-23) | — | 7 |
| BAPI-P-19 | compose への要求(`api` は publish せず `web` だけ 127.0.0.1 に publish、`crawler`・`indexer`・`web` を待たない、cron のタイムゾーンの同値定義) | 承認済みの案(ゲート3。2026-11-23。publish を `web` だけにする変更は G4-2(ゲート4。2026-11-26)。`web` を待たない点は実装で確定) | 13 | 8 |
| BAPI-P-20 | 時刻は UTC の ISO 8601・ミリ秒で返す(CA-P-38 の形式。admin-view 10.4 が API の時刻を ISO 8601(UTC)とする) | 承認済みの案(既承認文書の引用。ユーザー確認済み(ゲート3。2026-11-23)) | — | 5.1 |
| BAPI-P-21 | API の個別の技術選定: Python 3.12、FastAPI、uvicorn、pydantic、pydantic-settings、opensearch-py(同期)。「単一プロセス」も Crawler・Indexer が単一プロセスであることによる導出 | 承認済みの案(ゲート3でユーザー確認済み。2026-11-23。導出。出典: `apps/crawler/pyproject.toml`・`apps/indexer/pyproject.toml`) | — | 3 |
| BAPI-P-22 | 外部ライブラリの import の所有: `urllib3.exceptions` を OpenSearch の例外の分類のために `infrastructure.opensearch`(`failure.py`・`health_probe.py`)に限って許す。`cluster.health` のプローブは opensearchpy、HTTP のプローブは urllib3 | 承認済みの案(ゲート3。2026-11-23) | — | 3・7 |
| BAPI-P-23 | OpenAPI のタグは 6 種で、操作の対象のリソースで決める(EP-06・08 は `sources`、EP-07 は `jobs`)。B の「領域」列の「クロール操作」はタグではない | 承認済みの案(ゲート3。2026-11-23) | — | 5.4 |
| BAPI-P-24 | `CRAWLER_URL`・`INDEXER_URL` は MVP では `http` 限定(内部ネットワーク前提。TLS の検証設定は持たない) | 承認済みの案(ゲート3。2026-11-23) | — | 4 |
| BAPI-P-25 | **`urllib3` の import の所有に、ファイル単位の例外を 1 つ加える**: `infrastructure/opensearch/request_relay.py`(EP-15 の中継の層。GET・HEAD だけを `urllib3` で送る)。他の `infrastructure/opensearch` のファイルは `urllib3` を import しない(BAPI-P-22 の `urllib3.exceptions` の許可は変えない) | 案(0002 で決めた内容。ユーザーの個別確認はしていない。ユーザー回答 2026-12-03 は「GET・HEAD のみ・パス任意」まで)。**実装で確定(2026-12-03。ユーザーの確認ではない)**: `LibraryOwners.files` に `request_relay.py` だけを追加した | — | 3・7 |

**ゲート3(2026-11-23)で承認した ID**(ゲート1・2の対象外、または解釈・導出だったもの。ユーザーの判断が分かれうるものの要点と回答は 9.3):

| ID | 区分 | 確認の要点 |
| --- | --- | --- |
| BAPI-P-22・23・24 | 承認済みの案(ゲート3。2026-11-23) | `urllib3.exceptions` の import の許可範囲、OpenAPI のタグ 6 種の割り当て、Crawler・Indexer への接続を http 限定にすること |
| BAPI-P-6・7・8 | 承認済みの案(ゲート3。2026-11-23) | 環境変数の接頭辞 `LORELEY_API_`、urllib3、fastapi の下限 `>=0.143.2` |
| BAPI-P-11(一部) | 承認済みの案(ゲート3。2026-11-23) | パッケージ管理・テストを既存に揃えること |
| BAPI-P-13(一部) | 承認済みの案(ゲート3。2026-11-23) | `api` 自身の `GET /healthz`(契約外) |
| BAPI-P-15 | 不採用として扱った(解釈)。ゲート3(2026-11-23)で不採用のままでよいと確認済み | `Origin` 検査を採用しなかったことと、リスクの扱い(BAPI-U-8) |
| BAPI-P-16・17・18・19 | 承認済みの案(ゲート3。2026-11-23) | 共通 HTTP 規約の細部、アクセスログ、構成の共通方針、compose への要求 |
| BAPI-P-20 | 承認済みの案(既承認文書の引用。ゲート3でユーザー確認済み。2026-11-23) | 時刻を ISO 8601(UTC)で返すこと(0001 の「既存設計でそのまま使うもの」をユーザーが確認したか) |
| BAPI-P-21 | 承認済みの案(導出。ゲート3でユーザー確認済み。2026-11-23) | 個別の技術選定(FastAPI ほか)を、既存の `pyproject.toml` に揃えること |
| BAPI-U-8 | 未決 | 未対応のリスク(ブラウザ経由の書き込み要求)を受け入れるか、軽い緩和を足すか(ゲート3で、受け入れ・軽い緩和は足さないと確認済み) |

### 10.4 未決(BAPI-U)

| ID | 内容 | 決める場所 |
| --- | --- | --- |
| BAPI-U-1 | **消滅(v0.5。配信が `web` に移り、`app.frontend()` は使わない。後継は Nginx 設定の確認。HO-58)**。元の内容: `app.frontend("/admin", …)` の細部(`/admin` 末尾スラッシュなし、`/admin/` 配下の存在しないアセットの 404、`/api/` との優先)。0004 の未確認事項。ID は残す | 消滅(後継 HO-58) |
| BAPI-U-2 | 入れ子のマウント(サブアプリの中にサブアプリ)・サブアプリへの `FastAPI(root_path=…)`(未検証。`api` はどちらも使っていない)。サブアプリのマウント時の OpenAPI の `servers`・`paths` は確認済み(`servers` は `/api/admin/v1` に固定、`paths` は相対。実装で確定。D の AAM-U-2)。外側アプリの `root_path`(プロキシ配下)・例外ハンドラ・アクセスログの適用範囲は、基盤の実装で確定した(D の AAM-K-5。D 4.2) | 実装時確認(入れ子・`root_path` を使うとき) |
| BAPI-U-3 | Search API が同居・公開されたときの Admin API の扱い(認証の追加まで、破壊的操作が同じ公開範囲になる) | 別タスク(認証の設計) |
| BAPI-U-4 | `/`(ルート)と Search View の配置、`/admin/` 以外のフォールバック | Search View の設計 |
| BAPI-U-5 | Hey API 0.x の更新の影響、`throwOnError` と stale 表示の接続、生成コードのコミット方針 | E |
| BAPI-U-6 | **閉じた(v0.4。Issue #13。2026-12-05)**: スレッドの枯渇対策は C 8.1(`async def` + 区分別の上限。承認済みの案(ゲート3)。AAA-P-33)で決めた。区分別の上限(16・4・8・4。2026-12-04 に EP-15 専用の区分(上限 4)を足した。C の AAA-P-50)は、**単一管理者の通常利用を前提に妥当と判断**した(通常時の区分別の上限の合計は 32。EP-13 の期限後に放棄されたスレッドはこの上限の外に残りうるが、確認自身のタイムアウトで終わる。複数のリクエストが重なったときのスレッド数の上限は保証しない。実測のスレッド数は最大 5。負荷試験はしていない)。OpenSearch のタイムアウトは**実測と計算で確認して確定**、Crawler の応答 60 秒は値を変えず**暫定維持**とした(5.6。1 台の開発用 Mac での通常時の桁の確認)。残る 2 点は別 Issue: `crawler` 区分のトークン待ちの上限(#70)、EP-15 の応答全体の期限(#72)。接続タイムアウト型・DNS の遅延・並行する複数ユーザーの負荷は実機未確認 | 閉じた(CAPI-U-10・C の AAA-U-7 も同じ。別 Issue #70・#72) |
| BAPI-U-7 | セキュリティを有効にした OpenSearch での、読み取り専用の最小権限(`cluster_monitor`・`indices_monitor` 系。0004)。**v0.2: EP-15 は任意のパスを送るので、権限の範囲を超える要求は OpenSearch が 403 で拒否し、200 の `status` に入る(B 7.2)。最小権限を絞るほど EP-15 で読める範囲も狭まる(想定どおり。画面は 403 を結果として表示する)。実機の確認(OpenSearch 3.9.0。結合テストのスタックはセキュリティ無効)では、`/_nodes`・`/_cluster/settings`・`/_snapshot` などが読めた。権限を絞った環境での 403 は未確認(未検証)** | 実装時・運用 |
| BAPI-U-8 | **受け入れた未対応のリスク(ゲート3で受け入れを確認済み。2026-11-23)**: 認証なしの localhost 公開で、悪意あるウェブページからブラウザ経由で送られる書き込み要求への保護がない。ブラウザの単純なリクエスト(GET・HEAD・POST)で届くのは、本文なしの POST の EP-05(ソース削除ジョブ。全文書の削除)・EP-06(`force_delete` は既定 `false`)・EP-07(取消)。EP-04(PUT)・EP-08(DELETE)は preflight が要り CORS 未許可のため届かず、EP-08 は DNS rebinding でのみ到達しうる。DNS rebinding なら全 EP が対象。`Origin` 検査は、ゲート2の回答で採用が選ばれなかったため不採用として扱った(解釈)。ゲート3(2026-11-23)で、リスクは受け入れ(README に注意書き。HO-41)、軽い緩和(全 POST で `Content-Type` 必須など。要件にない追加)は足さないと明示回答があった。リスクはなくなっておらず、将来の認証導入時に再検討する(BAPI-U-3 と合わせる)。**v0.2: EP-15 により、DNS rebinding で読める範囲が任意のパスの GET・HEAD(`loreley-*` を含む全インデックス、クラスタ・ノード・スナップショットの情報など。`api` 用ユーザーに許された範囲)に広がる。EP-15 は POST で `Content-Type: application/json` を要するため、単純なリクエストでは届かない。この広がりを、認証なし・ローカルホストの信頼環境の範囲内として扱う(ユーザー回答 2026-12-03。許可パスの絞り込みはしない)。実機で、`/_nodes`・`/_nodes/stats`・`/_cluster/state`・`/_cluster/settings`・`/_snapshot` などが実際に読めることを確認した(2026-12-03。B 7.2)。また、設定の URL にパスのプレフィックスがある場合は、`path` の `..` で送り先が同じホストの別のパスに出られるが、同じ信頼環境の範囲として受け入れた(ユーザー回答 2026-12-03。B の AAPI-U-15)** | 認証の設計(別タスク) |

### 10.5 既存設計との不整合(I-n)

| ID | 内容 | 本書での扱い |
| --- | --- | --- |
| I-60 | SD §7.3「`api` は `indexer` に接続しない」と、Admin API が Indexer の `/healthz` を読むこと(BAPI-K-5) | 緩和を前提にする。SD は改訂せず、HO-1(9章)に「SD v0.9 での §7.3 改訂」を書いた |
| I-61 | crawler-api の CAPI-P-19・§4.7、indexer-api の §1(IA K67)は `/healthz` を「Admin API の契約外」とするが、Admin API はそれを読む | 2xx だけを判定し本文を解釈しない(P-5)。契約外であることは変えず、HO-8・HO-14 に位置づけの追記を書いた |
| I-62 | SD §14.4 は、重複起動の 409 を Admin API が通常は成功として扱う案とするが、本設計は成功扱いにせず 409 で返す(AAPI-P-35) | 逸脱として HO-4 に書いた(B 2.7) |
| I-63 | PD §3・§4 は Admin API の読み取りを Store 層に限る書き方だが、検索インデックス・OpenSearch のクラスタ情報も読む | 機能設計 6.1 で既出の PD 追従改訂の対象(HO-7) |
