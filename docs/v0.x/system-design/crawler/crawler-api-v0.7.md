# Crawler API リファレンス v0.7

- 版: v0.7
- 更新日: 2026-12-18(v0.6 は 2026-12-05)
- 前版: `crawler-api-v0.6.md`(変更しない。v0.6 の前版は `crawler-api-v0.5.md`)
- 位置づけ: Admin API が Crawler に対して呼ぶ内部 API(クロール起動、取り消し、ロック解放、データソース設定の登録・更新、ソース削除ジョブの起動)の契約を定める。入出力・拒否条件・エラー・冪等性だけを書き、ジョブの内部挙動(状態遷移、ロック、リース、リトライなど)は `crawler-architecture-v0.7.md` を参照する。
- v0.7 の改訂(2026-12-18。出典: タスク `20261217_create_web_connector`(Web Connector の実装。要件定義 `agent_tasks/20261217_create_web_connector/0000-requirements-definition.md`)と、Web Connector 詳細設計書 `crawler/connector/connector-web-v0.4.md`(以下 connector-web)の 16章(他文書への追従改訂の一覧)。**契約・仕様は変えない**):
  - 改訂の要旨: Web Connector(`connector_type` が `web`)が登録済みの種別になる事実に、`connector_type` の説明を合わせた(導出。connector-web 16章の Crawler API の行)。登録されている種別は、Web Connector の実装後に `file_system`・`web` の 2 つになる。エンドポイント・入出力・検証の規則(登録されている `ConnectorType` の値であること)・エラーコード・冪等性は変えていない。`warnings` は本 API の応答に現れないので、警告コードの追加(architecture v0.7 3.3.1)に伴う変更はない。
  - 変更した節: 冒頭、関連文書の表(architecture v0.7、decisions v0.6、module-structure v0.8、interface v0.4、file-system v0.4、connector-web v0.4 に更新)、4.4.1(`connector_type` の検証の説明)、4.4.3(処理の順序の帰結の注記)。
  - 新規 ID・更新した ID・解消した ID: なし。
  - U3 の回答の反映(2026-12-18。作業記録 `agent_tasks/20261217_create_web_connector/0019-u3-answers.md`): 本書の契約に関わる回答はない。関連文書の indexer-api を v0.11 に更新し、admin-api v0.7 を足した。
  - 承認の扱い: 本改訂は、既存の検証の規則(登録されている種別だけを受け付ける。承認済みの案)の適用範囲の説明を、種別の追加に合わせたもので、新しい設計判断を含まない(導出)。Web Connector を実装の対象にしたのは要件定義 0000(ユーザー作成)による。
- 本書の区分は 0章の凡例のとおり。**ユーザー承認(2026-11-16)を受けた案**(CAPI-P-1〜19 など、承認時点の現行版 v0.3 の案)は「承認済みの案」で、設計として承認済みであり、変更にはユーザー判断が要る。確定(`-K-`)にできるのは従来どおり、ユーザー回答(Q1、2026-11-13 の確定(作業記録 0010)、ヘルスチェック用の API を置くこと(CAPI-K-9。2026-11-13))と、Indexer 設計書・PD v0.19・`crawler-architecture-v0.7.md` で既に確定している事項だけ(5.2)。承認は、案を `-K-` に付け替えるものではない(ID は付け替えない)。**エンドポイントのメソッド・パス、リクエスト/レスポンスの形、JSON のキー名、エラーコード名は承認済みの案**。数値は「仮値・設定可能」のまま(承認は仮値の確定ではない。実装の既定値は `apps/crawler/README.md` 4章が正本)。**ただし v0.6(2026-12-05)で、Admin API → Crawler の HTTP タイムアウト(接続 3 秒・応答 60 秒)と競合の読み直しの回数は、値を変えない**(CAPI-U-10 を解消。ユーザー承認 2026-12-05)。接続 3 秒と競合の読み直しの回数は実測と計算で妥当性を確認して確定、応答 60 秒は暫定維持(受付の期限がない。#70。区分は v0.6 の改訂履歴の「確定の区分」)。
- Admin API の設計書がまだないため、本書が契約を先行定義する(CAPI-U-1)。
- v0.6 の改訂(2026-12-05。出典: タスク `20261202_review_timeout_design`(GitHub Issue #13「全体のタイムアウト設計を見直す」)。計算による整合確認と、1 台の開発用 Mac(Docker VM は CPU 2・メモリ約 3.8 GiB)での実測。**通常時の桁の確認**で、統計的な保証ではない。値は変えない):
  - **ユーザー承認(2026-12-05)**: 見直しの対象 58 項目(Web・Admin API・Crawler・Indexer・compose・Nginx のタイムアウト・再試行・猶予)の値を、すべて変えないことを承認した(「値を変えない」ことの承認で、各値の妥当性の確認とは別。次の「確定の区分」)。あわせて、値では直らない問題を別 Issue で扱うことを承認した(Crawler の受付の期限は #70、Crawler → Indexer の再試行は #71、全体の期限がない 3 箇所は #72)。
  - **確定の区分**(PR #73 のレビューを受けて統一。区分の正本は api-base-design v0.4 の改訂履歴の「確定の区分」。出典: 作業記録 0014 の 3 章): 「値を変えない」ことの承認と、各値の妥当性が確認されたこととは別である。本書に関わる項目は、**確定**が Admin API → Crawler の接続 3 秒と、競合の読み直しの回数(`jobs` 3 回・`sources` 5 回。実測と計算で妥当性を確認)、**暫定維持(別 Issue)**が応答 60 秒と受付途中の猶予 60 秒(Crawler の受付に期限がなく、結果不明の 504 や、窓が猶予を超えることがありうる。#70)。本書の範囲に、未確認・現行値維持と対象外の項目はない。
  - **計算値の位置づけ**: 本書に出る、受付の窓 約 216 秒(30 + 93 + 93)、Store 層の 1 操作 93 秒・5 操作 465 秒は、読み取りタイムアウト型の障害を仮定した条件付きの計算値で、保証された上限ではない。読み取りタイムアウトは処理全体の期限ではなく、応答が少しずつ届けば延びる。ロック作成後に応答が失われた場合なども計算に含めていない。#70 の設計で受付の期限を設けるまで、保証された上限として扱わない。
  - **CAPI-U-10 を解消**(5.4): Admin API → Crawler の HTTP タイムアウト(接続 3 秒・応答 60 秒)と、競合の読み直しの回数(`jobs` 3 回・`sources` 5 回)の値を維持し、根拠を書いた(接続 3 秒・競合の読み直しは確定、応答 60 秒は暫定維持)。**Admin API の 63 秒は、Crawler の受付を構造的には包含しない**(受付は Store 層の操作を直列に最大 5 回行い、1 操作は読み取りタイムアウト型の障害を仮定した計算値で 93 秒)。通常時は受付が 100 ms 未満(実測)で余裕が 700 倍以上あるが、OpenSearch が 60 秒停滞すると、Admin API は結果不明の 504 `crawler_response_lost` を返し、受付は直後に成功する(実測)。**この 504 は「結果不明」として受ける設計のまま**(3.4)で、受付に全体の期限を付けて 503 で返す対応は別 Issue #70。
  - **追記した節**: 3.4(結果不明の 504 と再送の実測)、4.3(受付途中の猶予 60 秒の根拠と窓の計算値)、5.4(CAPI-U-10)、5.7(他文書への依頼)。関連文書の参照を architecture v0.6・module-structure v0.7 に更新した。
  - 新規 ID・更新した ID: なし。解消した ID: CAPI-U-10。他の仕様(エンドポイント・入出力・エラー・冪等性)は変えていない。
- v0.5 の改訂(2026-12-02。出典: タスク `20261202_add_datasource_description` の作業記録 `0001-requirements-confirmation.md`(ユーザー回答。以下「0001」)、`0002-work-plan.md`(以下「0002」)、実装の記録 `0003-implement-store-and-crawler.md`。データソース設定に説明(`description`)を任意項目として追加する。実装は `apps/crawler/src/loreley_crawler/api/` と `sources/`):
  - **ユーザー回答 2026-12-02**(0001 の Q1・Q2。確定(`-K-`)への付け替えではない。承認済みの案でもない): 説明は**任意**の項目で、上限は **1,000 文字**、**改行を含められる**。前後の空白は除去し、除去した結果が空なら null(未設定)にする。MCP Server・Search View は実装しない(保存と設計書への追記まで)。
  - **案(実装で決めた内容。CAPI-P-31。ユーザー回答の範囲外の細部。ユーザーの確定でも承認済みの案でもない)**: (a) 項目 `description` は string または null で、登録・更新とも省略できる(省略は null。更新は全置換なので、省略すると保存済みの説明も null で上書きされる)。(b) Crawler が検証するのは、文字列または null であること(違反は 400 `reason=type`)と、孤立サロゲートを含まないこと(`reason=format`)だけ。1,000 文字の上限・前後の空白の除去・空の null 化は **Admin API の責務**で、Crawler は長さも空白も見ず、値をそのまま保存する(`ratio_threshold` の範囲を Admin API だけが検証するのと同じ分担。CAPI-K-3)。Admin API は常に `description` を明示して送る(null も)。(c) 内容の比較(登録の冪等判定、更新の「同じ内容」)に `description` を含める。省略は null に正規化してから、文字列は完全一致で比べる。(d) 応答(201・200)の本文に `description` を常に含める。(e) 保存済みの旧レコードで `description` がないものは、null として読む。(f) Indexer への開始通知と `settings_snapshot` には含めない。
  - 変更した節: 冒頭(区分の凡例、関連文書)、3.3(`reason` の `format` と複数違反の順序に `description` を追加)、4.4.1(項目表)、4.4.2(例、内容の比較規則)、4.4.3(全置換の注記)、5.3(CAPI-P-8 の検証の分担に `description` を追記、CAPI-P-31 を追加)、関連文書の参照(architecture v0.5、module-structure v0.6 に更新)。
  - 新規 ID: CAPI-P-31。更新した ID: CAPI-P-8(検証の分担の記述に `description` を追記)。解消した ID: なし。他の仕様は変えていない。
- v0.4 の改訂(ユーザー指示 2026-11-16「未確認事項について、設計書は承認する。2設計書の改版に反映する。それ以外は別タスク」。「未確認事項」は実装タスクの STATUS.md「ユーザー判断待ち」の項目で、「設計書は承認する」は判断待ち 1『設計書の承認』、「2設計書の改版に反映する」は判断待ち 2『設計書の改版』の意、「それ以外は別タスク」は判断待ち 3〜5(infra 前提作業の起票・コミット・Integration Test)。出典は作業記録 `agent_tasks/20261113_implement_crawler/0023-approve-and-revise-design.md`(以下「0023」)と、実装タスク `20261113_implement_crawler` の作業記録 0012・0017・0019・0021・0022。実装は `apps/crawler/src/loreley_crawler/api/` と `apps/crawler/README.md`):
  - **承認の扱い**: ユーザーは Crawler 設計書の現行版全体(architecture・crawler-api・module-structure・decisions・connector の interface / file-system / web)を承認した。これまで「案」だった CAPI-P-1〜19 は承認済みの案として扱う(ID は `-P-` のまま)。decisions v0.3 の4章「ユーザー判断待ち」10件のうち本書に関わる #1(`source_id` の文字種。CAPI-P-15)と #4(「削除中」を設定の `status=deleting` に置く。architecture CA-U-2)と #7(設定項目の必須・既定値なし・全置換 CAPI-P-7、`connector_type` の変更不可 CAPI-P-9、メンテナンス中の受付拒否を 409 とする CAPI-P-4)は、案どおり承認した。CA-U-3(メンテナンスフラグの書き込みは運用者の手動手順)も案どおり承認した(CAPI-K-5 の注記)。前提作業(infra)は、ユーザー指示「それ以外は別タスク」に従い、この改版では扱わない。
  - **承認で解消したもの(一部)**: CAPI-U-4 のうち文字種(表示用の名前の要否は未決のまま)、CAPI-U-3 のうち「Crawler API の入力としては既定値を持たず、必須・全置換とする」こと(Admin API / Admin View 側で既定値を補うか、`ratio_threshold` の入力単位は未決のまま。`schedule_interval_seconds` の下限・上限は、追補(2026-11-16)で cron 式に置き換わったので該当なし)、CAPI-U-8 のうち「`connector_type` の変更不可」(`external_id` に影響する項目を変えたときの扱いは未決のまま)、CAPI-U-1 のうち「Crawler のメンテナンス中の応答は 409」(Admin API の設計の不在とその再確認は未決のまま)。
  - **承認で解消しないもの(未決のまま)**: CAPI-U-2・5・6・7・10、および上記の「未決のまま」とした部分(承認の時点の記述。追補(2026-11-16)で CAPI-U-2・7 と、CAPI-U-4・8 の残りは、ユーザーの回答で解消した)。decisions v0.3 の4章の表と CM-U-4・CA-U-3 の ID 列にない `-U-` は、承認を理由に解消扱いにしていない(実機でしか確認できない項目、ユーザーの個別判断が要る項目を含む)。CAPI-U-7 は、受付途中ロックの保護(CAPI-P-6)は承認済みで、承認の時点で残っていた論点(追補で解消)は 5.4 の CAPI-U-7 のとおり、(a) 直近の長さ、(b) 保護の方法(`acquired_at` が直近なら解放しない案か、受付と解放の直列化か)、(c) `source_delete` の `running` と `owner` が自分以外のロックの細部。
  - **実装で決めた内容の反映**(実装タスクで決めた内容。ユーザーの確定ではない。新規 CAPI-P-20〜28、新設の未決 CAPI-U-11・12(下の追補で解消)): 更新(PUT)で `api` が保存済み設定を読んで `connector_type` を得ること(4.4.3)、`source_id` と `job_id` の検証(3.2)、400 の `details` の細部と複数違反の順序(3.2・3.3)、`config_invalid` の `message` の整形(3.3)、取り消しの 202 が 409 に変わりうること(4.2)、ロック解放の判定と形式不正な記録の扱い(4.3)、形式不正な設定記録の扱いとジョブ ID の衝突(4.1・4.4)、`/healthz` の実装済みの応答形とアクセスログ(3.6・4.7)、`ttl` などの int64 範囲を検証しないこと(4.4.1)、リクエスト本文の大きさの上限(この時点では設けていなかった。追補で 10 MiB に決まった。3.2)。
  - 変更した節: 冒頭、0章(区分の凡例)、1章(確認状況の表記)、3.1・3.2・3.3・3.6(新設)、4.1〜4.4、4.7、5.1〜5.4、5.7。他の仕様は変えていない。関連文書の参照を architecture v0.4、module-structure v0.5、decisions v0.4、connector-interface v0.3、connector-file-system v0.3、connector-web v0.3 に更新した(connector-web v0.3 は承認の反映と参照先の更新だけ)。
  - 新規 ID: CAPI-P-20〜28、CAPI-U-11・12。更新: CAPI-K-5(注記)、CAPI-U-1・3・4・8(一部解消)。他の ID は変更していない。
  - **追補(2026-11-16。出典: ユーザーの回答。作業記録 0024)**: 0023 の確認への回答で、承認の範囲の解釈は「上の解釈でよい」とされた。(1) **CAPI-U-11 は解消**(「int64 範囲外になるケースは考えなくてよい」。検証を足さず、現状のまま。4.4.1)。(2) **CAPI-U-12 は解消**(「一旦 10M にしておこう」。リクエスト本文の上限は 10 MiB = 10,485,760 バイト。仮値。3.2・CAPI-P-29)。実装(`api/request_body.py`)に反映した。(3) CA-U-20(architecture)の解消は architecture v0.4 の追補のとおり。いずれもユーザーの個別判断で、確定(`-K-`)ではない。新規 ID: CAPI-P-29。CAPI-P-28 の (a) は CAPI-P-29 に置き換わった。
  - **追補(2026-11-16。出典: ユーザーの回答。作業記録 0025)**: 未決の対話でのユーザーの回答を反映した(「案どおり承認」「ユーザー回答 2026-11-16」と書く。確定(`-K-`)への付け替えではない。版は上げず、その場で更新した)。(1) **設定項目 `schedule_interval_seconds` を廃止し、`schedule_cron`(cron 式の文字列。null は手動のみ)に置き換えた**(architecture CA-U-8 の解消。4.4.1 の項目表・検証・`reason`・例・内容の比較・変更の反映、5.3、5.4)。ユーザー回答の範囲は、cron 式、標準の 5 項目(分 時 日 月 曜日。秒なし)、タイムゾーンは Crawler の環境変数 1 つ(API の項目ではない)、項目名 `schedule_cron`、Crawler が止まっていた間に過ぎた時刻は起動しない。`@daily` などの別名を受け付けないこと、空白 1 つ区切り・前後空白なし・512 文字以内の絞り込みなど、検証の細部は提案(ユーザー未確認。新規 CAPI-P-30)。CAPI-U-3 のうち `schedule_interval_seconds` の下限・上限は、cron 式に置き換わったので該当なし。(2) **解消**: CAPI-U-2(設定の取得・一覧は Admin API が `loreley-sources` を直接読む。Crawler に読み取り API は足さない)、CAPI-U-7 の残り(ロック解放の保護は現状の実装を承認)、CAPI-U-8 の残り(`external_id` に影響する設定を変えても、移行処理・警告なし)、CAPI-U-4 の残り(表示名の項目は持たせない。管理画面は `source_id` を表示)。(3) なお未決: CAPI-U-1、CAPI-U-3 の残り(`ratio_threshold` の入力単位・Admin 側の既定値)、CAPI-U-5・6(Admin API・Web の設計時)、CAPI-U-10(実測後)。
- v0.3 の改訂(ユーザー回答 2026-11-13。出典は `agent_tasks/20261113_implement_crawler/0003-plan-approval-and-healthz-update.md`(以下「0003」)の §1): 完了条件 9「起動確認」の方法についての質問に対し、ユーザーが「`/healthz` を追加する」と回答した(2026-11-13)。ヘルスチェックの要否(CAPI-U-9、module-structure の CM-U-5)の解消はこれによる。**Crawler にヘルスチェック用の API を置く**ことを確定した(CAPI-U-9 の解消。CAPI-K-9)。確定は「置く」ことだけ。`GET /healthz` というパス・メソッド、応答の形、動作、Admin API の契約外の運用上の API とする位置づけは、crawler-module-structure の CM-U-5 にあった案(`api` が担当機能を呼ばずに受付開始後に 200 を返す。Indexer と同趣旨)を出発点にした案のまま(CAPI-P-19)。
  - 変更した節: 1章(「本書に置かないもの」の記述)、0章(対象)、3.1(起動前の見え方)、4.7(新設)、5.1(確認した事実)、5.2(CAPI-K-9)、5.3(CAPI-P-19)、5.4(CAPI-U-9 を解消)。他の仕様は変えていない。
  - 新規 ID: CAPI-K-9、CAPI-P-19。解消: CAPI-U-9。他の未決・案(CAPI-U-1〜8・10、CAPI-P-1〜18)は変更していない。関連文書の参照を architecture v0.3、decisions v0.3(v0.2 では decisions v0.1 を参照していた)に更新した。
- v0.2 の改訂: architecture v0.2(外部レビューの反映。ユーザーが確定したものだけを確定とした)への追従。
  - `connector_config` の確定時点を、architecture 4.5 の手順 6 の 1 回の読み取りに改めた(2.2、4.4.1、5.7。architecture CA-P-51)。
  - 確定(ユーザー回答 2026-11-13。作業記録 0010): データソース設定の「削除」はソース削除ジョブの起動で、設定だけを消す API は置かない(4.5。CAPI-K-8。architecture CA-K-22)。CAPI-P-11 は CAPI-K-8 に移した。CAPI-U-1 のうち「設定の削除」の解釈の確認は解消し、Admin API 設計の不在は未決のまま残した。
  - 新規 ID: CAPI-K-8。解消: CAPI-P-11(CAPI-K-8 へ移行)、CAPI-U-1 の一部。更新: CAPI-K-1、CAPI-U-1。関連文書に `crawler-design-decisions-v0.1.md` を追加。
  - 本書の応答には `settings_snapshot`・`warnings` の項目がないため(読み取りは Admin API が `loreley-jobs` を直接読む。2.3)、`settings_source_updated_at`(`settings_snapshot` の外の最上位項目。architecture 3.3.1)と 0 件警告(CA-P-52)に伴う変更はない。起動時の整合性検査(CA-P-55)は受付に影響せず、本書の対象外。

## 0. この文書について

- 対象: Admin API -> Crawler の呼び出し(1章の 6 つの API)。契約外の運用上の API(承認済みの案)として、ヘルスチェック用の API(`GET /healthz`。承認済みの案)も 4.7 に書く。
- 範囲外(参照のみ):
  - Crawler -> Indexer の呼び出し(architecture 7章)
  - ジョブの内部挙動(architecture 3〜9章)
  - `connector_config` の項目と検証の中身(各 Connector 文書)
  - Admin API -> Web UI の契約(Admin API 設計。未作成)
- 読み方: 1章で API の全体、2章で呼び出しの流れ、3章で共通事項、4章で各 API を同じ書式(概要 / エンドポイント / 呼び出し元 / リクエスト / レスポンス / エラー / 冪等性・注意事項 / 確認状況)で読む。5章に確認状況と未決をまとめた。

区分の凡例(Indexer 設計書に合わせる):

| 区分 | 意味 |
| --- | --- |
| 確定 | ユーザーが確定した事項(出典を書く) |
| 案 | ユーザーが承認していない提案。確定(`-K-`)にしない。承認(2026-11-16)を受けた案は、次の行の「承認済みの案」 |
| 承認済みの案 | 案(`CAPI-P-1`〜`19`)のうち、ユーザー承認(2026-11-16。承認時点の現行版 v0.3 の設計書の承認)を受けたもの。設計として承認済みであり、変更にはユーザー判断が要る。ID は `-P-` のまま。**本文中で「案」と書いた CAPI-P-1〜19 の事項は、承認済みの案と読む**(確定(`-K-`)ではない) |
| 実装で決めた内容 | 実装タスク(`20261113_implement_crawler`)で決めた内容を、ユーザー指示(2026-11-16)で反映したもの(`CAPI-P-20`〜`28`)。承認時点の設計書には無かった内容で、ユーザーの確定ではない。実装(`apps/crawler/`)が正本で、変更するときは設計書の改版が先 |
| 案(実装で決めた内容。v0.5) | v0.5 で追加した `CAPI-P-31`(説明 `description` の追加。architecture の `CA-P-78`、module-structure の `CM-P-39` も同じ)。ユーザー回答 2026-12-02(任意・1,000 文字・改行可・前後空白除去・空は null)の範囲外の細部を、実装タスク(`20261202_add_datasource_description`)で決めたもの。ユーザーの確定でも、承認済みの案でもない。ユーザー回答の部分は「ユーザー回答 2026-12-02」と書き、`-K-` には付け替えない |
| 提案(ユーザー未確認) | 追補(2026-11-16)で追加した `CAPI-P-30`(architecture の `CA-P-77`、module-structure の `CM-P-38` も同じ)。ユーザーの回答を受けて、メインが整理した細部と、実装で決めた細部。ユーザーは確認していない。承認済みの案でも、確定でもない |
| 未決 | 決めていない |
| 推測 | 根拠が弱い想定。推測と注記した事項 |
| 導出 | 他の仕様から導いた事項(明示された記述がなく、本書で導いた事項) |

ID 体系: 本書の確定・案(承認済みの案、実装で決めた内容を含む)・未決は `CAPI-K-n` / `CAPI-P-n` / `CAPI-U-n`。既存設計との不整合は `I-n`(本書の予約範囲は I-20〜I-29。I-1〜I-7 は architecture 13.5、I-10・I-11 は interface 11.5 を参照するだけで、本書では定義しない)。`CA-*` は architecture、`CI-*` は interface のもの。

関連文書:

| 文書 | 内容 | 本書との関係 |
| --- | --- | --- |
| `crawler/crawler-architecture-v0.7.md`(以下 architecture) | ジョブ状態、受付の手順、ロック・リース、`loreley-sources`・`loreley-jobs` のデータモデル、ソース削除ジョブ | 正本。本書は再掲せず、章を参照する |
| `crawler/crawler-design-decisions-v0.6.md`(以下 decisions) | 実装着手のための短い決定事項(採用方針、ユーザー確定事項、実装を妨げる未決、実装者が決めてよい事項) | 要約。本書・architecture が正本で、食い違えば本書・architecture を正とする |
| `crawler/crawler-module-structure-v0.8.md`(以下 module-structure) | `api` モジュールの責務と依存の規則(`api` が担当機能を呼ぶ経路、環境変数、起動順・停止順を含む) | 実装の構成。本書は HTTP の契約だけを書き、モジュール構成は再掲しない |
| `crawler/connector/connector-interface-v0.4.md`(以下 interface) | `connector_type`・`connector_config` の責務境界(8章)、`validate_config`(3.2)、エラー分類 | 同上 |
| `crawler/connector/connector-file-system-v0.4.md`、`connector-web-v0.4.md` | `connector_config` の項目と検証 | 本書は中身を見ない(不透明) |
| `indexer/indexer-api-v0.11.md`(以下 indexer-api) | Crawler -> Indexer の契約(v0.7 で新版に更新。3.4 は変わっていない) | 範囲外。エラー応答の書き方(3.4)だけ参考にした |
| `api/admin/admin-api-v0.7.md` | Admin API(Crawler を呼ぶ側。`connector_type: "web"` の追従) | 本書の呼び出し元。本書の契約は変えていない |

決定事項の出典として、SD v0.8(14.2、14.4、14.7)と PD v0.19(4.6、4.7、5.2)を参照した。SD v0.8 は廃止予定のため、本書は自文書で完結させ、SD への参照は出典の注記にとどめる。

---

## 1. API 一覧

| API | メソッド + パス(承認済みの案) | 呼び出し元 | 用途 | 冪等性 | 確認状況 | 詳細 |
| --- | --- | --- | --- | --- | --- | --- |
| クロール起動 | `POST /sources/{source_id}/crawl-jobs` | Admin API | 手動でクロールジョブを起動する。`force_delete`・`rewrite_mode` を指定できる | 冪等でない。重複起動はロックで拒否される(409 `lock_held`)。応答が失われた後の再送も同じ 409 になり、受付済みのジョブを確認できる | 操作は確定(Q1)、パス・入出力は承認済みの案 | 4.1 |
| 取り消し | `POST /jobs/{job_id}/cancel` | Admin API | `crawl` ジョブを取り消す | 冪等(重複しても 1 回と同じ。終了済みは 409 でジョブの状態を返す) | 同上 | 4.2 |
| ロック解放 | `DELETE /sources/{source_id}/lock` | Admin API | 実行中でないロック(リース切れ・孤児ロック)を解放する | 冪等(ロックがなければ何もせず 200) | 同上 | 4.3 |
| 設定の登録 | `POST /sources` | Admin API | データソース設定を新規登録する | 冪等(同じ内容の再送は 200。内容が異なれば 409) | 同上 | 4.4 |
| 設定の更新 | `PUT /sources/{source_id}` | Admin API | データソース設定を置き換える | 冪等(同じ内容は書き込まず 200) | 同上 | 4.4 |
| ソース削除ジョブ起動 | `POST /sources/{source_id}/delete-jobs` | Admin API | データソースの削除(全文書・記録・設定の削除)をジョブとして起動する | 冪等でない(クロール起動と同じ) | 同上 | 4.6 |

本書に置かないもの:

- **設定レコードだけを削除する API**: 置かない。データソースの削除はソース削除ジョブ起動(4.6)で行う(確定。4.5。CAPI-K-8)。
- **読み取り API**: ジョブ状態・登録結果・確認結果の区分・削除結果は Admin API が `loreley-jobs`・`loreley-deletions` を読み取りのみで直接読むため、置かない(2.3)。データソース設定の取得・一覧も、Admin API が `loreley-sources` を直接読むため置かない(ユーザー回答 2026-11-16。CAPI-U-2 を解消)。
- **定期起動**: Scheduler が Crawler 内部で行い、API ではない(architecture 4.3)。
- **メンテナンスフラグの操作**: 置かない(Q1 の範囲外。architecture 7.9)。
- **ヘルスチェック用の API**: 置く(確定。CAPI-K-9)。`GET /healthz` というパス・メソッドと、Admin API の契約外の運用上の API として上の 6 つの API に数えない位置づけは承認済みの案(CAPI-P-19)。実装済みの応答形は 4.7(CAPI-P-27)。

---

## 2. 概要

### 2.1 呼び出しの流れ

```text
Admin View -> Admin API --HTTP(本書の API)--> Crawler
                 |                              受付(同期): 検査 -> ロック取得 -> ジョブ `queued` を保存 -> 応答
                 |                              Job Runner(非同期、直列): ジョブを実行(architecture 4.5)
                 +-- 読み取りのみ --> loreley-jobs / loreley-deletions(ジョブ状態・登録結果・削除結果)
```

- Admin API は、起動などの「操作」だけを Crawler に中継する。状態の表示は Admin API が自分で読む(2.3)。
- 起動系 API(4.1、4.6)の受付は同期で、成功すれば `queued` のジョブを保存して `job_id` を返す。実行は応答の後に非同期で進む。

### 2.2 同期・非同期の別

| API | 応答の時点で済んでいること | 応答の後に進むこと |
| --- | --- | --- |
| クロール起動 | 検査、ロック取得、ジョブ(`queued`)の保存 | ジョブの実行(architecture 4.5) |
| ソース削除ジョブ起動 | 同上 | ソース削除の手順(architecture 8.1。実行開始時に `status=deleting`) |
| 取り消し | `queued` のジョブ: 取り消し完了(200)。`running` のジョブ: 要求の受付のみ(202) | Job Runner が次の確認点で止め、`cancelled` にする(architecture 4.6、4.7) |
| ロック解放 | ロック文書の削除、`running` のジョブの `failed` 化 | なし |
| 設定の登録・更新 | `loreley-sources` への保存 | なし(反映の境界は、ジョブが `loreley-sources` を読む時点(手順 6。`queued` -> `running` の遷移の直後)。それより前の更新は反映され、後の更新は反映されない。`connector_config` も同じ読み取りで確定する。4.4.1) |

### 2.3 状態の読み取り API を置かない理由

- `loreley-jobs` に書くのは Crawler だけで、Admin API は読み取りのみで直接読む(確定。CAPI-K-5)。ジョブの状態・登録結果・確認結果の区分・削除結果の表示は、この直接読み取りで足りる(architecture 2.1、2.2。CAPI-P-16)。
- 本書の応答にジョブの情報を載せるのは、受付直後に `job_id` と受付結果を知るための最小限の項目と、拒否時の既存ジョブの情報(4.1 の `details.existing_job`)だけ。
- Crawler に届かないときも、ジョブ状態と削除結果の表示は読み取りで続けられる(推測。architecture 9)。

---

## 3. 共通事項

### 3.1 通信方式と公開範囲

- Admin API(別コンテナ `api`)から Crawler(別コンテナ `crawler`)への HTTP。リクエスト・レスポンスは UTF-8 の JSON(`Content-Type: application/json`)。メッセージブローカーは使わない(architecture CA-K-1)。呼び出しは同期。
- 内部ネットワークだけで通信し、ホストに公開しない。Web UI や外部のクライアントから直接呼ばない(案。CAPI-P-1。architecture 10 の方針に合わせる)。
- **認証はない(MVP。確定。CAPI-K-7)**。到達できる呼び出し元は、ソース削除ジョブ(4.6)で任意のデータソースの全文書を消せ、ロック解放(4.3)や取り消し(4.2)もできる。公開しないことが唯一の防御になる(Indexer API と同じ前提。indexer-api 3.1)。
- ベース URL・ポートは本書では決めない(デプロイ設定。architecture 10)。実装の既定の待ち受けは `127.0.0.1:8001`(コンテナでは `0.0.0.0`)で、仮値・設定可能。値の正本は architecture 11章と `apps/crawler/README.md`。
- Crawler は、起動時の回復(architecture 5.8)が終わるまで受付を始めない(architecture 10、CA-P-40)。Admin API からは接続エラーに見える。Admin API の扱いは Admin API 設計(CAPI-U-1)。ヘルスチェック用の API(4.7。承認済みの案)も、受付を始めるまでは同じく接続できない。

### 3.2 ID と入力の検証

- **`source_id`**(パスと本文): 空でない、制御文字を含まない、UTF-8 で 256 バイト以内(確定。CAPI-K-6)。加えて、文字種を「半角英数字で始まり、半角英数字・`.`・`_`・`-` だけ」とする(承認済みの案。CAPI-P-15。architecture CA-U-15 への対応。ユーザー承認 2026-11-16 で案どおり承認)。理由: `source_id` は URL のパス(`/sources/{source_id}/...`。Indexer への呼び出しを含む)と、`lock-{source_id}` などの記録の ID に使われるため、`/`・`%`・`?`・`#`・`..` などを入れさせない(導出)。違反は 400 `invalid_request`(ただし `/` を含む値は、実装ではルーティングの段階で 404 `not_found` になる。3.3 の「パスの扱い」)。`source_id` は大文字と小文字を区別する(OpenSearch の ID が区別するため。導出)。
- **`job_id`**(パス): 256 バイト以内・制御文字なしの検証(CA-K-13 と同じ規則。違反は 400 `invalid_request`)の後、`loreley-jobs` の `record_type=job` の記録だけをジョブとみなす(案。CAPI-P-18)。`loreley-jobs` にはジョブのほかにロック(`lock-*`)・スキップ記録・原本サイズ超過記録・メンテナンスフラグが同居するので、それらの ID は 404 `job_not_found` とする。architecture 3.3 も同じ扱いを定めている。
- **JSON は厳密(strict)に扱う**(案。CAPI-P-14)。数値・真偽値を文字列などから変換しない(例: `force_delete` が `"true"`、`ttl` が小数は 400)。Crawler はこれらの値を、そのまま Indexer に厳密な型で送るため(architecture 7.4)。`NaN`・`Infinity` など JSON にない定数は 400。
- **未知の項目は 400**(案。CAPI-P-14)。Admin API の項目名の取りこぼしや綴りの誤りを検出するため。indexer-api 3.3 は未知の項目を無視するので、逆の方針になる(本 API は、Admin API との契約違反を早く見つける側に倒した。導出)。読み取り専用の項目(4.4 の表)を含めた場合も 400。`connector_config` の中身は Connector が検証する(4.4)。
- 400 のエラー本文には、入力の値を含めない(認証情報の参照名などが漏れないように。導出)。ただし、未知の項目の**名前**は `details.errors[].field` に載せる(整形して。3.3 の「`details.errors` の細部」)。値は載せない。
- **実装で決めた内容: 検証の対象と順序**(CAPI-P-21。実装タスクで決めた内容で、ユーザーの確定ではない):
  - `source_id` の規則(上の `source_id` の項)は、パスに `source_id` を持つ 4 つの API(クロール起動、ソース削除ジョブ起動、ロック解放、設定の更新)と、登録の本文の `source_id` に、同じ検証関数で適用する。パスの違反は `details.errors=[{field: "source_id", reason: "format"}]`。登録の本文の `source_id` が文字列でなければ `type`、規則違反は `format`。長さの上限は 256 文字(文字種が ASCII のため、文字数と UTF-8 のバイト数は一致する)。
  - `job_id`(パス)の違反(空、256 バイト超、制御文字、孤立サロゲート)は `details.errors=[{field: "job_id", reason: "format"}]`。
  - 処理の順は、パスの検証 -> 本文の検証 -> 担当機能の呼び出し(更新はさらに 4.4.3 の手順)。形式の違反は、設定の有無・ロック・メンテナンスの判定より先に 400 になる。
  - 本文を読むのはクロール起動・設定の登録・設定の更新だけ。取り消し・ロック解放・ソース削除ジョブ起動は本文を読まず、あっても無視する。`Content-Type` は検査しない。
- **本文の大きさの上限は 10 MiB(10,485,760 バイト。仮値)**(承認済みの案。CAPI-P-29。ユーザー指示 2026-11-16「一旦 10M にしておこう」。CAPI-U-12 を解消。「10M」は 10 MiB であることをユーザーが確認した 2026-11-16)。本文を読む API(クロール起動・設定の登録・設定の更新)に適用する。`Content-Length` を先に見て読む前に拒否し、チャンク転送などで `Content-Length` がないときは、読んだ量が上限を超えた時点で止める。`Content-Length` が数字でないときも同じ扱い。**超過は 413 ではなく、JSON として読めない本文と同じ 400 `invalid_request`(`details` なし)**(Indexer API の本文の上限の扱いと同じ。indexer-api 4.2)。値は設定にせず固定の定数とする(変えるときは設計書の改版が先)。

### 3.3 エラー応答の形

Indexer API(indexer-api 3.4)と同じ形にそろえ、`details` を加える(案。CAPI-P-13)。

```json
{
  "error": {
    "code": "lock_held",
    "message": "the source is locked by another job",
    "retryable": false,
    "details": { }
  }
}
```

- Crawler 自身のエラーの `message` は固定文で、文書の本文・認証情報を含めない。`config_invalid`(4.4)だけは、Connector の説明文を入れる(interface 6.1、CI-P-17)。`validate_config` は I/O をしない(interface 8章)ため、MVP の FS Connector の説明文は固定文で、項目名(配列は添字)と違反の種類だけを入れ、入力値・errno・パスは入れない(connector-file-system v0.3 の 2.2、CFS-P-28)。interface 6.1 の一般則では、Connector の説明文は errno 名・切り詰めた相対パスを含みうる。v0.3 は「そのまま」としていたが、実装は安全網として、孤立サロゲートの置換、制御文字のエスケープ、512 文字以内への切り詰めを通して返す(CAPI-P-23。実装タスクで決めた内容。architecture 11章の `failure_detail` の長さと同じ)。
- `retryable` は、503 `unavailable` だけ `true`。
- `details` は任意。`invalid_request` では `errors`(`field`・`reason` の配列)、拒否では `existing_job`(4.1)などを入れる。
- `reason` の値(案):

  | `reason` | 意味 |
  | --- | --- |
  | `required` | 必須の項目がない |
  | `type` | 型が違う(厳密な型。3.2)。`NaN` などの JSON にない定数、有限でない数値を含む。本文が JSON のオブジェクトでない場合は `field=body`(CAPI-P-22) |
  | `format` | 形式の違反(`source_id` の文字種・長さ・制御文字、`job_id` の形式、`schedule_cron` が 5 項目の cron 式でない(CAPI-P-30。提案)、`connector_config` の中の孤立サロゲート、`description` の孤立サロゲート(CAPI-P-31)など) |
  | `read_only` | 変更できない項目を含めた(`status`・`updated_at`、更新での `source_id`・`connector_type`) |
  | `unknown_field` | 定義にない項目を含めた |
  | `unsupported` | 登録されていない `connector_type` |

**`details.errors` の細部**(実装で決めた内容。CAPI-P-22。実装タスクで決めた内容で、ユーザーの確定ではない):

| 入力の状態 | 応答 |
| --- | --- |
| 本文が JSON として読めない(UTF-8 でない、構文の誤り、入れ子が深すぎる)、または本文が上限(10 MiB。3.2)を超える、`Content-Length` が不正 | 400 `invalid_request`。`details` は付けない |
| JSON だがオブジェクトでない | `errors=[{field: "body", reason: "type"}]`(`body` は項目名ではなく本文全体を指す) |
| `NaN`・`Infinity`・`1e999` など有限でない数値 | その項目の `type`。`connector_config` の中にあれば `field=connector_config`、`reason=type` |
| `connector_config` の中の孤立サロゲート | `field=connector_config`、`reason=format`(UTF-8 にできず保存で失敗するため、先に 400 にする) |
| 未知の項目 | `field` に項目名を載せ、`reason=unknown_field`。項目名は入力なので、孤立サロゲートの置換、制御文字のエスケープ、100 文字への切り詰めを通す |

- 違反が複数あるときは全部返す。順序は、必須の欠落(項目の定義順)、読み取り専用・未知の項目(本文の順)、値の違反(`source_id`、`connector_type`、`connector_config`、`ttl`、`ratio_threshold`、`min_delete_count`、`schedule_cron`、`description` の順)、`connector_config` の中身の違反。

全 API に共通のエラー:

| HTTP | `code`(案) | 意味 |
| --- | --- | --- |
| 400 | `invalid_request` | 形式不正(3.2)。JSON として不正な本文を含む |
| 404 | `not_found` | 未定義のパス(indexer-api 3.4 の `not_found` に倣う) |
| 405 | `method_not_allowed` | 未定義のメソッド(同上) |
| 404・405 以外 | `http_error` | 上記以外の HTTP 例外(同上。HTTP ステータスはそのまま) |
| 500 | `internal_error` | Crawler の想定外の異常(Connector の `connector_internal_error` を含む)。`retryable=false` |
| 503 | `unavailable` | Store 層(OpenSearch)の読み書きがリトライしても失敗した(architecture 9)。`retryable=true` |

- **例外と応答の対応**(実装で決めた内容。CAPI-P-23): 503 は Store 層の全体の異常(リトライを尽くしたもの。版条件の競合が解けない、ジョブ ID の衝突を含む。4.1・4.3・4.4)。500 は、Store 層の想定外の応答(形式不正で保てない記録を含む)、想定外の例外、`connector_internal_error`。500 の `message` は固定文で、リクエストの値・例外のメッセージを含めない。`ValueError` は 400 にしない(不具合を隠さないため 500)。HTTP のメソッドが違うときの 405 に `Allow` ヘッダは付けない(契約外)。6 つの API と `/healthz` 以外のパス(OpenAPI のドキュメントのパスを含む)は公開しないので、404 `not_found`。
- **パスの扱い**(実装の挙動。CAPI-P-23。実装タスクの TestClient での実測(`follow_redirects=False`)による。契約外の挙動で、実 uvicorn 上と Admin API からの実際のエンコードは未確認): (a) 末尾にスラッシュを付けたパス(`/healthz/`、`/sources/` など)は 404 でなく 307 リダイレクトになる(`Location` は末尾スラッシュなしのパス。Starlette の `redirect_slashes`)。応答は契約のエラー形式ではない。(b) `source_id`・`job_id` に `%2F` を入れたパスは、ルーティングの段階で 404 `not_found` になり、400 `invalid_request` にならない。(c) `%3F`・`%25`・`%2e%2e` を入れたパスは 400 `invalid_request`。したがって `source_id` の規則違反は 400 と 404 の両方になりうる。Admin API は 404 と 400 の両方を扱うこと。

- 起動系の受付の途中(ロック取得の後、ジョブ保存の前)で 503 になると、ジョブのないロック(孤児ロック)が残りうる(architecture 4.3 の手順 5)。孤児ロックは Crawler の起動時の回復(architecture 5.8)か、ロック解放(4.3)で消す(ロック解放は、取得から直近の間は 409 `lock_in_use` で拒否する。4.3)。

### 3.4 冪等性・再送

- Admin API は、応答が失われたときに再送しうる。各 API の再送時の結果は 1 章の表と 4章に書いた。
- 起動系(4.1、4.6)は冪等でないが、ロックがあるので二重には起動しない。再送が 409 `lock_held` になった場合、`details.existing_job`(4.1 の表の項目)で受付済みのジョブを確認できる。それを成功とみなすかは Admin API の扱い(CAPI-U-5)。
- **応答が失われる場合の実測(v0.6。1 台の開発用 Mac での測定。通常時の桁の確認)**: Admin API は Crawler の応答を 60 秒待つ(接続は 3 秒)。(a) Crawler が応答しない(コンテナを一時停止した)ときは、Admin API が結果不明の 504 `crawler_response_lost`(`outcome_unknown=true`)を **60.006 秒**で返した。Crawler を戻すと、その要請は処理されてジョブが作られていた(結果不明の 504 は実際には成功だった)。(b) OpenSearch が 60 秒停滞したときも、Admin API は 504 を **59.954 秒**で返し、Crawler の受付はその直後(**60.338 秒**)に成功した。いずれも設計どおり(結果不明として扱い、確認してから再送する)。受付に全体の期限を設けて、この 504 を 503 に変える対応は別 Issue #70。

### 3.5 時刻

- 応答の時刻(`queued_at`、`updated_at`、`lease_expires_at`)は UTC の ISO 8601・ミリ秒精度(例 `2026-11-13T01:02:03.456Z`)(architecture 2.5。CA-P-38)。リクエストに時刻はない。

### 3.6 アクセスログ(実装で決めた内容)

CAPI-P-27。実装タスクで決めた内容で、ユーザーの確定ではない。

- 出すのは**メソッド・ルートのテンプレート・ステータス・所要時間(ミリ秒)だけ**。ルートのテンプレートは `/sources/{source_id}/lock` のような定義上のパスで、ID を含む実際のパス・クエリ・本文・ヘッダは出さない(ログへの流出を防ぐため)。どのルートにも当たらなかったリクエストは、パスの代わりに `-` を出す。
- 水準は INFO。ただし `GET /healthz` は DEBUG(ヘルスチェックは間隔ごとに来るので、INFO では運用のログがヘルスチェックで埋まるため)。
- 想定外の例外は 500 `internal_error` にして再送出せず、ログには例外のクラス名・理由名(Store 層の異常の場合)・送出元の位置(ファイル:行・関数名)だけを出す。メッセージと入力値は出さない。
- Web サーバ(uvicorn)自身のアクセスログは使わない。

---

## 4. API リファレンス

### 4.1 クロール起動

**概要**: 手動でクロールジョブ(`job_type=crawl`、`trigger=manual`)を起動する。受付は同期で、architecture 4.3 の手順 1〜5 を行い、`job_id` を返す。実行(architecture 4.5)は非同期。受付の手順と実行の流れは architecture が正本で、本節は入出力と拒否だけを書く。

**エンドポイント**: `POST /sources/{source_id}/crawl-jobs`(案)

**呼び出し元**: Admin API(管理者の手動実行)

**リクエスト**(ボディは任意。省略は `{}` と同じ):

| 名前 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| `source_id`(パス) | string | ○ | データソース ID(3.2) |
| `force_delete` | boolean | 任意(既定 `false`) | 強制削除モード。指定できるのは手動実行のこの API だけ(確定。CAPI-K-2)。定期起動は常に `false`。ジョブに記録される(architecture 4.4)。厳密な真偽値 |
| `rewrite_mode` | boolean | 任意(既定 `false`) | 再書き込みモード。`force_delete` と同じく手動実行だけで指定でき、定期起動は常に `false`(案。CAPI-P-3。architecture 4.4)。`true` で運用する前の準備(要約生成の停止など)は Indexer の運用手順で、本書は定めない(architecture 4.4) |

```json
{ "force_delete": false, "rewrite_mode": false }
```

**レスポンス**(202。ジョブを `queued` で受け付けた):

| 名前 | 型 | 説明 |
| --- | --- | --- |
| `job_id` | string | ジョブ ID。Indexer の `crawl_id` と同値(architecture CA-P-1) |
| `job_type` | string | `crawl` |
| `source_id` | string | データソース ID |
| `status` | string | `queued` |
| `trigger` | string | `manual` |
| `force_delete`、`rewrite_mode` | boolean | ジョブに記録した値 |
| `queued_at` | datetime | 受付の日時 |

```json
{
  "job_id": "job-20261113T010203Z-3fa9c2d1",
  "job_type": "crawl",
  "source_id": "docs-share",
  "status": "queued",
  "trigger": "manual",
  "force_delete": false,
  "rewrite_mode": false,
  "queued_at": "2026-11-13T01:02:03.456Z"
}
```

(`job_id` の形式は architecture 3.3 の案。例の値は説明用。)

**エラー**(共通のエラーは 3.3):

| HTTP | `code`(案) | 条件 |
| --- | --- | --- |
| 404 | `source_config_not_found` | `loreley-sources` に設定がない(architecture 4.3 の手順 1) |
| 409 | `source_deleting` | ソース削除中のため新しいクロールを起動しない(確定の要件。CAPI-K-4)。その判定を設定の `status=deleting` で行うことは承認済みの案(architecture CA-U-2。承認 2026-11-16)。手順 4 の再確認でソース削除が入っていた場合を含む(architecture 4.3 の手順 4) |
| 409 | `maintenance_enabled` | メンテナンスフラグが立っている(architecture 7.9。`enabled` が真偽値の `false` と明示されていなければ「立っている」) |
| 409 | `lock_held` | そのソースのロック文書がすでにある(実行中・実行待ちのジョブ、またはリース切れ・孤児ロック) |

**`lock_held` の `details.existing_job`**(案。architecture 4.3 の「既存ジョブの状態を応答に含める」に対応):

| 名前 | 型 | 説明 |
| --- | --- | --- |
| `job_id` | string | ロック文書が指すジョブの ID |
| `job_type` | string または null | `crawl` / `source_delete`。ジョブ記録がない(孤児ロック)とき、または値が読めない(形式不正)ときは null(CAPI-P-26) |
| `status` | string または null | ジョブ記録の状態。ジョブ記録がない、または値が読めないときは null |
| `trigger` | string または null | `manual` / `schedule`。ジョブ記録がない、または値が読めないときは null |
| `lease_expires_at` | datetime または null | ロック文書のリース期限。`queued` のジョブのロックは null(architecture 5.1)。ロック文書に値がない(キーがない、または null)ときは null。値があるのに日時として読めないときだけ、期限切れとみなす代わりの値 `0001-01-01T00:00:00.000Z` を返す(CAPI-P-26) |

`queued_at`・`force_delete`・`rewrite_mode` などの詳細は載せない。必要なら Admin API が `loreley-jobs` を直接読む(2.3)。

**冪等性・注意事項**:

- 拒否の判定順は architecture 4.3 の手順どおり(設定 -> メンテナンスフラグ -> ロック -> 再確認)。複数に当たるときは先に判定したエラーを返す。
- 重複起動(`lock_held`)で受け取った `force_delete`・`rewrite_mode` の指定は、既存のジョブに反映されない(architecture 4.4)。指定が無視されたことの通知は Admin API の領域(CAPI-U-5)。
- 設定の値(`ttl` など)が欠けている・型が合わない場合は、受付では検査せず、実行開始時にジョブが `failed`(`config_invalid`)になる(architecture 3.2)。4.4 の登録・更新で検査するため、通常は起きない。
- **実装で決めた内容: 形式不正な設定記録の扱い**(CAPI-P-26。実装タスクで決めた内容で、ユーザーの確定ではない): 受付は設定の `status` だけを見て、他の項目の形式は見ない。`status` が `deleting` と読めれば、他の項目が形式不正でも 409 `source_deleting`。`status` が読めない形式不正でも、削除中とは判断できないので**受け付け**、実行開始時に `failed`(`config_invalid`)になる(開始通知の前なので安全)。ソース削除ジョブ起動(4.6)は、設定があれば形式不正でも受け付ける。
- **実装で決めた内容: ジョブ ID の衝突**(CAPI-P-26): 受付が作ったジョブ ID が既存のジョブと衝突したとき(乱数の衝突。ほぼ起きない)は、取得したロックを巻き戻したうえで 503 `unavailable`(`retryable=true`)を返す。再送すれば新しい ID で受け付けられる。ロックが指す ID が衝突した ID のため、その場で作り直さない。
- 受付の拒否を 409 の 3 種類に分けたのは、Admin API が原因ごとに表示を変えられるようにするため(案。CAPI-P-4)。メンテナンス中を 503 にする案もあるが、503 は Store 層の障害(`unavailable`)と区別しにくいため採らない。

**確認状況**: 操作の存在と `force_delete` の手動限定は確定(Q1。CA-K-17)。「削除中のデータソースに新しいクロールを起動しない」は確定(architecture CA-K-11 の要件(4))で、`status=deleting` で判定することは承認済みの案(architecture CA-U-2)。受付の手順は architecture 4.3 の承認済みの案。パス、ボディ、ジョブの項目、202、エラーコード名、409 の分割、`details.existing_job`、`rewrite_mode` の手動限定は承認済みの案(CAPI-P-2〜4)。形式不正な設定記録・ジョブ ID の衝突・`existing_job` の読めない値は実装で決めた内容(CAPI-P-26)。

### 4.2 取り消し

**概要**: `crawl` ジョブを取り消す。対象は `crawl` ジョブだけで、`source_delete` ジョブは取り消せず、再実行で復旧する(案。architecture 4.7、CA-P-33)。状態別の扱いは architecture 4.7 が正本で、本節は受付と応答だけを書く。

**エンドポイント**: `POST /jobs/{job_id}/cancel`(案)

**呼び出し元**: Admin API(管理者の操作)

**リクエスト**: パスの `job_id` だけ。ボディは不要。

**レスポンス**:

| HTTP | 本文 | 意味 |
| --- | --- | --- |
| 200 | `{ "job_id": "...", "status": "cancelled" }` | `queued` のジョブを取り消した(取り消し完了) |
| 202 | `{ "job_id": "...", "status": "running" }` | `running` のジョブへの取り消し要求の受付のみ(取り消しは完了していない)。最終状態はジョブ記録で確認する |

- **202 の意味**: 要求は Crawler の実行中に保持され、ジョブ実行が次の確認点(architecture 4.6)で `cancelled` にする(伝達方式は architecture 4.7。Crawler プロセス内のメモリ上のフラグ。CA-P-44)。リース切れの `running`(Crawler が止まっている場合など)では、確認点に達せず完了しないことがある。その場合は 4.3(ロック解放)を使う。

**エラー**(判定はこの順。上から最初に当たったものを返す):

| 順 | HTTP | `code`(案) | 条件 |
| --- | --- | --- | --- |
| 1 | 404 | `job_not_found` | その `job_id` のジョブがない(3.2。ジョブ以外の記録の ID を含む) |
| 2 | 409 | `job_not_cancellable` | ジョブの種別が `source_delete`(状態を問わない。終了済みの `source_delete` もこれ) |
| 3 | 409 | `job_already_finished` | `crawl` ジョブがすでに終端状態(`succeeded` / `partially_succeeded` / `failed` / `cancelled`)。`details.status` に状態を入れる |

**冪等性・注意事項**:

- 取り消し要求が複数届いても、`running` のジョブには 202 を返すだけで結果は 1 回と同じ。すでに `cancelled` なら 409 `job_already_finished`(`details.status=cancelled`)で、Admin API は成功として扱える。
- `queued` の取り消しと実行開始が競合したときは、先に条件付き更新に勝った側が有効(architecture 4.7)。取り消しが負けたときは `running` として扱い、202 を返す。
- 202 は取り消しの受付だけを示す。受付の後にジョブが別の理由で `failed` などで終わることもある。
- **実装で決めた内容: `running` への要求の後の再確認**(CAPI-P-24。実装タスクで決めた内容で、ユーザーの確定ではない): `running` のジョブへの要求は、メモリ上に記録した後でジョブ記録を読み直す。ジョブがすでに終端になっていれば(確認点に達する前に終わった場合)、終端の後に誰も消さない要求を残さないため要求を消し、409 `job_already_finished`(`details.status` に終端の状態)を返す。したがって、`running` と見えたジョブへの要求が 202 でなく 409 になりうる。Admin API は、409 `job_already_finished` を成功として扱える(上の冪等性の記述と同じ)。
- **既知の限界**(CAPI-P-24): `queued` のジョブを `cancelled` にした後の、そのジョブのロックの削除が Store 層の異常で失敗すると、その呼び出しは 503 になる。再送は、ジョブがすでに `cancelled` のため 409 `job_already_finished` になる。残ったロック文書は終端のジョブの孤児ロックで、ロック解放(4.3)か Crawler の起動時の回復(architecture 5.8)が消す。
- **終了通知の送信を始めた後の取り消しは、Indexer の削除を止めない**(確定。architecture CA-K-9)。応答は同じ 202。送信を始めたかどうかは、ジョブ記録の `finish_notice.send_started_at` から読める(architecture 3.3.1)。Admin View でどう示すかは Admin API の領域(CAPI-U-6)。
- メンテナンスフラグは確認しない(architecture 7.9 の確認点に含まれないため。導出。CAPI-P-17)。

**確認状況**: 操作の存在は確定(Q1)。対象を `crawl` のみとすること、状態別の扱いは architecture の案。パス、200/202 の使い分け、判定順、エラーコード名は承認済みの案(CAPI-P-5)。要求の後の再確認と既知の限界は実装で決めた内容(CAPI-P-24)。

### 4.3 ロック解放

**概要**: 管理者が、実行中でないロックを解放する。ロックがあるとそのソースのクロール・ソース削除を起動できないため(4.1 の `lock_held`)、止まったジョブ(リース切れ)や孤児ロックの後始末に使う。解放の手順は architecture 5.4 が正本で、本節は対象と入出力を書く。

**エンドポイント**: `DELETE /sources/{source_id}/lock`(案)

**呼び出し元**: Admin API(管理者の操作)

**リクエスト**: パスの `source_id` だけ。ボディは不要。データソース設定が存在しなくてもよい(ソース削除ジョブが設定を削除した後、ロック文書だけが残った場合に解放できるようにする。architecture 8.3)。

**レスポンス**(200):

| 名前 | 型 | 説明 |
| --- | --- | --- |
| `source_id` | string | データソース ID |
| `released` | boolean | ロック文書を削除したら `true`。ロック文書がなければ `false`(何もしていない) |
| `failed_job_id` | string または null | `failed`(`lock_released`)にした `running` ジョブの ID。なければ null |

**解放できるロック**(architecture 5.4 に基づく。`queued` のロックと受付途中のロックを対象外とすることは architecture の承認済みの案。CA-P-47。受付途中とみなす直近の長さ(60 秒。仮値)と保護の方法(`acquired_at` が直近なら解放しない。受付との直列化はしない)は、ユーザー回答 2026-11-16 で現状の実装を承認した。CAPI-U-7 を解消):

| ロック文書の状態 | 結果 |
| --- | --- |
| ジョブ記録がなく、`acquired_at` が直近でない(孤児ロック)。`acquired_at` が欠落・形式不正なら直近でないとみなす。ロック文書の `job_id` が欠落・文字列でない場合も、ジョブ記録のない孤児ロックとして扱う(空の ID で Store 層に問い合わせない。CAPI-P-25) | 解放する |
| ジョブが終端状態(孤児ロック) | 解放する |
| ジョブが `running` で、`lease_expires_at` を過ぎている(リース切れ)。null・形式不正も期限切れとみなす(Indexer が null・形式不正を「所有していない」とするため。導出) | 解放し、ジョブを `failed`(`lock_released`)にする |
| ジョブが `running` で、リース期限内 | 解放しない。409 `lock_in_use`。`crawl` ジョブは取り消し(4.2)を使う。`source_delete` ジョブは待つ |
| ジョブが `queued`(`lease_expires_at` は null) | 解放しない。409 `lock_in_use`。`crawl` ジョブは取り消し(4.2)を使う(案。architecture 5.4、CA-P-47) |
| ジョブ記録はあるが、`status` が読めない(形式不正) | 解放しない。409 `lock_in_use`(`details.existing_job.status` は null)。実行中でないと判断できないため(安全側。CAPI-P-25)。解消手段は運用手順(`apps/crawler/README.md` の「形式不正な記録の解消」。CA-U-3 と同様)に書く |
| ジョブ記録がないが、ロック文書の `acquired_at` が直近(仮値。architecture 11章は 60 秒) | 解放しない。409 `lock_in_use`。受付の途中(ロック取得後・ジョブ保存前。architecture 4.3 の手順 3〜5)の可能性があるため(案。下記) |
| ロック文書がない | 何もしない。200(`released=false`) |

**エラー**:

| HTTP | `code`(案) | 条件 |
| --- | --- | --- |
| 409 | `lock_in_use` | 上表で解放しないロック。`details.existing_job`(4.1 と同じ形) |

**冪等性・注意事項**:

- **受付の途中との競合**: 受付はロック取得(手順 3)とジョブ保存(手順 5)の間に、ジョブ記録のないロックを一時的に作る。この間に解放を受けると、受付の途中のロックを孤児ロックと誤認して消しうる。防ぐために、ロック文書の `acquired_at`(`create` 時に設定しハートビートでは更新しない。architecture 5.1)が直近のものは解放しない(承認済みの案。architecture 5.4、CA-P-47)。直近の長さは仮値(architecture 11章は 60 秒)。`acquired_at` で守り、受付と解放を Crawler 内で直列に処理しないことは、ユーザー回答 2026-11-16 で現状の実装を承認した(CAPI-U-7 を解消)。リース切れの `running`(`source_delete` を含む)は解放して、ジョブを `failed` にする(上の表)。**猶予の 60 秒は、v0.6 で値を変えず暫定維持とした**(ユーザー承認 2026-12-05。Admin API の同名の設定と同じ値で、compose の共通変数から配る)。通常の受付(ロック取得からジョブ保存まで)は 30〜80 ms(実測から導いた概数。admin-api-architecture 5.9)で、猶予に十分収まる。OpenSearch が遅いと、受付の窓は、読み取りタイムアウト型の障害を仮定した計算値で約 216 秒(ロック作成の応答 30 秒 + 設定の読み直し 93 秒 + ジョブ作成 93 秒。保証された上限ではない)まで延びて猶予を超えうるが、**窓の途中でロックが孤児に見える挙動は、実機で再現できていない**(OpenSearch の停滞中は Admin API の読み取りも失敗して観察できなかった。実機未確認)。窓を猶予の内側に収める対応(受付の全体の期限)は別 Issue #70。
- 読んだ版を条件にロック文書を削除する。条件が外れたら読み直して判定し直す(architecture 5.5 と同じ)。繰り返しても競合が解けないときは 503。
- **実装で決めた内容: 解放の順序**(CAPI-P-25。実装タスクで決めた内容で、ユーザーの確定ではない): ロック文書の版条件つき削除が先、ジョブの `failed`(`lock_released`)が後。リースの更新が再開して版が進んでいれば、削除は条件が外れ、読み直して判定し直す(その結果が `lock_in_use` になり、生きているジョブを `failed` にしない)。ロックの削除の後でジョブの更新が競合したら、ジョブが `running` のままである限り、読み直した版で `failed` にする。ロックの削除の後でジョブの更新が Store 層の異常で失敗すると 503 になり、ロックのない `running` のジョブが次回の起動時の回復まで残る(そのソースは新規に受け付けられる)。
- 孤児ロックの解放で削除の応答が失われると、再送は `released=false` になりうる(`released` の真偽が曖昧になる。既知の限界)。
- `source_delete` ジョブが `running`(リース期限内)のまま止まって動かない場合の脱出手段は、Crawler の再起動による回復(architecture 5.8、9)だけ(MVP)。リース切れになれば、この API で解放できる。
- 解放の後も動いている Crawler(リースの更新が遅れただけの場合)は、次のハートビートで所有権の喪失を知り、ジョブを止める(architecture 5.7)。
- ソース削除ジョブが所有権を失って止まったとき、設定の `status=deleting` は残る。解放の後に、ソース削除ジョブ起動(4.6)で再実行して復旧する(案。architecture 8.3)。`deleting` が残ったソースは、更新もクロールもできず、再実行で完了させる以外に戻す手段がない。
- この API はジョブを起動しない。解放の後のクロールの再実行は 4.1。
- メンテナンスフラグは確認しない(導出。CAPI-P-17)。
- 冪等: 同じ要求を重ねても、2 回目以降は `released=false` の 200 になる。

**確認状況**: 操作の存在は確定(Q1)。解放の対象(実行中でないロックだけ)は architecture 5.4 の案。パス、応答、`lock_in_use`、`queued` の扱い、受付の途中のロックの保護、null・形式不正の扱いは承認済みの案(CAPI-P-6)。解放の順序、形式不正なジョブ記録の扱い、`job_id` が読めないロックの扱いは実装で決めた内容(CAPI-P-25)。

### 4.4 データソース設定の登録・更新

**概要**: `loreley-sources` のデータソース設定を登録・更新する。共通項目と `connector_type`・`connector_config` の名称・型・意味は architecture 3.2 が正本で、本節はそれらの受け方、検証する主体、エラーを書く。`connector_config` は Crawler も本 API も中身を見ず、Connector が `ConnectorType.validate_config` で検証する(interface 3.2、8章)。

**4.4.1 項目と検証の分担**(案。CAPI-P-7、CAPI-P-8):

| 項目 | 型 | 登録 | 更新 | 検証する主体と内容 |
| --- | --- | --- | --- | --- |
| `source_id` | string | 本文で必須 | パスで指定(本文に含めると 400、`reason=read_only`) | Crawler: 3.2 |
| `connector_type` | string | 必須 | 本文に含めない(登録後は変更できない。含めると 400、`reason=read_only`。承認済みの案。CAPI-P-9) | Crawler: 登録されている `ConnectorType` の値であること(`file_system`・`web`。`web` は Web Connector の実装(connector-web)で登録される。architecture 3.2。違反は `reason=unsupported`。v0.7 で説明を更新。規則は変えていない) |
| `description` | string または null | 任意(省略は null=未設定) | 任意(省略は null に置き換える) | Crawler: 文字列または null(違反は 400 `reason=type`)。孤立サロゲートを含むと 400 `reason=format`(UTF-8 にできず保存で失敗するため)。**長さ(1,000 文字の上限)・前後の空白の除去・空の null 化は Admin API だけが行う**(ユーザー回答 2026-12-02。分担は案。CAPI-P-31)。Crawler は長さも空白も見ず、値をそのまま保存する(改行も含めて保つ)。表示名ではなく、表示名の項目は持たせない(CAPI-U-4) |
| `connector_config` | object | 必須 | 必須 | **Connector**(`validate_config`。I/O をしない。interface 8章)。Crawler は JSON のオブジェクトであることだけを見る |
| `ttl` | integer | 必須 | 必須 | Crawler: 整数であること。範囲は検証しない(int64 の範囲外も。下の注記) |
| `ratio_threshold` | number | 必須 | 必須 | **範囲(0 以上 1 未満)は Admin API だけが検証する**(確定。CAPI-K-3)。Crawler は有限の数値であることだけを見る。値は、Indexer が削除対象の割合(T÷D)と比べる割合そのもの。Admin View の入力単位(%)からの変換は Admin API の領域(CAPI-U-3) |
| `min_delete_count` | integer | 必須 | 必須 | Crawler: 整数であること。範囲は検証しない(int64 の範囲外も。下の注記) |
| `schedule_cron` | string または null | 任意(省略は null=手動のみ) | 任意(省略は null に置き換える) | Crawler: 文字列または null。文字列は、標準の 5 項目(分 時 日 月 曜日。秒なし)の cron 式として解釈できること(ユーザー回答 2026-11-16)。検証の細部は提案(CAPI-P-30。ユーザー未確認): 空白 1 つ区切り・前後空白なし・512 文字以内、`@daily` などの別名・秒つきの 6 項目・解釈できない式は 400(`reason=format`。文字列でなければ `type`)。検証は I/O をしない。`schedule_interval_seconds`(間隔(秒))は廃止し、これに置き換えた(architecture CA-U-8、CA-P-12)。cron 式を解釈するタイムゾーンは Crawler の環境変数(architecture 10章)で、設定項目ではない |
| `status` | `active` / `deleting` | 受け付けない(登録時は `active`) | 受け付けない(現在の値を保つ) | `deleting` にするのはソース削除ジョブだけ(architecture 8.1)。含めると 400(`reason=read_only`) |
| `updated_at` | datetime | 受け付けない | 受け付けない | Crawler が設定する。含めると 400(`reason=read_only`) |

- **範囲を検証しないことの注記**(CAPI-P-28。実装タスクで決めた内容の注記。範囲を検証しないこと自体は CA-K-16 による): `ttl`・`min_delete_count` は、整数であることだけを検証し、64 ビット符号付き整数(int64)の範囲外の値も 400 にしない。範囲外の値は、Store 層の `long` の範囲を超えて保存に失敗し 500 `internal_error` になりうる(推測。実機では未確認)。保存できても、実行時に Indexer が開始通知の int64 の範囲を検証して拒否するため、ジョブが `failed` になりうる(Indexer の README の記述による)。つまり、範囲外の値は 400 ではなく 500 や実行時の失敗になりうる。`ratio_threshold` の極端な値(桁数の大きい整数など)の保存は未確認。Admin API が範囲を守ること(CAPI-K-3 の呼び出し元の責務)を前提とする。ユーザー判断(2026-11-16。CAPI-U-11 を解消)で、範囲外になるケースは考えず、`api` でも弾かない(検証を足さない)。
- `ttl`・`ratio_threshold`・`min_delete_count` を必須にするのは、既定値が決まっていないため(Indexer 側も未決。architecture 3.2)。既定値が決まれば、Admin API が補う案も取れる(CAPI-U-3)。
- `description`(v0.5。CAPI-P-31。実装で決めた内容)は、`ttl` などと違って必須ではなく、既定値は null(未設定)。Admin API は更新でも常に明示して送る(null も)。送らない古いクライアントの更新は、全置換の規則で説明を null に戻す。説明はクロール・削除の判断に使わず、Indexer への開始通知と `settings_snapshot` にも含めない(architecture 3.2、7.4)。保存済みの旧レコードで項目がないものは、null として読む(形式不正にしない)。保存値が文字列でも null でもなければ形式不正な設定記録として扱う(4.4.2・4.4.3 の既存の規則。CAPI-P-26)。
- 型の検証を Crawler が行うのは、型が合わないと実行開始時にジョブが `failed` になり(architecture 3.2)、Indexer も厳密な型を要求するため(CA-K-5。導出)。範囲の検証をしないのは CA-K-16(確定)による。
- 登録・更新は**接続確認をしない**(`validate_config` は I/O をしない。interface 8章、CI-P-9)。接続の不備は、ジョブ開始時の `create`(architecture 4.5 の手順 8)で検出される。
- 認証情報は参照名だけを持つ(architecture 3.2、PD 4.8)。
- 反映の境界は、ジョブが `loreley-sources` を読む時点(architecture 4.5 の手順 6。`queued` -> `running` の遷移の後に 1 度だけ読む。案。CA-P-51)。その読み取りで、`ttl`・`ratio_threshold`・`min_delete_count` と `connector_config` を同じ版で確定する。読む時点より前の更新は、そのジョブに反映される(受付済みで `queued` の間の更新を含む。導出)。後の更新は、そのジョブに反映されない。手順 8 の `validate_config`・`create` は、手順 6 で保持した `connector_config` を使い、`loreley-sources` を読み直さない(architecture 3.2・4.5)。
- `schedule_cron` の変更は、次の定期起動の判定から有効になる(Scheduler が、保存済みの設定の cron 式で、メモリ上の前回の判定時刻より後で最初に合う時刻を判定する。architecture 4.3、CA-P-77。提案)。ジョブ記録の `queued_at` や `updated_at` は、起動の基準にならない。Crawler が止まっていた間に過ぎた時刻は、起動しない(ユーザー回答 2026-11-16)。
- `connector_config` のうち `external_id` の導出に影響する項目(例: FS のルート)を変えると文書の同一性が変わりうる。その扱いは各 Connector 文書が定める(interface 8章)。本 API は、そのことを理由に更新を拒否しない。この点は、ユーザー回答 2026-11-16 で、移行処理・警告を置かないことにした(FS 設計書 2.4 のとおり。CAPI-U-8 を解消。`connector_type` の変更不可は、上の表のとおり承認済み。CAPI-P-9)。

**共通のエラー**(4.4.2・4.4.3):

| HTTP | `code`(案) | 条件 |
| --- | --- | --- |
| 400 | `invalid_request` | 4.4.1 の Crawler の検証に違反(`details.errors` に項目と理由。理由の値は 3.3)。`connector_type` が登録されていない値のときは `reason=unsupported`。更新の本文に `source_id`・`connector_type`(パスまたは登録時に決まる項目)を含めたときは `reason=read_only` |
| 400 | `config_invalid` | `validate_config` が `connector_config` の違反を返した(interface 6.2 の `config_invalid`)。`message` は Connector の説明文(3.3) |
| 500 | `internal_error` | `validate_config` が `connector_internal_error`(想定外の例外。interface 6.2)を返した |

#### 4.4.2 登録

**エンドポイント**: `POST /sources`(案)

**呼び出し元**: Admin API(しきい値の範囲の検証を済ませてから呼ぶ。CAPI-K-3)

**リクエスト**: 4.4.1 の「登録」列のとおり。

```json
{
  "source_id": "docs-share",
  "connector_type": "file_system",
  "connector_config": { "...": "Connector 固有の項目(各 Connector 文書で定義)" },
  "ttl": 2592000,
  "ratio_threshold": 0.3,
  "min_delete_count": 10,
  "schedule_cron": "0 3 * * *",
  "description": "共有ドライブの設計資料(1 行目)\n(2 行目。改行も保つ)"
}
```

(数値は説明用で、既定値ではない。既定値は未決。`description` は省略できる(省略は null)。)

**レスポンス**: 201(新規に保存した)、または 200(同じ内容がすでに登録されていた。下記)。本文は保存した設定で、4.4.1 の全項目(`source_id`・`status`・`updated_at` を含む)。`description` は、未設定でも省略せず、常に含める(null か文字列。v0.5。CAPI-P-31)。

**エラー**: 共通のエラーに加えて、

| HTTP | `code`(案) | 条件 |
| --- | --- | --- |
| 409 | `source_already_exists` | 同じ `source_id` の設定がすでにあり、内容が異なる、または `status=deleting`。`details.status` に既存の `status` を入れる。既存の設定が形式不正のときは、内容が同じとはみなさず 409 にする。`status` が読めなければ `details.status` は null(CAPI-P-26) |

**冪等性・注意事項**:

- 保存は「存在しない場合だけ成功する作成」で行う(architecture 3.1 の `create`)。同時に 2 つの登録が来ても 1 つだけ成功する。
- 同じ `source_id` に同じ内容の再送は、200 で既存の設定を返す(応答が失われた再送を成功にするため。案。CAPI-P-10)。`status=deleting` のものは、同じ内容でも 409。
- **内容の比較規則**(登録・更新で共通。キーの順の無視・省略の正規化・`ratio_threshold` の数値比較は CAPI-P-10 の承認済みの案、`connector_config` の JSON の型の区別は実装で決めた内容 CAPI-P-26): `schedule_cron` と `description` の省略は `null` に正規化してから、JSON のキーの順を無視して値で比べる(`schedule_cron` の文字列は完全一致で比べ、空白の違いを同じ式とはみなさない。提案。CAPI-P-30。`description` も文字列は完全一致で比べ、前後の空白・改行の違いを同じ説明とはみなさない。実装で決めた内容。CAPI-P-31)。説明だけが違う場合は、同じ内容の再送とはみなさず、登録は 409、更新は書き込みを行う。`ratio_threshold` は数値として比べる(`1` と `1.0` は等しい)。`connector_config` は JSON の型を区別して比べる(`1` と `1.0`、`1` と `true` は等しくない。迷うときは書き込む側に倒す。CAPI-P-26)。`status`・`updated_at` は比べない。
- ソース削除が完了した後(設定が消えた後)は、同じ `source_id` で再登録できる。ただし、孤児ロックが残っているときは、ロック解放(4.3)で消すまで、クロールを起動できない(4.1 の `lock_held`)。

#### 4.4.3 更新

**エンドポイント**: `PUT /sources/{source_id}`(案)

**呼び出し元**: Admin API(しきい値の範囲の検証を済ませてから呼ぶ。CAPI-K-3)

**リクエスト**: 4.4.1 の「更新」列のとおり。登録と同じ形で、`source_id` と `connector_type` は含めない。**更新は、変更できる項目の全置換**(案。CAPI-P-7)。必須項目の省略は 400 で、保存済みの値を保つ部分更新はしない(「更新で値が省略されたときの扱い」は architecture 3.2 が本書に委ねた事項)。任意項目の `schedule_cron` と `description` も同じで、省略すると保存済みの値を保たず null で上書きする(v0.5。CAPI-P-31)。

**レスポンス**: 200。本文は保存した設定(登録と同じ形)。

**エラー**: 共通のエラーに加えて、

| HTTP | `code`(案) | 条件 |
| --- | --- | --- |
| 404 | `source_config_not_found` | 設定がない |
| 409 | `source_deleting` | 設定の `status=deleting`(削除中の設定は変更しない。導出) |
| 500 | `internal_error` | 既存の設定が形式不正で、`status` または `connector_type` が読めない(保つべき値がないため、書かない。安全側。CAPI-P-26) |

**処理の順序**(実装で決めた内容。CAPI-P-20。実装タスクで決めた内容で、ユーザーの確定ではない):

1. 本文の形式を検証する(400 `invalid_request`)。
2. 保存済みの設定を 1 回読む(Store 層の異常はリトライし、尽きたら 503)。
3. 設定があり、保存済みの `connector_type` が読めれば、その種別で `validate_config` を行う(違反は 400 `config_invalid`、想定外は 500)。読めた `connector_type` が登録されていない種別のときは 500(`ValueError`。3.3)。設定がない、または種別が読めない場合は、検証せずに 4 に進む。
4. 更新する(読んだ版を条件に置き換え。下記)。404・409・500 の判断はここで行い、`api` では行わない。

- 理由: 更新の本文は `connector_type` を含められず(登録後は変更できない。4.4.1)、`validate_config` を呼ぶ種別は保存済みの値でしか得られないため、`api` が保存済みの設定を 1 回読む。更新は読み取りを 1 回余分に行う。
- 順序の帰結: 設定がない・削除中のソースでも、種別が読めれば先に `connector_config` を検証するので、`config_invalid` の 400 が 404・409 より先に返りうる。設定がないときは検証せず 404 になる。
- 手順 2 の読み取りと手順 4 の置き換えは別の操作で、その間に設定が削除され別の種別で再登録されると、古い種別で検証されうる(導出)。v0.6 までは種別が `file_system` だけで、別の種別で再登録されることがなかった。Web Connector の登録で種別が 2 つ(`file_system`・`web`)になり、この窓(ソース削除ジョブの完了から再登録までの間に、更新の手順 2 と手順 4 がまたがる場合に限る)で種別の違う設定に置き換わる可能性が生じる(導出)。窓の中で何が保存されるか(手順 4 の版の条件で競合として扱われるか)は、本改訂では確認していない(未確認)。v0.7 では契約を変えず、窓が意味を持つようになったことだけを記録する。
- 登録されていない `connector_type` の保存済み設定の更新(手順 3 の 500)は、Web Connector を未登録に戻した(ロールバックした)後の Web のソースで起こりうる。本書の契約は変えず、既知の制約として connector-web 15.1 に記載がある(別 Issue。connector-web CW-K-20)。
- 形式不正な設定でも、`status` と `connector_type` が読めれば、更新(全置換)で書き直して修復できる。

**冪等性・注意事項**:

- 内容が現在の設定と等しいときは(比較規則は 4.4.2)、書き込まずに 200 を返し、`updated_at` も変えない(案。CAPI-P-10)。同じ内容の更新で `updated_at` を動かさないのは、冪等にするため(以前は `updated_at` が、そのソースで初めて定期起動する場合の起点に使われていたが、cron 式への置き換え(2026-11-16)で、定期起動の基準には使わなくなった。architecture 4.3)。
- 受付済みで `queued` のジョブには、この更新が反映される(4.4.1 の反映の境界)。
- 読んだ版を条件に置き換え、`status` は常に現在の値を保つ(導出)。ソース削除ジョブが `status=deleting` に更新した直後に、更新が `active` に戻してしまうことを防ぐため。競合したら読み直し(その時点で `deleting` なら 409)、繰り返しても解けなければ 503。

**確認状況**: 登録・更新の操作の存在(Q1)と、しきい値の範囲検証の主体が Admin API であること(CA-K-16)は確定。`status` を登録・更新で変更させないこと(architecture 13.7 の依頼。「削除中」の置き場所自体は承認済みの案。architecture CA-U-2)、`connector_config` の検証を Connector が行うこと、`ttl` などの型検証を Crawler が行うことは承認済みの案。パス、必須項目、全置換、`source_already_exists`、冪等の扱いも承認済みの案(CAPI-P-7〜10)。更新で保存済み設定を読むこと、形式不正な設定記録の扱いは実装で決めた内容(CAPI-P-20・26)。範囲を検証しないことの注記は CAPI-P-28。

### 4.5 データソース設定の削除(API を置かない)

- Q1 はデータソース設定の削除を対象に挙げる。一方、architecture は、設定レコードを削除するのをソース削除ジョブの手順 5 だけに限る(3.2、8章)。設定だけを先に消すと、検索インデックスに文書が残ってしまうため(architecture 3.2)。
- そこで、設定レコードだけを削除する API は置かない。データソースの削除は、ソース削除ジョブ起動(4.6)で行う。Admin API は、管理者の「データソースの削除」操作を 4.6 に対応づける。**確定**(ユーザー回答 2026-11-13。作業記録 0010。architecture CA-K-22。CAPI-K-8)。
- 確定した内容: 設定の「削除」は、そのソースの索引済み文書も削除する操作である。K29 の順序(設定の削除は文書などの削除の後、ロック文書の削除の前)は維持する。設定だけを消す API・操作は、今後置かない(置く場合は、K29 の順序の見直しになるため、ユーザーの再判断が要る)。

### 4.6 ソース削除ジョブ起動

**概要**: データソースの削除を `source_delete` ジョブとして起動する。ジョブの手順と所有権を失ったときの停止は architecture 8.1・8.2(CA-K-11)が正本で、本節は入出力と拒否だけを書く。受付は 4.1 と同じ手順だが、`status=deleting` のデータソースも受け付ける(案。architecture 8.3。途中で止まったジョブを再実行して復旧すること自体は確定(CAPI-K-4)で、再実行の手段をこの API の再呼び出しにすることと、受付で `deleting` を許すことは案。CAPI-P-12)。

**エンドポイント**: `POST /sources/{source_id}/delete-jobs`(案)

**呼び出し元**: Admin API(管理者の操作)

**リクエスト**: パスの `source_id` だけ。ボディは不要。

**レスポンス**(202): 4.1 と同じ項目で、`job_type` は `source_delete`、`status` は `queued`、`trigger` は `manual`。`force_delete`・`rewrite_mode` は含めない。

**エラー**(共通のエラーは 3.3):

| HTTP | `code`(案) | 条件 |
| --- | --- | --- |
| 404 | `source_config_not_found` | 設定がない。設定の削除(手順 5)の後にロック文書だけが残った場合は、再実行は不要で、ロック解放(4.3)で消す(architecture 8.3) |
| 409 | `maintenance_enabled` | メンテナンスフラグが立っている(クロールと同じ受付の手順を使うため。architecture 8.1 の順 0。導出) |
| 409 | `lock_held` | そのソースのロック文書がすでにある。`details.existing_job`(4.1 と同じ形)。`source_delete` ジョブがすでに実行待ち・実行中のときもこれ |

`source_deleting` は返さない(削除中でも受け付けるため)。

404 `source_config_not_found`(本書の API 全体で共通)は設定レコードがない場合で、interface 6.2 の分類名 `source_not_found`(データソースの起点が存在しない)とは別の意味。

**冪等性・注意事項**:

- **実行中のメンテナンス**: 409 `maintenance_enabled` は受付時だけ。受付の後、ジョブの開始後にメンテナンスフラグが立った場合は、architecture 7.9・CA-U-17 の確認点でジョブが `failed`(`maintenance`)になりうる(契約としては、受付の後に失敗しうる)。`failed` になったジョブは、フラグを下ろした後に再実行で復旧できる(確定。CAPI-K-4。再実行は本 API の再呼び出しで、案)。
- 受付では設定の `status` を変えない。`deleting` にするのは Job Runner が実行を始めるとき(architecture 8.1 の順 0)。受付の後は、ロックを持つため、そのソースのクロールの起動は `lock_held` になる。
- `source_delete` ジョブは取り消せない(4.2)。途中で止まって `failed` になったら、再実行して復旧する(確定。CAPI-K-4)。再実行の手段はこの API をもう一度呼ぶこと(案)で、各手順は冪等であり、すでに済んだ分は成功として扱われる(architecture 8.3)。
- 実行中(`running`、リース期限内)の `source_delete` ジョブが止まって動かなくなった場合の脱出手段は、Crawler の再起動による回復(architecture 5.8、9)だけ(MVP)。リース切れになれば 4.3 でも解放できる。
- `status=deleting` が残ったソースは、設定の更新(4.4)もクロールの起動(4.1)もできない。ソース削除の再実行で完了させる以外に、元に戻す手段はない。
- 削除は取り返しがつかない(そのソースの全文書、スキップ記録、削除の記録、設定が消える)。この API には確認や二重送信を防ぐ仕組みがなく、誤操作の防止は Admin API・Admin View の側に委ねる(認証がないため。3.1)。
- 完了は、ジョブ記録の状態(`succeeded`)で判断する(Admin API が読み取る)。設定が消えたことの確認方法は、Admin API が `loreley-sources` を直接読んで確かめる(CAPI-U-2 を解消。ユーザー回答 2026-11-16)。
- 設定が形式不正でも、設定があれば受け付ける。受付で作ったジョブ ID が衝突したときは 503(4.1。CAPI-P-26)。

**確認状況**: 操作の存在は確定(Q1)。ジョブの手順の順序と、途中で止まったジョブを再実行で復旧することは確定(architecture CA-K-11)。受付に `status=deleting` を許すこと、再実行の手段、受付の拒否条件(メンテナンス中を含む)は architecture 8.1・8.3 の案で、本書はそれに従う。パス、応答、エラーコード名は承認済みの案(CAPI-P-12)。形式不正な設定の受け付けは実装で決めた内容(CAPI-P-26)。

### 4.7 ヘルスチェック用の API(`GET /healthz`。契約外)

- **確定**(CAPI-K-9): Crawler にヘルスチェック用の API を置く。出典は 0003 §1。完了条件 9「起動確認」の方法についての質問に対し、ユーザーが「`/healthz` を追加する」と回答した(2026-11-13)。ユーザーが決めたのは「置く」ことだけで、`GET /healthz` というパス・メソッドを含む以下の仕様は、承認時点では案(CAPI-P-19)だった。その案は、ユーザー承認(2026-11-16)により承認済みの案になった。
- **位置づけ(承認済みの案)**: コンテナの稼働確認(運用)用の API。Admin API が呼ぶ API ではなく、Admin API・Admin View の契約に含めない(1章の 6 つの API に数えない。CAPI-K-1 の範囲の外)。Indexer の `/healthz`(契約外。indexer-api 1章)と同趣旨。
- **動作(承認済みの案。crawler-module-structure の旧 CM-U-5 の案を出発点にした)**: `api` が担当機能(`jobs`・`sources`)のどれも呼ばず、HTTP の受付が始まっていれば 200 を返す。パスとメソッドは `GET /healthz`。内部情報(版・設定・ログ・ジョブの状態)は返さない。認証なし(CAPI-K-7)で、ホストに公開しない(3.1)。
- **実装済みの応答形**(CAPI-P-27。実装タスクで決めた内容で、ユーザーの確定ではない): 200 で本文は `{"status": "ok"}`(Indexer に倣った形)。リクエストの本文・クエリは読まない。他の 6 つの API と同じ `Content-Type: application/json`。このパスと形は 1 つの関数に局所化してあり、変えるときは設計書の改版が先。`/healthz` を含め、6 つの API 以外に公開するパスはない(OpenAPI のドキュメントのパスも公開しない。末尾スラッシュ付きの `/healthz/` は 404 でなく 307 リダイレクトになる実装の挙動で、契約外。3.3)。アクセスログは DEBUG(3.6)。
- **起動順との関係(承認済みの案。起動順そのものは変えない)**: 受付の開始は起動順の最後で、整合性検査 -> OpenSearch への接続 -> 起動時の回復 -> スレッドの起動 -> 受付開始の順(architecture 10、CA-P-40)。したがって、起動時の回復が終わるまでは接続自体ができず、ヘルスチェック用の API も応答しない(3.1 の「接続エラーに見える」と同じ。導出)。実装は、受付の可否を `api` に状態として持たず、HTTP アプリケーションを回復の後に作ることで実現している(起動順の詳細は module-structure)。整合性検査に失敗したときはプロセスが終了するため、応答しない。
- **200 の意味(導出)**: 受付が始まっている(起動順を終えている)ことだけを示す。担当機能を呼ばないため、起動後の OpenSearch・Indexer への到達性や、Job Runner・ハートビートのスレッドが動いていることは示さない。
- **Dockerfile の `HEALTHCHECK` と compose のヘルスチェックの設定**: Dockerfile の `HEALTHCHECK` は `apps/indexer/Dockerfile` に倣い、`GET /healthz` を呼ぶ。起動時の回復が終わるまで応答しないため、`--start-period`(猶予時間)は十分に取る(導出)。実装の採用値は間隔 15 秒・タイムアウト 5 秒・再試行 3 回・`--start-period` 180 秒(仮値。実測ではない。根拠は `apps/crawler/README.md` の 6 章)。compose 側の設定(間隔・猶予時間など)は、`crawler` を compose に追加する infra 側の前提作業で、本書は決めない(ユーザー指示 2026-11-16「それ以外は別タスク」に従い、この改版では扱わない)。
- **実機での確認**: `healthy` になることの確認(実 OpenSearch・実 Indexer に接続して回復が終わるところ)は、Integration Test に持ち越した(実装タスク 20261113_implement_crawler 0021 §6)。応答の形は、単体テスト(TestClient)と、実 uvicorn+偽のバックエンドで確認した。

---

## 5. 確認状況

### 5.1 確認した事実(2026-11-13)

- architecture 13.7 の「crawler-api への依頼」の 7 点(列挙された項目の数)を確認し、本書の該当箇所に対応した(5.6)。
- architecture 13.7 の「v0.2 での依頼」の crawler-api 向け 3 点を確認し、(1)(2)を反映した。(3)(`settings_snapshot`・`warnings` を記述している場合の追従)は、本書にその記述がないため変更なし。
- architecture 2.1・2.2 は、Admin API が `loreley-jobs`・`loreley-deletions` を読み取りのみで読むと書く。`loreley-sources` については、architecture 2.1〜2.3 が Admin API の読み取りのみの直接読み取りを案として想定する(CA-P-46)。直接読むことは、ユーザー回答 2026-11-16 で案どおり承認した(CAPI-U-2 を解消)。Admin API の設計自体は CA-U-12。
- Admin API の設計書はない。`docs/v0.x/system-design/` に Admin API の設計はなく、`search-api/`・`web-ui/` は空で、`apps/` には `indexer/` しかない(CAPI-U-1)。
- SD v0.8 14.2 の「Admin API が Crawler に中継する操作」の行は「クロールの起動(強制削除モードの指定を含む)、取り消し、ロック解放、突合の起動」で、ソース削除ジョブの起動とデータソース設定の登録・更新・削除が含まれない。14.2 のしきい値の検証の行と 14.4(6) は設定の登録・更新の中継に触れるが、中継操作の行には含まれない。SD 1.2 はソース削除を Crawler のジョブとするが、起動の経路を書いていない(I-20。14.2 を再確認した)。
- SD v0.8 14.4: 重複起動は 409 で既存ジョブの状態を含める(案)。Admin API は通常これを成功として扱い、既存ジョブがリース切れの `failed`、または失効したロックのときは警告する(案)。本書の `lock_held` と `details.existing_job` はこれを受ける(Admin API の扱いは CAPI-U-5)。
- PD v0.19 4.6: Admin View にデータソース・実行周期・TTL・しきい値・最小件数の設定、クロールの手動実行、手動実行だけの強制削除がある。

- v0.3 で追加で確認(2026-11-13): Indexer は契約外の `GET /healthz` を持ち(indexer-api 1章)、`apps/indexer/Dockerfile` の `HEALTHCHECK` がその `/healthz` を使っている。Crawler のヘルスチェック用の API の案(4.7)は、この Indexer の扱いに合わせた(Crawler 側の実装・`apps/crawler/` は未作成)。

- v0.4 で追加で確認(2026-11-16): 実装(`apps/crawler/src/loreley_crawler/api/`、`sources/validation.py`、`jobs/` の取り消し・ロック解放・受付)と `apps/crawler/README.md` を読み、3.2・3.3・3.6・4.1〜4.4・4.7 の追加分が実装と一致することを確認した。応答の形は単体テスト(FastAPI の TestClient)の結果による(実装タスクの作業記録 0017・0021)。`apps/crawler/` は実装済み(v0.3 の記述「未作成」は当時の事実)。実装がメンテナンス中の設定更新・取り消し・ロック解放を 409 にしないことは、CAPI-P-17 どおり(実装タスクの 0017 §0)。Indexer が開始通知の型と int64 の範囲を検証することは `apps/indexer/README.md` の記述で確認した。

確認していないこと: OpenSearch 実機での `create`・条件付き置き換えの挙動(Integration Test に持ち越し。実装タスクの 0021 §6)、Admin API 側の実装・期待、HTTP サーバの実装(パスのエンコードの扱いは、TestClient での実測(`follow_redirects=False`)で、末尾スラッシュ付きのパスの 307 リダイレクトと、`%2F` を含む ID の 404・`%3F`・`%25`・`%2e%2e` を含む ID の 400 を確認した(3.3)。実 uvicorn 上と Admin API が送る実際のエンコードは未確認)、範囲外の整数を実 OpenSearch に書いたときの挙動(CAPI-P-28)。

### 5.2 確定(CAPI-K)

確定にしたのは、ユーザー回答(Q1。2026-11-13 の確定を含む。ヘルスチェック用の API を置くことは CAPI-K-9)と、Indexer 設計書・PD・architecture で確定済みの事項だけ。2026-11-16 の承認は、案を確定(`-K-`)に付け替えるものではない(承認済みの案は 5.3)。

| ID | 内容 | 出典 |
| --- | --- | --- |
| CAPI-K-1 | 本書の範囲は、Admin API が呼ぶ Crawler の口だけ。対象は、クロール起動(`force_delete`・`rewrite_mode` の指定を含む)、取り消し、ロック解放、データソース設定の登録・更新・削除(削除はソース削除ジョブの起動で実現する。CAPI-K-8)、ソース削除ジョブ起動。Crawler -> Indexer の呼び出しは含めず、Indexer の契約は参照のみ | ユーザー回答 Q1、architecture CA-K-19 |
| CAPI-K-2 | 強制削除(`force_delete`)は、手動実行のクロールの起動時にだけ指定できる | architecture CA-K-17 |
| CAPI-K-3 | しきい値の範囲(0 以上 1 未満)の検証は Admin API だけが行い、Crawler と Indexer は検証しない | architecture CA-K-16 |
| CAPI-K-4 | 削除中のデータソースに新しいクロールを起動しない。途中で止まったソース削除ジョブは、再実行で復旧する | architecture CA-K-11 の要件(3)(4)。「`source_delete` の受付で `status=deleting` を許すこと」と、再実行の手段(この API の再呼び出し)は含まない(案。CAPI-P-12) |
| CAPI-K-5 | `loreley-jobs` に書くのは Crawler だけ。Admin API は書かず、読み取りのみ。(メンテナンスフラグの書き込み手段は例外で、運用者の手動手順とする案。確定ではなく、ユーザー承認(2026-11-16)を受けた承認済みの案。architecture CA-K-2、CA-U-3) | architecture CA-K-2 |
| CAPI-K-6 | `source_id` は空でなく、制御文字を含まず、UTF-8 で 256 バイト以内(256 バイトは Indexer 側では検証規則としての仮値。indexer-api 3.3) | architecture CA-K-13 |
| CAPI-K-7 | MVP は認証なし | PD v0.19 8.1 |
| CAPI-K-8 | データソース設定の「削除」は、そのソースの索引済み文書も削除する操作で、ソース削除ジョブの起動(4.6)に対応づける。設定レコードだけを削除する API は置かない(CAPI-P-11 から移行) | ユーザー回答(2026-11-13。作業記録 0010)、architecture CA-K-22 |
| CAPI-K-9 | Crawler にヘルスチェック用の API を置く。確定は「置く」ことだけ。`GET /healthz` というパス・メソッド、応答の形、動作、位置づけなどの詳細は案(CAPI-P-19)(CAPI-U-9 から移行) | ユーザー回答(2026-11-13。0003 §1)。完了条件 9「起動確認」の方法についての質問に、ユーザーが「`/healthz` を追加する」と回答した。ヘルスチェックの要否(CAPI-U-9、CM-U-5)の解消はこれによる |

### 5.3 案(CAPI-P)

- CAPI-P-1〜19: 承認済みの案(ユーザー承認 2026-11-16。設計として承認済み。変更にはユーザー判断が要る)。ID は付け替えない。
- CAPI-P-20〜28: 実装で決めた内容(実装タスク 20261113_implement_crawler。ユーザー指示 2026-11-16 で反映)。ユーザーの確定ではなく、承認時点の設計書に無かった内容。実装が正本で、変更するときは設計書の改版が先。
- CAPI-P-29: ユーザー指示 2026-11-16 で決まった本文の上限。CAPI-P-30: 追補(2026-11-16)の提案(`schedule_cron` の検証。ユーザー未確認。承認済みの案でも確定でもない)。
- CAPI-P-31: v0.5 で追加した、説明 `description` の追加の実装で決めた内容(ユーザー回答 2026-12-02 の範囲外の細部。ユーザーの確定でも承認済みの案でもない)。

| ID | 内容 | 章 |
| --- | --- | --- |
| CAPI-P-1 | HTTP + JSON(UTF-8)、同期呼び出し。内部ネットワークだけで通信し、ホストに公開しない | 3.1 |
| CAPI-P-2 | API の一覧(メソッドとパス)。クロール起動とソース削除ジョブ起動は別のエンドポイント(拒否条件が異なるため) | 1 |
| CAPI-P-3 | クロール起動: ボディは任意、`rewrite_mode` も手動実行だけで指定(定期は常に `false`)、202 とジョブの項目 | 4.1 |
| CAPI-P-4 | 受付の拒否を 409 の `source_deleting` / `maintenance_enabled` / `lock_held` に分ける。設定がなければ 404。`lock_held` は `details.existing_job` を返す | 4.1 |
| CAPI-P-5 | 取り消し: 対象は `crawl` のみ。`queued` は 200、`running` は 202(受付のみ)。409 は `job_already_finished` / `job_not_cancellable`。404 は `job_not_found`。判定順は `job_not_found` -> `job_not_cancellable` -> `job_already_finished` -> 200/202 | 4.2 |
| CAPI-P-6 | ロック解放: `DELETE /sources/{source_id}/lock`。孤児ロック・リース切れの `running`(`lease_expires_at` が null・形式不正を含む)を解放し、`queued` とリース期限内の `running`、取得直後(受付の途中)のロックは 409 `lock_in_use`。設定がなくても解放できる。ロックがなければ 200 `released=false` | 4.3 |
| CAPI-P-7 | 設定の項目の受け方: `ttl`・`ratio_threshold`・`min_delete_count` は必須で既定値なし。`ratio_threshold` は Indexer が比べる割合そのもの。更新は全置換で、必須項目の省略は 400 | 4.4 |
| CAPI-P-8 | 検証の分担: Crawler は `connector_type`・型・`schedule_cron`(5 項目の cron 式。CAPI-P-30。提案)・`description`(型と孤立サロゲートだけ。v0.5。CAPI-P-31)、`connector_config` は Connector(`validate_config`)、しきい値の範囲は Admin API。登録・更新では接続確認をしない | 4.4 |
| CAPI-P-9 | `status`・`updated_at` は受け付けない(400)。更新は `status` を変えず、`connector_type` も変更できない。削除中の設定の更新は 409 | 4.4 |
| CAPI-P-10 | 冪等: 登録は同じ内容の再送を 200、異なれば 409。更新は同じ内容なら書き込まず 200(`updated_at` も変えない) | 4.4 |
| CAPI-P-11 | (確定に移行した。CAPI-K-8 を参照。ユーザー回答 2026-11-13。ID は欠番にせず残す) | 4.5 |
| CAPI-P-12 | ソース削除ジョブ起動: `status=deleting` も受け付ける(architecture 8.3 の案)。再実行の手段をこの API の再呼び出しにする。設定がなければ 404、メンテナンス中は 409。受付では `status` を変えない | 4.6 |
| CAPI-P-13 | エラー形式: Indexer API と同じ `error.code`・`message`・`retryable` に `details` を加える。503 だけ `retryable=true` | 3.3 |
| CAPI-P-14 | JSON は厳密(型変換をしない)。未知の項目は 400 | 3.2 |
| CAPI-P-15 | `source_id` の文字種: 半角英数字で始まり、半角英数字・`.`・`_`・`-` だけ | 3.2 |
| CAPI-P-16 | 状態の読み取り API を置かない(Admin API が `loreley-jobs` を直接読む) | 2.3 |
| CAPI-P-17 | メンテナンスフラグを確認するのは起動系(4.1、4.6)だけ。取り消し・ロック解放・設定の登録・更新では確認しない | 4.2、4.3 |
| CAPI-P-18 | `job_id` の対象は `record_type=job` の記録だけ。ロック・スキップ記録・メンテナンスフラグなどのIDは 404 `job_not_found`。`job_id` も 256 バイト以内・制御文字なしを検証する | 3.2 |
| CAPI-P-19 | ヘルスチェック用の API の仕様(CAPI-K-9 の詳細。すべて承認済みの案): パス・メソッドは `GET /healthz`。Admin API の契約外の運用上の API で、1章の 6 つの API に数えない(CAPI-K-1 の範囲の外)。`api` が担当機能(`jobs`・`sources`)のどれも呼ばず、受付開始後に 200(本文は `{"status": "ok"}` を出発点)。起動順(architecture 10)は変えず、最後に受付を始めるため、回復完了前・整合性検査の失敗時は応答しない。200 は受付が始まったことだけを示す(導出)。Dockerfile の `HEALTHCHECK` は `apps/indexer/Dockerfile` に倣い、`--start-period` を十分に取る(導出。値は実装時)。compose のヘルスチェックの設定は infra 側の前提作業 | 1、4.7 |
| CAPI-P-20 | (実装で決めた内容)更新(PUT)の処理順: 本文の形式検証 -> 保存済み設定を 1 回読む(リトライあり) -> 設定があり `connector_type` が読めれば、保存済みの種別で `validate_config` -> 更新。設定がない・種別が読めないときは検証せず、404・409・500 を更新の結果に任せる。`config_invalid` の 400 が 404・409 より先に返りうる | 4.4.3 |
| CAPI-P-21 | (実装で決めた内容)`source_id` の規則をパスに持つ 4 つの API と登録の本文に同じ検証関数で適用、`job_id` の `format`。処理の順はパス -> 本文 -> 担当機能。取り消し・ロック解放・ソース削除ジョブ起動は本文を読まない。`Content-Type` は検査しない | 3.2 |
| CAPI-P-22 | (実装で決めた内容)400 の `details` の細部: JSON でない本文は `details` なし、オブジェクトでなければ `field=body`・`type`、有限でない数値は `type`、`connector_config` の中の孤立サロゲートは `format`、未知の項目名は整形して返す。違反は全部、決めた順序で返す | 3.3 |
| CAPI-P-23 | (実装で決めた内容)`config_invalid` の `message` は 512 文字以内・エスケープ済みで返す(v0.3 の「そのまま」を改める)。例外と応答の対応(503 / 500)。`ValueError` は 500。405 に `Allow` ヘッダなし。公開するパスは 7 つ(ただし末尾スラッシュ付きは 307、`%2F` を含む ID は 404 など、実装の挙動は 3.3「パスの扱い」) | 3.3 |
| CAPI-P-24 | (実装で決めた内容)取り消し: `running` への要求を記録した後にジョブを読み直し、終端なら要求を消して 409 `job_already_finished`。`queued` の取り消し後のロック削除が失敗すると 503、再送は 409(既知の限界) | 4.2 |
| CAPI-P-25 | (実装で決めた内容)ロック解放: ロック文書の版条件つき削除が先、ジョブの `failed`(`lock_released`)が後。ジョブ記録の `status` が読めないときは 409 `lock_in_use`(`existing_job.status` は null)。`job_id` が読めないロックは孤児ロック。ロック削除後のジョブ更新が Store 層の異常で失敗すると 503 | 4.3 |
| CAPI-P-26 | (実装で決めた内容。内訳: (a) 受付は設定の `status` だけを見て、読めなくても受け付ける(クロールは実行開始時に `config_invalid`)、(b) ソース削除ジョブ起動は設定があれば受け付ける、(c) ジョブ ID の衝突は巻き戻して 503、(d) `existing_job` の読めない値は null(値があるのに日時として読めない `lease_expires_at` だけ `0001-01-01T00:00:00.000Z`)、(e) 登録は既存の設定が形式不正なら 409(`status` が読めなければ `details.status` は null)、(f) 更新は `status`・`connector_type` が読めなければ 500、読めれば全置換で修復、(g) `connector_config` の内容比較は JSON の型を区別する) | 4.1、4.4 |
| CAPI-P-27 | (実装で決めた内容)`GET /healthz` の実装済みの応答形(200・`{"status": "ok"}`)とアクセスログ(メソッド・ルートのテンプレート・ステータス・所要時間だけ。`/healthz` は DEBUG)。Dockerfile の `HEALTHCHECK` の採用値(仮値) | 3.6、4.7 |
| CAPI-P-28 | (実装で決めた内容。内訳: (a) リクエスト本文の大きさの上限を設けていない → **CAPI-P-29 に置き換わった**(2026-11-16)、(b) `ttl`・`min_delete_count` の int64 の範囲を検証しない(旧: `schedule_interval_seconds` も対象だったが、cron 式に置き換わった)。範囲外は 400 でなく 500 や実行時の失敗になりうるが、ユーザー判断(2026-11-16)で範囲外のケースは考えず、検証を足さない(4.4.1。CAPI-U-11 を解消)) | 4.4.1 |
| CAPI-P-29 | (承認済みの案。ユーザー指示 2026-11-16)リクエスト本文の大きさの上限は 10 MiB(10,485,760 バイト。仮値、設定にしない)。超過は 413 ではなく 400 `invalid_request`(`details` なし)。`Content-Length` を先に見て、ないときは読んだ量で止める(CAPI-U-12 を解消) | 3.2 |
| CAPI-P-30 | (**提案。ユーザー未確認**。ユーザー回答 2026-11-16(cron 式、標準の 5 項目(秒なし)、タイムゾーンは環境変数 1 つ、項目名 `schedule_cron`、止まっていた分は起動しない。architecture CA-P-12)を受けて、メインが整理した細部と、実装で決めた細部。承認済みの案でも確定でもない)`schedule_cron` の検証と扱い: 文字列または null。空白 1 つ区切りの 5 項目だけ(前後・連続の空白、改行は拒否)、512 文字以内(実装で決めた内容)。`@daily` などの別名(提案)・秒つきの 6 項目・合う時刻が探索の範囲にない式(例 `5 * */16 * 5#2`)は 400 `reason=format`(文字列でなければ `type`)。cronsim が許す英語名(`MON`・`JAN`)・`L`・`LW`・`#` は、そのまま許す。内容の比較は文字列の完全一致。変更は次の定期起動の判定から有効で、ジョブ記録の `queued_at`・`updated_at` は起動の基準にならない(architecture CA-P-77) | 4.4.1、4.4.2 |
| CAPI-P-31 | (**実装で決めた内容**。ユーザー回答 2026-12-02(任意・上限 1,000 文字・改行可・前後空白の除去・空は null。MCP・Search View は実装しない)を受けて、実装タスクで決めた細部。ユーザーの確定でも承認済みの案でもない)設定の `description`: string または null。登録・更新とも省略でき、省略は null(更新は全置換なので null で上書き)。Crawler の検証は文字列または null(`type`)と孤立サロゲートなし(`format`)だけ。長さ・空白の除去・空の null 化は Admin API の責務で、Crawler は値をそのまま保存する。内容の比較(登録の冪等、更新の「同じ内容」)に含める(完全一致)。応答(201・200)に常に含める。旧レコードの項目なしは null として読む。Indexer への開始通知・`settings_snapshot` に含めない | 4.4.1、4.4.2、4.4.3 |

### 5.4 未決(CAPI-U)

| ID | 内容 | 決める場所 |
| --- | --- | --- |
| CAPI-U-1 | Admin API の設計の不在。本書は Admin API の設計より先に契約を定義した。Admin API 設計時に、パス・応答・エラーコード・Admin API 側のリトライと表示への対応づけを再確認する(architecture CA-U-12 と対応)。**一部解消**(ユーザー承認 2026-11-16): Crawler がメンテナンス中の受付を 409 で拒否する案(CAPI-P-4)は承認済み(decisions v0.3 の4章 #7)。Admin API 側で 409 をどう扱うかは未決のまま。なお、Q1 の「設定の削除」と「ソース削除ジョブ起動」を同じ操作として扱う解釈の確認は、2026-11-13 に確定して解消した(CAPI-K-8) | Admin API 設計時 |
| CAPI-U-2 | **解消**(ユーザー回答 2026-11-16)。Admin API が `loreley-sources` を直接読む(architecture CA-P-46 の案どおり)。Crawler に読み取り API は足さない。旧: データソース設定の取得・一覧の経路。Admin API が `loreley-sources` を読み取りで直接読むか、Crawler が読み取り API を持つか | 解消(ユーザー回答) |
| CAPI-U-3 | 設定項目の既定値・範囲。`ttl`・`min_delete_count` の範囲検証の要否と担当(int64 の範囲外の扱いは CAPI-U-11)、`ratio_threshold` の入力単位(Admin View の % から割合への変換)、既定値(Indexer の architecture U-1)、(旧: `schedule_interval_seconds` の下限・上限。cron 式に置き換わったので該当なし。ユーザー回答 2026-11-16)。**一部解消**(ユーザー承認 2026-11-16): Crawler API の入力としては既定値を持たず、必須・全置換とする(CAPI-P-7)ことは承認済み(decisions v0.3 の4章 #7)。残る論点: Admin API / Admin View 側で既定値を補うか(Indexer の architecture U-1 が決まったとき)、入力単位の変換、範囲(周期の下限・上限は、cron 式に置き換わったので該当なし)。全置換の更新には、Admin View が現在値を取得する経路(CAPI-U-2)が前提になる | ユーザー判断、Admin API 設計時 |
| CAPI-U-4 | **解消**(ユーザー回答 2026-11-16)。表示名の項目は持たせない(管理画面は `source_id` を表示)。`source_id` の文字種は、案(CAPI-P-15。architecture CA-U-15)どおり承認した(承認 2026-11-16。decisions v0.3 の4章 #1)。旧: 表示用の名前の項目が要るか(architecture 3.2 の共通項目にはない) | 解消(ユーザー回答) |
| CAPI-U-5 | 重複起動(409 `lock_held`)を Admin API が成功として扱うか。無視された `force_delete`・`rewrite_mode` の通知。リース切れ・孤児ロックの警告(SD v0.8 14.4 の案) | Admin API 設計時(architecture CA-U-12) |
| CAPI-U-6 | 終了通知の送信開始後の取り消しが削除を止めないことの Admin View での示し方。取り消し完了の確認方法(読み取りの間隔) | Admin API・Web 設計時 |
| CAPI-U-7 | **解消**(ユーザー回答 2026-11-16)。ロック解放の保護は、現状の実装を承認した: `acquired_at` が直近 60 秒(仮値)以内のロックは解放しない。受付と解放の直列化はしない。リース切れの `running`(`source_delete` を含む)は解放して、ジョブを `failed` にする。`queued` のロックと受付途中のロックを解放の対象外とすること(CAPI-P-6、architecture CA-P-47)は、2026-11-16 に承認済み。60 秒は仮値のまま。旧: ロック解放の対象の細部(直近の長さ、保護の方法、`source_delete` の `running` と `owner` が自分以外のロックの扱い) | 解消(ユーザー回答) |
| CAPI-U-8 | **解消**(ユーザー回答 2026-11-16)。`external_id` に影響する設定(FS のルートなど)を変えたときは、移行処理・警告を置かない(FS 設計書 2.4 のとおり)。`connector_type` を登録後に変更できないこと(CAPI-P-9)は、承認 2026-11-16(decisions v0.3 の4章 #7)。旧: `external_id` の導出に影響する `connector_config` の項目を変えたときの扱い(interface 8章) | 解消(ユーザー回答) |
| CAPI-U-9 | 解消(CAPI-K-9。ユーザー回答 2026-11-13。0003 §1)。Crawler にヘルスチェック用の API を置く。`GET /healthz` というパス・メソッド、応答の形、動作は案(CAPI-P-19。承認 2026-11-16 で承認済みの案、4.7)。compose のヘルスチェックの設定は infra 側の前提作業で、本書は決めない。module-structure の CM-U-5 も同様に解消した(CM-K-11、CM-P-27)。番号は残す | (解消済み) |
| CAPI-U-10 | **解消**(v0.6。ユーザー承認 2026-12-05。値は変えない)。**Admin API → Crawler の HTTP タイムアウトは接続 3 秒・応答 60 秒(計 63 秒。Admin API 側の設定。api-base-design 5.6)**、更新・解放の競合の読み直しは `jobs` が 3 回・`sources`(設定の登録・更新)が 5 回(設定可能)で、値を変えない。接続 3 秒と読み直しの回数は確定、応答 60 秒は暫定維持(受付の期限がない。#70)。根拠(1 台の開発用 Mac(Docker VM は CPU 2・メモリ約 3.8 GiB)での測定。通常時の桁の確認): 書き込みの受付の最大は 83 ms(Admin API 経由。Crawler 側のハンドラは、クロール起動が 56〜75 ms、設定の登録が 10〜22 ms、ロック解放が 3〜6 ms)で、応答の 60 秒に対し 700 倍以上の余裕がある。**構造上は、Admin API の 63 秒は Crawler の受付を包含しない**: 受付は Store 層の操作を直列に最大 5 回(クロール起動・ソース削除ジョブ起動)行い、1 操作は 93 秒(30 秒 × 3 回 + 待ち約 3 秒)、5 操作は 465 秒になる(読み取りタイムアウト型の障害を仮定した条件付きの計算値で、保証された上限ではない)。OpenSearch が通常の速さなら受付は ms で終わり、接続できないときは再試行の待ち(約 3 秒)だけで 503 `crawler_unavailable` を返す(実測 2.945 秒)。**OpenSearch が 60 秒停滞すると、Admin API は 59.954 秒で結果不明の 504 を返し、受付は 60.338 秒で成功した**(実測。3.4)。これは結果不明の 504 として受ける設計で、受付に全体の期限を設ける対応は **別 Issue #70**。競合の読み直しは、書き手が通常 1 者のため 1 回で解けるのが通常(計算。競合の周回は実測していない)。実機未確認: 接続タイムアウト型の障害(接続要求が無応答になる。Docker の一時停止・停止では再現できない)、複数の利用者が同時に受付を行うときの競合。旧: 数値(Admin API から Crawler への HTTP タイムアウト、更新・解放の競合の再試行回数)。すべて仮値・設定可能・未決(Indexer K39 に準拠)。受付は Store 層への読み書きを数回行うので、タイムアウトはそれを見込む。実装の既定は、`jobs` の競合の読み直しが 3 回、設定の登録・更新(`sources`)が 5 回(コード上の既定値) | 解消(ユーザー承認) |
| CAPI-U-11 | **解消**(ユーザー指示 2026-11-16「int64 範囲外になるケースは考えなくてよい」。検証を足さず現状のまま。残る論点なし)。旧: `ttl`・`min_delete_count`(旧: `schedule_interval_seconds` も。cron 式に置き換わった)が int64 の範囲外のときの扱い。現状(CAPI-P-28)は範囲を検証せず、400 でなく 500 や実行時の失敗になりうる。`api` で、型として表現できる範囲だけを `reason=format` で弾くかを決める(CA-K-16「範囲は見ない」との関係の整理が要る)。出典: 実装タスクの 0012 §5-8、0022 §3-4 | ユーザー判断、設計書の改版 |
| CAPI-U-12 | **解消**(ユーザー指示 2026-11-16「一旦 10M にしておこう」。10 MiB、仮値。CAPI-P-29。「10M」は 10 MiB であることをユーザーが確認した(2026-11-16))。旧: リクエスト本文の大きさの上限を設けるか、設けるなら値(CAPI-P-28 (a))。内部ネットワークだけに置く前提(3.1)。出典: 実装タスクの 0019 §4-8 | ユーザー判断、設計書の改版 |

### 5.5 既存設計との不整合(I-n)

| ID | 内容 | 本書での扱い |
| --- | --- | --- |
| I-20 | SD v0.8 14.2 の「Admin API が Crawler に中継する操作」の行(クロールの起動、取り消し、ロック解放、突合の起動)に、ソース削除ジョブの起動と、データソース設定の登録・更新・削除がない。SD 14.2 のしきい値の検証の行と 14.4(6) は設定の登録・更新の中継に触れるが、中継操作の行には含まれない。SD 1.2 はソース削除を Crawler のジョブとするが、起動経路を書かない | Q1 に従い、本書で定義する(4.4〜4.6)。SD は廃止予定のため修正しない |

I-20 以外に、今回の範囲で新たな不整合は見つけていない(`rewrite_mode` の追加は I-4、突合ジョブは I-2 で、architecture 13.5 に記載済み)。I-21〜I-29 は未使用。

### 5.6 architecture 13.7「crawler-api への依頼」への対応

| 依頼 | 本書での対応 | 章 |
| --- | --- | --- |
| 受付の拒否条件(ロック保持中・削除中・メンテナンス中) | 409 `lock_held` / `source_deleting` / `maintenance_enabled`。設定がなければ 404 | 4.1 |
| `force_delete`・`rewrite_mode` を手動のみ受け付ける | 起動 API だけが受け取り、定期起動は常に `false`(`rewrite_mode` は案) | 4.1 |
| ロック解放の対象 | 孤児ロックとリース切れの `running`。`queued`・リース期限内の `running`・受付途中のロックは対象外(案。architecture 5.4、CA-P-47) | 4.3 |
| `source_delete` の受付で `status=deleting` を許す | 許す(案。architecture 8.3)。メンテナンス中と `lock_held` は拒否 | 4.6 |
| 「設定の削除」と「ソース削除ジョブ起動」の関係 | 設定レコードだけを削除する API は置かず、ソース削除ジョブ(手順 5)だけが削除する(確定。CAPI-K-8。ユーザー回答 2026-11-13) | 4.5 |
| `source_id` の検証(CA-U-15) | 文字種の案を置いた(CAPI-P-15)。承認(2026-11-16)で案どおり承認。表示用の名前は持たせない(ユーザー回答 2026-11-16。CAPI-U-4 を解消) | 3.2 |
| 設定レコードの `status` は登録・更新で変更不可 | `status` を受け付けず(400)、更新は現在値を保つ | 4.4 |

### 5.7 他文書への依頼

本書では他文書を直さない。本書から architecture への修正要望は、architecture に反映済みで(architecture 13.7)、本書の 3.2・4.2・4.3・4.4.1 は実在の章参照に直した。

| 要望(architecture の箇所) | 反映先 | 残る未決 |
| --- | --- | --- |
| ジョブ記録の書き手(5.3) | architecture 5.3(CA-P-43) | なし |
| 取り消し要求の伝達方式(4.7) | architecture 4.7(CA-P-44。メモリ上のフラグ) | なし |
| `record_type`(`job` だけがジョブ。3.3) | architecture 3.3 | なし |
| Admin API の `loreley-sources` 読み取り(2.1〜2.3) | architecture 2.1〜2.3(CA-P-46。案) | 経路は直接読むことで解消(CAPI-U-2。ユーザー回答 2026-11-16)。Admin API の設計は CA-U-12 |
| `acquired_at` の意味、`queued` のロック、受付途中のロック(5.1・5.4) | architecture 5.1・5.4(CA-P-47。仮値 60 秒は 11章) | なし(CAPI-U-7 を解消。ユーザー回答 2026-11-16) |
| `connector_config` の確定時点(3.2・4.5) | architecture 3.2・4.5(v0.2: 手順 6 の 1 回の読み取りで確定。CA-P-51) | なし |
| `source_id` の文字種(CA-U-15) | architecture 3.2・7.10・CA-U-15 に CAPI-P-15 を案として記載 | 承認(2026-11-16)で案どおり承認。architecture 側の記載は architecture v0.4 を参照 |
| 横断一覧(13.8) | architecture 13.8(CAPI-U-1〜10 と I-20 を掲載) | なし |
| Admin API → Crawler の HTTP タイムアウト(接続 3 秒・応答 60 秒)の根拠(CAPI-U-10) | api-base-design 5.6(v0.4 に反映) | 受付の全体の期限は GitHub Issue #70 |

- v0.4: 実装で決めた内容のうち architecture・module-structure に属するもの(環境変数名、採用値、整合性検査、起動順・停止順、`api` が `ConnectorRegistry` を得る import の経路など)は、architecture v0.4・module-structure v0.5 の側に書く。本書には書かない。
- interface: なし。
- FS・Web 文書: `connector_config` の `validate_config` が、データソース設定の登録・更新の API から呼ばれる(I/O なし、エラーは `config_invalid`)ことを前提にする(interface 8章に既出)。追加の依頼はない。
