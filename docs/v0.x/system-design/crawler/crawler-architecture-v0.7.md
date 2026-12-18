# Crawler アーキテクチャ設計書 v0.7

- 版: v0.7
- 更新日: 2026-12-18(v0.6 は 2026-12-05)
- 前版: `crawler-architecture-v0.6.md`(変更しない。v0.6 の前版は `crawler-architecture-v0.5.md`)
- 位置づけ: Crawler の設計(責務と境界、データモデル、ジョブ、ロック・リース、リトライ・スキップ、Indexer との連携、ソース削除、障害)を、Indexer 設計書と突き合わせたうえで本書だけで読めるようにまとめた設計書。あわせて、Crawler 設計書全体の課題の横断一覧(13.8)を持つ。
- 本書は「案」「推測」「未決」を確定扱いにしない。ユーザー承認済みの事項だけを「確定」とし、本書の確定は Indexer 設計書(`indexer-api-v0.11.md`、`indexer-architecture-v0.12.md`。v0.7 で新版に更新。確定の内容は前版から引き継がれている)・PD v0.19 でユーザーが承認済みの事項と、ユーザー回答(Q1〜Q3、2026-11-13 の 2 点(CA-K-21・CA-K-22)、および v0.7 でタスク `20261217_create_web_connector` のユーザー回答(CA-K-23〜25))の内容に限る(13.2)。SD v0.8 の「案」と、Indexer 設計書の「案(Indexer 実装で採用中)」は案のまま扱う。数値は「仮値・設定可能・未決」とする(CA-U-1)。v0.3 までの本書の「案」(CA-P)は、2026-11-16 のユーザー承認で「承認済みの案」になった(下の v0.4 の改訂)。承認は確定(CA-K)への格上げではない。
- v0.7 の改訂(2026-12-18。出典: タスク `20261217_create_web_connector`(Web Connector の実装。要件定義 `agent_tasks/20261217_create_web_connector/0000-requirements-definition.md`)と、Web Connector 詳細設計書 `connector/connector-web-v0.4.md`(以下 connector-web)の 16章(他文書への追従改訂の一覧)。Web Connector の追加に伴う共通部分(interface v0.4)の変更への追従):
  - **ユーザー回答(確定。CA-K-23〜25)**: 作業記録 `agent_tasks/20261217_create_web_connector/0008-u1-answers-and-r6b.md`(Q-40-1: 列挙中の HTTP 取得に限り Connector 内の上限つきのリトライ。尽きたら列挙の `Failed`)、`0011-u2-answers-and-followup-checks.md`(回答 3: 取り消しは中断の問い合わせ関数 (B)。interface・architecture の変更を承認。例外の変換と保護ラッパで `ConnectorInterrupted` を通し、取得中は確認点を通してスキップ・リトライの対象にしない)、`0013-d3-rereview-and-u2-followup.md`(追加回答 1: 認証値で範囲外にした URL の件数を `Completed` に載せ、`crawl` がジョブ記録の `warnings` に記録する)。connector-web の CW-K-7・16・22、interface v0.4 の CI-K-11・12・14 に対応する。
  - **案(ユーザー未確認。connector-web の案に依存し、設計 PR のマージで承認。U3(2026-12-18)でユーザーが PR マージで承認と回答。個別の承認ではない。CA-P-79・80)**: `ConnectorInterrupted` を `crawl` の 1 か所(`CrawlExecutor` の異常終了の処理)で確認点に変え、`cancelled`・`lock_lost`・`internal_error` に振り分けること、中断の問い合わせ関数の中身(所有と取り消しのメモリ上の確認だけ。メンテナンスフラグを含めない)(connector-web CW-P-38)。警告コード名 `secret_urls_excluded` と項目 `count`(connector-web CW-P-42)。
  - **導出**: 3.2 の `connector_type` の `web` を「将来」から登録済みの種別に改めた(Web Connector が要件 0000 で実装の対象になった。connector-web 1章・18.2 の CW-K-1)。11章の Web の仮値は connector-web 3.1・3.3 を正本として参照する。
  - **変更した節**: 冒頭(区分の凡例・ID 体系・関連文書)、3.2、3.3.1(警告コード)、4.5(手順 8・10)、4.6(確認点)、4.7(Connector の中断)、6.1(Connector 内リトライの例外)、6.2、6.3、11章(Web の仮値の参照)、13.1、13.2(CA-K-23〜25)、13.3(CA-P-79・80)、13.6、13.7、13.8(CI-U・CW-U・I-40〜49・CM-U-8 の状態、CW-U-21〜30・I-45〜49・I-12 の追加)。**他の節・ID は v0.6 のまま**。
  - 新規 ID: CA-K-23〜25、CA-P-79・80。更新: CA-P-18(例外の注記)、CA-P-36(`web` の位置づけ)、CA-P-73(警告コードの追加)。
  - **U3 の回答の反映(2026-12-18。作業記録 `agent_tasks/20261217_create_web_connector/0019-u3-answers.md`)**: (1) 回答 1: I-12 を解消にした(Web の正規化がクエリの `\` を `%5C` に符号化する。connector-web CW-K-28。13.8)。(2) 回答 6: robots.txt を既定で守ること(CW-K-30)・サイトマップは MVP の対象外であること(CW-K-31)が確定した(13.8 の CW-U-4・5)。回答 2 の固定拒否の追加(CW-K-29)は connector-web だけに関わり、本書は変えない。(3) 回答 7: CA-P-79・80 は案のまま、ユーザーが「設計 PR のマージで承認」と回答した(個別の承認ではない)。(4) 関連文書の Indexer 設計書の参照を、同じタスクの新版(indexer-api v0.11、indexer-architecture v0.12)に更新した(本書が参照する節番号・K 番号は新版でも同じ)。
  - **PR #122 のレビュー対応**: 13.8 の CW-U-21〜30 の行に、CW-U-21・22(1 要求の期限の保証)が実装フェーズ冒頭の必須の技術検証のゲートで、成り立たなければ実装を止めてユーザーとの設計判断に戻ることを書き足した(connector-web 18.4。逃げ道は未検証の候補で承認に含まれない)。
- v0.6 の改訂(2026-12-05。出典: タスク `20261202_review_timeout_design`(GitHub Issue #13「全体のタイムアウト設計を見直す」)の、計算による整合確認と、1 台の開発用 Mac(Docker VM は CPU 2・メモリ約 3.8 GiB)での実測。**実測は通常時の桁の確認**で、統計的な保証ではない。**値は変えない**):
  - **ユーザー承認(2026-12-05)**: 見直しの対象 58 項目(Web・Admin API・Crawler・Indexer・compose・Nginx のタイムアウト・再試行・猶予)の値を、すべて変えないことを承認した(「値を変えない」ことの承認で、各値の妥当性の確認とは別。値では直らない問題は、別 Issue で扱う。次の「確定の区分」)。本書に関わる Crawler の時間・回数の値(11章)も、値は変えない。**確定の対象は時間・回数の値で、件数・容量の上限(バッチ・原本・列挙)は対象外**(従来どおり仮値)。
  - **確定の区分**(PR #73 のレビューを受けて統一。区分の正本は api-base-design v0.4 の改訂履歴の「確定の区分」。出典: 作業記録 0014 の 3 章): 「値を変えない」ことの承認と、各値の妥当性が確認されたこととは別である。本書に関わる Crawler の項目は次のとおり。**確定**(実測または計算で妥当性を確認し、根拠を 11章に書いた): Indexer API 別のタイムアウト、Store 層・ハートビート用クライアントのタイムアウト、ハートビートの値、Indexer クライアントの接続 10 秒、競合の読み直し・書き込みの回数、全件走査・削除の設定、ポーリング、Job Runner の走査間隔、停止の時間予算(全体は実測 6.1 秒で確認。個々の 10 秒・5 秒は `main.py` の固定値(仮値))・`stop_grace_period`・`HEALTHCHECK`。**暫定維持(別 Issue)**: 受付途中の猶予 60 秒(受付に期限がない。#70)、共通のリトライ 3 回・待ち 1 秒 → 2 秒(Indexer の再起動に耐えない。#71)。**未確認・現行値維持**: Scheduler の判定周期 30 秒(測定も計算もしていない。スケジュール実行は対象外。追加の実測は求めない)。**対象外**(確定の対象にしていない): 件数・容量の上限(バッチ・原本・列挙など)。
  - **計算値の位置づけ**: 本書に出る、受付の窓 約 216 秒(30 + 93 + 93)、Store 層の 1 操作 約 93 秒・5 操作 約 465 秒・回復の 2 操作 約 186 秒、Indexer 呼び出しの `delete_documents` の 5,760 秒・通常クライアントの 180 秒・`delete_by_query` の 1,800 秒、`last-seen` の約 183 秒は、読み取りタイムアウト型(または接続タイムアウト型)の障害を仮定した条件付きの計算値で、保証された上限ではない。読み取りタイムアウトは処理全体の期限ではなく、応答が少しずつ届けば延びる。ロック作成後に応答が失われた場合なども計算に含めていない。#70 の設計で受付の期限を設けるまで、保証された上限として扱わない。すべての経路の上限を計算し直してはいない。
  - **根拠の追記**: 11章に「根拠(v0.6)」を足した(Indexer API 別のタイムアウトの余裕の倍率、共通の再試行、Store 層・ハートビート用クライアント、競合の再試行 3・5・3 回、Indexer クライアントの接続 10 秒、全件走査の要請 60 秒、猶予 60 秒、ポーリング・走査の間隔)。5.3(ハートビート)、5.9(競合の再試行の回数)、6.1(再試行の根拠と限界)、10章(停止・回復の実測)にも、該当する根拠を書いた。
  - **訂正**: (1) **起動時の回復の見積もり**(5.8・10章): 「最悪 約 93 秒の約 2 回分」を、最小構成(回復する対象がない)の 2 操作は ms、前回クラッシュの典型は 5 操作、OpenSearch が停滞すると 1 操作が約 93 秒で失敗してプロセスが終了し、**約 100 秒周期で再起動を繰り返す**、通常は `docker restart` のコマンドが返ってから約 3 秒後(開始からは約 4〜5 秒)に受付を再開する、に改めた。(2) **`delete_documents` のタイムアウト 4,200 秒の根拠**(11章): 「600 秒 × 6 = 3,600 秒に余裕を足した値」を、「`delete_by_query` が 600 秒 × 6 周 = 3,600 秒、Indexer の通常の呼び出し 24 回(6 周 × 4 回)が、読み取りタイムアウト型の障害を仮定して 1 回 90 秒ずつで 2,160 秒、全体の計算値は 5,760 秒(接続タイムアウト型を含めると、通常クライアントは 180 秒(接続 30 + 読み取り 30 の各試行を数えた値)、`delete_by_query` は 1,800 秒(接続タイムアウトだけが 3 回続く型の値)になり、さらに長い。実機未確認。いずれも保証された上限ではない)で、4,200 秒はこれを包含しない。通常時の余裕(実測 1.49 秒)を根拠に確定した」に改めた。
  - **運用上の注意と対応方針(クロール中の Indexer の再起動)**(6.1・9章): Crawler の Indexer 呼び出しの再試行(3 回・待ち 1 秒 + 2 秒 = 約 3 秒)は、Indexer の再起動(停止から受付の再開まで約 4〜5 秒)に耐えない。**クロールの最中に Indexer を再起動・停止すると、約 3〜5 秒後にジョブが `failed`(`indexer_unavailable`)になる**(実測)。ユーザー承認(2026-12-05。J1=A)により、値は変えず、**運用の注意(クロール中に Indexer を再起動しない。失敗したら Indexer が healthy になってからクロールを再実行する)を書き、Indexer 専用の再試行設定を設ける対応は別 Issue #71 の案**とした(再試行の設定は Store 層と共通の 1 組のため、共通の値を延ばすと、OpenSearch が止まったときの Store 層の失敗の通知まで延びる)。
  - **別 Issue**(ユーザー承認 2026-12-05): #70(Crawler の受付に全体の期限を設け、結果不明の 504 を減らす。猶予 60 秒に対する受付の窓の縮小を含む)、#71(Crawler → Indexer の再試行を Indexer の再起動に耐える長さにする)、#72(全体の期限がない 3 箇所。Crawler には関係しない)。
  - **実機未確認**(測れなかったもの): 接続タイムアウト型の障害(接続要求が無応答になる。Docker の一時停止・停止では再現できない)、DNS の遅延、受付の窓の途中でロックが孤児に見える挙動、Indexer の 183 秒を超える停止、長い HTTP リクエストの最中の Indexer の停止、ジョブ削除ワーカーの 1 サイクル、並行する複数の利用者の負荷(負荷試験は対象外)。
  - **解消した ID**: CAPI-U-10(crawler-api v0.6)。**一部解消**: CA-U-1(時間・回数の値は、Scheduler の判定周期(未確認・現行値維持)を除いて確定。13.4)。新規 ID: なし。他の仕様は変えていない。
  - **変更した節**: 冒頭(版・前版・関連文書の参照)、5.3・5.8・5.9、6.1、9章、10章、11章、13.1(v0.6 の確認)、13.4(CA-U-1)、13.7(crawler-module-structure の追従)、13.8(CA-U-1・CM-U-6・CAPI-U-10)。**他の節・ID は v0.5 のまま**。PR #73 の外部レビューへの対応(2026-12-05。値は変えない)として、上の「確定の区分」「計算値の位置づけ」を足し、11章の表現を揃え、crawler-module-structure の参照を v0.7 にした。
- v0.5 の改訂(2026-12-02。出典: タスク `20261202_add_datasource_description` の作業記録 `0001-requirements-confirmation.md`(ユーザー回答。以下「0001」)、`0002-work-plan.md`(以下「0002」)、実装の記録 `0003-implement-store-and-crawler.md`。データソース設定に説明(`description`)を任意項目として追加する):
  - **ユーザー回答 2026-12-02**(0001 の Q1・Q2。確定(`-K-`)への付け替えではない。承認済みの案でもない): 説明は**任意**の項目で、上限は **1,000 文字**、**改行を含められる**。前後の空白は除去し、除去した結果が空なら null(未設定)にする。MCP Server・Search View は実装しない(Store への保存と設計書への追記まで)。
  - **案(実装で決めた内容。CA-P-78。ユーザー回答の範囲外の細部。ユーザーの確定でも承認済みの案でもない)**: (a) Crawler が検証するのは、文字列または null であること(違反は `type`)と、孤立サロゲートを含まないこと(`format`)だけ。上の 1,000 文字の上限・空白の除去・空の null 化は **Admin API の責務**で、Crawler は値をそのまま保存する(`ratio_threshold` の範囲を Admin API だけが検証するのと同じ分担。CA-K-16)。(b) マッピングは `text`・`index: false`(検索・絞り込みに使わない。保存と取得だけ)。`loreley-sources` は `dynamic: strict` のため、項目の追加が要る。既存の環境には `init-indices.sh` の `extend_mapping`(`loreley-jobs` と同じ方法)で足す。(c) 保存値の読み方: 項目がない(旧レコード)・null は null(未設定)として正常に読み、文字列はそのまま、ほかの型は形式不正。(d) 比較と通知: 登録・更新が「同じ内容」かの判定に説明も含める。説明は、クロール・削除の判断に使わず、Indexer への開始通知と `settings_snapshot` にも含めない(`settings_snapshot` は 6 項目のまま)。
  - 変更した節: 冒頭(区分の凡例、ID 体系、関連文書)、3.1(マッピングの表、`dynamic`、既存の環境への反映)、3.2(項目表、説明の検証・読み方・通知に含めないこと)、7.4(スナップショットに含めない)、12章(#44 を追加)、13.3(CA-P-78 を追加)、関連文書の参照(`crawler-api-v0.5.md`、`crawler-module-structure-v0.6.md` に更新)。
  - 新規 ID: CA-P-78。解消・更新した ID: なし(CA-P-49 の `dynamic` と `loreley-sources` の項目は、実装を反映して注記した)。他の仕様は変えていない。
  - 実機での確認(2026-12-02。結合テスト `tests/integration/crawler/test_01_startup.py` の新規テスト。Crawler 結合テスト 17 passed): (i) 旧定義(`description` なし・`dynamic: strict`)の `loreley-sources` に説明つきの書き込みをすると、OpenSearch が 400 で拒否する。(ii) `init-indices.sh` を再実行すると、`description` が `text`・`index: false` で足され、`dynamic` は strict のまま、既存項目の型は変わらず、説明つきの書き込みが 201 で通る。なお、「再実行しないと Crawler の登録・更新が 500 になる」は、(i) の 400 拒否からの導出で、Crawler が 500 を返すことまでは実機で確認していない。
- v0.4 の改訂(2026-11-16。出典: ユーザー指示 2026-11-16「未確認事項について、設計書は承認する。2設計書の改版に反映する(判断待ち 2『設計書の改版』の意)。それ以外は別タスク(判断待ち 3〜5)」と、作業記録 `agent_tasks/20261113_implement_crawler/0023-approve-and-revise-design.md`(以下「0023」)。実装タスクは `20261113_implement_crawler`):
  - **承認の反映**: 上の指示の「未確認事項」は STATUS.md の「ユーザー判断待ち」の項目で、その 1『設計書の承認』により、Crawler 設計書の現行版全体(architecture・crawler-api・module-structure・decisions と、connector 配下の interface・file-system・web)が承認された。これまで「案」(CA-P)だったものは**承認済みの案**(変更にはユーザー判断が要る。確定(CA-K)ではない)として扱う。decisions v0.3 の 4章『ユーザー判断待ち』の表の ID 列と、CM-U-4・CA-U-3(作業記録 `agent_tasks/20261113_implement_crawler/0021-final-summary.md` §2 の12件)は、**設計書の案どおりで承認**された(実装も案どおり)。ID は付け替えず `-P-` のままにする。対応する未決(CA-U)の行には、13.4・13.8 で「案どおり承認」と付けた(CA-U-2・3・4・6・7・15・16・17・19)。CA-U-19(0 件列挙のときの削除の保留)は選択肢 (a)「現状維持(0 件を異常とせず、警告(CA-P-52)で気づけるようにする)」で承認され、(b)(c) は採用しない。**この ID 列と CM-U-4・CA-U-3 にない未決は、新たに解消していない**(未回答の判断を承認扱いにしない)。infra の前提作業(3.1、10章)は、ユーザー指示 2026-11-16「それ以外は別タスク」(判断待ち 3〜5)に従い、この改版では扱わない。
  - 承認で**変わらないもの**: 確定(CA-K)の定義(ユーザー回答・既承認文書の引用)。承認済みの案を CA-K に付け替えていない。ID 列にない未決は未決のままにした(承認の時点の記述。CA-U-5・8・9・13 と CA-U-14 の Crawler 側は、下の追補(2026-11-16)のユーザー回答で解消した): CA-U-1・5・8・9・10・12・13・14(対応する CA-P が承認済みでも、残る論点を 13.4 に一文で書いた)、実機でしか確認できない CA-U-18、Admin API 設計時に決める CAPI-U-1 の Admin API 設計の不在。仮値(数値)は「仮値・設定可能」のまま(承認は仮値の確定ではない。実装の既定値は 11章と `apps/crawler/README.md` 4章)。
  - **実装で決めた内容の反映**(実装タスク 20261113_implement_crawler。ユーザー指示 2026-11-16 で反映): `apps/crawler/` の実装で決めたことを CA-P-56〜CA-P-76 として足した(Store 層の結果区分と例外、応答喪失後のリトライ、読み取りの規則、状態遷移の補足、メンテナンスフラグの確認位置、記録の整理の種別ごとの判定、件数の不変条件の確認位置、終了通知・ポーリング・警告の具体、ソース削除・Scheduler の補足、起動順・停止の時間予算・整合性検査・採用した仮値)。これらは**実装で決めた案**で、ユーザーの確定ではなく、上の承認の対象(v0.3 までの内容)にも含まれない。挙動の正本は実装(`apps/crawler/`、`apps/crawler/README.md`)。
  - 変更した節: 冒頭(区分の凡例)、2.5、3.1、3.2、3.3.1、3.3.3、4.2、4.3、4.5〜4.8、5.1、5.3〜5.5、5.8、5.9(新設)、6.1、6.3、6.4、7.5〜7.9、8.1、9章(9.1 を新設)、10章、11章、12章(#24 の修正、#40〜#43 の追加)、13.1〜13.5、13.7、13.8、関連文書の参照(新版の名前に更新)。
  - 新規 ID: CA-P-56〜CA-P-76、CA-U-20(8.1 の設定が先に失われた場合の復旧手段。下の追補で解消)。承認で解消した ID: CA-U-2・3・4・6・7・15・16・17・19(案どおり承認。行は残し、内容に注記した。ID は付け替えない)。
  - **追補(2026-11-16。出典: ユーザーの回答。作業記録 0024)**: 0023 の確認への回答で、(1) 承認の範囲の解釈(現行版全体を承認、`-P-` は承認済みの案、ID 列にない `-U-` は未決、CA-U-19 の案 (a) は Web Connector にも及ぶ)は「上の解釈でよい」とされた。(2) **CA-U-20 は「滅多に起こらないので、シンプルな形がいい」として解消**した(専用の復旧経路を置かない。13.4)。(3) CAPI-U-11 は「int64 範囲外になるケースは考えなくてよい」、CAPI-U-12 は「一旦 10M にする」として解消した(crawler-api v0.4 の追補。13.8)。いずれもユーザーの個別判断で、確定(`-K-`)への付け替えではない。数値(10 MiB)は仮値。
  - **追補(2026-11-16。出典: ユーザーの回答。作業記録 0025)**: 未決事項の対話でのユーザーの回答を反映した。回答は具体的な選択なので「案どおり承認」「ユーザー回答 2026-11-16」と書く。確定(`-K-`)への付け替えではない。ID は付け替えず、行は残し、内容に「解消(ユーザー回答 2026-11-16)」と注記した。版は上げず、その場で更新した。
    - **定期起動の周期を cron 式に置き換えた(CA-U-8 を解消。CA-P-12)**: 設定項目 `schedule_interval_seconds`(間隔(秒))を廃止し、`schedule_cron` に置き換えた(3.1、3.2、4.3、10章、11章、12章)。**ユーザー回答の範囲**: cron 式、標準の 5 項目(分 時 日 月 曜日。秒なし)、タイムゾーンは Crawler の環境変数 1 つ(全ソース共通)、項目名 `schedule_cron`、cron 式の解釈にライブラリを使う、Crawler が動いていない間(停止・再起動・回復中)に過ぎた時刻は再開後も起動しない(旧: 再開後に 1 回だけ起動するから変わった)。**ユーザーが回答していないのは、メインの提案(ユーザー未確認。CA-P-77)**: `@daily` などの別名を受け付けないこと、環境変数名 `LORELEY_CRAWLER_TIMEZONE`、IANA 名・未設定は UTC、空白 1 つ区切り・前後空白なし・512 文字以内の絞り込み、起動の判定の実装(メモリ上の前回の判定時刻。ジョブ記録の `queued_at` は使わない)、夏時間の扱い。実装で決めた内容(ユーザー回答ではない): 前回の判定時刻の初期化と進め方、夏時間の補正(CA-P-77)。
    - **解消(ユーザー回答 2026-11-16)**: CA-U-8、CA-U-13(回復時に確認結果の区分を書かない。案どおり)、CA-U-5(ジョブ記録は MVP では自動で消さない。運用で手動整理し、自動の整理は後から追加する)、CA-U-4 の残り(`error_count` は抽出失敗の件数のまま。「利用者への表示」は CA-U-12 に委ねる)、CA-U-9(テストベクタは Crawler 側だけ。実 Indexer との `document_id` の一致は別タスクの結合テストで確認する)、CA-U-14 の Crawler 側(CM-U-9。未設定の Indexer の上限は警告を出して検査を省略する。環境変数名は現状のまま。compose で両者に同じ値を渡す定義は、CA-U-14 の運用部分として別タスクに残る)、CAPI-U-2(設定の取得・一覧は Admin API が `loreley-sources` を直接読む。CA-P-46 の案どおり)、CAPI-U-7・8・4 の残り(crawler-api の追補のとおり)、CA-U-7・CI-U-4 の残り(識別子エラーは警告のみ。現状どおり)、CI-U-6(事前確認を置かない)。CI-U-1・3 の残りは interface、CM-U-3・9 は module-structure の追補のとおり。CA-U-20・CAPI-U-11・12 は上の追補(作業記録 0024)で解消済みで、今回の変更はない。
    - 新規 ID: CA-P-77(提案。ユーザー未確認。上の cron 式の細部)。置き換わった ID: CA-P-12(間隔(秒)から cron 式へ)。13.4・13.8 の該当行を更新し、なお未決のまま残る論点を 13.4 に一文で書いた。
  - 設計の方針は変えていない。ただし、実装が v0.3 の字義から変えた箇所は、その節に理由を書いた: 6.4 の記録の整理の判定(CA-P-70)、4.2 の `queued` -> `failed`(CA-P-60)、5.5 のロック文書を削除しない場合(CA-P-62)。他文書(crawler-api・module-structure・FS)に属する実装の決定は、それぞれの新版が扱う。
- v0.3 の改訂(ユーザー回答 2026-11-13。出典は `agent_tasks/20261113_implement_crawler/0003-plan-approval-and-healthz-update.md`(以下「0003」)の §1): 完了条件 9「起動確認」の方法についての質問に対し、ユーザーが「`/healthz` を追加する」と回答した(2026-11-13)。ヘルスチェックの要否(CAPI-U-9、CM-U-5)の解消はこれによる。Crawler にヘルスチェック用の API を置くことが確定した(ユーザー回答)ことへの追従だけ。**CA-K は追加しない**(確定の記録は module-structure v0.4 の CM-K-11 と crawler-api v0.3 の CAPI-K-9。確定は「置く」ことだけで、`GET /healthz` というパス・メソッド、応答の形、動作などの詳細は案)。
  - 変更した節: 10章(起動順の後にヘルスチェックの 1 項目を追記)、13.8(横断一覧の CAPI-U-9・CM-U-5 を「解消」に)、関連文書の参照(module-structure v0.4、crawler-api v0.3、decisions v0.3)。他の仕様は v0.2 から変えていない。
  - 新規 ID・解消した CA-* の ID: なし(本書の ID は変更しない)。
- v0.2 の改訂: 外部レビュー(ユーザーが 2026-11-13 に提示)の指摘のうち妥当なものを反映した改版。ユーザーが確定したものだけを確定とし、それ以外は案・未決のままにした。
  - 設定の読み取りを 1 回にする(4.5 の手順 6 で、`running` への遷移の後に `connector_config` も同じ版で確定する。読み取りの失敗は `running` からの `config_invalid`。診断用の読んだ版は `settings_snapshot` の外の `settings_source_updated_at`。3.2、3.3.1、4.5、7.4。CA-P-51)。
  - 0 件列挙の観測性(`warnings` への警告。7.7。CA-P-52)。削除を保留するかは新規の未決(CA-U-19)。
  - 確定(ユーザー回答 2026-11-13。作業記録 0010): 索引・マッピングの作成担当は `opensearch-init`(3.1。CA-K-21。CA-U-11・I-6 は解消)、データソース設定の削除はソース削除ジョブの起動(3.2、8章。CA-K-22)。
  - Repository の全件走査・ID のバルク削除・走査前の refresh の契約(3.1、6.4。CA-P-53)、ソース削除の順 3 の条件指定の削除(8.1。CA-P-54)。
  - 識別子エラーが削除判定に与える影響の明記(7.7)。CA-U-7 に選択肢を追記。
  - Crawler の起動時の整合性検査(10章、11章。CA-P-55)。CA-U-14 に追記。
  - 新規 ID: CA-K-21・22、CA-P-51〜55、CA-U-19。解消: CA-U-11、I-6。更新: CA-U-7、CA-U-14、CA-U-18、CA-P-14・36・37・49。関連文書に `crawler-design-decisions-v0.1.md` を追加。他文書への依頼は 13.7。

区分の凡例(Indexer 設計書に合わせる):

| 区分 | 意味 |
| --- | --- |
| 確定 | ユーザーが確定した事項(出典を書く)。2026-11-16 の承認でも定義は変えない(承認済みの案を「確定」に付け替えていない) |
| 案(承認済み) | v0.3 までの `CA-P-1`〜`CA-P-55`。2026-11-16 のユーザー承認により承認済みの案になった(変更にはユーザー判断が要る。確定(CA-K)ではない)。ID は `-P-` のまま。本文中の「案」「最終決定は CA-U-n」のうち、13.4 で「案どおり承認」と付けた行に対応するものは、案どおりで承認された |
| 案(実装で決めた内容) | v0.4 で追加した `CA-P-56`〜`CA-P-76`。実装タスク(`20261113_implement_crawler`)で決めた内容を、ユーザー指示(2026-11-16)で設計書に反映した。ユーザーの確定でも、承認済みの案でもない |
| 提案(ユーザー未確認) | 追補(2026-11-16)で追加した `CA-P-77`(crawler-api の `CAPI-P-30`、module-structure の `CM-P-38` も同じ)。ユーザーの回答を受けて、メインが整理した細部と、実装で決めた細部。ユーザーは確認していない。承認済みの案でも、確定でもない |
| 案(実装で決めた内容。v0.5) | v0.5 で追加した `CA-P-78`(説明 `description` の追加。crawler-api の `CAPI-P-31`、module-structure の `CM-P-39` も同じ)。ユーザー回答 2026-12-02(任意・1,000 文字・改行可・前後空白除去・空は null)の範囲外の細部を、実装タスク(`20261202_add_datasource_description`)で決めたもの。ユーザーの確定でも、承認済みの案でもない。ユーザー回答の部分は「ユーザー回答 2026-12-02」と書き、`-K-` には付け替えない |
| 案(v0.7。ユーザー未確認) | v0.7 で追加した `CA-P-79`・`CA-P-80`。connector-web の案(CW-P-38・42)に依存する。ユーザーの確定でも承認済みの案でもない。U3(2026-12-18。作業記録 0019 の回答 7)でユーザーが「設計 PR のマージで承認」と回答した(個別の承認ではない。マージまでは案) |
| 未決 | 決めていない。承認で解消しないもの(案の無い未決、実機でしか確認できない項目、ユーザーの個別判断が要るもの)は未決のまま |
| 推測 | 根拠が弱い想定。推測と注記した事項 |
| 導出 | 他の仕様から導いた事項(明示された記述がなく、本書で導いた事項) |

ID 体系: 本書の確定・案・未決は `CA-K-n` / `CA-P-n` / `CA-U-n`(`CA-P-56`〜`CA-P-76` は v0.4 で追加した実装で決めた内容。`CA-P-77` は追補(2026-11-16)で追加した提案。`CA-P-78` は v0.5 で追加した、説明の追加の実装で決めた内容。`CA-P-79`・`CA-P-80` は v0.7 で追加した、ユーザー未確認の案)。既存設計との不整合は `I-n`(本書の予約範囲は I-7〜I-9。I-1〜I-6 の定義は 13.5(I-6 は v0.2 で解消)、interface の I-10〜I-12 と connector-web の I-40〜I-49 は 13.8 に載せる)。interface の `CI-K` / `CI-P` / `CI-U` は `connector/connector-interface-v0.4.md` のもの。connector-web の `CW-K` / `CW-P` / `CW-U` は `connector/connector-web-v0.4.md` のもの。

関連文書:

| 文書 | 内容 | 本書との関係 |
| --- | --- | --- |
| `crawler/connector/connector-interface-v0.4.md`(以下 interface) | Connector の抽象、`external_id`・`document_id`・`content_hash` の規則、エラー分類名と属性、`interrupt`・`ConnectorInterrupted`、`Completed` の件数 | 識別子規則とエラー分類名の正本。本書は再掲せず参照する |
| `crawler/crawler-api-v0.7.md` | Admin API -> Crawler の契約 | 本書はジョブ側の挙動だけを書く |
| `crawler/connector/connector-file-system-v0.4.md`、`connector-web-v0.4.md`(以下 connector-web) | Connector 固有の設定・列挙・取得 | `connector_config` は本書では不透明に扱う。connector-web 16章が v0.7 の改訂の出典 |
| `crawler/crawler-module-structure-v0.8.md` | モジュール構成 | 本書の責務・並行モデルの要件を実装に落とす |
| `crawler/crawler-design-decisions-v0.6.md`(以下 decisions) | 実装着手のための短い決定事項の文書(採用方針、ユーザー確定事項、実装着手を妨げる未決、実装者が決めてよい事項) | 本書と各設計書の要約で、理由・詳細は本書が正(食い違えば decisions を直す) |
| `indexer/indexer-api-v0.11.md`(以下 api) | Crawler -> Indexer の契約(v0.11 で `source_updated_at` が任意に) | 契約は再掲せず参照する。本書は呼び出し順と Crawler 側の扱いを書く |
| `indexer/indexer-architecture-v0.12.md`(以下 arch) | Indexer の設計(K 番号、P 番号、U 番号) | 同上 |
| `api/admin/admin-api-v0.7.md`、`ui-admin/ui-admin-functions-v0.5.md` | Admin API・Admin View(`web` の種別、警告 `secret_urls_excluded` の表示) | 本書は参照するだけ(3.3.1 の警告の表示はこれらが扱う) |
| `apps/indexer/README.md` 3・6・9 章、`apps/indexer/src/loreley_indexer/infrastructure/opensearch/jobs.py`、`common/locks.py`、`infra/opensearch/schema/jobs.json` | Indexer 実装の事実の確認元(13.1) | ロック文書・メンテナンスフラグの形式の確認 |
| `apps/crawler/`(実装)、`apps/crawler/README.md` | Crawler の実装と、起動・設定・運用の手順(環境変数の一覧は 4章) | CA-P-56 以降(実装で決めた内容)の正本。挙動が本書と食い違えば実装が正で、本書を直す |

決定事項の出典として、SD v0.8(1.2、1.3、3.1、3.3、4.1〜4.7、14 章)と PD v0.19(4.1、4.7、4.8、5.1、5.2、9.2)を参照した。SD v0.8 は廃止予定のため、本書は自文書で完結させ、SD への参照は出典の注記にとどめる。

---

## 1. 位置づけと前提

### 1.1 範囲

- 本書が定める: ジョブの状態と遷移、ロック・リース・ハートビート、リトライ・スキップ・連続 20 件の規則、スキップ記録、登録結果の集計、削除結果の確認結果の区分、`loreley-sources`・`loreley-jobs` のデータモデル、Crawler -> Indexer の連携(呼び出し順・バッチ化・再送・終了通知・ポーリング・エラー別の扱い)、ソース削除ジョブ、障害と再起動。
- 本書が定めない(参照のみ): Indexer API の契約(api)、`external_id` 規則・`document_id` 算出・`content_hash`・エラー分類名(interface)、Admin API -> Crawler の契約(crawler-api)、Connector 固有の設定・列挙・取得(各 Connector 文書)、Python のモジュール構成(crawler-module-structure)。

### 1.2 前提

- MVP は単一ホスト・単一 Crawler・単一 Indexer・直列実行・認証なし(プロダクト設計の前提)。バックエンドは Python。
- Crawler と Indexer は同じホストの時計で動く(arch 2.5。時刻ずれは想定しない)。
- 数値(バッチ件数・サイズ、タイムアウト、リース時間、ハートビート間隔、ポーリング間隔・上限時間、リトライ回数)は「仮値・設定可能・未決」とする(arch K39 に準拠。11章。CA-U-1)。

### 1.3 本書が正本となる事項

ジョブ状態、ロック・リース・ハートビート、リトライ・スキップ・連続 20 件の規則、スキップ記録、登録結果の集計、確認結果の区分、`loreley-jobs`・`loreley-sources` のデータモデル、Crawler -> Indexer の連携。他文書は参照のみとする。

### 1.4 設計原則(導出)

1. **削除は安全側に倒す**。迷ったときは、ジョブを `failed` にして終了通知で削除させない。誤削除は取り返しがつかず、削除の遅れは次のクロールで取り戻せるため(arch 9.13)。
2. **Indexer に見せる値は固定する**。設定スナップショットと終了通知の内容はジョブごとに固定し、再送では同じ値を送る(CA-K-5、CA-K-6)。
3. **ジョブの status と削除結果は切り離す**(CA-K-4)。ジョブは列挙と登録の結果だけを表す。
4. **Crawler は検索インデックスと `loreley-deletions` を読まない**。Indexer の状態は Indexer API(Status API)だけで知る。
5. **所有権は常に確かめる**。ロックを失った Crawler は、以降 Indexer に書き込みを要請しない(5章)。

---

## 2. 責務と境界

### 2.1 論理構成

```text
Admin API(別コンテナ `api`)
        |  HTTP(クロール起動・取り消し・ロック解放・設定の登録/更新/削除・ソース削除。契約は crawler-api)
Crawler(別コンテナ `crawler`)
 受付 / Job Runner(直列実行) / Scheduler(定期起動) / ハートビート / Indexer クライアント
        |                         |                              |
 データソース                   Indexer(別コンテナ)           Store 層(OpenSearch)
 (Connector 経由。FS は :ro)      HTTP: 開始通知・last-seen・     loreley-sources
                                  バッチ登録・終了通知・Status・    loreley-jobs
                                  ソース削除 1〜3
```

- Crawler は Connector(interface)を呼んでデータソースを列挙・取得し、Indexer に渡す。Connector は Indexer・ジョブ・ロックを知らない(interface 1.4)。
- Admin API は `loreley-jobs` を読み取りのみで直接読み、起動などの操作だけを Crawler に中継する(CA-K-2、CA-K-19)。データソース設定の表示(PD 4.6 の Admin View)のために、`loreley-sources` も読み取りのみで直接読む経路を想定する(案。CA-P-46。直接読むことは、ユーザー回答 2026-11-16 で案どおり承認した。crawler-api の CAPI-U-2 を解消。Crawler に読み取り API は足さない。Admin API の設計自体は CA-U-12)。

### 2.2 責務分担

| 責務 | 担当 |
| --- | --- |
| ジョブ(状態、起動の受付、直列実行)、ロック、リース、ハートビート | Crawler |
| `loreley-jobs` と `loreley-sources` への書き込み | Crawler(唯一)。Admin API は書かない。メンテナンスフラグの書き込み手段だけは別(運用者の手動手順。案。3.4。CA-U-3) |
| `loreley-deletions` と検索インデックスへの書き込み | Indexer(唯一)。Crawler は書かない(期限による削除も要請しない。ソース削除の要請だけが例外。8章) |
| データソースの列挙、原本の取得、定期起動 | Crawler(Connector を使う) |
| `external_id`・`document_id`・`content_hash` の算出と検証、孤立サロゲートの処理 | Crawler(共通処理。interface 5章) |
| リトライ・スキップの判断、連続 20 件の打ち切り | Crawler(6章)。Indexer は文書単位の失敗種別を返すだけ |
| 開始通知・終了通知の送信、Status API のポーリング、結果の要約と確認結果の区分の記録、バッチ応答の集計 | Crawler(7章) |
| 削除の判断(割合ルール、件数照合、対象の決定)、世代の管理、削除の実行 | Indexer。Crawler は関与しない |
| 抽出・正規化、要約、書き込み前のロック所有確認 | Indexer(Crawler は `lock` を要請に添える) |
| しきい値の範囲の検証 | Admin API(CA-K-16)。Crawler は検証しない |
| ジョブ状態・登録結果・削除結果の表示 | Admin API(`loreley-jobs`・`loreley-deletions` を読み取りのみで読む) |
| データソース設定の表示 | Admin API(`loreley-sources` を読み取りのみで読む。ユーザー回答 2026-11-16 で案どおり承認。CAPI-U-2 を解消。CA-P-46) |

### 2.3 インデックスごとの書き込み役

| インデックス | 内容 | 書く | Crawler が読むか |
| --- | --- | --- | --- |
| `loreley-sources` | データソース設定(3.2)。Admin API は表示のために読み取りのみで直接読む(ユーザー回答 2026-11-16 で案どおり承認。CAPI-U-2 を解消。CA-P-46) | Crawler(Admin API は crawler-api 経由で中継) | 読む |
| `loreley-jobs` | ジョブ、ロック文書、スキップ記録、原本サイズ超過記録、メンテナンスフラグ(3.3) | Crawler(メンテナンスフラグだけ運用者の手動手順。案) | 読む |
| `loreley-deletions`(仮名) | 削除の記録 | Indexer のみ | 読まない(Status API 経由) |
| 検索インデックス | 文書の唯一の正本 | Indexer のみ | 読まない |

- `loreley-texts` は使わない。文書の正本は検索インデックスで、Crawler は本文を保存しない(I-3)。
- Indexer は `loreley-sources` を読まず、`loreley-jobs` からはロック文書とメンテナンスフラグだけを読む(arch 2.3)。

### 2.4 通信方針

- Crawler と Indexer は別コンテナで、メッセージブローカーを介さず HTTP で直接通信する(確定。CA-K-1)。内部ネットワークだけで通信し、ホストに公開しない。Indexer API は認証がなく、`DELETE` でソースの全文書を削除できる(api 3.1)。
- Crawler から Indexer への登録は同期 HTTP で、応答を確認しながら進める(api 2)。遅い Indexer がクロール全体の所要時間を決める。MVP では許容する。
- Crawler の HTTP クライアントの要件は 7.10 にまとめる(`DELETE` の JSON ボディを含む)。

### 2.5 時刻の前提

- 時刻はすべて UTC の ISO 8601・ミリ秒精度(例 `2026-11-13T01:02:03.456Z`)で書く(案。CA-P-38)。Indexer が同じ形式に正規化して扱うため(api 3.6)、揃えておくと比較でずれない。
- ロック文書の `lease_expires_at` はタイムゾーン付きでなければならない。オフセットのない値は、Indexer の実装がロックを所有していないものとして扱う(13.1)。
- **読めない日時**(実装で決めた内容。CA-P-59): Crawler が記録から日時を読むとき、タイムゾーンのない値・日時として読めない値のほか、UTC にすると表せる範囲を超える値(例 `9999-12-31T23:59:59-05:00`)も「読めない日時」として扱う。読めない日時の扱いは項目ごとに決める(`lease_expires_at`・`acquired_at` は 5.1。定期起動は、cron 式への置き換え(2026-11-16)で `queued_at` を読まなくなった。4.3)。

---

## 3. データモデル

### 3.1 Repository と索引の作成担当

- Crawler は Store 層(`loreley-sources`、`loreley-jobs`)を Repository インターフェース経由で読み書きする(arch 3.5 と同じ方針)。必要な操作(案。CA-P-37、CA-P-53): ID による取得、存在しない場合だけ成功する作成(`create`)、読んだ版を条件にした置き換え(`if_seq_no`/`if_primary_term`)、読んだ版を条件にした削除、単純な条件での一覧、全件走査と ID のバルク削除(下記の契約)、条件指定の削除(案。8.1 の順 3 が全件走査 + バルク削除で足りるなら置かない。CA-P-54。実装は置いていない。8.1)。
- Indexer 実装の Store 層の操作は、取得・一覧・無条件の保存・条件付きの置き換え・無条件の削除で、`create` と条件付きの削除はない(13.1)。ロックの取得(5.2)には `create` が要るため、Crawler 側で用意する。
- **操作の結果区分と例外**(実装で決めた内容。CA-P-56): Repository の操作の結果は、成功、`Conflict`(409。版条件の不一致)、`NotFound`(記録がない)、`AlreadyExists`(`create` で同じ ID がある)、全体の異常の 5 つの区分で表す。**全体の異常だけは、結果区分でなく例外で伝播させる**(`StoreUnavailableError`。理由名つき。接続できない・タイムアウト・認証や権限の誤り・429・5xx・索引がない・クラスタの制限など)。呼び出し側は個別に処理せず、操作単位でリトライを尽くしたら `store_unavailable` にする(9章)。想定外の 4xx と、応答を解釈できないもの(クエリ・マッピングの誤り、記録の形式不正など、Crawler の不具合の疑い)は、別の例外 `StoreUnexpectedResponseError`(種別名つき)で伝播させ、リトライせずにジョブを `failed`(`internal_error`)にする。理由名・種別名は固定の短い名前だけで、OpenSearch の応答本文・`reason`・記録の内容は含めない(一覧は 9.1)。**記録がない場合の版条件つきの書き込み(置き換え・削除)は `Conflict`** で返る(使い捨ての OpenSearch 3.9.0 で確認。並行時の原子性は未確認で、CA-U-18 のまま)。`NotFound` は、版条件なしの取得・走査の結果区分である。呼び出し側は、`Conflict` も `NotFound` も「条件が外れた」として記録を読み直す。
- **索引とマッピングの作成担当は、既存の `opensearch-init`**(確定。CA-K-21。ユーザー回答 2026-11-13。I-6・CA-U-11 は解消)。Indexer は索引を作らない。`opensearch-init`(`infra/opensearch/schema/`)が、`loreley-sources` の索引を追加し、`loreley-jobs` の定義を拡張して、作成・管理する。現行の `infra/opensearch/schema/jobs.json` は、Indexer が読む 4 項目(`owner`・`job_id`・`lease_expires_at`・`enabled`)だけを定義した、結合テスト用の仮定義(`dynamic: false`)である(13.1)。Crawler が 3.3 の項目を一覧・並べ替えに使うには、定義の追加が要る。そのとき、Indexer が読む 4 項目の型(`owner`・`job_id` は keyword、`lease_expires_at` は date、`enabled` は boolean)は変えられない(型に合わない値は書き込みが拒否される。13.1)。Indexer の結合テストも同じ `jobs.json` を使うので、同時に更新する。`loreley-sources` の索引は、現状作成物がない。これらの変更は、Crawler の実装タスクの前提作業とする(作業記録 0010)。**既存の環境への反映**(案。確定の範囲(作成・管理の担当)は超えない): `infra/opensearch/init-indices.sh` は `create_index_if_absent` で、索引がすでにあれば何もしない(確認済み)ため、`jobs.json` を拡張しても、既存の環境の `loreley-jobs` には入らない。前提作業に、既存の索引への項目の追加(put mapping。`dynamic: false` なので、項目の追加で足りる想定。未確認。CA-U-18)か、開発・検証用の既存ボリュームの作り直しのどちらかを含める。どちらにするかは実装タスクで決める。前提作業には、`infra/opensearch/init-indices.sh` への `loreley-sources` の作成の追加も含める(案。CA-K-21 の確定範囲は超えない)。スクリプトは索引ごとに `create_index_if_absent` を明示的に列挙している(確認済み)ため、`schema/` の定義に加え、呼び出しの追加と、索引名の環境変数(既存の `JOBS_INDEX_NAME` などに倣った名前、例 `SOURCES_INDEX_NAME`。実際の名前は実装時に決める)の追加が要る。
- **マッピングの案**(案。CA-P-49。作成担当は確定(CA-K-21)だが、個々の定義は案のまま。3.2・3.3 の項目から導ける範囲):

  | 索引 | 項目 | 型 | 使う場面 |
  | --- | --- | --- | --- |
  | `loreley-jobs` | `record_type`、`source_id`、`job_id`、`job_type`、`status`、`trigger`、`owner`、`document_id`、`last_job_id` | keyword | 種類・ソース・状態での一覧、スキップ記録の整理(6.4)、ジョブの取得。`owner`・`job_id` は Indexer が読むので keyword で固定 |
  | `loreley-jobs` | `queued_at`、`started_at`、`finished_at`、`heartbeat_at`、`acquired_at`、`first_skipped_at`、`last_skipped_at`、`first_detected_at`、`last_detected_at`、`settings_source_updated_at` | date | 並べ替え(`queued_at` の順の実行)、受付途中のロックの判定(5.4)(定期起動の起点には使わない。4.3。2026-11-16 に置き換わった) |
  | `loreley-jobs` | `lease_expires_at` | date | Indexer が読む。null を許す(`queued` のロック)。型は変えられない |
  | `loreley-jobs` | `enabled` | boolean | Indexer が読むメンテナンスフラグ。型は変えられない |
  | `loreley-jobs` | `settings_snapshot`、`finish_notice`、`registration`、`deletion_summary`、`warnings` | object(索引しない) | 表示用。`_source` から読む(件数が多い ID 一覧を含みうる) |
  | `loreley-sources` | `source_id`、`connector_type`、`status` | keyword | 一覧・絞り込み |
  | `loreley-sources` | `ttl`、`min_delete_count` | long(整数) | Indexer に渡す値の型を保つ |
  | `loreley-sources` | `schedule_cron` | keyword | 定期起動の対象(`schedule_cron` が設定された `active` のソース)の一覧に使う(`schedule_interval_seconds` の置き換えに伴う型。メインの提案。マッピングの最終決定は infra の前提作業。CA-P-77) |
  | `loreley-sources` | `ratio_threshold` | double | 同上 |
  | `loreley-sources` | `updated_at` | date | 更新日時 |
  | `loreley-sources` | `description` | text(`index: false`。検索・絞り込みに使わない) | 保存と取得だけ(`_source` から読む)。v0.5 で追加(CA-P-78。実装で決めた内容) |
  | `loreley-sources` | `connector_config` | object(索引しない) | 不透明 |

  `dynamic` の設定(`strict` にするか)は案のままで、`opensearch-init` の実装時に決める(CA-P-49)。型に合わない値は書き込みが拒否される(13.1)。**v0.5 の注記**(実装の現状。新しい決定ではない): 実装の `infra/opensearch/schema/sources.json` は `dynamic: strict` で、マッピングにない項目を含む書き込みは拒否される。したがって、項目を足す(`description` の追加)ときは、既存の環境の `loreley-sources` にもマッピングを足す必要がある。`init-indices.sh` は、`loreley-jobs` に加えて `loreley-sources` にも `extend_mapping`(`PUT _mapping`。スキーマファイルにあって索引にない項目だけを足す。何度実行しても結果は同じ)を呼ぶ。既存の環境では、更新後に `opensearch-init` を再実行する。**再実行しないと、`description` を含む登録・更新が Store 層の書き込みの失敗(500)になる**(CA-P-78。`apps/crawler/README.md` の記述。OpenSearch が旧定義への説明つきの書き込みを 400 で拒否することは結合テスト `test_01_startup.py` で確認済みで、500 になるのはそこからの導出。Crawler の応答までは実機で確認していない。冒頭の改訂記録を参照)。
- **全件走査・バルク削除の契約**(案。CA-P-53): OpenSearch の通常の検索は、既定で先頭から 10,000 件までしか返さない(`max_result_window`)。スキップ記録・原本サイズ超過記録は、ソースの文書数に比例しうる(想定規模は 1 万〜10 万文書。arch 15.1)ため、`from`/`size` の一覧では取りこぼす。6.4 の整理(一覧 -> 削除)とソース削除(8章)は、次の契約の操作を使う。
  - **全件走査**: 条件に合う記録を、point in time(PIT)と `search_after` で最後まで読む。並べ替えは、一意になるタイブレークを含める。走査は **`record_type` ごとに 1 回ずつ**行い、`skip` と `oversize` を 1 回の走査にまとめない。第一候補は、一意な keyword 項目(`source_id` と 1 種類の `record_type` で絞った上の `document_id`。スキップ記録・原本サイズ超過記録の ID は `skip-{source_id}-{document_id}`・`oversize-{source_id}-{document_id}` で(3.3)、1 ソース・1 種類の中では `document_id` が一意になる。同じソースで `skip` と `oversize` が同じ `document_id` で共存しうるので、両種をまとめて `document_id` で並べると同順位が生じ、`search_after` が取りこぼし・重複を起こす(件数が 10,000 件を超えるときだけ現れる)。導出。Indexer の削除対象の取得が `document_id` ソートを使うのと同じ考え方)。PIT 使用時の暗黙のタイブレーク `_shard_doc` は、OpenSearch 3.9.0 の実機で使えた場合の代替とする(CA-U-18)。ページサイズと PIT の保持時間は仮値(11章)。走査が終わったら、途中で失敗・中断した場合も PIT を閉じる。
  - **走査の前の refresh**: 走査の前に、対象の索引を refresh する(OpenSearch の検索は、書いた直後の記録が見えるとは限らないため)。整理の一覧(6.4)が直前の書き込みを見落とさないようにする。見落としの害は、特にソース削除で記録が孤児として残ること。整理では、今回書いた記録は削除対象でないので、見落としても誤削除にはならない(導出)。
  - **ID のバルク削除**: 一覧した記録の ID を、1 回の件数の上限(仮値。11章)ごとに分けて削除する。部分失敗(一部の ID だけ失敗)は、失敗した ID だけを 6.1 の設定でリトライし、尽きたら Store 層への書き込みの失敗として扱う(`store_unavailable`。9章)。すでに存在しない ID は成功とみなす(導出。再実行で冪等にするため)。
  - Indexer の削除対象の取得(arch K47。確定)は、PIT を使わず、一意な `document_id` ソートの `search_after` だけで読む。本書の PIT の採用はそれとは独立した案で、実機で PIT に問題が見つかれば、PIT なし(一意なソートの `search_after`)でもよい(導出)。
- **一覧・走査の補足**(実装で決めた内容。CA-P-57): (1)走査だけでなく、`from`/`size` の一覧(上限は `max_result_window` に合わせた 10,000 件。実行待ちのジョブ、ロックの一覧、過去のジョブの取得に使う。定期起動の起点の読み取りは、cron 式への置き換え(2026-11-16)で不要になった)も、検索の前にその索引を refresh する。契約に refresh を明記していたのが走査と条件指定の削除だけだったので、補った(直前の書き込みを見落とさないため)。(2)全件走査の並べ替えは、呼び出し側が、**一意な `document_id` で終える**(並べ替えの指定がない走査は拒否する)。ページの境界をまたぐ同順位は検出できず取りこぼすので、呼び出し側(記録の整理・ソース削除)の責任とし、テストで担保する。実機で一意にならなかったとき(同じソース・同じ種別で `document_id` を持たない記録が 2 件以上あるなど)は、`non_unique_sort` で `failed`(`internal_error`)になる(安全側)。(3)一部のシャードの失敗や検索のタイムアウトで欠けた結果、refresh の一部失敗は、成功として返さず `StoreUnavailableError`(`search_incomplete`・`refresh_incomplete`)にする。(4)PIT が期限切れ・閉じられていて使えないときは `StoreUnavailableError`(`pit_expired`)で、操作単位のリトライでは直らない(走査が終わっているため)。呼び出し側は、**走査のブロック全体**(PIT を開いてから閉じるまで)をリトライの単位にする。(5)一覧が上限に達したときは、取りこぼした一覧を成功にせず `StoreUnexpectedResponseError`(`source_list_truncated`・`job_list_truncated`・`lock_list_truncated`)にする(想定規模では起きない)。
- Crawler の Store 層への書き込みに失敗したときの扱いは 9章。

### 3.2 `loreley-sources`(データソース設定)

ID は `source_id`。共通項目と `connector_type`、`connector_config` だけを本書が定める(案。CA-P-36)。

| 項目 | 型 | 説明 |
| --- | --- | --- |
| `source_id` | string | ID と同じ値。登録後は変更できない。Indexer の検証(空でない、制御文字なし、UTF-8 で 256 バイト以内)を満たす値だけを登録できる(CA-K-13。文字種の制限は CA-U-15。案は crawler-api の CAPI-P-15) |
| `connector_type` | string | Connector の実装を選ぶ識別子。値は `file_system`、`web` とする(案。綴りは各 Connector 文書と合わせる。interface 8章)。v0.7: `web`(匿名でアクセスできるサイト。connector-web)は、タスク `20261217_create_web_connector` の要件(0000)で実装の対象になり、登録される種別になった(導出。旧: 「`web`(将来)」)。PD v0.23 4.1 で、Web は MVP の Connector に加わった。登録されていない値の扱いは crawler-api 4.4.1(`reason=unsupported`)と 4.5 の手順 8(`config_invalid`) |
| `description` | string または null | データソースの説明(自由な文章。表示名ではない。表示名の項目は持たせない。CAPI-U-4)。**任意**(ユーザー回答 2026-12-02)。null は未設定。上限 1,000 文字・改行可・前後空白の除去・空は null(ユーザー回答 2026-12-02)。これらを整えるのは Admin API で、Crawler は検証・加工しない(CA-P-78。案)。項目がない旧レコードは null として読む。クロール・削除の判断には使わない |
| `connector_config` | object | Connector 固有の設定。本書と crawler-api は中身を見ない(不透明)。固有項目の定義と検証は各 Connector 文書と Connector が持つ(interface 8章)。認証情報は参照名だけを持ち、平文を保存しない(PD 4.8) |
| `ttl` | integer | 期限の秒数(開始通知の設定スナップショット。型は arch K59)。既定値は Indexer 側でも未決(arch U-1) |
| `ratio_threshold` | number | 割合ルールのしきい値。範囲(0 以上 1 未満)の検証は Admin API だけ(CA-K-16)。Crawler は検証しない |
| `min_delete_count` | integer | 削除の最小件数 |
| `schedule_cron` | string または null | 定期起動の周期を表す cron 式(標準の 5 項目。秒なし。ユーザー回答 2026-11-16)。null は手動のみ。タイムゾーンは、設定ごとではなく Crawler の環境変数 1 つ(全ソース共通。10章)。`schedule_interval_seconds`(間隔(秒))は廃止し、これに置き換えた(CA-U-8 を解消。CA-P-12)。別名の拒否など検証の細部は CA-P-77(提案。ユーザー未確認) |
| `status` | `active` / `deleting` | `deleting` は、ソース削除ジョブの実行中・中断中(8章。案。置き場所の最終決定は CA-U-2) |
| `updated_at` | datetime | 更新日時 |

- 値の範囲(実装の現状。新しい決定ではない): Crawler は `ttl`・`min_delete_count` の範囲を検証せず、`api` は整数であることだけを検証する。64 ビット整数の範囲を超える整数は、400 ではなく、Store 層の書き込みの失敗(`long` に入らない。500)や Indexer 側の 400 になりうる。ユーザー判断(2026-11-16。CAPI-U-11 を解消)で、範囲外になるケースは考えず、検証を足さない。CA-K-16 の方針(範囲は検証しない)は変えていない。
- `schedule_cron` は、文字列(または null)であることと、5 項目の cron 式として解釈できることを検証する(違反は 400 `invalid_request`。crawler-api 4.4.1。細部は CA-P-77)。文字列なので、上の値の範囲(int64)の話は `schedule_cron` には当てはまらない(`schedule_interval_seconds` を廃止した)。
- `description`(v0.5。CA-P-78。実装で決めた内容)は、文字列または null であること(違反は `type`)と、孤立サロゲートを含まないこと(UTF-8 にできず保存で失敗するため。違反は `format`)だけを検証する(400 `invalid_request`。crawler-api 4.4.1)。長さ・空白は検証せず、値はそのまま保存する。登録・更新で省略すると null(更新は全置換なので、省略すると保存済みの説明も null で上書きされる。crawler-api 4.4.3)。保存値を読むときは、項目がない・null を null(未設定)として正常に読み、文字列以外の値は形式不正として扱う(読めない項目の扱いは、既存の項目と同じ)。`description` は開始通知にも `settings_snapshot` にも含めない(7.4。`settings_snapshot` は 6 項目のまま。Indexer は変更しない)。
- `ttl`・`ratio_threshold`・`min_delete_count` の未指定(欠損)の扱いと、更新で値が省略されたときの扱いは、Admin API・crawler-api の領域で未決(arch U-1、U-15)。Crawler は、ジョブの開始時に値が欠けている、または型が合わない場合は、開始通知を送らずジョブを `failed`(理由 `config_invalid`)にする(案)。範囲は検証しない。
- 実行中のジョブは、開始時点(4.5 の手順 6)の設定を使い続ける。設定を更新しても実行中のジョブには反映されず、次のジョブから反映される(案。interface 8章と同じ前提)。手順 6 で、`running` への遷移の後に `loreley-sources` を **1 度だけ**読み、`ttl`・`ratio_threshold`・`min_delete_count` と `connector_config` を同じ版(同じ読み取りの結果)で確定する(案。CA-P-51)。手順 8 の `validate_config`・`create` は、保持した `connector_config` を使い、`loreley-sources` を読み直さない。手順 6 の読み取りより後に設定を更新しても、そのジョブには反映されない。削除条件(`ttl` など)と取得対象(`connector_config`)が別の版にならないための規則である。
  - 手順 6 の読み取りで、設定レコードがない、`status=deleting`、値が欠けている・型が合わない場合は、`config_invalid` で `failed`(開始通知の前)にする。ジョブはすでに `running` なので、4.2 に新しい遷移は要らない。
  - `settings_snapshot` が書かれる前(`running` のまま未書き込み)に Crawler が止まっても、再起動時の回復(5.8)で `failed`(`crawler_restart`)になり、開始通知は送られていないので、害はない。
  - `connector_config` は、メモリ上の実行コンテキスト(ジョブ実行が持つ状態)だけに持ち、ジョブ記録には保存しない(案)。Crawler が再起動すると `running` のジョブは `failed`(`crawler_restart`。5.8)になり、再実行は新しいジョブとして設定を読み直す。保存して復元する必要がないため(導出)。
  - 診断用に、読んだ設定の `updated_at` を、ジョブ記録の別の最上位項目 `settings_source_updated_at` に記録する(案。`settings_snapshot` には含めない。3.3.1)。
- 設定レコードを削除するのは、ソース削除ジョブの手順 5 だけとする(8章)。データソース設定の「削除」は、そのソースの索引済み文書も削除する操作で、ソース削除ジョブの起動に対応づける。設定だけを消す操作は置かない(確定。CA-K-22。ユーザー回答 2026-11-13)。設定だけを先に消すと、検索インデックスに文書が残るため。

### 3.3 `loreley-jobs`

1 つの索引に、次の 5 種類の記録を置く(案。CA-P-37)。ID の接頭辞が重ならないようにする。

| `record_type` | ID | 書き手 | 内容 |
| --- | --- | --- | --- |
| `job` | `{job_id}`(`job-{UTC 日時}-{16 進 8 桁の乱数}` の形。CA-P-1) | Crawler | ジョブ(3.3.1) |
| `lock` | `lock-{source_id}` | Crawler | ソースごとの実行ロック(3.3.2。5章) |
| `skip` | `skip-{source_id}-{document_id}` | Crawler | スキップ記録(3.3.3。6.4) |
| `oversize` | `oversize-{source_id}-{document_id}` | Crawler | 原本サイズ超過記録(3.3.4。6.5) |
| `maintenance` | `maintenance` | 運用者(手動手順。案。CA-U-3) | メンテナンスフラグ(7.9) |

`job_id` は全ソースを通じて一意でなければならない(Indexer は `crawl_id` だけで削除結果を管理するため。13.1)。ジョブ記録は `create`(存在しない場合だけ成功)で保存するので、`job_id` が衝突すれば保存に失敗して検出できる(導出)。`job_id` で記録を取得したときは、`record_type=job` の記録だけをジョブとみなす(ロック・スキップ記録などの ID を `job_id` として渡されても、ジョブとして扱わない。crawler-api 3.2)。

#### 3.3.1 ジョブ記録(案。CA-P-37)

| 項目 | 説明 |
| --- | --- |
| `job_id` | ID と同じ値。`crawl_id` として Indexer に送る(CA-P-1) |
| `job_type` | `crawl` / `source_delete` |
| `source_id`、`trigger` | 対象のソース。起動の種別(`manual` / `schedule`) |
| `owner` | 実行している Crawler の ID(5.1) |
| `status` | 4.2 の状態 |
| `queued_at`、`started_at`、`finished_at` | 受付・実行開始・終了の日時 |
| `force_delete`、`rewrite_mode` | 受付時の指定(4.4)。スナップショットの元になる |
| `settings_snapshot` | 設定スナップショット(下記)。`running` への遷移の直後(4.5 の手順 6)に 1 度だけ追記し、以降変えない |
| `settings_source_updated_at` | 手順 6 で読んだ設定の `updated_at`(診断用。案。CA-P-51)。`settings_snapshot` の外に置く(下記) |
| `finish_notice` | 終了通知の固定した内容と、初回の送信の開始時刻(`send_started_at`)(下記) |
| `registration` | 登録結果(7.7) |
| `deletion_summary`、`confirmation` | 削除結果の要約と、確認結果の区分(7.6) |
| `failure_reason`、`failure_detail` | `failed` の理由コード(4.8)と説明。説明は分類名を基本とし、列挙失敗・`create` 失敗では Connector の説明文(固定文 + errno 名 + 切り詰めた相対パス)を、`external_id_collision` では、後に検出された 1 件の切り詰めた `external_id` と、共有する `document_id` を載せてよい(案。CA-P-45。先に列挙された 1 件の文字列は保持していない。7.7)。保存する前に、共通処理が文字数の切り詰め、制御文字のエスケープ、孤立サロゲートの置換を適用する(Connector の担保に加えた二重の防御。案。CA-P-48)。文書の本文・認証情報は含めない。長さの上限は仮値(11章)。interface 6.1 の説明文(`message`)の定義は、interface 側で緩和済み(CI-P-17。長さの上限は本書の仮値に従う) |
| `warnings` | 警告(固定文のコードと件数。件数に上限を置く。仮値) |

- **設定スナップショット**(確定。CA-K-5): `crawl_started_at`、`ttl`、`ratio_threshold`、`min_delete_count`、`force_delete`、`rewrite_mode` の 6 項目。ジョブごとに、`running` への遷移の直後(4.5 の手順 6)に 1 度だけ組み立てて保存し、開始通知の再送では保存した値をそのまま送る(7.4)。再送のたびに設定を読み直さない(読み直すと、設定変更が間に入ったとき値が変わって 409 `crawl_start_conflict` になり、ジョブが `failed` になる。api 4.1)。
- **`settings_source_updated_at`**(案。CA-P-51。CA-K-5 の確定には含まれない): 手順 6 で読んだ設定の `updated_at` を、診断用に、ジョブ記録の別の最上位項目として持つ(実行がどの版の設定で動いたかを、設定の更新時刻と突き合わせて後から確かめるため)。**`settings_snapshot` の中には置かない**: `settings_snapshot` は CA-K-5 で確定した 6 項目だけにして、これをそのまま Indexer に送る実装でも、余計な項目で 400 にならないようにする(構造で防ぐ)。Indexer には送らない。`connector_config` はジョブ記録に保存しない(3.2)。
- **終了通知の固定した内容**(確定。CA-K-6): 送る JSON 本文(`outcome`、`enumerated_count`、ID 一覧、`finished_at` など)を、最初の送信の前に `finish_notice` に保存する。送信の開始の時刻は別に `send_started_at` に記録する(案。CA-P-42。7.5)。再送では常に保存した内容を送る(7.5。再送で内容が変わると 409 `finish_content_mismatch`)。
- **`finish_notice` の形式**(実装で決めた内容。CA-P-72): `{content, send_started_at}`。`content` は Indexer に送る本文そのもの(`source_id`・`outcome`・`finished_at`。`enumeration_completed` のときは `enumerated_count`・`skipped_document_ids`・`oversize_document_ids` も)。`send_started_at` は `enumeration_completed` の初回の送信を始める直前の時刻で、未送信は null。`failed`・`cancelled` の通知は `send_started_at` を記録しない(取り消しの境界に当たらない。4.7)。送信前の固定済みの `enumeration_completed` を `failed`・`cancelled` に置き換えるときは、`finish_notice` を新しい内容で書き換える(7.5)。
- **`warnings` の形式**(実装で決めた内容。CA-P-73): 固定の `code` と固定の項目だけを持つオブジェクトの配列。同じ `code` は 1 つだけ残し、件数に上限を置く(11章)。警告コード(名称は案): `invalid_external_id`(件数と、上限付きの例 `reason`・`external_id`。7.7)、`enumerated_zero_after_nonzero`(`previous_job_id`・`previous_enumerated_count`。7.7)、`finish_id_list_over_threshold`(`count`・`threshold`。7.5)、`finish_not_acknowledged`(7.5)、`polling_aborted`(`confirmation`。7.6)、`secret_urls_excluded`(`count`。4.5 の手順 10。v0.7。名称と項目は案 CA-P-80)。Indexer の応答の文字列・本文は載せない。
- **`secret_urls_excluded`**(v0.7。記録することは確定。CA-K-25。名称・項目は案。CA-P-80。connector-web 10.1): 列挙が `Completed` で終わり、`Completed` の件数(認証値を含みうるため範囲外にした URL の件数。interface 3.3 の 8)が 1 以上のとき、`{"code": "secret_urls_excluded", "count": 件数}` を 1 件記録する。0 のときは記録しない。URL は載せない(秘密を含みうるため)。観測のためだけの警告で、ジョブの status・削除の挙動を変えない(他の警告と同じ)。FS は件数が常に 0 なので記録されない。
- **`failure_detail` の補足**(実装で決めた内容。CA-P-60): 設定の読み取りの失敗(値の欠落・型違い)では、問題のある項目名だけを載せる(値は載せない)。`validate_config` の失敗は、Connector の説明文を載せる(4.8)。

#### 3.3.2 ロック文書

形式と運用は 5章。Indexer が読む項目は `owner`・`job_id`・`lease_expires_at` の 3 つ(13.1)。

#### 3.3.3 スキップ記録(案。CA-P-22)

SD v0.8 3.1(案)の項目を引き継ぐ。`document_id` は interface 5.2 の算出値。

| 項目 | 内容 |
| --- | --- |
| `source_id`、`document_id`、`external_id` | 対象の識別(`external_id` は規則適用後の値) |
| `stage` | 失敗した段階(`fetch` / `index`) |
| `reason` | 失敗の分類(interface 6.2 の分類名、または Indexer の失敗種別名)と短い固定文。本文・秘密情報は含めない |
| `attempts` | 直近のクロールでの試行回数 |
| `consecutive_skips` | 連続してスキップされたクロール数 |
| `first_skipped_at`、`last_skipped_at`、`last_job_id` | 最初・直近にスキップした日時と、直近のジョブ ID |

実装で決めた内容(CA-P-69): `reason` は `{分類名}: {固定文}` の形で、固定文は次の表のとおり(Connector・Indexer の説明文は載せない)。既存の記録の更新では、`attempts`・`last_skipped_at`・`last_job_id` に加え、`stage`・`reason` も最新の失敗の内容に書き換える(取得段階と登録段階で失敗の種類が変わりうるため)。`last_job_id` がすでに今回のジョブなら、応答喪失後のリトライとみなして更新せず、`consecutive_skips` を二重に増やさない(5.9)。

| 分類名 | 固定文 |
| --- | --- |
| `fetch_not_found` | 取得時に文書が見つからなかった |
| `fetch_permission_denied` | 取得の権限がなかった |
| `fetch_transient` | 取得の一時的な失敗が続いた |
| `connector_internal_error` | Connector の想定外の例外 |
| `document_rejected` | Indexer が文書を拒否した |

#### 3.3.4 原本サイズ超過記録(案。CA-P-23)

| 項目 | 内容 |
| --- | --- |
| `source_id`、`document_id`、`external_id` | 対象の識別 |
| `detected_by` | 拒否した側(`crawler` / `indexer`) |
| `size` | 原本のサイズ(バイト)。分かる場合だけ(`size_hint` か申告値) |
| `first_detected_at`、`last_detected_at`、`last_job_id` | 最初・直近に検出した日時と、直近のジョブ ID |

PD v0.19 4.2 が、原本サイズ超過を「文書単位のエラーに記録し、Admin View で確認できる」と決めているため、記録を持つ。記録先・項目は CA-U-4(2026-11-16 に案どおり承認。`error_count` の定義はユーザー回答 2026-11-16 で決まり、CA-U-4 は解消した。「利用者への表示」(PD 9.2 #8)は Admin API・Admin View の設計の領域で、CA-U-12 に委ねる)。

### 3.4 メンテナンスフラグ

形式は 7.9。書き込み手段は未決(arch U-24。CA-U-3)。

### 3.5 保持期間

ジョブ記録は、MVP では自動で消さない(ユーザー回答 2026-11-16。CA-U-5 を解消)。増えすぎたときは運用で手動整理し、自動の整理は後から追加する。arch の `deletion_result` の保持件数 N とは別。スキップ記録・原本サイズ超過記録は、6.4 の規則で消す(変更なし)。

---

## 4. ジョブとライフサイクル

### 4.1 ジョブの種別

| 種別 | 内容 | 起動 |
| --- | --- | --- |
| `crawl` | 列挙クロール。Indexer への通知・登録・削除結果の確認を含む(4.5) | 手動(Admin API 経由)・定期 |
| `source_delete` | データソースの削除(8章) | 手動(Admin API 経由) |

突合ジョブは MVP にない(I-2)。要約生成は Indexer 内部の処理で、ジョブの対象ではない(arch 7.2)。

### 4.2 状態と遷移(案。CA-P-10。SD v0.8 4.1 の状態名を引き継ぐ)

`queued` -> `running` -> `succeeded` / `partially_succeeded` / `failed` / `cancelled`

| 遷移 | 条件 |
| --- | --- |
| `queued` -> `running` | Job Runner が選び、条件付き更新で遷移する(4.5 の手順 6)。設定スナップショットは、遷移の直後に追記する。設定の読み取りに失敗したときも、`running` からの `failed` で、`queued` から直接 `failed` にはならない |
| `queued` -> `cancelled` | 実行前に取り消された(4.7) |
| `queued` -> `failed` | 実行を始められなかった(実装で決めた内容。CA-P-60): (a)実行開始のリース設定で、ロック文書がない・他のジョブのものだったとき(`lock_lost`。実行せずに `failed`)。(b)実行対象が `running` にする前に例外で終わったときの最後の手段(`store_unavailable` / `internal_error`。4.8)。設定の読み取りの失敗は、上のとおり `running` からの `failed` のまま |
| `running` -> `succeeded` | 列挙が最後まで完了し、終了通知の 202 を確認し、ポーリングを終えた(確認結果の区分は 7.6)。スキップ・識別子エラー(下記)がない。成否は、受理の確認の結果に依存しない |
| `running` -> `partially_succeeded` | 同上で、スキップした文書(`skipped_count` が 1 以上)、または識別子エラー(`invalid_external_id`。CA-P-25)がある |
| `running` -> `failed` | 4.8 の異常 |
| `running` -> `cancelled` | 取り消された(4.7) |

- `running` の間は、列挙・登録・終了通知・削除結果のポーリング(7.6)のすべてを含む。ジョブは、Indexer の削除結果が終端状態になる(またはポーリングを打ち切る)まで完了しない(PD 4.7。CA-K-4)。最終状態は、ポーリングの終了後に記録する。
- 抽出失敗(`extract_failed`)と原本サイズ超過(`oversize`)は、ジョブの最終状態に影響しない(案。CA-P-10、CA-P-23。CA-U-4 は 2026-11-16 に解消)。
- 削除結果が `skipped_by_ratio` や `validation_failed` などで削除されなかったことは、ジョブの失敗にしない(確定。CA-K-4。削除結果の状態は Indexer が持ち、ジョブには要約を残すだけ)。
- 終端状態は `succeeded` / `partially_succeeded` / `failed` / `cancelled`。リース切れの `running` は、Admin API が `failed` として表示する(5.4。表示の詳細は CA-U-12)。

### 4.3 起動

- **手動**: Admin API が crawler-api 経由で要求する。`force_delete`・`rewrite_mode` を指定できる(4.4)。
- **定期**(ユーザー回答 2026-11-16 の範囲。CA-U-8 を解消。CA-P-12): Scheduler が、データソースごとの `schedule_cron`(cron 式。標準の 5 項目: 分 時 日 月 曜日。秒なし。null は手動のみ)に従って起動する(`schedule_interval_seconds`(間隔(秒))から置き換わった)。cron 式を解釈するタイムゾーンは、Crawler の環境変数 1 つで、全データソース共通(10章)。**Crawler が動いていない間(停止・再起動・回復中)に過ぎた cron の時刻の分は、起動しない**(取り返さない。再開後も 1 回も起動しない)。旧(CA-P-12 の旧記述): 止まっていた間の複数回分は取り返さず、再開後に期限を過ぎていれば 1 回だけ起動する、は、再開後も起動しないに変わった。そのソースのロックを保持するジョブがあるときは、その回を見送る(受付の待ち行列を作らない。見送った回は取り返さない)。`status=deleting` のソースは起動しない(現状どおり)。起動は、Scheduler が受付と同じ処理(下記の受付の手順)を呼んで行う(受付処理の共通化は module-structure で決める前提。5.3)。判定の実装の補足は、次の 2 つの箇条(提案と、CA-P-67)。
- **定期起動の判定と検証の細部**(**提案。ユーザー未確認**。CA-P-77。「実装で決めた内容」とした部分は、実装で決めたことで、ユーザー回答ではない): (1)基準は、Scheduler がメモリ上に持つ「前回の判定時刻」(永続化しない)。各判定(tick)で、前回の判定時刻より後で最初に cron に合う時刻が現在以前なら、1 回だけ起動して、前回の判定時刻を現在に進める(tick の間に複数の時刻が過ぎても 1 回)。ジョブ記録の `queued_at` や、設定の登録・更新時刻は、起動の基準に使わない(状態を別に持たず `loreley-jobs` から導出していた旧案は置き換わった)。基準が `queued_at` ではないので、直前・直後に手動クロールを実行しても、cron の時刻の定期起動は抑止されない(ロックがあれば見送り。導出)。(2)実装で決めた内容: 前回の判定時刻は、Scheduler の生成時と `start()`(起動時の回復の後)に現在時刻で初期化する(組み立てから `start()` までに過ぎた時刻も起動しない)。ソース一覧の読み取りに失敗した tick は、前回の判定時刻を進めない(次の tick が同じ区間を判定する。Store 障害が続いた後に最大 1 回起動しうる)。個別ソースの受付で例外が出た tick は進める(その時刻は取り返さない。ログのみ)。時計が戻った(現在が前回の判定時刻より前)tick は、前回の判定時刻を現在にそろえて起動しない(安全側)。戻った区間を時計が再び通過すると、起動済みの時刻を再度起動しうる(既知の制約。運用では時計を戻さない前提)。(3)夏時間(実装で決めた内容): ライブラリ(cronsim)に従う。春の存在しない時刻は 1 回起動する。秋の 2 回ある時刻は補正を入れた(CA-P-77 (d))。運用は UTC・Asia/Tokyo を想定する。
- **Scheduler の補足**(実装で決めた内容。CA-P-67。cron 式への置き換え(2026-11-16)で、起動の判定の部分は、上の CA-P-77 に置き換わった): 判定は一定の周期(判定周期 30 秒。仮値。11章)で行う。起動してよいかの判定は、前回の判定時刻(メモリ上)より後で最初に cron に合う時刻を求め、現在時刻と比べて行う(間隔(秒)のときの、直近の `crawl` ジョブの `queued_at` を起点にする判定は、置き換えにより不要になった。`loreley-jobs` から起点を読まない)。保存済みの設定が形式不正のソース(`schedule_cron` が文字列でない、または cron 式として解釈できない場合を含む)は、警告をログに出して見送る。受付の拒否のうち、ロック保持中・メンテナンス中・削除中による見送りは通常の動作で、ログの水準は DEBUG。設定なし(`SourceConfigNotFound`。一覧の後に設定が消えた場合)は INFO。Store 層の異常・想定外の例外でも Scheduler は止まらず、そのソース(一覧の失敗なら全体)を見送って、次の周期を待つ。
- **受付の手順**(案。CA-P-4)。受付は同期で、成功なら受付応答(ジョブ ID)を返す。
  1. `loreley-sources` を読む。設定がない、または `status=deleting` なら拒否する(ソース削除中は新しいクロールを起動しない。確定。CA-K-11 の要件(4))。
  2. メンテナンスフラグを読む。立っていれば拒否する(7.9。CA-P-34)。
  3. ロック文書を `create` する(5.2)。すでにあれば拒否する(既存ジョブの状態を応答に含める。拒否の応答形式は crawler-api)。
  4. `loreley-sources` を読み直す。手順 1〜3 の間にソース削除が入っていれば、ロック文書を削除して拒否する(導出。ソース削除ジョブも同じロックを取るため、手順 3 に成功した側だけが進める)。
  5. ジョブ記録(`queued`)を保存して応答する。手順 3 と 5 の間で止まるとジョブのないロック(孤児ロック)が残る。起動時の回復で消す(5.8)。
- **受付の補足**(実装で決めた内容。CA-P-61): (1)手順 5 で `job_id` が衝突して保存できなかったとき(乱数の衝突。ほぼ起きない)は、取得したロック文書の `job_id` が衝突した ID のため、その場でジョブを作り直さず、受付を巻き戻したうえで `StoreUnavailableError`(`job_id_collision`)を送出する(503・再試行可能。crawler-api)。(2)`crawl` の受付は、設定の `status` が読めない形式不正でも受け付け、実行開始(4.5 の手順 6)が `config_invalid` で `failed` にする(開始通知の前なので安全)。`source_delete` の受付は、設定が存在すれば形式不正でも受け付ける(8.3)。受付で拒否するのは、設定がない、または `status=deleting`(`crawl` のみ)と読めたときである。(3)ロック取得・ジョブ記録の作成・巻き戻しの応答喪失後のリトライは 5.9。
- 実行は直列で、Job Runner は `queued` のジョブを `queued_at` の順に 1 件ずつ実行する(案。CA-P-11)。同じソースに `queued` または `running` のジョブは 1 つしか存在できない(ロックが 1 つだけのため)。

### 4.4 `force_delete`・`rewrite_mode`(案。CA-P-13)

- `force_delete` は手動実行の起動時だけ指定でき(確定。CA-K-17)、`rewrite_mode` も手動実行だけにする(案)。定期起動では、どちらも常に `false` にする(案。SD v0.8 14.4 の `force_delete` の規則に合わせる)。
- 指定はジョブ記録に残し、設定スナップショット(3.3.1)の元にする。実行中のジョブが同じソースの重複起動で受け取った指定は反映しない(拒否される。4.3)。
- `rewrite_mode` を起動の指定に加えるのは本書の追加(I-4。SD v0.8 14.4 に記載がない)。Indexer 側の根拠は arch K26・K41(確定)。`rewrite_mode=true` のクロールの前に Indexer の要約生成を止めて終えておく手順は運用の事項で、Indexer の README が定める(README 8章。本書は定めない)。

### 4.5 クロールジョブの処理フロー

呼び出しの詳細は 7章、リトライ・スキップは 6章。実行は Job Runner が直列に行う。

| 手順 | 内容 |
| --- | --- |
| 1〜5 | **受付**(4.3。crawler-api からの起動の同期処理。ロックの取得とジョブ `queued` の保存を含む) |
| 6 | **実行開始**: ロック文書の `lease_expires_at` を設定する(所有の確認を兼ねる)。続けて、ジョブ記録を条件付き更新で `queued` -> `running` にし、`started_at` を書く(`crawl_started_at` はこの時点の時刻で、`started_at` と同じ値。CA-P-14)。取り消し・競合の判定はここで行い、条件付き更新に負けた(取り消された)ときは、ロックを解放して止める。その後、`loreley-sources` を **1 度だけ**読み、`ttl`・`ratio_threshold`・`min_delete_count` と `connector_config` を同じ版で確定する(`connector_config` はメモリ上の実行コンテキストだけに持ち、ジョブ記録に保存しない。3.2。CA-P-51)。設定スナップショット(6 項目。`crawl_started_at` は上の時刻)を `settings_snapshot` に、読んだ設定の `updated_at` を `settings_source_updated_at`(`settings_snapshot` の外の別項目。3.3.1)に、条件付き更新で追記する。設定レコードがない、`status=deleting`、値が欠けている・型が合わないときは、`config_invalid` で `failed`(開始通知の前。`running` からの遷移。3.2) |
| 7 | メンテナンスフラグを再度確認する(立っていれば `failed`、理由 `maintenance`) |
| 8 | 手順 6 で保持した `connector_config` で(`loreley-sources` は読み直さない。3.2。CA-P-51)、`ConnectorType.validate_config` により設定を確認し、`create` で Connector を作る(interface 3.2)。`create` には中断の問い合わせ関数 `interrupt` を渡す(v0.7。確定。CA-K-24。関数の中身は 4.7)。失敗したら(`transient` はリトライ後。6.2)、開始通知を送らずに `failed` にする(`config_invalid` または `enumeration_failed`)。このため、事前確認の専用操作は置かない(CA-P-15。interface CI-U-6 への対応) |
| 9 | **開始通知**を送る(7.2、7.4) |
| 10 | **列挙・last-seen・取得・登録**をチャンク単位で繰り返す(4.6)。列挙が `Completed` を返した時点で、その件数(interface 3.3 の 8)が 1 以上なら、警告 `secret_urls_excluded` を `warnings` に加える(3.3.1。v0.7。記録することは確定 CA-K-25。記録の位置(`crawl` の列挙の `Completed` の分岐)は connector-web 10.1 の案 CW-P-42) |
| 11 | 列挙が `Completed` で、すべての応答を確認し終えたら、登録結果を `partial=false` で確定し(7.7。0 件列挙の警告を含む。CA-P-52)、スキップ記録・原本サイズ超過記録を整理し(6.4)、**終了通知**(`enumeration_completed`)の内容を固定して送る(7.5)。202 を確認する |
| 12 | **削除結果のポーリング**(7.6)。ポーリング中もジョブは `running` で、ハートビートを続ける |
| 13 | 登録結果・削除結果の要約・確認結果の区分を記録し、最終状態を書く。最後にロックを解放する(5.5) |

手順 8 以降で失敗したときの扱いは 4.8。

手順 11 の内部の順序(実装で決めた内容。CA-P-71): 登録結果を `partial=false` で確定した直後・記録の整理(6.4)の前に、件数の不変条件を確認する(7.5)。

### 4.6 チャンク処理(案。CA-P-16)

interface の列挙はストリーミングで、`next()` が 1 件ずつ `DocumentRef` を返す。Indexer は、見つけた文書の `last_seen_at` の更新を**取得より前**に要請させる(api 2)。両立させるため、列挙を一定件数(チャンク。仮値)ごとに区切って処理する。

1. 列挙から `DocumentRef` を受け取り、共通処理で `external_id` を処理して `document_id` を算出する(interface 5章)。次の場合を除き、チャンクに加える。
   - `invalid_external_id`: 記録して除外する(CA-P-25。7.7)。
   - 同じ `document_id` が列挙済み: 元の `external_id`(規則適用前)が同じなら重複として捨てる。異なれば `external_id_collision` で、ジョブを `failed` にする(案。CA-P-24。最終決定は CA-U-6。理由は 4.8)。
2. チャンクが満ちる、または列挙が `Completed` になったら、チャンクの `document_id` を **`last-seen` で要請する**(`document_ids` の上限以下に分割する。7.3)。応答の `update_conflict` は上限付きでリトライし、解消しなければ `failed`(6.2)。
3. チャンクの文書を順に取得し(`fetch(ref, max_bytes)`。6.5 の原本サイズ超過の判定を含む)、取得できた原本をバッチに加える。取得に失敗した文書は 6.2 に従い、バッチには入れない。バッチの閉じ条件(7.3)に達したら、手順 4 でそのバッチを登録し、バッチ分の原本を解放してから、取得を続ける(取得と登録はチャンク内で交互に進める)。保持する原本はバッチ 1 つ分まで。
4. バッチを登録し、応答の文書単位の結果を集計する(7.7)。失敗した文書は 6.2 に従って再送またはスキップする。チャンクの最後の文書を取得し終えたら、残りのバッチを閉じて登録する。
5. 次のチャンクへ進む。

- 取り消し・所有権の喪失は、各リクエストの前と文書の区切りで確認する(4.7、5.7)。**メンテナンスフラグは、実行開始(4.5 の手順 7)、`create`・開始通知・`last-seen`・バッチ登録の各試行の前、および `enumeration_completed` の初回の送信の前の 1 回(`send_started_at` の記録の前。7.5)に確認し、文書の区切りごとには Store 層を読まない**(区切りで確認するのは、ハートビートの所有状態と取り消し要求というメモリ上の確認だけ。終了通知の送信そのもの(リトライを含む)でもフラグは読まない。実装で決めた内容。CA-P-65。7.9)。
- **Connector の中の確認(v0.7。確定。CA-K-24)**: 上の確認点は `next()`・`fetch()` の呼び出しの外にある。1 回の呼び出しが長く戻らない Connector(Web。文書にならない要求やリトライ・ペーシングの待ちが続くと `next()` が長く戻らない。connector-web 11.1)のために、`create` に渡した中断の問い合わせ関数 `interrupt`(4.7)を Connector が呼び、真なら `ConnectorInterrupted` を送出する(interface 3.2)。`ConnectorInterrupted` は列挙の `Failed`・取得の失敗に数えず、4.7 の流れで確認点に変える。FS は `interrupt` を呼ばない(1 件ごとに戻るので、上の確認点で足りる)。
- 列挙が `Failed` になったら、以降のチャンクは処理しない。それまでに登録した文書はそのまま残る。ジョブを `failed` にし、終了通知は `outcome=failed` で送る(4.8)。
- 共通処理は、列挙した `document_id` の集合を持つ(CA-P-26。7.7)。スキップ・原本サイズ超過の ID の集合と、登録結果の集計(最初の結果の保持を含む)は、`crawl` の実行状態としてジョブ実行が持つ(7.5、7.7)。

### 4.7 取り消し

取り消しは `crawl` ジョブだけを対象にする(案。CA-P-33、CA-P-42。`source_delete` は取り消さず、再実行で復旧する)。契約は crawler-api。ジョブ記録の書き込みは 5.3 の書き手の表。

| 取り消しのとき | 扱い |
| --- | --- |
| `queued` | 条件付き更新でジョブを `cancelled` にし、ロックを解放する(実行開始の条件付き更新と競合したら、先に勝った側が有効) |
| `running` で、終了通知(`enumeration_completed`)の初回の送信を始める前(列挙・登録中。内容の固定後を含む) | 列挙を `close()` し、終了通知を `outcome=cancelled` で送る(内容を固定して送る。届かなくても削除されないので安全。7.5)。ジョブを `cancelled`、登録結果は、集計の確定前なら `partial=true` のまま、確定後(`partial=false` で確定した後。終了通知の内容の固定後を含む)なら `partial=false` のまま記録し、ロックを解放する |
| `running` で、終了通知(`enumeration_completed`)を送った後(ポーリング中を含む) | 削除処理は止まらない(CA-K-9)。ポーリングを打ち切り(確認結果の区分は `unconfirmed`。案)、ジョブを `cancelled`、登録結果は `partial=false` のままにし、ロックを解放する |

「送った後」とは、`outcome=enumeration_completed` の終了通知の初回の送信を始めた時点(`finish_notice` に `send_started_at` を記録した時点)以降とする(その後は Indexer が受理しているかもしれないため。導出)。送信を始めた後に取り消されたときは、送信中(リトライ中)ならリトライをやめ、Indexer に届いたかどうかは不明のまま確認結果の区分は書かない(削除が進みうることは CA-K-9 のとおり。案。CA-P-42)。内容の固定だけで送信を始めていない間の取り消しは「送る前」として扱い、`enumeration_completed` を送らずに `outcome=cancelled` を新たに固定して送る(7.5。案)。`failed`・`cancelled` の通知の記録は、これに当たらない。

**実装で決めた補足**(CA-P-63): (1)境界は `send_started_at` の記録の前後で、ちょうど記録の直後に取り消されたときは「送信開始後」として扱う(`cancelled` の通知は送らない)。(2)`running` への取り消し要求は、要求を記録した後に、ジョブ記録を読み直す。すでに終端になっていれば、終端の後に誰も消さない要求を残さないよう要求を消して、409 `job_already_finished` を返す。このため、202 を返すつもりの要求が 409 になりうる(crawler-api 4.2)。(3)`queued` の取り消しで `cancelled` にした後のロックの削除が Store 層の異常で失敗すると、その呼び出しは 503 になり、再試行は 409 `job_already_finished` になる。ロック文書は終端のジョブの孤児ロックとして残り、管理者のロック解放か起動時の回復(5.8)が消す(5.5 が許容する)。

**取り消し要求の伝達**(案。CA-P-44): `running` のジョブへの取り消しは、API 側が、`job_id` をキーにした Crawler プロセス内のメモリ上の取り消し要求(フラグ)に記録して 202 を返す(単一 Crawler の前提。ジョブ記録は書かない)。

- Job Runner は、確認点(4.6 の「各リクエストの前と文書の区切り」、リトライの待ち、ポーリングの待ち)でフラグを参照し、立っていれば上の表の扱いにする。長い待ちの間も、一定の間隔でフラグを見られるようにする(待ちを中断できること。interface 3.1 のペーシングの記述。Connector の中の待ちは下の「Connector の中断の問い合わせ」。v0.7 で参照先を connector-web v0.4 の 11章に改めた)。ジョブが終端状態になったら、フラグを消す。
- 要求を受け付ける側は、ジョブ記録を読んで状態を判定する(`queued` なら上の表の `queued` の行、`running` ならフラグ、終端状態なら拒否。crawler-api 4.2)。同じ要求が重なってもフラグは 1 つで、結果は 1 回と同じ。
- Crawler が再起動するとフラグは失われる。しかし再起動で `running` のジョブは 5.8 で `failed`(`crawler_restart`)になるので、取り消し要求の消失と整合する(取り消し要求を受け付けたまま再起動したジョブは、`cancelled` ではなく `failed` で終わる)。
- リース切れの `running`(Crawler が止まっている、ハートビートが切れているなど)は、確認点に達せず取り消しが完了しないことがある。その場合は、ロック解放(5.4。crawler-api 4.3)で `failed`(`lock_released`)にする。
- `crawl` ジョブも同じで、確認点に達しない(中断できない呼び出しの途中など)ときの脱出は、Crawler の再起動による回復(5.8)だけ(MVP)。その間もハートビートは独立して続くので、リースは切れない。
- この方式は、API 側の処理と Job Runner が同一の Crawler プロセスにあること(単一プロセス。MVP)を前提にする(案)。
- crawler-api 4.2 の「要求は実行中に保持され、次の確認点で反映される」と整合する(その方式をここで定めた)。

**Connector の中断の問い合わせ**(v0.7。方式は確定。CA-K-24。出典: タスク `20261217_create_web_connector` 作業記録 0011 回答 3。connector-web CW-K-16。細部は案。CA-P-79。connector-web 11.3 の CW-P-38):

- 目的: Connector の 1 回の呼び出し(Web の `next()`)が長く戻らない間も、取り消しと所有権の喪失を反映する(connector-web 11.1)。上の確認点は Connector の呼び出しの外にしかないため。
- 関数(案。CA-P-79): `crawl` は、`create`(4.5 の手順 8)に、「所有権を失った、または取り消しが要求された」ときに真を返す関数 `interrupt` を渡す。中身は、確認点のうち所有と取り消しの 2 つ(実装の `LOCAL_CHECKS`)を呼び、`OwnershipLost`・`CancellationRequested` を捕まえて真を返すもので、`crawl` の中に置く(`jobs` は変えない)。メモリ上の確認だけで I/O はない。メンテナンスフラグは Store 層を読むので含めない(4.6 の確認点の方針と同じ)。関数は Job Runner のスレッドからだけ呼ばれる(Connector の補助スレッドからは呼ばない。module-structure 2.2・R9)。
- Connector の動作: 要求の前と、ペーシング・リトライの待ちの途中(1 秒以下の刻み)で関数を呼び、真なら `ConnectorInterrupted` を送出する(connector-web 11.3。interface 3.2)。
- 通し方(確定。CA-K-24): 想定外の例外の変換(`connector_internal_error` への変換。interface 3.2)と `ConnectorType` の保護ラッパは、`ConnectorInterrupted` を変換せずに通す。列挙・取得・列挙の開始のどこで送出されても、列挙の `Failed`・取得の失敗として扱わず、取得中でもリトライ・スキップ記録・連続スキップの計数の対象にしない(6.2・6.3)。
- 確認点への変換(案。CA-P-79): `ConnectorInterrupted` はジョブ実行の異常終了の処理(実装の `CrawlExecutor` の `_end_abnormally`)まで抜け、そこで確認点(所有と取り消し)を呼び直す。`CancellationRequested` なら上の表の取り消し(`cancelled`)、`OwnershipLost` なら `failed`(`lock_lost`。5.7)に進める。どちらも検出されなければ(関数と確認点の間の競合。起きない見込み)、`failed`(`internal_error`。説明文「Connector が中断したが確認点で検出されなかった」)にする。変換を 1 か所に置く理由は、列挙・取得・列挙の開始のどこで中断しても同じ経路になり、各場所に捕捉を足すより漏れが少ないため(connector-web 11.3)。
- 反映の遅れ: Connector の 1 要求の期限と待ちの刻みで決まる(connector-web 11.3。Web では「`request_deadline_seconds` + 1 秒」を見込む。案 CW-P-39)。FS は `interrupt` を使わず、従来どおり確認点で反映される(FS 文書 9.1)。

### 4.8 異常系と終了状態(案。CA-P-10)

`failure_reason` は Crawler が付ける理由コード(名称は案)。Indexer 側の `reason`(削除結果の `failed` の理由など)とは別の名前空間。

| 状況 | ジョブ | `failure_reason` | 終了通知 |
| --- | --- | --- | --- |
| 手順 6 の設定の読み取りの失敗(設定レコードがない、`status=deleting`、値の欠落・型違い。3.2) | `failed` | `config_invalid`(設定なし・`deleting`・値の欠落・型違いは `failure_detail` の固定文で区別する) | 送らない |
| `validate_config`・`create` の失敗(開始通知の前) | `failed` | `config_invalid` / `enumeration_failed`(Connector の説明文を `failure_detail` に。3.3.1) | 送らない |
| 開始通知の失敗(リトライ尽き、409、400) | `failed` | `indexer_unavailable` / `indexer_rejected` | 送らない |
| 列挙の `Failed`(`source_*`、`enumeration_incomplete`、`connector_internal_error`(列挙時)) | `failed` | `enumeration_failed`(分類名と Connector の説明文を `failure_detail` に。3.3.1) | `failed` |
| `external_id` の衝突 | `failed` | `external_id_collision`(後に検出された 1 件の切り詰めた `external_id` と、共有する `document_id` を `failure_detail` に。3.3.1) | `failed` |
| 列挙した文書数が上限を超えた(CA-P-26) | `failed` | `enumeration_too_large` | `failed` |
| 連続スキップが規定の件数に達した(6.3) | `failed` | `skip_limit_exceeded` | `failed` |
| `write_conflict`・`update_conflict` が解消しない(確定。CA-K-10) | `failed` | `conflict_unresolved` | `failed` |
| Indexer への要請が 500・503・接続エラーなどで直らない(7.8) | `failed` | `indexer_unavailable` | `failed`(届かなくてよい) |
| Indexer が 400・409 で拒否した、契約外の応答(7.8) | `failed` | `indexer_rejected` | `failed` |
| `lock_not_owned`、リース切れ・ハートビート失敗(5.7) | `failed` | `lock_lost` | 下記の条件を満たすときのみ `failed`(届かなくてよい) |
| バッチ応答の `document_id` が Crawler の算出値と一致しない(CA-P-27) | `failed` | `document_id_mismatch` | `failed` |
| メンテナンスフラグが立っている(7.9) | `failed` | `maintenance` | 下記の条件を満たすときのみ `failed` |
| 終了通知(`enumeration_completed`)を送れない(リトライ尽き、409) | `failed` | `finish_notice_failed` | (これ以上送らない) |
| Crawler の想定外の例外 | `failed` | `internal_error` | 下記の条件を満たすときのみ `failed`(できれば) |
| Store 層(`loreley-jobs`・`loreley-sources`)への書き込みが、リトライを尽くしても失敗した(9章。CA-P-50) | `failed`(記録できる場合) | `store_unavailable` | 下記の条件を満たすときのみ `failed`(できれば) |
| Crawler の再起動(5.8) | `failed` | `crawler_restart` | 送らない |
| 管理者によるロック解放 | `failed` | `lock_released` | 送らない |

- 「終了通知 `failed`」は、**開始通知が成功した後で、かつ `enumeration_completed` の初回の送信を始める前**(`finish_notice.send_started_at` の記録前)に限り、可能なら送る(CA-P-28)。送信を始めた後(ポーリング中の `lock_lost`、想定外の例外など)は、`failed` の通知を送らない。受理の有無が不明で、別の内容は Indexer が 409 `finish_content_mismatch` で拒否し、7.8 でその 409 が `finish_notice_failed` に写って元の理由を上書きしかねないため(削除が進みうることは 4.7・CA-K-9 と同じ)。内容は `outcome`・`source_id`・`finished_at` だけで、最初の送信前に `finish_notice` に固定する。届かなくても削除されない(arch 4.4)ので、リトライは 7.5 の設定に従い、尽きたら諦める。
- 終了通知が Indexer に受理される前にクロールが失敗した場合は、削除しない。受理された後は、応答が失われてジョブが失敗扱いになっても、削除処理が続きうる(確定。CA-K-9)。このときの結果は、削除結果に残る。
- **実装で決めた補足**(CA-P-60・CA-P-72):
  - 最終状態は**1 度だけ**記録する。終端になった後に最終状態を書こうとしても何もしない(最後の手段も終端のジョブを上書きしない)。他者が終端にしたジョブ(`lock_released` など)には、終了通知も記録も行わない。他者が状態を変えていた・記録が消えていたときは上書きせず、所有権の喪失(`job_record_superseded`)として記録し、ロック文書を削除させない(5.5)。
  - 最後の手段: 実行対象が最終状態を記録しないまま終わった(例外を送出した、または返った)とき、Job Runner が `failed` を記録する。理由は、Store 層の異常(`StoreUnavailableError`)なら `store_unavailable`、`StoreUnexpectedResponseError` を含むそれ以外なら `internal_error`。ログには例外の種類だけを出す。ジョブを終端にできなかったとき、および `queued` の先頭のジョブ記録が形式不正のときも、Job Runner は止まらず、警告して走査間隔だけ待つ(形式不正の記録は、手で直すまで先頭を塞ぐ。運用手順に書く)。
  - 取得が契約外の分類(`fetch` が返してはならないもの)を返したときは、削除に関わるため `failed`(`internal_error`)にする。
  - 終了通知の失敗の対応づけ: 送信のリトライを尽くしたとき・409 は `finish_notice_failed`、それ以外の拒否(400・契約外の応答など)は `indexer_rejected`(7.8)。
  - 失敗した(設定エラーを含む)ジョブの `registration` は、集計が 1 件もなければ 0 件・`partial=true` で付ける(7.7)。

---

## 5. ロック・リース・ハートビート

### 5.1 ロック文書の形式(I-5 への対応。案。CA-P-2)

Indexer が仮に置いた形式(13.1)を、そのまま採用する。食い違いはなく、Indexer 側の修正は要らない。

| 項目 | 型 | 説明 |
| --- | --- | --- |
| ID | | `lock-{source_id}` |
| `owner` | string | 実行している Crawler の ID。安定した ID を設定で与える(再起動の前後で同じ値。案。CA-P-3)。256 バイト以内・制御文字なし |
| `job_id` | string | ロックを持つジョブの ID(`crawl` と `source_delete` の両方) |
| `lease_expires_at` | datetime(タイムゾーン付き)または null | リースの期限。`queued` の間は null(下記)。2.5 の形式で書く |
| `record_type`、`source_id`、`heartbeat_at` | | Crawler が足す項目(Indexer は読まない) |
| `acquired_at` | datetime | ロックを `create` した時刻。`create` 時に必ず設定し、ハートビートでは更新しない。受付の途中のロックの保護(5.4)に使う。Crawler が足す項目(Indexer は読まない) |

- Indexer の所有判定は、`owner` と `job_id` が書き込み要請の `lock` と一致し、かつ現在時刻が `lease_expires_at` より前であること。文書がない・期限切れ・不一致・形式不正は、すべて「所有していない」(13.1。arch 8章)。
- 要請に添える `lock` は、ロック文書の `owner`・`job_id` と同じ値にする(7.2)。
- `queued` のジョブが持つロックは、`lease_expires_at` を null にする(案。リースの失効判定の対象にしない。SD v0.8 4.3 の考え方)。Indexer は null を「所有していない」と扱うが、`queued` の間は Indexer を呼ばないので問題ない。リースは、実行開始(手順 6)で、`running` への遷移の直前に設定する(4.5)。リースの設定の後・`running` への遷移の前に Crawler が止まると、ロックに期限があるのにジョブは `queued` のままになる。この状態は、起動時の回復(5.8)で `queued` のまま実行され、実行開始でリースが再設定されるので、害がない(導出)。リースの値を持つのはロック文書だけで、ジョブ記録には持たない(二重管理を避けるため。案)。
- **読み取りの規則**(実装で決めた内容。CA-P-59): Indexer の判定に合わせて、読めないものは「所有していない」側に倒す。`lease_expires_at` が読めない値(日時でない・オフセットなし・範囲外。2.5)のロックは、リースが期限切れとして扱う。`acquired_at` が読めない値は、十分に古いとして扱う(管理者のロック解放・起動時の回復で、壊れたロックも解放できるようにするため)。`owner` が文字列でないロックは、`owner` を空として読む(自分と一致しないので、回復は触らず警告し、管理者の解放で消す)。`job_id` が欠落・文字列でないロックは、ジョブ記録のない孤児ロックとして扱う(空の `job_id` では Store 層に問い合わせない)。ロックを `create` するときの `lease_expires_at` と `heartbeat_at` は null で、`heartbeat_at` は最初のリース設定で書く。ロックが指すジョブ記録の `status` が読めない(形式不正)ときは、実行中でないと判断できないので、解放も回復による削除もしない(5.4、5.8)。
- Crawler 側の形式は、本書の承認(2026-11-16)により承認済みの案になった(確定(CA-K)ではない)。Indexer 設計書の記述は案(実装で採用中)のままである(I-5)。

### 5.2 取得(案。CA-P-4)

- ロックの取得は、ロック文書の `create`(存在しない場合だけ成功)で行う。すでに存在すれば取得に失敗し、起動を拒否する。
- 取得は受付の時点で行う(4.3)。クロールとソース削除は同じロックを取るので、同じソースで両方が同時に進むことはない。
- リース期限が切れたロックを、別のジョブが自動で引き継ぐことはない(5.6)。

### 5.3 更新(ハートビート。案。CA-P-5)

- ハートビートは、`running` の間、ジョブの実行(同期 HTTP の待ち、リトライの待ち、Connector の呼び出し、ポーリング、ソース削除の応答待ちを含む)とは独立して続ける。ジョブ実行が長い呼び出しの中にいても、リースを更新できること(要件。SD v0.8 4.3 と arch 9.11 の記述。ソース削除については確定。CA-K-11 の要件(1))。実現方法(別スレッドなど)は module-structure で決める(CA-U-10。interface CI-U-9)。
- 間隔はリース時間の 3 分の 1 程度(仮値。リース時間 5 分、間隔 100 秒を仮に置く。リース時間の既定値は PD 9.2 #4 が未決で、確定ではない。CA-U-1)。
- 更新は、自分が直前に書いた版(`_seq_no`・`_primary_term`)を条件にした置き換えで、`lease_expires_at` を現在時刻 + リース時間に、`heartbeat_at` を現在時刻にする。ロック文書を書くのは、受付時の `create`(5.2)、受付の巻き戻し(4.3 の手順 4)、実行開始時のリース設定(4.5 の手順 6)と、実行開始の条件付き更新に負けたときの解放(同手順 6)、この更新、`queued` の取り消し時の解放(4.7)、通常の解放(5.5)、管理者の解放、起動時の回復での削除(5.8)。ハートビートはジョブ記録を書かない。ジョブ記録の書き手は次の表(CA-P-43)。
  - 条件が外れた(409)ときは、ロック文書を読み直す。自分の `owner`・`job_id` で期限内なら、読んだ版で更新をやり直す。文書がない・他のジョブのもの・期限切れなら、所有権の喪失(5.7)とする。
  - Store 層の書き込みが失敗したときは、次の間隔を待たず、短い間隔でやり直す。最後に成功した更新の `lease_expires_at` を過ぎたら、所有権の喪失とする。
  - 所有の確認の実装(実装で決めた内容。CA-P-59): ジョブ実行がリクエストの前に行う「所有しているか」の確認は、I/O をせず、ハートビートがメモリ上に持つ状態(喪失の記録の有無と、最後に成功した更新のリース期限)と時計だけで答える。期限を過ぎたことを観測しただけでは喪失を記録しない。記録するのは、更新が失敗し続けて期限を過ぎたとき、ロック文書の消失・他のジョブのもの・期限切れの読み取り、`lock_not_owned`、想定外の例外、停止の待ちの超過である。更新に成功して期限が延びれば、確認は通るようになる。期限切れの観測そのものを永続化したいなら、改版が要る(Indexer が所有の最終的な判定者のため、現行は安全側)。
  - **値の根拠(v0.6。値は変えない)**: 再試行間隔 10 秒 < 更新間隔 100 秒 < リース 300 秒、停止の待ち 30 秒 ≧ ハートビート専用クライアントのタイムアウト 10 秒 × 2 の関係は、起動時の検査(10章)と単体テストで保たれる(計算)。リース 300 秒の間に更新の機会が 3 回以上ある(間隔 100 秒。失敗したら 10 秒間隔でやり直す。計算)。ハートビート専用のクライアントは通常の Store 層(30 秒)とは別なので、Store 層の操作が遅れても更新は止まらない。**実測(間接)**: Indexer を 100 秒停止してもクロールは `succeeded` で完了し(待ちの間もハートビートが続いた。11章)、10,000 文書の初回クロール(235.5 秒)でも所有権の喪失は起きなかった。更新の間隔そのものは測っていない。

- **ジョブ記録の書き手**(案。CA-P-43): ジョブ記録は、Job Runner と、API 側の処理(crawler-api の受付・取り消し・ロック解放)が書く。同時に書く者がいるため、すべての更新は読んだ版(`_seq_no`・`_primary_term`)を条件にし、条件が外れたら読み直して判定し直す。

  | 書く内容 | 書き手 | 方式 |
  | --- | --- | --- |
  | `queued` のジョブ記録の保存(4.3 の手順 5) | API 側(受付)と Scheduler(受付と同じ処理を呼ぶ) | `create` |
  | `queued` -> `cancelled`(4.7) | API 側(取り消し) | 読んだ版を条件にした更新。Job Runner の `queued` -> `running` と競合したら、先に条件に勝った側が有効。取り消しが負けたら読み直し、`running` なら取り消し要求を伝える(4.7) |
  | `running` への遷移と、`running` 以降のすべての更新(設定スナップショットと `settings_source_updated_at` の追記、登録結果、`finish_notice`、削除結果の要約、確認結果の区分、最終状態) | Job Runner | 自分が最後に書いた版を条件にした更新。条件が外れたら読み直し、状態が `failed`(`lock_released`)などに変わっていれば所有権の喪失(5.7)として止める |
  | `running` -> `failed`(`lock_released`。管理者のロック解放。5.4) | API 側(ロック解放) | 読んだ版を条件にした更新。リース切れの `running` だけが対象。Job Runner の更新が先に入って条件が外れたら、読み直して判定し直す(終端状態か、リース更新が再開していれば何もしない) |
  | `running` -> `failed`(`crawler_restart`)ほか(5.8) | 起動時の回復 | 受付・Job Runner の開始前に行うので、他の書き手と競合しない |

  受付処理を API 側と Scheduler で共通にすることは、module-structure で決める前提とする。Job Runner とハートビートと API 側は別の実行単位で、実現方法(スレッド・非同期など)は module-structure で決める(CA-U-10)。ここで定めるのは、書き手の分担と条件付き更新による競合の防止まで。

### 5.4 リース切れ

- `lease_expires_at` を過ぎたロックは、Indexer から見て「所有していない」。`running` のジョブでリースが切れたものは、Admin API が `failed` として表示する(SD v0.8 4.3。案。判定の方法は Admin API の設計で再確認する。CA-U-12)。
- リース切れだけでは、別のジョブも Crawler もロックを自動で引き継がない。前の Crawler が止まったのか遅いだけなのか区別できないため(案。CA-P-6)。引き継ぎは、Crawler の再起動時の回復(5.8)と、管理者のロック解放(crawler-api)に限る。
- 管理者のロック解放は、ロックを持つジョブが実行中でない(リース切れ、または孤児ロックの)場合だけ受け付ける(案)。解放するときは、読んだ版を条件にロック文書を削除し、`running` のジョブがあれば `failed`(`lock_released`)にする(ジョブ記録の書き込みは 5.3 の書き手の表)。実行中のジョブの中止には取り消し(4.7)を使う。
- **`queued` のジョブのロック**は、`lease_expires_at` の有無(null か、実行開始の途中で期限が入ったか)にかかわらず、解放の対象にしない(案。CA-P-47。crawler-api 4.3。`crawl` ジョブは取り消しを使う)。**受付の途中のロック**(ロック取得後・ジョブ保存前。4.3 の手順 3〜5)は、ジョブ記録がなくても、`acquired_at` が直近(仮値。11章)のものは孤児ロックとみなさず、解放しない(案。CA-P-47)。受付と解放を直列に処理する方法でもよい。最終決定は crawler-api の CAPI-U-7。
- **解放の判定と順序**(実装で決めた内容。CA-P-62): 管理者のロック解放は、(1)ロック文書がなければ何もしない。(2)ジョブ記録がなく `acquired_at` が直近でないもの、またはジョブが終端状態のもの(孤児ロック)は解放する。(3)`queued` のジョブ、リース期限内の `running` のジョブのロックは解放しない(`lock_in_use`)。(4)リース切れ(期限が null・読めない値を含む)の `running` のジョブのロックは解放し、ジョブを `failed`(`lock_released`)にする。**順序は、ロック文書の削除(読んだ版を条件)が先、ジョブの `failed` が後**。リースの更新が再開していれば版が進んで削除に失敗するので、読み直して判定し直す(生きているジョブを `failed` にしない)。ロックの削除の後でジョブ記録の更新が競合したら、ロックのない `running` のジョブは所有を失っているので、`running` のまま読み直した版で `failed` にする。ロックが指すジョブ記録の `status` が読めない(形式不正)ときは、実行中でないと判断できないので `lock_in_use` にする(`existing_job.status` は null)。

### 5.5 解放(案。CA-P-8)

- ジョブの最終状態を記録した後に、**ハートビートを止めてから**、読んだ版を条件にロック文書を削除する(解放の後にハートビートが書き込まないため。止めた後に更新が走っても、状態を変えない)。読んだ版を条件にするのは、他のジョブのロックを消さないため。条件が外れたときは読み直し、自分のものなら再試行し、そうでなければ何もしない。解放するのは、所有権の喪失を記録しておらず、かつ自分のロックのときだけ(5.7)。
- ロックは、削除結果が終端状態になるまで保持する(api 5、arch 9.11。案)。ポーリングの失敗や上限時間の超過で確認を終えた後は、解放する(同上)。
- 最終状態の記録とロックの解放の間で止まったときは、状態が終端のジョブのロック(孤児ロック)が残る。起動時の回復で消す(5.8)。
- **最終状態を記録できていないとき**(実装で決めた内容。CA-P-62。v0.3 の「終わり方を問わず解放する」の例外): 解放は実行対象の終わり方を問わず 1 回行うが、**最終状態を記録できていない**ジョブ(Store 層の異常が続いて、最後の手段の `failed` も記録できなかった)のロック文書は削除しない。`running` のジョブのロックを消すと、新しい受付を通してしまうため。ハートビートは必ず止める。ロックは、リースが切れた後に管理者の解放(ジョブを `failed`(`lock_released`)にする)か、次回の起動時の回復(5.8)が片付ける。
- `source_delete` ジョブは、手順の最後(8章)までロックを保持する(確定。CA-K-11)。

### 5.6 引き継ぎ

5.4 のとおり、引き継ぎは Crawler の再起動時の回復と管理者の解放だけ(案)。前の Crawler の停止を確認する方法は、単一 Crawler・単一ホストの前提で、再起動 = 前のインスタンスは停止済み、とみなす(案。SD v0.8 4.3、PD の未決 #14 の MVP での扱い)。

### 5.7 所有権の喪失(案。CA-P-7)

ハートビートの失敗、ロック文書の消失、`lock_not_owned`(7.8)、リース切れのいずれかで、所有権を失ったと分かったときの扱い。

- ジョブ実行は、以降 Indexer に書き込み(last-seen、バッチ登録、ソース削除)を要請しない。各リクエストの前に、所有を保っているかを確認する(ハートビートの状態を見る)。
- すでに送ったリクエストは取り消せない(Indexer は文書ごとに所有を確認するので、書き込みは拒否される。api 3.2)。
- `crawl` ジョブは `failed`(`lock_lost`)にする。終了通知 `outcome=failed` は、`enumeration_completed` の初回の送信を始める前に限り、可能なら送る(終了通知は所有確認の対象外。届かなくてよい。4.8)。送信を始めた後(ポーリング中など)は送らない。`enumeration_completed` は新たに送らない。
- **ロックの解放の基準**(保守側。案。CA-P-8): 所有権の喪失を記録しているときは、ロック文書が自分の `owner`・`job_id` のままでも削除しない(起動時の回復 5.8 か、管理者のロック解放 5.4 に委ねる)。解放(5.5)は、所有権の喪失を記録しておらず、かつロック文書が自分のものであるときだけ行う。ハートビートの停止の待ちが上限(11章)を超えたときは、所有権の喪失として扱い、ロック文書は削除せずに終了処理を続ける。
- `source_delete` ジョブは、後続の削除を止めて `failed` にする(確定。CA-K-11 の要件(2))。再実行で復旧する(8章)。

### 5.8 Crawler 起動時の回復(案。CA-P-9)

Crawler は、crawler-api の受付と Job Runner・Scheduler を始める前に、次を行う。対象は `owner` が自分のロックと、そのジョブだけ。

1. `running` のジョブ(`crawl`・`source_delete`)を `failed`(`crawler_restart`)にする。登録結果は最後に記録した値のままにする(集計の確定前なら `partial=true`、確定後なら `partial=false`。終了通知の送信の有無を問わない。7.7)。ポーリング中だったジョブには、確認結果の区分を書かない(案。ユーザー回答 2026-11-16 で、書かない案どおりに CA-U-13 を解消)。終了通知は送らない。
2. 終端状態のジョブのロック、ジョブ記録のないロック(孤児ロック)、手順 1 で `failed` にしたジョブのロックを、読んだ版を条件に削除する。
3. `queued` のジョブは、そのまま残して `queued_at` の順に実行する(ロックは保持したまま。`lease_expires_at` は null。期限が入っていても、実行開始で再設定される)。
4. `owner` が自分以外のロックは触らず、警告をログに出す(単一 Crawler の前提では起きない)。

実装で決めた補足(CA-P-64): (a)判断できないロックは削除しない(保守側)。`owner` が自分以外のジョブが `running` のままのロックは、触らず警告する。(b)ロックが指すジョブ記録の `status` が形式不正で読めないときは、そのロックを削除せず、ジョブ記録も変更せず、警告して続行する(回復全体を止めない)。管理者のロック解放も同じ状況を `lock_in_use` にする。解消する手段は、運用者が OpenSearch 上で該当のジョブ記録(または孤児ロック文書)を手で直す・削除することだけである(ソース削除ジョブの再実行は、ロックが残っていて受付が 409 `lock_held` になり、順 3 もジョブ記録・ロックを消さないので、手段にならない。コードの読みによる判断で、実機では未確認。運用手順に書く。CA-U-3 と同様)。

`source_delete` ジョブが中断した場合、`loreley-sources` の `status=deleting` は残る(8章)。新しいクロールは起動できず、ソース削除の再実行で復旧する。

**回復にかかる時間(v0.6。実測と計算。1 台の開発用 Mac での測定で、通常時の桁の確認)**:

- **操作の数**(計算): 回復する対象がない最小構成は Store 層の 2 操作で、通常は ms で終わる。前回クラッシュで `running` のジョブやロックが残っている典型は 5 操作(`list` 系は 1 操作が 2 回のリクエスト)。
- **通常時**(実測): 回復する対象がない最小構成の回復は、起動の約 0.1 秒後に終わった。Crawler を `docker restart` すると、API が受付を再開する(EP-06 が初めて 202 になる)のはそのコマンドが返ってから約 3 秒後(コマンドは 1.3〜1.6 秒で返るので、開始からは約 4〜5 秒)だった。その間の Admin API の受付は 503 `crawler_unreachable`(接続拒否で、12〜23 ms で返る)。クロール中に停止した場合は、回復が `failed_jobs=1 deleted_locks=1` で、ジョブを `failed`(`crawler_restart`)にしてロックを消した。Docker の healthy 表示は、確認の間隔(15 秒)の都合で、実際に受け付けられるようになってから最大約 15 秒遅れる(コマンドが返ってから 16.1〜16.3 秒)。
- **OpenSearch が停滞(応答しない)しているとき**(実測): 回復の最初の操作が、1 操作の計算値の約 93 秒(30 秒 × 3 回 + 待ち約 3 秒。読み取りタイムアウト型を仮定)で失敗し(`StoreUnavailableError`)、**プロセスが終了して Docker が再起動し、約 90〜100 秒の周期で繰り返す**(5 分間 healthy にならなかった)。`--start-period` の 180 秒はこの周期より長いので、その間は `starting` のままになる(unhealthy にならない。unhealthy は再起動の契機にならず、Crawler に依存するサービスもない)。OpenSearch が戻った直後の回復は 1 秒以内に完了した。実害は、管理画面で Crawler が接続できない表示が続くことだけで、設計どおり(回復の失敗は再起動に任せる)。

### 5.9 書き込みの応答喪失とリトライ(実装で決めた内容。CA-P-58)

Store 層の書き込みがタイムアウト・接続断で失敗してリトライしたとき、最初の書き込みはすでに成功していた可能性がある。リトライの結果が `AlreadyExists`(`create`)や `Conflict`(版条件つきの書き込み)でも失敗とは決めず、**記録を読み直して、自分の書き込みなら成功として扱う**。

- ロックの取得: `create` が `AlreadyExists` なら読み直し、`owner`・`job_id` が自分のものなら取得成功、他のものなら拒否する。読む前に消えていたら取り直す(上限付き。尽きたら `lock_acquire_contention`)。
- リースの設定・ハートビートの更新・ロックの解放: 5.3・5.5 のとおり、条件が外れたら読み直して判定し直す(尽きたら `lease_contention`・`lock_release_contention`)。
- ジョブ記録: `create` が `AlreadyExists` なら読み直し、記録の内容が自分が書こうとした内容と一致すれば成功、異なれば `job_id` の衝突(4.3)。更新は、読み直した内容が**自分の書いた内容と一致するとき**成功とみなす。
- スキップ記録・原本サイズ超過記録: 読み直して `last_job_id` が今回のジョブなら、すでに書いたとみなして書き直さない(`consecutive_skips` を二重に増やさない。3.3.3)。

読み直しを繰り返しても競合が解けないときは、理由名つきの `StoreUnavailableError`(9.1)にする。

**読み直し・書き込みの回数(v0.6。値は変えない。計算)**: 版条件つきの書き込みが競合したときの読み直しは、`jobs` のロック・ジョブ記録・解放が **3 回**(共通の定数)、設定の登録・更新(`sources`)が **5 回**(書き手が増えうるので別の値で、設定可能)、スキップ記録・原本サイズ超過記録の書き込みが **3 回**である。書き手は通常 1 者(または先に条件に勝った側が有効な 2 者)なので、1 回で解けるのが通常で、尽きたときは上の `StoreUnavailableError` になる。競合が続く周回の所要時間は測っていない(実機未確認)。

---

## 6. 取得とリトライ・スキップ

### 6.1 リトライ設定(案。CA-P-18)

| 設定 | 仮値 | 内容 |
| --- | --- | --- |
| 最大試行回数 | 3 回(最初の 1 回 + リトライ 2 回) | リクエスト単位(Indexer API の呼び出し)と、文書ごと・処理段階(取得、登録)ごとに数える |
| バックオフ | 初回 1 秒、2 倍、上限 30 秒、ジッタあり | 指数バックオフ |

- 値は arch 4.4(案)と SD v0.8 3.1(案)の既定値に合わせる。設定可能で、未決(CA-U-1)。無制限のリトライにならないよう、必ず上限を置く。
- Connector は内部でリトライしない(interface CI-P-5)。リトライの回数の規則は、ここに一本化する。
- **例外(v0.7。確定。CA-K-23。interface CI-K-11)**: 列挙(`next()`)の中で行う HTTP 取得(Web のページと robots.txt)に限り、Connector の中で上限つきのリトライをする。回数・待ち・対象・列挙全体の上限は connector-web 7.5 が正本(数値は connector-web の案 CW-P-18。最大 3 回・1 秒から 2 倍・上限 30 秒・ジッタ 0.2 は本節と同じ形)。尽きたら列挙の `Failed` で、Crawler はその `Failed` をリトライしない(6.2 のまま)。`fetch` の要求は Connector の中でリトライせず、本節の設定で Crawler がリトライする(試行の回数が 3 × 3 にならないため)。Connector の中のリトライの待ちも中断の問い合わせの対象(4.7)。
- リトライの待ちの間もハートビートは続く(5.3)。
- **試行回数の数え方**(実装で決めた内容。CA-P-68): 最大試行回数は、**リクエスト単位**(Indexer API の呼び出し、取得の試行。リクエスト全体の失敗のリトライ)と**文書単位**(バッチ応答で `document_rejected`・`write_conflict`・`update_conflict` になった文書だけの再送)を、別枠で数える(それぞれ最初の 1 回を含めて 3 回)。文書単位の再送の前の待ちも、リクエスト単位と同じバックオフに従う。待ちの間も、所有・取り消しの確認点を通す。
- **値の根拠と限界(v0.6。値は変えない。ユーザー承認 2026-12-05)**: この再試行の設定(3 回、待ち 1 秒 → 2 秒)は **Store 層(OpenSearch)の呼び出しと Indexer API の呼び出しで共通の 1 組**である(設定は分けていない)。
  - **Store 層**(実測): OpenSearch を止めると、Admin API の書き込み(クロール起動・設定の登録)は、再試行の待ち(1 + 2 秒)だけで 503 `crawler_unavailable` を **2.945 秒**で返した(Admin API の応答待ち 60 秒の内側)。
  - **Indexer 呼び出し(限界)**(実測): 待ちの合計は約 3 秒で、**Indexer の再起動(停止から受付の再開まで約 4〜5 秒)より短い**。クロールの最中に Indexer を再起動すると、約 3〜5 秒後にジョブが `failed`(`indexer_unavailable`)になる(Indexer の停止でも約 3 秒後)。待ちを延ばす値の変更は、Store 層の失敗の通知(OpenSearch が止まったときの 503 と、Store 操作の計算値 約 93 秒)まで延ばすため採らなかった。
  - **運用上の注意**: **クロールの最中(`running` のジョブがある間)に Indexer を再起動・停止しない**。失敗(`failed`(`indexer_unavailable`))したら、Indexer が healthy になってから、クロールを再実行する(9章)。
  - **対応方針(案。別 Issue #71)**: Indexer 呼び出し専用の再試行設定(例: 待ちの合計 15 秒以上)を設け、再起動に耐える長さにする。Store 層の再試行(3 回・待ち約 3 秒)は変えない。実装の変更(設定・`indexer_client`・呼び出し側)を伴うので、この改訂では扱わない。

### 6.2 失敗の種別と Crawler の扱い(案。CA-P-19)

interface 6章の属性(`scope`・`retry`)に合わせる。`retry` が `transient` または `unknown` ならリトライし、`permanent` ならリトライしない(SD v0.8 3.1 の案は、`permanent` も同じ回数を試すとしていたが、interface が属性を用意したため、属性に従う)。**PD v0.19 との差**(I-8): PD(4.2 など)は、取得できない文書(権限エラーなど)も数回リトライしてからスキップすると読めるが、本書は `retry=permanent` の属性に従い、権限エラー(`fetch_permission_denied`)をリトライせず、即時にその文書だけをスキップする(再試行で直らないため。PD の趣旨である「その文書だけスキップ」は満たす)。例外が 2 つある。列挙の `Failed` は、ストリーミング列挙を途中から再開できないため、`retry` に関わらずリトライしない。`create` の失敗は列挙の前なので、`retry` が `transient`(例: `source_unreachable`)ならリトライする(開始通知の前。4.5 の手順 8)。リトライを尽くしてもだめなときの扱いは次の表。

| 失敗 | 出所 | リトライ | 尽きたら、または即時 | 連続スキップの計数 |
| --- | --- | --- | --- | --- |
| `fetch_transient`(document・transient) | 取得 | する | その文書をスキップ(`stage=fetch`) | 数える(取得段階) |
| `fetch_permission_denied`(document・permanent。I-8) | 取得 | しない | その文書をスキップ | 数える(取得段階) |
| `fetch_not_found`(document・permanent) | 取得 | しない | その文書をスキップ(下記) | 数える(取得段階) |
| `connector_internal_error`(取得時。document・unknown) | 取得 | する | その文書をスキップ。連続して規定の件数に達したらジョブ `failed`(6.3。interface 6.2 の申し送りへの対応) | 数える(取得段階) |
| `oversize`(document・permanent。取得時) | 取得 | しない | スキップではなく、原本サイズ超過として記録(6.5) | 数えない |
| `invalid_external_id`(document・permanent) | 共通処理 | しない | 登録せず、識別子エラーとして記録(CA-P-25)。スキップではない | 数えない |
| `external_id_collision`(document・permanent) | 共通処理 | しない | ジョブ `failed`(CA-P-24) | |
| 列挙の `Failed`(source) | 列挙 | しない(列挙のやり直しはしない) | ジョブ `failed`(4.8) | |
| Indexer の文書単位 `document_rejected` | 登録 | する(その文書だけを再送) | その文書をスキップ(`stage=index`) | 数える(登録段階) |
| Indexer の文書単位 `oversize` | 登録 | しない | スキップではなく、原本サイズ超過として記録(6.5) | 数えない |
| Indexer の文書単位 `lock_not_owned` | 登録・last-seen | しない | スキップもしない。ジョブ `failed`(`lock_lost`。5.7) | |
| Indexer の文書単位 `write_conflict`・`update_conflict` | 登録・last-seen | する(上限付き) | 解消しなければジョブ `failed`(`conflict_unresolved`)。期限削除は行われない。スキップの対象にしない(確定。CA-K-10) | 数えない(K51 からの導出。arch 3.5 の案) |
| リクエスト全体の 500・503・接続エラー・タイムアウト | 全 API(Status API を除く。7.6) | する | ジョブ `failed`(スキップにしない。7.8) | |
| リクエスト全体の 400・409 | 全 API | しない | ジョブ `failed`(7.8) | |

- `fetch_not_found` をスキップにするのは、件数照合を保つためである(導出)。その文書が列挙の対象だったのに登録されなかったとき、スキップ一覧に載せないと `enumerated_count` と `N_seen + E_missing` が合わなくなる(7.5)。実際にファイルが消えていた場合は、次のクロールで列挙されず、記録も消える(6.4)。
- 列挙の `Failed` をリトライしない方針は v0.7 でも変えない。列挙中の一時失敗は、Connector の中のリトライ(6.1 の例外。CA-K-23)で吸収し、尽きたものだけが列挙の `Failed` として届く(interface CI-U-11・I-40 の解消)。
- `ConnectorInterrupted`(v0.7。CA-K-24)は失敗の種別ではなく、上の表のどの行にも当たらない。取得中に送出されても、リトライせず、スキップ記録を作らず、ジョブの取り消し・所有権の喪失の処理(4.7)に進む。
- 抽出の失敗(`extract_failed`)は、Indexer が `status: ok` で返すため、リトライもスキップもしない(arch 4.3)。
- OpenSearch 全体の異常は、Indexer がリクエスト全体の 503 で返す(`store_error` という失敗種別はない。api 4.3)ので、文書単位のスキップにならない。

### 6.3 連続スキップの打ち切り(案。CA-P-20)

- スキップの連続を、**取得段階と登録段階で別々に**数える。
  - 取得段階: 取得でのスキップ(`fetch_*`、取得時の `connector_internal_error`)。**取得に成功した**(`fetch` が原本を返した)文書が入るとリセットする。
  - 登録段階: Indexer の `document_rejected` によるスキップ。Indexer が **`status: ok` を返した**文書が入るとリセットする。
- どちらかが規定の件数(仮値 20 件。設定可能。CA-U-1)に達したら、ジョブを `failed`(`skip_limit_exceeded`。`failure_detail` に段階と直近の失敗の分類名)にする。`oversize` と識別子エラーは、計数を増やさず、リセットもしない。
- 例: 500 件の列挙のうち、読めないファイルが散在して 20 件ある。間に取得に成功する文書が入るので、取得段階の連続は 20 件に達しない。20 件はスキップされ、ジョブは `partially_succeeded` になる。一方、マウント切れなどで取得が連続して 20 件失敗すれば、`failed` になる。
- この打ち切りの主体は Crawler で、Indexer は `document_rejected` の連続を数えない(確定。CA-K-10。api 3.5)。件数の 20 は案(設定可能)。
- **登録段階の連続 20 件は api 3.5・SD v0.8 3.1 の案どおり。取得段階への拡張は、それらにない本書の独自の拡張**(案。取得の失敗が連続するのは、マウント切れなどの全体の異常の疑いがあるため。拡張自体の是非は CA-U-16)。
- `connector_internal_error`(取得時)の連続は、取得段階の計数に含める。専用の閾値は置かない(MVP。interface 6.2 が委ねた「連続発生時の打ち切り」の本書での答え)。
- 取得中の `ConnectorInterrupted`(v0.7。CA-K-24)は、計数を増やさず、リセットもしない(スキップではなく、ジョブの終了に進むため。4.7)。
- Web では、取得段階の連続 20 件は「サイトが落ちた」ことの検知として、そのまま使える(connector-web 8.3 の導出)。
- **計数の反映順**(実装で決めた内容。CA-P-68): 登録段階の連続スキップは、文書単位の再送を終えてから、バッチの文書の順に計数へ反映する(再送の回の順に反映すると、散在するスキップが連続して見えるため)。

### 6.4 スキップ記録(案。CA-P-22)

- 文書をスキップするとき、その文書の `skip` 記録を書く(なければ作り、あれば `attempts`・`last_skipped_at`・`last_job_id` を更新し、`consecutive_skips` を 1 増やす)。書く内容は 3.3.3。本文・秘密情報は書かない。
- スキップ記録は、クロールの最後(終了通知の前。手順 11)に整理する。そのソースの `skip` と `oversize` の記録を、3.1 の全件走査で一覧し(`record_type` ごとに 1 回ずつ走査する。10,000 件を超えても取りこぼさない。CA-P-53)、次のどちらかに当てはまるものを 3.1 のバルク削除で削除する。判定は**記録の種類ごと**で、残すのは「今回もその種類の結果になった文書」の記録だけである(実装で決めた内容。CA-P-70。v0.3 の (a) の字義どおりだと、前回スキップして今回原本サイズ超過になった文書の `skip` 記録が残り続けるため、種類ごとの判定に具体化した)。`skip` 記録は今回スキップした文書のものだけ、`oversize` 記録は今回原本サイズ超過だった文書のものだけを残す。それ以外は削除する。すなわち次の記録である。
  - (a) 今回のクロールで列挙され、その種類の結果にならなかった文書(登録に成功した文書、別の種類の結果になった文書)の記録。
  - (b) 今回のクロールで列挙されなかった文書(元ファイルが消えた)の記録。

  `document_id` が読めない(形式不正の)記録は、判断できないので消さない(ソース削除の順 3 は、そのソースの記録をすべて消すので、形式不正な記録も消す。8.1)。整理は、件数の不変条件の確認(7.5)の後に行う。
- 整理は、列挙が `Completed` で、すべての応答を確認し終えた後にだけ行う(失敗したクロールで消すと、残すべき記録を失うため)。1 件ずつ登録のたびに削除するのではなく、一覧して、まとめて行う(導出。件数が多いときの呼び出しを減らす)。
- ソース削除では、そのソースの記録をすべて削除する(8章)。
- Indexer はスキップ記録を読まない(arch 2.3)。スキップした文書の ID は、終了通知で Indexer に渡す(7.5)。

### 6.5 原本サイズ超過(案。CA-P-23。interface CI-U-3 への対応)

Crawler 側でも上限を超えた原本を拒否する(確定。CA-K-14。Indexer との二重防御)。拒否の方式・記録・影響は次のとおり(案。CA-U-4 は 2026-11-16 に解消。上限値などの数値は仮値のまま。interface の CI-U-3)。

- **方式**: 上限は Crawler の設定 `max_raw_bytes`(仮値。Indexer の `MAX_RAW_BYTES` 以下にする。CA-U-14)。共通処理が `fetch` の `max_bytes` として渡し、Connector が読み取り中の超過で `oversize` を送出する(interface 7章)。`DocumentRef` に `size_hint` があり、それが上限を超えるときは、読まずに `oversize` にする(案)。
- **Indexer 側の拒否**: Crawler の上限が Indexer の上限以下なら、通常は Indexer の拒否は起きない。起きた場合(Crawler の設定の不整合や、申告 `size` の食い違い)は、バッチ応答の `oversize` として同じ扱いにする。
- **記録**: `oversize` 記録(3.3.4)を書く。スキップ記録とは別にする(PD 4.2「スキップではなく」)。整理は 6.4。
- **ジョブの status への影響**: なし(案)。原本サイズ超過だけで `partially_succeeded` にはしない。登録結果の `oversize_count` で数える(7.7)。
- **終了通知**: Crawler 側の拒否と Indexer 側の `oversize` の結果から `document_id` を集め、重複を除いて `oversize_document_ids` に載せる(7.5)。新規文書は Indexer に送られず索引にないので、載せないと件数照合が合わなくなる(interface 7章)。
- すでに索引にある同じ文書は、Indexer に送らないので書き換わらない(確定。CA-K-14)。`last_seen_at` は列挙時に更新済みで、削除対象にならない。

---

## 7. Indexer との連携

契約(エンドポイント、項目、エラー)は api が正本で、本書は再掲しない。エンドポイントの形・キー名・失敗種別名は api では案(Indexer 実装で採用中)で、本書はその名前で参照する(I-5)。

### 7.1 呼び出し順(確定。CA-K-3)

| 段階 | 内容 | api | 備考 |
| --- | --- | --- | --- |
| 1 | ロック取得(受付) | | 4.3、5.2 |
| 2 | 実行開始(設定の読み取りとスナップショットの確定)、`validate_config`・`create` | | 4.5。Indexer を呼ばない |
| 3 | 開始通知 | 4.1 | ロック取得後・列挙前 |
| 4 | `last-seen` の要請(チャンクごと) | 4.2 | 取得より前 |
| 5 | バッチ登録(チャンクごと) | 4.3 | 同期。文書単位の結果 |
| 6 | 終了通知 | 4.4 | すべての `last-seen` とバッチ登録の応答を確認した後。202 |
| 7 | 削除結果のポーリング | 4.5 | 終端状態になるまで。ロックは保持 |
| 8 | 記録とロックの解放 | | 5.5 |

段階 2 は Crawler 内部の処理で、Indexer の契約ではない(案。4.5)。ソース削除は別の順序(8章。api 4.6〜4.8)。

### 7.2 各 API の使い方

Crawler が何を送り、応答をどう扱うか。エラー別の扱いは 7.8。

| API | 送る内容(Crawler 側の出どころ) | 応答の扱い |
| --- | --- | --- |
| 開始通知 | `crawl_id`(= `job_id`)、`source_id`、設定スナップショットの 6 項目(`crawl_started_at`、`ttl`、`ratio_threshold`、`min_delete_count`、`force_delete`、`rewrite_mode`。`settings_snapshot` の値) | 200 で次へ。再送は同一値(7.4) |
| `last-seen` | `crawl_id`、`crawl_started_at`(スナップショットと同じ文字列)、`lock`(`owner`・`job_id`)、`document_ids`(Crawler が算出した小文字 64 桁の 16 進) | `updated`・`unchanged`・`not_found` は成功(新規文書の `not_found` は正常)。`update_conflict` は上限付きでリトライ。`lock_not_owned` は `failed`(6.2) |
| バッチ登録 | `crawl_id`、`crawl_started_at`、`lock`、`documents[]`(interface 4章の項目。`external_id` は interface 5.1 の最終形、`raw_content` は標準の base64、`content_hash`・`size` は共通処理の導出値) | 文書単位の結果を集計(7.7)。`status: failed` は 6.2。`status: ok` は成功(`extract_failed: true` も成功) |
| 終了通知 | `source_id`、`outcome`、(`enumeration_completed` のとき)`enumerated_count`・`skipped_document_ids`・`oversize_document_ids`、`finished_at`。固定した内容(7.5) | 202 は冪等に処理されたことだけを示す(7.5) |
| Status API | `crawl_id` | 7.6 |
| ソース削除 1〜3(8.1 の順 1・2・4) | 8章 | 8章 |

### 7.3 バッチ化と `last-seen` の分割(案。CA-P-17)

- `last-seen`: チャンク内の `document_id` を、`last-seen` の分割の上限(11章。Indexer の `MAX_LAST_SEEN_IDS` 以下。仮値は README 3章)ごとに分割して送る。
- バッチ登録: 次のいずれかに達したらバッチを閉じる(仮値。設定可能。CA-U-1)。
  - 文書数(Indexer の `MAX_BATCH_DOCUMENTS` 以下)
  - 原本のバイト数の合計(Indexer の `MAX_BATCH_BYTES` 以下で、base64 後のリクエストボディが `MAX_REQUEST_BODY_BYTES` 以下になる値)
- Crawler の仮値は、Indexer の設定の上限以下でなければならない(超えるとリクエスト全体が 400 になり、ジョブが `failed` になる)。上限は Indexer の設定で、API からは取得できない(CA-U-14)。
- 失敗した文書だけを再送する(その文書を含む新しいバッチで送る。Indexer は冪等。api 3.5)。バッチ応答の文書の結果が一部だけ得られないとき(リクエスト全体の失敗)は、バッチ全体を同じ内容で再送する。
- 取得した原本は、バッチを登録して応答を集計するまでメモリに持ち、その後に解放する(4.6。interface 7章)。保持する原本はバッチ 1 つ分までで、バッチの合計バイト数(仮値)が Crawler のメモリの上限を決める。チャンクの件数は原本の保持量を決めない(チャンクに残るのは `DocumentRef` と ID だけ)。

### 7.4 設定スナップショットと再送時の同一値(確定。CA-K-5)

- 設定スナップショットは、実行開始(手順 6。`running` への遷移の直後)に 1 度だけ組み立てて `settings_snapshot` に保存し、開始通知・`last-seen`・バッチ登録の `crawl_started_at` を含め、同じ値(同じ文字列)を使う。
- スナップショットの元になる `ttl`・`ratio_threshold`・`min_delete_count` と、Connector に渡す `connector_config` は、手順 6 の同じ 1 回の読み取りの結果で、同じ版である(案。CA-K-5 の確定には含まれない。CA-P-51。3.2)。
- 型は strict に送る(確定。arch K59): `ttl` と `min_delete_count` は整数、`ratio_threshold` は有限の数値、`force_delete` と `rewrite_mode` は真偽値。`"true"` や `1` などに変換して送らない(7.10)。`rewrite_mode` は省略せず、常に真偽値で送る(省略と `false` は同じ扱いだが、固定のためにそろえる。導出)。
- Indexer は意味上の範囲を検証しない(arch K59)。Crawler も範囲を検証しない(CA-K-16)。
- 設定の `description`(3.2。v0.5。CA-P-78)は、設定スナップショットにも開始通知にも含めない。Indexer は説明を使わない(Indexer 設計書の項目は変えない)。
- 開始通知のリトライ(7.8)は、同じスナップショットを送るので、応答が失われても冪等に収束する(api 4.1)。

### 7.5 終了通知

- **内容の組み立て**(`enumeration_completed`。項目名は api 4.4。案で、Indexer 実装で採用中):
  - `enumerated_count`: 列挙した文書の `document_id` の集合の件数(重複を除く)。スキップした文書・抽出失敗の文書・原本サイズ超過の文書を含む。FS の対象外のファイルは列挙しないので含まない(確定。CA-K-7。ユーザー回答 Q2)。識別子エラーの文書は `document_id` を持たないので含まない(CA-P-25)。
  - `skipped_document_ids`: スキップした文書(6.2。`fetch_not_found` を含む)の ID(重複を除く)。`oversize_document_ids` とは別項目(案。arch P32)。
  - `oversize_document_ids`: 原本サイズ超過の文書(Crawler 側・Indexer 側)の ID(重複を除く)。
  - `skipped_count`(任意): `skipped_document_ids` の件数。`finished_at`: 内容を固定する時刻。
- **件数照合を成り立たせる規則**(導出。CA-P-21): Indexer は `enumerated_count == N_seen + E_missing` のときだけ削除を判断する(式は確定。CA-K-7)。`N_seen` は `last_seen_at >= crawl_started_at` の件数(api 4.4)、`E_missing` は `skipped_document_ids` と `oversize_document_ids` の和集合のうち、索引にないものの件数。したがって、列挙した文書は、(a) 索引にあって `last-seen` で更新されたか、(b) `skipped_document_ids` または `oversize_document_ids` に載っているか、のどちらかでなければならない。登録に至らなかった列挙済みの文書(新規で索引にないもの)をどちらにも載せないと、件数が合わず、削除が見送られる(`validation_failed`)。Crawler は索引を読めないので、登録されなかった列挙済みの文書は、すべてどちらかに載せる。`skipped_document_ids` と `oversize_document_ids` は、今回のクロールの `crawl` の実行状態(ジョブ実行が保持するメモリ上の集合)から作る(永続のスキップ記録・原本サイズ超過記録からは作らない)。共通処理が持つのは列挙済みの ID の集合(CA-P-26)だけで、スキップ・サイズ超過の ID の集合は持たない(interface 2章の共通処理の定義)。
- **ID の合算件数の上限**(S-1): `skipped_document_ids` と `oversize_document_ids` の合算件数が Indexer の `SKIP_OVERSIZE_ID_LIMIT`(既定 10,000。13.1)を超えると、Indexer は終了通知を 202 で受理したうえで、削除の判定を `validation_failed`(`id_limit_exceeded`)にする(削除されない。api 4.4)。上限は Indexer の設定で、API から取得できない(CA-U-14)。Crawler は、合算件数が警告閾値(11章の仮値。Indexer の `SKIP_OVERSIZE_ID_LIMIT` に合わせて設定する)を超えそうなとき、ジョブ記録の `warnings` に警告を残す(案。CA-P-41)。
- **固定**(確定。CA-K-6): 初回の送信を始める前に、内容を `finish_notice` に保存する。再送は保存した内容をそのまま送る。`failed`・`cancelled` の通知も同じ(固定の対象)。
- **送信の開始の記録**(`send_started_at`。案。CA-P-42): 初回の送信を始める直前に、`finish_notice` に記録する。取り消しが有効かどうかの境界に使う(4.7)。
- **`failed`・`cancelled` の通知内容の省略**(案。Indexer 実装で採用中。api 4.4、API-U-12): 内容は `outcome`・`source_id`・`finished_at` だけにする。Indexer は省略を受理し、ID 一覧は保存しない。省略が受理されなくなった場合は、api 4.4 の「可能な範囲で送る」に従い、`enumerated_count` と ID 一覧を含めて固定する。
- **固定後・初回送信前の取り消し**(案。CA-P-42): まだ Indexer に届いていないので、取り消しは有効とする。固定済みの `enumeration_completed` は送らず、`outcome=cancelled` の通知を新たに固定して送る。K24・K25 の「再送では同一内容」は、送信を始めた通知に対する規則と解釈する(導出。4.7)。
- **202 は受理の確認ではない**(確定。CA-K-8): 遅れた通知や未知の `crawl_id` にも 202 が返るため。受理の有無は、ポーリング(7.6)の最初の応答で確認する。根拠は、`finish_received_at` があること、または `status=failed` かつ `reason` が `outcome_failed` / `outcome_cancelled` であること(api 4.5)。根拠が得られない終端状態(例: `discarded`)は、警告をジョブ記録に残す(案。CA-P-29)。202 の後の最初の応答が `running` かつ `finish_received_at` なしのときも、警告を残してポーリングを続け、上限時間で `unconfirmed` にする(通常は起きない。Indexer は `finish_received_at` を永続化してから 202 を返す。api 4.4)。
- **リトライ**: 6.1 の設定に従う。500・503・接続エラー・タイムアウトはリトライし、直らなければ `finish_notice_failed` でジョブを `failed` にする(削除が行われないだけで安全。応答だけが失われた場合は、削除が進みうる。CA-K-9)。409(`finish_content_mismatch`・`finish_source_mismatch`)は Crawler の不具合の検出で、リトライしない。
- **件数の不変条件の確認位置**(実装で決めた内容。CA-P-71): 件数照合の Crawler 側の局所的な不変条件「`enumerated_count` = 登録した文書 + スキップした文書 + 原本サイズ超過の文書」(識別子エラーの文書は含まない)を、**登録結果の確定の直後・記録の整理(6.4)の前**に確認する。成り立たないのは Crawler の不具合なので、壊れた集計をもとに記録を消さない・削除の判断のきっかけになる通知を送らないよう、整理も `enumeration_completed` も行わず、ジョブを `failed`(`internal_error`。値は載せない)にして、`failed` の通知を送る(4.8)。終了通知の送信の前にも確認する(二重防御。足し算だけで安価)。
- **終了通知の送信前の確認**(実装で決めた内容。CA-P-72): `enumeration_completed` は削除の判断のきっかけになる通知なので、内容を固定して `finish_notice` に保存した後、`send_started_at` を記録する前に、所有・取り消し・メンテナンスフラグを確認する。ロックを失っている・メンテナンス中なら送らず、ジョブを `failed` にして `failed` の通知を送る(送信を始めていないので、4.8 の条件を満たす)。送信(リトライを含む)の確認点は取り消しだけ(終了通知は所有確認の対象外。5.7)。`failed`・`cancelled` の通知は確認点を通さず、固定済みの未送信の `enumeration_completed` は置き換え、`send_started_at` を記録しない。記録の形式は 3.3.1、送信の失敗の対応づけは 7.8。
- **取り消し**: 4.7(案。CA-P-42)。初回の送信を始めた後の取り消しは、削除を止められない。送信中(リトライ中)に取り消されたときは、リトライをやめる。Indexer に届いたかどうかは不明のままで、確認結果の区分は書かない(削除が進みうることは CA-K-9 のとおり)。

### 7.6 Status API のポーリングと確認結果の区分

- 終了通知(`enumeration_completed`)の 202 を確認したら、`status` が終端状態(`running` 以外)になるまでポーリングする(確定。CA-K-3)。間隔・上限時間・失敗の連続回数は仮値(CA-U-1)。待機中(`waiting_for` あり)も `running` のままなので、続ける。
- 列挙の失敗・取り消し(終了通知の前)・開始通知の失敗のときは、ポーリングしない(確認に入らない)。
- **契約にない `status` の扱い**(実装で決めた内容。コードレビューの指摘 2026-11-16。CA-P-73 の補足): `running` 以外をすべて終端とみなす(CA-K-3)ので、Status API の応答の `status` が Indexer の契約の値(`running`・`deleted`・`skipped_by_ratio`・`validation_failed`・`discarded`・`failed`。indexer-api 4.5。名前の一覧は案)にないとき(バージョン不整合・想定外の応答)は、終端とみなさず(`confirmed` の根拠にせず)、応答の解析で契約違反(`IndexerRejected(malformed_response)`)にする。ポーリングの失敗の一つとして数える(404 以外なので、連続が規定の回数に達すると `unconfirmed`)。Indexer が `status` に値を足したときは、Crawler の側の一覧の更新が要る。
- ポーリングの失敗(リクエストのタイムアウト、接続エラー・5xx、404)は、成功の応答が入るたびに連続の数え直しとする。連続が失敗の連続回数(リトライ設定の回数。6.1)に達したら、またはポーリング全体の上限時間を超えたら、確認を打ち切る。**打ち切った場合は、警告と確認結果の区分をジョブ記録に残すだけで、ジョブの status は変えず、再確認しない**(確定。CA-K-4)。
- **確認結果の区分**(名称と対応は案。CA-P-30):

  | 区分 | 条件 |
  | --- | --- |
  | `confirmed` | 削除結果が終端状態になったことを確認できた |
  | `unconfirmed` | ポーリング全体の上限時間を超えた(待機中のままを含む)。または、連続した失敗に 404 以外(接続エラー・5xx・タイムアウト)が 1 つでも含まれて、連続回数に達した。終了通知後の取り消しで確認を打ち切った |
  | `unknown` | 404 だけが、連続回数に達するまで続いた |
  | (記録しない) | 確認に入っていない・終えられなかったジョブ(列挙の失敗、終了通知前の取り消し、開始通知・終了通知の失敗、ポーリング中の Crawler の停止と回復。回復時は区分を書かない。ユーザー回答 2026-11-16 で CA-U-13 を解消) |

- 404 は、保持件数を超えて消えた、または `loreley-deletions` を失った場合を意味し、Crawler は区別できない(api 4.5。「結果不明」に統一する)。
- 終端状態を確認したら、削除結果の要約(`status`、`reason`、`forced`、`target_count`、`denominator`、`deleted_count`、`enumerated_count`、`n_seen`、`e_missing`、`finish_received_at`、`deletion_started_at`、`finished_at`)を `deletion_summary` に写す(案。CA-P-32)。打ち切ったときは、最後に読めた応答の項目と読めた日時を写す。
- 削除結果の `failed`・`skipped_by_ratio`・`validation_failed`・`discarded` は、ジョブの status を変えない(確定。CA-K-4)。
- ポーリング中もジョブは `running` で、ハートビートを続ける(5.3)。ロックは、確認を終えるまで保持し、その後に解放する(5.5)。
- Admin View は、確認結果の区分と `loreley-deletions` の現在値を併記して「結果未確認」「結果不明」を表示する(arch 2.2。Admin API の領域)。
- **ポーリングの実装**(実装で決めた内容。CA-P-73): ポーリング全体の上限時間は、**最初の要請からの経過**で測る。最初の要請の前にも、所有・取り消しを確認する。待ちの間の確認点は所有・取り消しで、メンテナンスフラグは毎回は読まない。`deletion_summary` は、最後に読めた応答の項目を写し(値のない項目は省き、文字列は表示用に整形する)、確認を打ち切ったときだけ、その応答を読めた日時を `observed_at` として添える。`confirmation` は、確認に入ったジョブにだけ書く(列挙の失敗、終了通知の前の取り消し、開始通知・終了通知の失敗では書かない)。打ち切ったときの警告コードは `polling_aborted`(3.3.1)。

### 7.7 登録結果の集計と再送規則(案。CA-P-31)

Crawler が `loreley-jobs` のジョブ記録 `registration` に持つ(確定。CA-K-15)。項目名は案。

| 項目 | 内容 |
| --- | --- |
| `enumerated_count` | 列挙した文書の `document_id` の集合の件数(7.5 と同じ値) |
| `created_count` / `updated_count` / `unchanged_count` | バッチ応答の `change` の `created` / `updated` / `unchanged`(確定。arch K50)。`last_seen_at` の `result: unchanged` とは別(api 4.2) |
| `skipped_count` | スキップした文書の数 |
| `oversize_count` | 原本サイズ超過の文書の数(Crawler 側・Indexer 側の合計。重複を除く) |
| `error_count` | 抽出に失敗した文書(`extract_failed: true`)の数(ユーザー回答 2026-11-16 で、この定義のまま CA-U-4 を解消。`skipped_count`・`oversize_count` とは別。保持はジョブ記録の保持(3.5。MVP は自動で消さない)に従う) |
| `invalid_id_count` | 識別子エラーの文書の数(CA-P-25) |
| `partial` | 集計途中の値か |

- **再送時の規則**(案。api の API-U-16): `document_id` ごとに、**最初に受け取れた `status: ok` の結果**を保持し、再送の結果で数え直さない。応答を受け取れずに再送した文書は、再送の結果で数える。このため、`created` が `unchanged` と数えられうる(集計は厳密でない。契約に含めない。api 4.3)。`rewrite_mode=true` のクロールでは、既存の文書も `updated` になる。
- **途中の値**(案。SD v0.8 3.3 を引き継ぐ): バッチの応答を集計するたびにジョブ記録を更新し、`partial=true` にしておく。すべての応答を確認し終えたら、終了通知の前に `partial=false` で確定する。確定前にジョブが `failed`・`cancelled` で終わったときは、集計途中の値を `partial=true` のまま保持する(集計が 1 件もない段階の `failed` は、0 件・`partial=true`。確定。CA-K-15)。集計の確定後(終了通知の内容の固定後・送信の前後を問わない)の取り消しや失敗は、`partial=false` のまま(戻さない)。設定エラーなど、列挙に入る前の失敗も同じで、`registration` は 0 件・`partial=true` で付ける(実装で決めた内容。CA-P-60)。
- 集計の反映は、バッチの応答ごと(案。頻度は SD v0.8 12.5 の未決)。
- **識別子エラー**(CA-P-25): `invalid_external_id` の文書は、登録も `last-seen` の要請もできず、`enumerated_count` にも終了通知の `skipped_document_ids`・`oversize_document_ids` にも載せない。`invalid_id_count` で数え、ジョブ記録の `warnings` に件数と、上限付き(仮値)の例(分類名と、共通処理が見える規則適用前の `external_id` を切り詰めた表示用の文字列。孤立サロゲートは表示用置換。interface 5.1。保存前に共通処理が文字数の切り詰めと制御文字のエスケープも適用する。CA-P-48)を残す。`locator` は不透明で本体は中身を見ないので使わない(interface 3.2。I-43 は本書で解消。interface 3.2 は変更なし)。秘密情報を含みうる Connector(Web。URL のクエリなど。v0.6 の時点では将来の Connector)では、除去・伏字が前提(connector-web の CW-U-17。Web 設計書 10.1)。ジョブは `partially_succeeded` にする。個別の永続的な記録は持たない(次のクロールで同じ結果になるため。CA-U-7 は 2026-11-16 に解消)。
- **識別子エラーと削除判定**(導出。CA-U-7 は 2026-11-16 に解消): `invalid_external_id` の文書は `document_id` を持てず、登録されない。識別子の規則と Connector が変わらない定常状態では、その文書は索引に存在せず、`last-seen` も削除判定も関わらないので、安全である。**安全でなくなる条件**: 識別子の規則(interface 5章)や Connector の実装の変更で、以前は有効だった(索引にある)文書が不正になると、その文書は `document_id` を算出できず、`last-seen` が更新されないまま、`ttl` の経過後に期限削除の対象になる。件数照合は成り立つ(識別子エラーの文書は `enumerated_count` にも `N_seen` にも入らないため)ので、Indexer からは異常に見えない。削除対象が最小件数以下の小さなソースでは、割合ルールにも守られない(Indexer の割合ルール・最小件数。arch 9章)。**残るリスク**: 現行の案(`partially_succeeded`、削除は止めない)では、`invalid_id_count` の警告が残るだけで、管理者が気づく前に `ttl` が経過すれば削除される。`invalid_id_count` が 1 件でもあれば削除を抑止する選択肢は、PD・Indexer にない新規の挙動で、CA-U-7 に記録した(確定扱いにしない。承認前の記述。CA-U-7 は 2026-11-16 に案どおり承認)。**ユーザー回答 2026-11-16**: このリスクは、現状どおり警告のみ(`partially_succeeded`・削除は止めない)を受け入れた。管理者が `ttl` の経過前に `invalid_id_count` の警告に気づく運用とする(CA-U-7・CI-U-4 を解消)。
- **0 件列挙の警告**(案。CA-P-52): 列挙が 0 件で `Completed` になった(`enumerated_count` が 0)とき、登録結果の確定時(4.5 の手順 11)に、同じソースで直前に列挙を完了した `crawl` ジョブ(`registration.partial=false` の最新のもの。`registration` は索引しないので、新しい順に `_source` を読んで探す。読む件数は上限付き。11章)の `registration.enumerated_count` が 1 件以上なら、ジョブ記録の `warnings` に固定文のコード(例 `enumerated_zero_after_nonzero`。名称は案)と、前回の件数・`job_id` を残す。理由: 0 件の列挙は異常としない(PD v0.19 5.2。FS 3.4)ので、共有のマウントが外れて空に見えても、ジョブは `succeeded` になり、削除対象が最小件数以下の小さなソースでは割合ルールで守られず、`ttl` の経過後に削除されうる(導出)。警告は、管理者が気づく手がかりを足すだけで、ジョブの status・終了通知・削除の挙動は変えない。削除を保留するかは CA-U-19(選択肢 (a) 現状維持で承認 2026-11-16。保留する (b)(c) は採用しない)。管理者の確認手順は connector-file-system 3.4 に置く(13.7)。
- **ID 集合の保持**(案。CA-P-26。interface CI-U-10 への対応): 共通処理は、列挙した文書について `document_id`(32 バイトの値でよい)と、元の `external_id`(規則適用前)の SHA-256(32 バイト)を持つ。同じ `document_id` で元の値の SHA-256 が違えば衝突と判定できる。文字列は持たないので、衝突の検出時に手元にあるのは後に検出された 1 件の `external_id` だけである。`failure_detail` には、その 1 件の切り詰めた `external_id` と共有する `document_id` を載せる(案。CA-P-45)。もう 1 件は、同じ `document_id` になる別表記(NFC/NFD の違い、`\` と `/` の違いなど。interface 5.1、I-10)で、管理者は表示された側を(FS では `exclude_patterns` で)除けば衝突を避けられる。列挙を再実行して 1 件目を回収する案は、失敗経路だけの例外として実装コストが高いので採らない(案)。1 件あたりの大きさは、オブジェクトのオーバーヘッドを含めて 200 バイト前後と見積もる(推測。実測していない)。想定規模(10 万文書。arch 15.1。目標値ではない)で 20 MB 前後。保持する件数に上限 `max_enumerated_documents`(仮値)を置き、超えたらジョブを `failed`(`enumeration_too_large`)にする。保持できない規模の扱い(外部の領域に持つなど)は MVP では扱わない。

### 7.8 エラー別の扱い(案。CA-P-19)

api 3.4 の「Crawler の扱い」は案(ユーザー未確認)で、本書もその案を採る。リトライは 6.1 の設定。

| 応答 | 対象 API | Crawler の扱い |
| --- | --- | --- |
| 400 `invalid_request` | 全 | リトライしない。ジョブ `failed`(`indexer_rejected`)。ID・型・サイズなど Crawler 側の不整合の疑い(7.10) |
| 409 `crawl_already_finished`・`stale_crawl_started_at`・`crawl_start_conflict` | 開始通知 | リトライしない。ジョブ `failed`(`indexer_rejected`)。終了通知は送らない |
| 409 `crawl_not_started`・`crawl_source_mismatch`・`crawl_started_at_mismatch`・`crawl_already_closed`・`crawl_finished` | `last-seen`・バッチ登録 | リトライしない。ジョブ `failed`(`indexer_rejected`)。開始通知を送り直さない(api 4.2) |
| 409 `finish_content_mismatch`・`finish_source_mismatch` | 終了通知 | リトライしない。ジョブ `failed`(`finish_notice_failed`)。受理の有無は Crawler の不具合の検出で、優先度は低い(api 4.4) |
| 409 `lock_not_owned` | ソース削除 1〜3(8.1 の順 1・2・4。順 1 は Indexer が所有を確認しない契約だが、返ってきたときも順 2・4 と同じに扱う。CA-P-66) | リトライしない。ジョブ `failed`(`lock_lost`)。再実行で復旧する(8章) |
| 文書単位の `lock_not_owned` | `last-seen`・バッチ登録 | リトライもスキップもしない。ジョブ `failed`(`lock_lost`) |
| 404 `crawl_not_found` | Status API | ポーリングの失敗(7.6) |
| 500 `internal_error` | 全 | リトライ。直らなければジョブ `failed`(`indexer_unavailable`)。Status API ではポーリングの失敗 |
| 503 `unavailable`、接続エラー、タイムアウト | 全 | 同上。接続エラーは Indexer の起動前の接続拒否を含む(arch 2.4)。ソース削除 1・2(8.1 の順 1・2)の 503(試行・再実行の上限超過)も同じ扱いで、再実行で続きから完了する(8章) |
| 404 `not_found`・405 `method_not_allowed`・`http_error` | 全 | 契約外の呼び出し(Crawler の不整合)。リトライしない。ジョブ `failed`(`indexer_rejected`) |
| 2xx だが契約と合わない(成功のステータスの違い、JSON でない、必須項目の欠落、未知の値、要請との件数・対応の不一致。実装で決めた区分 `malformed_response`。CA-P-56) | 全 | リトライしない。ジョブ `failed`(`indexer_rejected`)。Crawler の不整合か、契約外の Indexer の疑い |

- 区分: 呼び出しごとの Status API の失敗の扱い(ジョブの status を変えない)は確定(CA-K-4)。`write_conflict`・`update_conflict` は確定(CA-K-10)。それ以外の最右列は案。
- 終了通知の失敗の対応づけ(実装で決めた内容。CA-P-72): 送信のリトライを尽くしたとき・409 は `finish_notice_failed`、それ以外の拒否(400・契約外の応答など)は `indexer_rejected`。Indexer の異常は、例外でなく型付きの結果(`IndexerUnavailable`: `http_500`・`http_503`・`connection_error`・`timeout`、`IndexerRejected`)で返し、呼び出し側が表のとおりに扱う。
- Indexer が応答を失った(タイムアウトした)後も、処理が続く窓がありうる。Indexer は同じソースの要請を直列に処理し、所有確認を文書ごとに行う(arch 8章)。残る窓は、MVP では既知の制限として許容する。

### 7.9 メンテナンスフラグ(案。CA-P-34。I-5 への対応)

- 形式は Indexer の仮定義を採用する: `loreley-jobs` の ID `maintenance`、項目 `enabled`(真偽値)。文書がない場合は「立っていない」。文書があって `enabled` が真偽値の `false` と明示されているときだけ「立っていない」で、それ以外(真偽値でない値、欠落)は「立っている」とみなす(fail-closed。Indexer の読み取りは確定。CA-K-18。Crawler の読み取りも同じ規則にする。案)。形式の食い違いは、Indexer の削除と要約の書き込みを止め続けるため(arch U-34)、同じ規則で読む。
- Indexer は、登録と `last-seen` ではフラグを確認せず、不正な値は fail-closed で読む(確定。K63)。したがって書き込みを止める役は Crawler に置く(導出。arch 11章は案)。Crawler は、次の時点でフラグを読み、立っていれば書き込みの要請を止める。
  - 起動の受付(4.3)と、実行開始・`create` の前(4.5 の手順 7)。立っていれば拒否または `failed`(`maintenance`)。
  - `source_delete` ジョブ(8章)の、8.1 の順 1・2・4(Indexer API のソース削除 1・2・3)の送信の前(案。CA-U-17)。立っていれば、後続を止めて `failed`(`maintenance`)にする(ロックは終了処理まで保持し、再実行で復旧する。8.3)。Indexer の arch 11章の開始前チェック(対象のソースに `running` のクロールがない、など)に `source_delete` ジョブは含まれていない点は、確認事項(CA-U-17)。
  - チャンク処理の各 `last-seen`・バッチ登録の送信の前(4.6)。立っていれば、以降の要請を止めて `failed`(`maintenance`)にし、終了通知は `outcome=failed` を(4.8 の条件で)可能なら送る(導出。メンテナンスの目的は検索インデックスの書き込みの停止で、`loreley-deletions` に `failed` を記録する終了通知は止める対象に含めないと解釈する)。
- 書き込み手段は未決(arch U-24。CA-U-3)。Indexer の README にはフラグを書く具体的な手順がなく(8章はフラグを確認する挙動だけ)、運用手順は未整備(CA-U-3)。MVP では運用者の手動の書き込みを想定する(案)。crawler-api にフラグの操作は置かない(Q1 の範囲外)。停止中の応答・再開の手順など細部は arch U-12 が未決。
- **確認する位置の整理**(実装で決めた内容。CA-P-65): `crawl` ジョブがフラグを読むのは、(1)実行開始(4.5 の手順 7)、(2)`create`(手順 8)・開始通知・`last-seen`・バッチ登録の各試行の前、(3)`enumeration_completed` の初回の送信の前の 1 回(内容の固定の後・`send_started_at` の記録の前。7.5)である。終了通知の送信そのもの(リトライを含む)の確認点は取り消しだけで、フラグを読まない(7.5)。文書の区切りごと・取得の前後・Store 層の書き込みの前・ポーリングの待ち・`failed`/`cancelled` の終了通知でも読まない(区切りで確認するのはメモリ上の所有・取り消しだけ)。リトライの待ちの途中でも、約 1 秒ごとに確認点を通す(Retrier の実装)ので、フラグの確認を含む呼び出し(上の (2))では、バックオフの待ちの間もフラグを読む。`source_delete` ジョブは、8.1 の順 1・2・4 の各試行の前と待ちの間に読み、順 0・3・5 では読まない(8.1)。

### 7.10 ID 制約の担保と HTTP クライアントの要件

Indexer の検証(arch K59。確定)に対する、Crawler 側の担保。違反は、リクエスト全体の 400 になり、再送しても直らない。規則は api 3.3 が正本で、数値(256 バイト、4096 バイトなど)は検証の規則としての仮値であり、Indexer 側の変更に追随する。

| 対象 | 担保 |
| --- | --- |
| `source_id` | 登録時に検証する(空でない、制御文字なし、UTF-8 で 256 バイト以内。3.2)。URL のパスに使われるので、送るときはパーセントエンコードする(導出。文字種の制限は CA-U-15。案は crawler-api の CAPI-P-15) |
| `crawl_id`(= `job_id`)、`lock.owner`、`lock.job_id` | Crawler が生成・設定する値で、256 バイト以内・制御文字なしにする(CA-P-1、CA-P-3) |
| `external_id` | 共通処理が interface 5.1 の規則で処理・検証し、孤立サロゲートを事前に置き換える(CI-K-4)。4096 バイト以内、NUL なし |
| `title`・`path`・`url`・`mime_type` | 孤立サロゲートの表示用置換(interface 4章)。置換しないと文書が `document_rejected` になり、スキップになる |
| `content_hash` | 小文字 64 桁の 16 進(共通処理が算出。interface 5.4) |
| `document_ids`・ID 一覧 | 小文字 64 桁の 16 進(interface 5.2) |
| 型 | strict(7.4)。日時はタイムゾーン付き |
| `raw_content` | 標準の base64(パディングあり・改行なし) |

HTTP クライアントの要件(案。CA-P-39):

- `DELETE` に JSON ボディ(`{"lock": {"owner": "...", "job_id": "..."}}`)を載せられること(確定。CA-K-12。ソース削除 2・3 は `lock` が必須で、ボディなしは 400)。クライアントによっては `DELETE` のボディを落とすので、契約テストで確認する(12章)。
- JSON の数値・真偽値を文字列に変換しないこと。base64 は改行を入れない形式を使うこと。
- タイムアウトは API ごとに設ける(11章。仮値)。ソース削除 1(`deletions:discard`)は、実行中の削除バッチの完了を待つ(api 4.6)ので長く、ソース削除 2(`DELETE .../documents`)は `delete_by_query` を含み、さらに長い。待ちの間もハートビートは続く(5.3)。
- 呼び出しは同期。接続エラー・タイムアウトは 6.1 のリトライの対象。

### 7.11 `document_id` の二重実装対策(interface CI-U-1 への対応)

- Crawler がバッチ応答の `results[].document_id`(Indexer が算出)を、自分の算出値と**実行時に照合する**(案。CA-P-27。interface CI-P-4 の 2 案目)。不一致は、`last-seen` と終了通知の ID が Indexer の ID とずれることを意味する(削除が止まる、または意図しない対象を指す)ので、ジョブを `failed`(`document_id_mismatch`)にする。
- テストベクタは Crawler 側のテストだけに置く(Indexer 側のテストには置かず、`apps/indexer` は変更しない)。実 Indexer との `document_id` の一致は、別タスクの結合テスト(Integration Test)で確認する。共有ライブラリは作らない(module-structure CM-P-6)。ユーザー回答 2026-11-16(CA-U-9・CM-U-3・CI-U-1 を解消)。

---

## 8. ソース削除ジョブ

データソースを削除するジョブ(`source_delete`)。Indexer の手順は api 4.6〜4.8、arch 9.14。ここでは Crawler 側の手順と扱いを定める。データソース設定の「削除」は、このジョブの起動として実現し、設定だけを消す操作は置かない(確定。CA-K-22)。

### 8.1 手順

ロックを最後まで保持し、ロック文書の削除は最後に行う(確定。CA-K-11。arch K29)。手順の順序と、スキップ記録の削除を Crawler が行うことは arch 9.14 に従う(案。実行は Crawler のジョブ)。表の「順」は本書の手順の番号で、Indexer API の「ソース削除 1〜3」(api 4.6〜4.8)は順 1・2・4 に当たる。

| 順 | 内容 | 主体 | 失敗時 |
| --- | --- | --- | --- |
| 0 | 受付: `crawl` と同じ手順(4.3。ただし `status=deleting` のソースも受け付ける。8.3)でロック文書を `create` し、ジョブ(`source_delete`)を `queued` にする。Job Runner が実行を始めるとき、`running` にし、`loreley-sources` を `status=deleting` に更新する | Crawler | ロックが取れなければ拒否 |
| 1 | ソース削除 1: `POST .../deletions:discard`。そのソースの終端でない削除結果を `discarded` にする。`lock` は添えるが所有は確認されない | Indexer | 503 はリトライ。尽きたらジョブ `failed` |
| 2 | ソース削除 2: `DELETE .../documents`。`lock` を JSON ボディで添える。そのソースの文書をすべて削除する | Indexer | 409 `lock_not_owned` はジョブ `failed`(`lock_lost`)。503 はリトライし、尽きたらジョブ `failed`(再実行で続きから消せる) |
| 3 | そのソースの `skip` 記録と `oversize` 記録を削除する。案は、`source_id` と `record_type`(`skip`・`oversize`)を条件にした削除(一覧せず、`delete_by_query` に相当する操作。CA-P-54)。`record_type` ごとに全件走査(3.1)して ID のバルク削除でもよく、どちらにするかは実装時に決める(結果は同じで、どちらも冪等)。いずれも、実行の前に対象の索引を refresh する(3.1)。`lock`・`job` などの他の種類の記録は消さない | Crawler | リトライし、尽きたらジョブ `failed`(`store_unavailable`。4.8) |
| 4 | ソース削除 3: `DELETE .../deletion-records`。`lock` を JSON ボディで添える | Indexer | 順 2 と同じ |
| 5 | `loreley-sources` のデータソース設定を削除する | Crawler | リトライし、尽きたらジョブ `failed`(`store_unavailable`。4.8) |
| 6 | ジョブの最終状態(`succeeded`)を記録し、最後にロック文書を削除する(5.5) | Crawler | |

- 「削除中」の状態(CA-P-35): `loreley-sources` の `status=deleting`(順 0 の実行開始で設定し、順 5 の設定削除でレコードごと消える)。ジョブが失敗してロックを失っても、`deleting` が残るので、新しいクロールは起動されない(確定の要件。CA-K-11 の要件(4))。置き場所の最終決定は CA-U-2(arch U-4。他の候補は、ロック文書とジョブの状態)。
- **メンテナンスフラグ**(承認済みの案。CA-U-17): 順 1・2・4(Indexer API のソース削除 1・2・3)の送信の前に、フラグを確認する。立っていれば、後続を止めて `failed`(`maintenance`)にする。ロックは終了処理まで保持し、再実行で復旧する(8.3)。7.9。
- **フラグの範囲の結論**(実装で決めた内容。CA-P-65): 確認するのは順 1・2・4(の各試行の前と、リトライの待ちの間)だけで、順 0(`status=deleting` への更新)・順 3・順 5 では確認しない。順 3・5 は Crawler 自身の記録(`loreley-jobs`・`loreley-sources`)の削除で、フラグの目的(検索インデックスへの書き込みの停止)の対象外のため。このため、順 2 の最中にフラグが立っても順 3 は実行され、順 4 の前で `failed`(`maintenance`)になり、フラグが下りた後の再実行で冪等に完了する。順 4 の最中に立っても順 5 は実行される。ジョブ 1 件の実行中のフラグの読み取りは、リトライも待ちもなければ合計 3 回(順 1・2・4 に 1 回ずつ。リトライの待ちの間は約 1 秒ごとに読む)。取り消しは確認しない(ソース削除は取り消せない)。
- **順 0・3・5 と設定がない場合の補足**(実装で決めた内容。CA-P-66): 順 0 の `status=deleting` への更新は `updated_at` を変えない。順 3 は、`record_type`(`skip`・`oversize`)ごとの全件走査 + ID のバルク削除で実装した(条件指定の削除は置いていない。CA-P-54 で実装時に決めるとした選択で、結果は同じ)。順 3 は形式不正な記録も消す(ソース削除では孤児を残さない)。クロールの整理(6.4)は `document_id` が読めない記録を消さない。順 5 は、設定が `status=deleting` のときだけ削除する(順 0 の後に設定が作り直された場合など、`deleting` でない設定は別の設定を消さないために削除せず、ジョブを `failed`(`internal_error`)にする)。受付の後・順 0 の前に設定が消えた場合(競合)でも、冪等な順 1〜4 は実行し、ジョブは成功する(順 5 は削除済みとして成功)。受付は設定がなければ `source_delete` も拒否する(4.3 の手順 1・8.3)ので、設定だけが先に失われて Indexer 側にデータが残った場合(再実行できない)は、ユーザー判断(2026-11-16)で、専用の復旧経路を置かず運用で対処する(CA-U-20 を解消)。
- 設定の削除(順 5)は、文書・スキップ記録・削除の記録の削除が終わってから行う(途中で止まった場合に再実行できるように。arch 9.14)。

### 8.2 ハートビートと所有権(確定。CA-K-11)

- 順 0 から 6 まで、ハートビートを続ける(要件(1))。順 1 の応答待ち(実行中のバッチを待つ。ハングした場合は待ち続ける。arch 9.13(10))の間も、独立したハートビートでリースは切れない。discard の応答待ち中のリース切れの扱い(api の API-U-14 の未決)は、この設計では独立したハートビートで解消する(案)。
- 所有権を失った(ハートビートの失敗、`lock_not_owned`、リース切れ)ときは、後続の削除操作を止めて `failed`(`lock_lost`)にする(要件(2)。5.7)。
- 順 2・4 は、リースが切れていれば Indexer が 409 `lock_not_owned` で拒否し、何も書かない。

### 8.3 再実行と復旧

- 途中で止まったジョブ(`failed`)は、再度 `source_delete` を起動して復旧する(要件(3))。`status=deleting` のソースに対して、`source_delete` の受付を許す(案)。順 1・2・4 は冪等で(api 4.6〜4.8)、何度でも再実行できる。順 3・5 も、すでに削除済みなら成功として扱う(導出)。
- 順 5 の後(設定がない)に止まった場合は、ロック文書だけが残る。起動時の回復(5.8)か、管理者のロック解放で消す。そのソースの再実行は要らない(導出)。
- ソース削除中のソースに、新しいクロールを起動しない(確定。CA-K-11 の要件(4))。受付(4.3 の手順 1・4)と Scheduler がそれぞれ確認する。

---

## 9. 障害と再起動

| 状況 | 扱い |
| --- | --- |
| Indexer のダウン・遅延(接続不可、タイムアウト、5xx) | リトライし、直らなければジョブ `failed`(スキップにしない)。終了通知は届かなくてよい(削除されない)(7.8。arch 12章) |
| クロール中の Indexer の再起動・停止(v0.6) | **再起動はリトライより長く、ジョブが `failed`(`indexer_unavailable`)になる**(実測: クロール開始の約 20 秒後に `docker restart` して約 3〜5 秒後に失敗、停止なら約 3 秒後)。リトライの待ち(合計約 3 秒。6.1)が、Indexer の停止から受付の再開まで(約 4〜5 秒)より短いため。**運用の注意: クロールの最中に Indexer を再起動・停止しない。失敗したら、Indexer が healthy になってからクロールを再実行する**。対応方針は 6.1(別 Issue #71 の案)。これは接続が拒否される停止・再起動の場合で、**接続は成立したまま Indexer が応答しない**場合は別である。`last-seen` の呼び出しはタイムアウト 60 秒 × 3 回 + 待ちで最大約 183 秒(読み取りタイムアウト型を仮定した計算値)まで待つので、100 秒の一時停止ではクロールが完了した(実測: `succeeded`、318 秒。Indexer 側は元の要請を完了し、Crawler の再送は排他で待って成功した。183 秒を超える停止は実機未確認) |
| Indexer の再起動(Crawler のポーリング中) | Indexer が待機中・判定中・実行中の削除結果を `failed`(`indexer_restart`)にする。Indexer の再起動からの復帰がポーリングの打ち切り(連続失敗の回数・上限時間)より早ければ、ポーリングは終端状態を読んで区分は `confirmed`、遅ければ `unconfirmed`(接続エラーが続くため)。ジョブの status は変えない(CA-K-4)。Indexer の起動には時間がかかる(README 2章の HEALTHCHECK の `--start-period` は 120 秒)ので、ポーリングの仮値(連続失敗の回数・間隔)は CA-U-1 で再検討する |
| Crawler の OpenSearch(Store 層)に書き込めない・読めない | ジョブ記録・ロックの書き込みはリトライし、尽きたら `failed`(`store_unavailable`。4.8。CA-P-50)にする。ハートビートが継続できずリースが切れたら、所有権の喪失(5.7)としてジョブを止める。Store 層に書けないため、`failed` の記録も残らないことがある(復旧後の起動時の回復で `failed` にする。5.8) |
| Crawler の停止・再起動 | リース切れで `failed` と表示され、再起動時の回復(5.8)で `failed` にする。終了通知を送った後の停止では、Indexer は受理済みで削除が続きうる(区分は残らない) |
| 終了通知の応答の喪失 | 同じ内容で再送する(7.5)。受理済みなら 202(冪等)。受理後に応答だけが失われ、再送もすべて失敗したときは、ジョブは `failed` でも削除が進みうる(CA-K-9) |
| ポーリングの失敗・上限時間の超過 | 警告と区分だけを残し、ジョブの status は変えない(7.6) |
| Admin API から Crawler に届かない | 起動・操作はできないが、ジョブ状態と削除結果の表示は、読み取りで続けられる(推測。arch 12章) |
| データソースのマウント切れ(FS) | 列挙の失敗として `failed`(interface 6章)。取得段階では取得の失敗が連続し、連続スキップの打ち切り(6.3)にかかりうる。判定は FS 文書(connector-file-system 3.3) |
| メンテナンスフラグが立っている | 起動を受け付けず、実行中は要請を止めて `failed`(7.9) |
| 定期起動を逃した | 取り返さない(4.3) |
| 想定外の例外(Crawler) | ジョブ `failed`(`internal_error`)にする。終了通知は、`enumeration_completed` の初回の送信を始める前に限り、可能なら `failed` で送る(4.8) |
| Store 層の想定外の応答(クエリ・マッピングの誤り、記録の形式不正、一意でない並べ替えなど。CA-P-56) | リトライしない。ジョブ `failed`(`internal_error`)(9.1) |
| Crawler の停止(SIGTERM。実装で決めた内容。CA-P-74) | 10章の「停止」のとおり。実行中のジョブの完了を待たず、終了処理もしない。次回の起動時の回復が `failed`(`crawler_restart`)にする |

### 9.1 Store 層・所有権の喪失の理由名と種別名(実装で決めた内容。CA-P-56)

Store 層の異常は 2 つの例外で伝播する。名前は固定の短い文字列で、OpenSearch の応答本文・`reason`・記録の内容は含まない(ログと `failure_detail` にも、この名前だけを出す)。

| 例外 | 意味 | 扱い | 理由名・種別名 |
| --- | --- | --- | --- |
| `StoreUnavailableError`(理由名) | Store 層全体の異常、またはリトライで解けるかもしれない状態 | 操作単位でリトライし、尽きたら `failed`(`store_unavailable`)。記録できないときは次回の起動時の回復(5.8)に委ねる | 接続・応答: `connection_error`・`connection_timeout`・`transport_error`・`http_NNN`(401・403・429・5xx の実際のステータス。例 `http_503`)・`cluster_block_exception`・`circuit_breaking_exception`・`index_not_found_exception`。走査・一覧: `search_incomplete`・`refresh_incomplete`・`pit_expired`(走査全体をやり直す。3.1)・`bulk_delete_incomplete`(バルク削除の部分失敗が、リトライを尽くしても残った)。競合が解けない: `lock_acquire_contention`・`lease_contention`・`lock_release_contention`・`lock_cleanup_contention`・`job_update_contention`・`source_register_contention`・`source_update_contention`・`source_delete_contention`・`document_record_write_contention`。受付: `job_id_collision`(4.3) |
| `StoreUnexpectedResponseError`(種別名) | Crawler の不具合の疑い(クエリ・マッピングの誤り、記録の形式不正、一意でない並べ替え、一覧の取りこぼし) | リトライしない。`failed`(`internal_error`) | `non_unique_sort`・`serialization_error`・`opensearch_error`・`http_NNN`(想定外の 4xx)・OpenSearch のエラー種別名・`malformed_source_record`・`malformed_job_record`・`source_list_truncated`・`job_list_truncated`・`lock_list_truncated` |

所有権の喪失の理由名(ジョブ実行がロックを失ったと分かったときに記録する固定名。5.7): `lock_not_owned`(Indexer の 409 または文書単位の結果)、`job_record_superseded`(他者がジョブ記録の状態を変えた・記録が消えた)、`lease_expired`、`lock_missing`、`lock_taken_over`、`unexpected_error`(ハートビートの想定外の例外)、`stop_timeout`(ハートビートの停止の待ちの超過)。

Indexer への要請の結果は、例外でなく型付きの結果で返す: 成功、`IndexerUnavailable`(500・503・接続エラー・タイムアウト。リトライの対象)、`IndexerRejected`(400・409・404・405・その他の HTTP エラーと、2xx なのに契約と合わないもの(`error_code` が `malformed_response`)。リトライしない)。7.8。

---

## 10. コンテナ・マウント(最小限)

- `crawler` は独立したコンテナで、バックエンドは Python。検索対象ディレクトリの読み取り専用(`:ro`)マウントは `crawler` だけに付ける(arch 2.4 の案)。マウントの具体は FS 文書。
- 設定は環境変数で与える(案): OpenSearch の接続先(Store 層)、Indexer の URL、`loreley-sources` と `loreley-jobs` の索引名、`owner` に使う安定した Crawler の ID(CA-P-3)、11章の仮値、起動時の検査に使う Indexer の上限の値(CA-P-55)。秘密情報は Store 層に保存しない(PD 4.8)。
  - **Indexer の上限**: Indexer の設定名(`LORELEY_INDEXER_` を除いた名前。README 3章の `MAX_RAW_BYTES`・`MAX_BATCH_DOCUMENTS`・`MAX_BATCH_BYTES`・`MAX_REQUEST_BODY_BYTES`・`MAX_LAST_SEEN_IDS`・`SKIP_OVERSIZE_ID_LIMIT`)に対応する値を、compose で Crawler にも渡す。Indexer の実際の環境変数名は `LORELEY_INDEXER_` 付き(例 `LORELEY_INDEXER_MAX_RAW_BYTES`。`apps/indexer/src/loreley_indexer/config.py` の `env_prefix`)で、Crawler が読む実際の名前は `LORELEY_CRAWLER_INDEXER_<名前>`(ユーザー回答 2026-11-16。module-structure の CM-U-9 を解消。CA-P-75)。
  - **環境変数の名前**(実装で決めた内容。CA-P-75): 接頭辞は `LORELEY_CRAWLER_` で、設定のフィールド名の大文字を続ける(例 `LORELEY_CRAWLER_OPENSEARCH_URL`)。必須は 3 つ(`OWNER`・`OPENSEARCH_URL`・`INDEXER_URL`)で、未設定は起動失敗。Indexer の上限は、Indexer の設定名(`LORELEY_INDEXER_` を除いた名前)の前に `INDEXER_` を付けた `LORELEY_CRAWLER_INDEXER_<名前>`(例 `LORELEY_CRAWLER_INDEXER_MAX_RAW_BYTES`)で読む(ユーザー回答 2026-11-16 で現状どおりとした。CM-U-9 を解消。Crawler 自身の `MAX_RAW_BYTES` と取り違えないため)。**タイムゾーン**: `schedule_cron` の解釈に使うタイムゾーンは、環境変数 `LORELEY_CRAWLER_TIMEZONE`(IANA 名。例 `Asia/Tokyo`。未設定は UTC。全データソース共通)で与える。環境変数で 1 つだけ(全ソース共通)持つことはユーザー回答 2026-11-16。変数の名前、IANA 名、未設定は UTC、不正な名前は起動失敗とすることは、メインの提案でユーザー未確認(CA-P-77)。`UTC` は OS の tzdata を使わず、ほかの名前は OS の tzdata を使う(実装で決めた内容)。環境変数の一覧と既定値は `apps/crawler/README.md` 4章が正本。
  - **`loreley-jobs` の索引名**: Indexer(`LORELEY_INDEXER_JOBS_INDEX_NAME`)、`opensearch-init`(`JOBS_INDEX_NAME`。`infra/opensearch/init-indices.sh`)、Crawler の 3 者に、compose で同じ値を渡す(既定は `loreley-jobs`。CA-U-14)。
  - **`loreley-sources` の索引名**: `opensearch-init` と Crawler の 2 者に、compose で同じ値を渡す(Indexer は読まない。2.3)。`opensearch-init` 側の変数は、`init-indices.sh` に `loreley-sources` の作成を追加するときに加える(3.1 の前提作業。名前は実装時)。
- **起動時の整合性検査**(案。CA-P-55): Crawler は起動時に、上の Indexer の上限の値を読み、自分の仮値(11章)が超えていれば起動を失敗させる(fail fast。受付・回復より前)。Indexer の上限は API から取得できず(CA-U-14)、設定ミスがあると、本番のジョブが途中で 400 により `failed` になる。そうなる前に、起動で検出する。Indexer も設定どうしの整合を起動時に検査して失敗する(README 3章)。
  - 検査する項目(Crawler の値 ≤ Indexer の上限。11章の項目名で書く): `max_raw_bytes` ≤ `MAX_RAW_BYTES`、バッチの文書数 ≤ `MAX_BATCH_DOCUMENTS`、バッチの原本のバイト数 ≤ `MAX_BATCH_BYTES` かつ その 4/3 倍(base64 後) ≤ `MAX_REQUEST_BODY_BYTES`、`last-seen` の分割の上限(7.3。1 回の要請の `document_ids` の最大件数。チャンクの件数とは別の項目) ≤ `MAX_LAST_SEEN_IDS`、終了通知の ID 一覧の警告閾値 ≤ `SKIP_OVERSIZE_ID_LIMIT`。あわせて、自分の値どうし(`max_raw_bytes` ≤ バッチの原本のバイト数)も検査する(原本 1 件がバッチに入らないと、上限内の文書が登録できないため。導出)。
  - 実装が追加した検査(実装で決めた内容。CA-P-75): ハートビートの停止の待ち ≥ ハートビート専用クライアントのタイムアウトの 2 倍(更新 1 回 + 読み直し 1 回の分。ちょうど 2 倍は可)、ハートビートの大小関係(再試行間隔 < 更新間隔 < リース)、`loreley-sources` と `loreley-jobs` の索引名が異なること(記録の ID の衝突を防ぐ)。違反の出力は項目名と数値だけで、値・秘密は出さない。未設定の Indexer の上限は、起動を失敗させず、警告して該当項目の検査だけを省略する(ユーザー回答 2026-11-16 で承認した CM-U-9 の未設定の扱い。警告には項目名だけを出す)。
  - 失敗の出し方: プロセスを終了し、ログに項目名・Crawler の値・Indexer の上限を出す。
  - 限界: 検査できるのは、Crawler に渡された値と自分の仮値の整合まで。Indexer が実際に使っている値との一致は、compose で両者に同じ値(同じ定義元)を渡す運用に依存する。既定の compose(`deploy/compose/compose.yaml`)は、Indexer に上限の変数を渡しておらず、Indexer はコードの既定値(README 3章)を使っている。そのため、Crawler 側で上限の値が未設定のときは、検査が素通りしうる。未設定のときは、警告して該当項目の検査を省略する(ユーザー回答 2026-11-16。module-structure の CM-U-9 を解消。Indexer の既定値と突き合わせる扱い、起動を失敗させる扱いは採らない)。compose で両者に同じ値を渡す定義は、infra の別タスクで、CA-U-14 の運用部分として残る。
  - 採らない選択肢: Indexer に上限を返す API を追加し、Crawler が起動時にそれを読む案。確実だが Indexer の変更を伴うため、記録するだけにする(CA-U-14)。
- 起動順(承認済みの案。CA-P-40。実装で具体化した内容は CA-P-74): 設定の読み込みと整合性検査(上記。CA-P-55) -> **ログの設定 -> 未設定の Indexer 上限の警告** -> OpenSearch のクライアントの作成(接続はしない) -> 組み立て -> 起動時の回復(5.8。最初の読み書きがここで OpenSearch に接続する) -> Job Runner の起動 -> Scheduler の起動 -> crawler-api の受付開始(アプリケーションの作成と uvicorn の開始)。ハートビートはジョブの実行ごとに起動する(5.3)。**アプリケーションは回復とスレッドの起動の後に作る**ので、回復が終わるまで `/healthz` を含むどの API にも接続できない(接続拒否に見える)。設定エラー・整合性検査の違反・OpenSearch に接続できない・回復の失敗は、HTTP を開く前にプロセスを異常終了する(終了コード非 0。再起動ポリシーに任せる)。Indexer の起動は待たない(接続エラーはリトライの対象。arch 2.4)。
- **停止(SIGTERM・SIGINT)**(承認済みの案 CM-U-4 と、実装で決めた内容。CA-P-74): 停止は、uvicorn(受付の停止。処理中のリクエストを最大 10 秒待つ)-> Scheduler -> Job Runner の順に行い、後ろの 2 つは停止を要求して各最大 5 秒待つ。**実行中のジョブの完了は待たず、最終状態の記録・ロックの解放といった終了処理もしない**。ジョブは `running`、ロック文書も残り、次回の起動時の回復(5.8)が `failed`(`crawler_restart`)にしてロックを削除する(安全性は変わらない。再実行は管理者が改めてクロールを起動する)。OpenSearch・Indexer の接続は閉じない(閉じると、実行中のジョブが途中で失敗の記録を試み、「終了処理をしない」方針とずれるため。プロセスの終了に任せる)。ハートビートのスレッドは、ロック文書を削除せずプロセスとともに終わる。シグナルは uvicorn が受け、graceful shutdown の後に元のハンドラを戻して再送出するので、そのままでは `main` の停止処理が走らずに終わる。そこで `uvicorn.run` の前後だけ、再送出を受け流すハンドラを入れ、`main` が戻った後に停止処理を行う。終了コードは 0。起動中(回復など)の SIGTERM は停止処理を通らずプロセスがそのまま終わる(回復は冪等で、`running` のジョブは次回の回復が `failed` にする)。起動の途中(Job Runner・Scheduler の起動、アプリケーションの作成)で失敗したときは、開始したスレッドを止めてから異常終了する。
- **停止の時間予算と `stop_grace_period`**(実装で決めた内容。CA-P-74): 停止にかかる最大の時間は、uvicorn の graceful shutdown(最大 10 秒。接続が残っているとき)+ Scheduler の停止の待ち(最大 5 秒。Scheduler のリトライの待ち最大約 3 秒を含む)+ Job Runner の停止の待ち(最大 5 秒)で、足して最悪約 20 秒。Docker の既定の停止猶予(10 秒)を超えうる。さらに、処理中の同期の HTTP ハンドラ(Store 層のリトライで約 90 秒。読み取りタイムアウト型を仮定した計算値)があると、終了はそれだけ遅れる。停止の予算(全体)は下の実測 6.1 秒で確認したが、個々の 10 秒と 5 秒は環境変数でなく `main.py` の固定値(仮値)で、ハートビートの停止の待ち(ロックの解放のために待つ上限。11章)とは別である。**compose の `stop_grace_period`(`docker run` なら `--stop-timeout`)は 30 秒以上を目安にする**(根拠: 最悪約 20 秒に余裕を足した値で、仮値。処理中の同期ハンドラがあるとさらに遅れうる。compose の `crawler` サービスを含む infra の前提作業は、ユーザー指示 2026-11-16「それ以外は別タスク」(判断待ち 3〜5)に従い、この改版では扱わない)。猶予を超えて SIGKILL されても、ジョブは次回の回復で `failed`(`crawler_restart`)になるので、安全性は変わらない(超えても安全性は変わらないため、30 秒は必須ではなく目安)。 **実測(v0.6。1 台の開発用 Mac での測定)**: クロール中(`running` のジョブがある)の `docker stop` は **6.1 秒**で終了し(終了コード 0)、猶予 30 秒の内側に収まった。ジョブがない状態での再起動(停止 + 起動)は 1.3〜1.8 秒。停止中、ジョブは Admin API から `running` のまま(リース 300 秒が切れるまで)見え、再起動の回復で `failed`(`crawler_restart`)になる。処理中の同期ハンドラが長引く(Store 層の再試行で約 90 秒)場合は測っていない(実機未確認)。
- ヘルスチェック用の API: Crawler に置く(確定。ユーザー回答 2026-11-13。0003 §1。module-structure CM-K-11、crawler-api CAPI-K-9)。確定は「置く」ことだけで、`GET /healthz` というパス・メソッド、応答の形、動作は案(module-structure CM-P-27、crawler-api 4.7)。案では、`api` が担当機能を呼ばずに応答し、上の起動順の最後(受付開始)より前は接続できないため、起動時の回復の完了前は応答しない。Dockerfile の `HEALTHCHECK` は `apps/indexer/Dockerfile` に倣い、回復の完了まで応答しないため `--start-period`(猶予時間)を十分に取る(案。導出。値は実装時)。compose のヘルスチェックの設定(間隔・猶予時間など)は、`crawler` を compose に追加する前提作業(infra)で決め、本書は値を決めない。実装の Dockerfile の `HEALTHCHECK` は、`GET /healthz` に対し、間隔 15 秒・タイムアウト 5 秒・再試行 3 回、`--start-period` 180 秒とした(実装で決めた内容。CA-P-74)。v0.5 までは「回復の最悪の所要時間(Store 層の 1 操作あたり、リクエスト 30 秒 × 最大 3 回 + 待ち約 3 秒 = 約 93 秒)の約 2 回分を見込んだ値で、実測ではない」と書いたが、**v0.6 で訂正した**(値は変えない)。「約 2 回分」は回復の操作が最小構成の 2 つのときにしか合わない(前回クラッシュの典型は 5 操作。5.8)。ただし、**通常は回復が ms で終わり、API は `docker restart` のコマンドが返ってから約 3 秒後(開始から約 4〜5 秒)に受付を再開する**ので、180 秒は余裕が大きい。**OpenSearch が停滞していると、1 操作が約 93 秒で失敗してプロセスが終了し、約 100 秒周期で再起動を繰り返す**。start-period の間は `starting` のままで、unhealthy は再起動の契機でなく、Crawler に依存するサービスもないため、実害は管理画面で Crawler が接続できない表示が続くことだけである(5.8)。タイムアウトやリトライを伸ばしたときは、猶予も見直す。ホストは `127.0.0.1` 固定である。
- 現在のリポジトリの compose(`deploy/compose/`)は OpenSearch と Indexer だけを定義している(13.1)。`crawler` の追加は実装時に行う。索引(`loreley-sources`・`loreley-jobs`)は `opensearch-init` が作る(確定。CA-K-21)。`crawler` は Indexer と同じく、`opensearch-init` の正常終了(`service_completed_successfully`)を待って起動する(案。索引がない状態で起動しないため。導出)。
- ポートは内部ネットワークだけで、ホストに公開しない。認証はない(MVP)。

---

## 11. 非機能・仮値

すべて「仮値・設定可能・未決」(CA-U-1。2026-11-16 の承認は仮値の確定ではない)。**ただし v0.6(2026-12-05)で、時間・回数の値(タイムアウト・ハートビート・ポーリング・走査の間隔・停止と起動の時間)は、値を変えず、実測または計算で妥当性を確認して確定した**(ユーザー承認。根拠は表の下の「根拠(v0.6)」)。例外として、受付途中の猶予 60 秒と共通のリトライは**暫定維持**(別 Issue #70・#71)、Scheduler の判定周期 30 秒は**未確認・現行値維持**(測定も計算もしていない)。件数・容量の上限(バッチ・原本・列挙など)は確定の対象外で、従来どおり仮値。v0.4 で、空欄だった行に実装の既定値(採用値)を入れ、実装が追加した行を足した。実装の既定値の正本は `apps/crawler/README.md` 4章(ポーリング・`warnings`・過去ジョブ・受付途中の猶予・ID 一覧の警告閾値など、この表に値のある行は、実装の既定値も同じ)。Indexer の値(README 3章)との関係を右の列に示す。Crawler の値が Indexer の上限を超えると、リクエスト全体が 400 になる(CA-U-14)。起動時に、Indexer の上限の値と突き合わせて検査する(案。CA-P-55。10章)。

| 項目 | 仮値 | Indexer の値との関係 |
| --- | --- | --- |
| リース時間 | 300 秒 | |
| ハートビート間隔 | 100 秒(リース時間の 1/3) | |
| 最大試行回数 | 3 回 | arch 4.4 の案と同じ |
| バックオフ | 初回 1 秒、2 倍、上限 30 秒、ジッタあり | 同上 |
| 連続スキップの打ち切り | 20 件 | api 3.5 の案と同じ |
| チャンクの件数(`last-seen`・取得の単位) | 500 件 | `last-seen` の要請は、下の分割の上限で分けて送る(7.3)。チャンクの件数そのものは、Indexer の上限に縛られない |
| `last-seen` の分割の上限(1 回の要請の `document_ids` の件数。7.3) | 500 件 | `MAX_LAST_SEEN_IDS` 以下。起動時の検査の対象(10章) |
| バッチの文書数 | 20 件 | `MAX_BATCH_DOCUMENTS` 以下 |
| バッチの原本の合計 | 32 MiB | `MAX_BATCH_BYTES` 以下(base64 後が `MAX_REQUEST_BODY_BYTES` 以下) |
| 原本 1 件の上限 `max_raw_bytes` | 20 MiB | `MAX_RAW_BYTES` 以下 |
| 列挙した文書数の上限 `max_enumerated_documents` | 500,000 件 | 想定規模は 1 万〜10 万文書(arch 15.1。目標値ではない)。Indexer の `MAX_DELETION_TARGETS` とは別 |
| HTTP のタイムアウト: 開始通知・終了通知・Status API | 30 秒 | |
| HTTP のタイムアウト: `last-seen` | 60 秒 | |
| HTTP のタイムアウト: バッチ登録 | 300 秒 | 抽出に時間がかかる文書がある(README 9章) |
| HTTP のタイムアウト: ソース削除 1(discard) | 600 秒 | 実行中の削除バッチの完了を待つ |
| HTTP のタイムアウト: ソース削除 2(文書の全削除) | 4,200 秒 | Indexer の設定に依存する。`delete_by_query` の計算値は `OS_DELETE_BY_QUERY_TIMEOUT_SECONDS` ×(1 + `DELETE_BY_QUERY_MAX_RERUNS`)で、既定では 600 × 6 = 3,600 秒(README 3章)。**v0.6 の訂正**: これに、Indexer の通常の OpenSearch 呼び出し(6 周 × 4 回 = 24 回。読み取りタイムアウト型を仮定して 90 秒ずつ = 2,160 秒)を加えた計算値は **5,760 秒**である(読み取りタイムアウト型の障害を仮定した条件付きの値で、保証された上限ではない。接続タイムアウト型を含めると、通常クライアントは 1 回 180 秒(接続 30 + 読み取り 30 の各試行を数えた値)、`delete_by_query` は 1,800 秒(接続タイムアウトだけが 3 回続く型の値)になり、さらに長い。実機未確認)。4,200 秒はこれを包含しない。4,200 秒は「通常時の余裕」を根拠に確定した値(実測では `delete_by_query` が 10,000 件で 1.49 秒、ソース削除ジョブ全体で 6 秒)。再実行回数を上げたら合わせて延ばす |
| HTTP のタイムアウト: ソース削除 3 | 60 秒 | |
| HTTP の接続のタイムアウト(Indexer。全 API 共通。v0.6 で追記) | 10 秒(実装の既定。CA-P-76) | 接続できない Indexer(起動前・停止中など)で、リトライの待ちを長引かせないために短くする。接続拒否は即座に失敗するので、通常は 10 秒に達しない。接続要求が無応答になる障害は実機未確認(下の「根拠(v0.6)」) |
| Status API のポーリング間隔 | 5 秒 | |
| ポーリング全体の上限時間 | 30 分 | PD 9.2 #11 が未決 |
| ポーリングの失敗の連続回数 | 3 回(リトライ設定と同じ) | |
| `warnings` の件数、識別子エラーの例の件数の上限 | 20 件 | |
| `failure_detail` 全体の長さの上限 | 512 文字 | 切り詰めた `external_id`・相対パスの表示は 1 件 200 文字まで(`warnings` の例も同じ)。切り詰め・制御文字のエスケープ・孤立サロゲートの置換は共通処理が適用する(CA-P-48) |
| 受付の途中のロックとみなす `acquired_at` の長さ | 60 秒 | 受付は Store 層の読み書きを数回行う。長さ(60 秒)と保護の方法は、ユーザー回答 2026-11-16 で実装を承認した(CAPI-U-7 を解消。60 秒は仮値のまま)。**v0.6 で暫定維持**(値は変えない。Admin API の同名の設定と同じ値。HTTP タイムアウトなどの数値も v0.6 で値を維持し、CAPI-U-10 を解消した)。通常の受付は 30〜80 ms(実測から導いた概数。admin-api-architecture 5.9)。OpenSearch が遅いと受付の窓は、読み取りタイムアウト型の障害を仮定した計算値で約 216 秒(ロック作成の応答 30 秒 + 設定の読み直し 93 秒 + ジョブ作成 93 秒。保証された上限ではない)まで延び、猶予 60 秒を超えうる(窓の途中でロックが孤児に見える挙動は実機未確認。窓の途中でロックが孤児に見える挙動は実機未確認)。窓を猶予の内側に収める対応は別 Issue #70 |
| リクエスト本文の上限(crawler-api 3.2) | 10 MiB(10,485,760 バイト。仮値。CAPI-P-29。設定にしない。ユーザー指示 2026-11-16) | Indexer の `MAX_REQUEST_BODY_BYTES` とは別(Admin API → Crawler の API の上限)。超過は 400 `invalid_request` |
| Scheduler の判定周期 | 30 秒(実装の既定。CA-P-76) | module-structure の CM-U-6 と合わせて決める(同 2.2 に数値の案はない)。**v0.6 では未確認・現行値維持**(測定も計算もしていない。CM-U-6 の残り) |
| Job Runner の走査間隔(起床通知の取りこぼし対策) | 5 秒(実装の既定。CA-P-76) | 同上 |
| ハートビート更新の失敗時の再試行間隔(5.3) | 10 秒(実装の既定。CA-P-76) | 同上。ハートビート間隔(100 秒)より十分短くする。再試行間隔 < 更新間隔 < リース(10章の検査) |
| Store 層のクライアントのタイムアウト | 30 秒。ハートビート専用は 10 秒(実装の既定。CA-P-76) | module-structure の CM-U-6 と合わせて決める(同 7.4 に数値の案はない。値は v0.6 で確定し、module-structure v0.7 で CM-U-6 を一部解消した)。ハートビート専用のものは、再試行間隔とリース時間に収まる短さにする |
| 版条件つきの書き込みの競合を読み直す回数(5.9。v0.6 で追記) | `jobs`(ロック・ジョブ記録・解放)3 回、設定の登録・更新(`sources`)5 回、スキップ記録・原本サイズ超過記録の書き込み 3 回(実装の既定。設定可能なのは `sources` のみ) | 書き手は通常 1 者なので 1 回で解けるのが通常(計算)。尽きたときは `StoreUnavailableError`(9.1) |
| ハートビートの停止の待ちの上限 | 30 秒(実装の既定。CA-P-76) | ハートビート専用クライアントのタイムアウトの 2 倍以上(10章の検査。更新 1 回 + 読み直し 1 回の分。module-structure 4.4) |
| 終了通知の ID 一覧(`skipped_document_ids` + `oversize_document_ids`)の警告閾値 | 8,000 件 | Indexer の `SKIP_OVERSIZE_ID_LIMIT`(既定 10,000)以下に合わせる。超えると削除が `validation_failed` になる(CA-U-14) |
| 全件走査のページサイズ(3.1) | 1,000 件 | OpenSearch の `max_result_window`(既定 10,000)以下 |
| 全件走査の PIT の保持時間(3.1) | 1 分 | 1 ページを処理する間、保持できる長さ |
| ID のバルク削除 1 回の件数(3.1) | 1,000 件 | |
| 0 件列挙の警告のために読む過去のジョブの件数(7.7) | 10 件 | 新しい順に、`registration.partial=false` のジョブが見つかるまで。見つからなければ警告しない |
| 条件指定の削除・全件走査の 1 回の要請のタイムアウト(3.1、8.1) | 全件走査は 60 秒(実装の既定。CA-P-76)。条件指定の削除は置いていない | ハートビート専用のクライアントとは別にする(長くなりうる)。**v0.6 の根拠**: 通常の読み書き(30 秒)より長くしてよい、1 ページ(1,000 件)の検索の 1 回分で、PIT の保持時間(60 秒)と同じ値にした(導出。設計が空欄だった値を、実装者の仮値のまま確定した)。ソース削除の経路(Indexer 側の削除)では走査を使わず、走査の所要時間は測っていない(実機未確認) |
| 定期起動の周期 | データソースごとの設定(`schedule_cron`。cron 式) | 連続する cron の時刻の間隔は、クロールの所要時間より長くする。TTL はクロールの間隔より長くする(SD v0.8 3.4) |
| 定期起動の cron 式のタイムゾーン | 環境変数 1 つ(全ソース共通。ユーザー回答 2026-11-16)。名前 `LORELEY_CRAWLER_TIMEZONE`・IANA 名・未設定は UTC は提案(ユーザー未確認。CA-P-77) | 数値の仮値ではない。夏時間のあるタイムゾーンは解釈ライブラリに従う |
| HTTP の待ち受け | `127.0.0.1:8001`(コンテナでは `0.0.0.0`。実装の既定。CA-P-76) | Indexer の 8000 と重ならない |
| リトライのジッタの割合 | 0.2(実装の既定。CA-P-76) | 6.1 の「ジッタあり」の具体化 |
| 停止時の待ち: uvicorn の graceful shutdown / Scheduler・Job Runner の停止の待ち | 10 秒 / 各 5 秒(実装の固定値。環境変数ではない。CA-P-76) | 10章の停止の時間予算。`stop_grace_period` は 30 秒以上 |
| Dockerfile の `HEALTHCHECK` | 間隔 15 秒・タイムアウト 5 秒・再試行 3 回・`--start-period` 180 秒(実装の採用値。CA-P-76) | 通常は回復が ms で終わり、`docker restart` のコマンドが返ってから約 3 秒後(開始から約 4〜5 秒)に受付を再開する。healthy の表示は間隔(15 秒)の都合で、コマンドが返ってから 16.1〜16.3 秒後(実測)。OpenSearch が停滞すると回復が約 93 秒で失敗して再起動を繰り返す(10章・5.8) |

**根拠(v0.6。値は変えない。ユーザー承認 2026-12-05)**:

測定の範囲は、**1 台の開発用 Mac(Docker VM は CPU 2・メモリ約 3.8 GiB)に compose 一式を起動した環境での測定で、通常時の桁の確認**である(各項目は 5 回程度。障害の注入は `docker pause`・`stop`・`restart` で 1 回ずつ。統計的な保証ではない)。タイムアウトは、構造上の保証(内側の呼び出しの計算値の合計が外側を超えない)を求めず、**「応答しないことの検知」として、通常時の最大に対し十分な余裕を持たせた値**とする。

| 項目 | 値(変更なし) | 根拠 |
| --- | --- | --- |
| Indexer API 別のタイムアウト(開始 30・終了 30・Status 30・`last-seen` 60・バッチ登録 300・ソース削除 1 が 600・2 が 4,200・3 が 60 秒) | 同左 | 実測(10,000 文書の初回クロール 235.5 秒、`succeeded`。Indexer のアクセスログ)。最大に対する外側の倍率は、開始通知 132 ms(約 227 倍)、バッチ登録(20 件)618 ms(約 485 倍)、**`last-seen`(500 件)4,728 ms(約 12.7 倍。最も小さい)**、終了通知 20 ms(約 1,500 倍)、Status API 61.5 ms(約 490 倍)。ソース削除は `delete_by_query` が 10,000 件で 1.49 秒、ジョブ全体で 6 秒。`last-seen` の必要平均は 1 回あたり約 60 ms(1,001 回で 60 秒)で、実測は約 4.7 ms のため、チャンクの大きさ(500 件)とタイムアウトは変えない。内側(Indexer の OpenSearch 呼び出し)の計算値の合計は外側を超えうる(構造保証なし)が、通常時の余裕で成立する。バッチ登録の 300 秒と、抽出に時間がかかる文書(CA-U-1)の関係は測っていない |
| Indexer が一時停止したときの耐性 | `last-seen` 60 秒 × 3 回 + 待ち = 約 183 秒(読み取りタイムアウト型を仮定した計算値) | 実測: Indexer を 100 秒一時停止してもクロールは完了(318 秒)。183 秒を超える停止は実機未確認 |
| 共通のリトライ(3 回、1 秒 → 2 秒、上限 30 秒、ジッタ 0.2) | 同左(**暫定維持**) | 実測: OpenSearch の停止時、書き込みの 503 が 2.945 秒(待ち 1 + 2 秒)。**Indexer の再起動には耐えない**(6.1・9章。別 Issue #71 の案) |
| Store 層のクライアント 30 秒、ハートビート専用 10 秒 | 同左 | 通常の OpenSearch 1 回は数 ms(実測)。OpenSearch が停滞すると 1 操作が約 93 秒(30 秒 × 3 回 + 待ち約 3 秒)で尽き、回復が失敗して再起動を繰り返す(実測。5.8) |
| Indexer クライアントの接続 10 秒 | 同左 | 接続拒否は即座に失敗する(実測: Indexer の停止で約 3 秒 = リトライの待ちだけで失敗)。接続要求が無応答になる型は再現できず、**実機未確認** |
| 競合の読み直し・書き込み(3・5・3 回) | 同左 | 計算(5.9)。競合が続く周回は測っていない |
| 全件走査(ページ 1,000・PIT 60 秒・要請 60 秒・バルク削除 1,000) | 同左 | 計算(上の行のとおり、走査の所要時間は測っていない) |
| ポーリング(5 秒・上限 30 分・失敗 3 回) | 同左 | 実測: ソース削除ジョブ(10,000 件)は 6 秒で完了 |
| Job Runner の走査間隔 5 秒 | 同左 | 実測: 受付から実行開始まで約 0.05 秒(2 回の観測。起床通知による。走査は取りこぼしの備え。生ログで確認できたのは、受付の 202 から `crawl started` まで 0.047 秒の 2 回だけで、0.2 秒は確認できなかった) |
| Scheduler の判定周期 30 秒 | 同左(**未確認・現行値維持**) | 測定も計算もしていない(スケジュール実行は対象外。追加の実測は求めない) |
| ハートビート(リース 300・更新 100・再試行 10・停止の待ち 30 秒) | 同左 | 計算と間接の実測(5.3) |
| 猶予 60 秒(受付の途中のロック) | 同左(**暫定維持**) | 上の表の行のとおり。窓の縮小は別 Issue #70 |
| 停止の猶予・`HEALTHCHECK` | 同左 | 実測(10章。停止 6.1 秒、healthy 16.1〜16.3 秒) |

**実機未確認**(測れなかったもの): 接続タイムアウト型の障害、DNS の遅延、受付の窓の途中でロックが孤児に見える挙動、Indexer の 183 秒を超える停止、長い HTTP リクエストの最中の Indexer の停止、ジョブ削除ワーカーの 1 サイクル、並行する複数の利用者の負荷。

- 想定規模は 1 万〜10 万文書(arch 15.1。目標値ではない)。同期 HTTP のため、Indexer が遅いとクロール全体の所要時間が延びる(arch 15.3)。クロールの所要時間は実装後に実測して決める。
- `schedule_cron` は、連続する 2 回の起動時刻の間隔が、クロールの所要時間より長くなるように設定する(arch 15.3 の緩和策。cron 式では間隔が一定とは限らないので、最も短い間隔で考える)。
- **Web Connector の仮値**(v0.7): Web 固有の値(ソースごとの `connector_config` の `request_interval_seconds`・`max_pages` など、プロセス全体の `LORELEY_CRAWLER_WEB_*` のタイムアウト・リトライ・上限など)は、connector-web 3.1・3.3 を正本とし、本表に再掲しない(数値はすべて connector-web の案。CW-P-8・32)。本表との関係: (1) 列挙で読む HTML の上限 `max_body_bytes` には、`main.py` が本表の `max_raw_bytes` を渡す(connector-web 3.3・9.6)。(2) 列挙中のリトライの形(3 回・1 秒から 2 倍・上限 30 秒・ジッタ 0.2)は本表の最大試行回数・バックオフと同じ形で、別の設定(`LORELEY_CRAWLER_WEB_RETRY_MAX_ATTEMPTS` など。connector-web 3.3)として持つ(6.1)。(3) `max_pages` の上限 100,000 では、本表の `max_enumerated_documents`(500,000)に届かない(connector-web 6.5 の導出)。(4) Web のクロールの所要時間は、数千ページで約 2 時間の見積もり(connector-web 6.7。推測)。定期起動の間隔と TTL はこれより十分長くする(上の `schedule_cron` の注意と同じ)。

---

## 12. テスト観点

実装時のテストの観点。Indexer との連携は、Indexer の結合テストと同じ構成(OpenSearch と Indexer を compose で起動)でも確認する(推奨。README 10章)。

| # | 観点 | 期待 |
| --- | --- | --- |
| 1 | `document_id` の算出(サンプルベクタ。interface 5.2) | 期待値と一致する。バッチ応答の `document_id` と実行時に照合し、不一致なら `failed`(`document_id_mismatch`) |
| 2 | 呼び出し順 | 開始通知 -> `last-seen`(取得より前)-> バッチ登録 -> 終了通知 -> ポーリング。すべての応答を確認する前に終了通知を送らない |
| 3 | `crawl_id` と設定スナップショット | `crawl_id` が `job_id` と同値。開始通知・`last-seen`・バッチ登録の `crawl_started_at` が同じ文字列。開始通知の再送が同一値(応答の喪失を模擬) |
| 4 | 型の strict | `ttl`・`min_delete_count` は整数、`ratio_threshold` は数値、`force_delete`・`rewrite_mode` は真偽値で送られる。`rewrite_mode` を省略しない |
| 5 | 終了通知の固定 | 内容が最初の送信前に保存される。再送が同じ内容(`finished_at` を含む)。再送で 409 にならない |
| 6 | 202 と受理 | 202 を受理の確認として扱わない。`finish_received_at` または `failed` + `outcome_*` で受理を確認する |
| 7 | `enumerated_count` | 重複を除く。スキップ・抽出失敗・原本サイズ超過を含む。FS の対象外ファイルを含まない。識別子エラーの文書を含まない |
| 8 | 件数照合 | 列挙済みで登録されなかった文書(`fetch_not_found` を含む)が `skipped_document_ids` に載る。実 Indexer で `validation_failed` にならない |
| 9 | リトライとスキップ | チャンク内で取得とバッチ登録が交互に進み、保持する原本がバッチ 1 つ分を超えない。取得に失敗した文書はバッチに入らず、登録に失敗した文書だけが再送される(取得失敗と登録失敗が同じチャンクに混在してもよい)。6.2 の表の各行。最大 3 回、バックオフ。`document_rejected` のみ Indexer 由来のスキップ。`oversize` はリトライしない。`write_conflict`・`update_conflict` は上限付きリトライ後 `failed`(スキップしない) |
| 10 | 連続スキップ | 取得段階と登録段階で別々に数える。取得段階は取得の成功、登録段階は `status: ok` でリセットされ、どちらかが連続 20 件に達したら `failed`(`skip_limit_exceeded`)。500 件中 20 件の読めないファイルが散在するだけでは打ち切られない。連続 20 件の取得失敗は打ち切られる。登録段階の `document_rejected` が連続 20 件でも打ち切られる。`connector_internal_error`(取得時)の連続は取得段階として打ち切られる。`oversize`・識別子エラーは計数もリセットもしない |
| 11 | エラー別の扱い(7.8) | 400・409 はリトライしない。500・503・接続エラーはリトライし、直らなければ `failed`。ポーリングの失敗はジョブの status を変えない |
| 12 | ポーリングの区分 | 404 のみ -> `unknown`。混在・上限時間 -> `unconfirmed`。成功が入ると連続が数え直される。区分を残した後に再確認しない |
| 13 | ロックとハートビート | `create` の原子性(同時に 2 つの受付で 1 つだけ成功)。同期 HTTP の待ち中・Connector の呼び出し中・ポーリング中もリースが更新される。所有権の喪失でリクエストが止まる。解放の後にハートビートが起きても、ロック文書と状態を変えない |
| 14 | 取り消し | `queued` / 終了通知の前 / 後。終了通知の後は削除が止まらず、ポーリングを打ち切る(`unconfirmed`) |
| 15 | 起動時の回復 | `running` が `failed`(`crawler_restart`)。孤児ロックが消える。`queued` が実行される |
| 16 | ソース削除 | 順 0〜6 の順序。ロックが最後まで残る。所有権を失うと止まる。再実行で完了する。`deleting` のソースにクロールを起動できない |
| 17 | `DELETE` のボディ | ソース削除 2・3(8.1 の順 2・4)が `lock` を JSON ボディで送る(HTTP クライアントがボディを落とさない) |
| 18 | メンテナンスフラグ | 立っていると起動を拒否し、実行中は要請を止める。形式が不正(`enabled` が真偽値でない)なら「立っている」 |
| 19 | ID 制約 | 孤立サロゲートを含むファイル名で、バッチ全体が 400 にならない。`source_id` の違反を登録時に拒否する。256 バイトを超える `job_id` を生成しない |
| 20 | 登録結果の集計 | 再送で数え直さない(最初の `ok` の結果を保持)。`partial` の遷移。`rewrite_mode` で既存の文書が `updated` |
| 21 | 識別子の例外 | `invalid_external_id`(登録されず、`invalid_id_count`、`partially_succeeded`)。`external_id_collision`(ジョブ `failed`) |
| 22 | 原本サイズ超過 | Crawler 側で上限を超える原本を拒否して `oversize_document_ids` に載せる。既存の文書は書き換わらない。ジョブの status が変わらない |
| 23 | 定期起動 | `force_delete`・`rewrite_mode` が常に `false`。ロックがあるときは見送る(取り返さない)。cron の時刻の判定(4.3。CA-P-77。提案)。Crawler が止まっていた間に過ぎた時刻は起動しない(再開後も。ユーザー回答 2026-11-16)。ソース一覧の読み取りに失敗した tick は前回の判定時刻を進めない。時計が戻った tick は起動しない。秋の夏時間の 2 回ある時刻で、同じ時刻が繰り返し起動しない。不正な cron 式は、登録・更新が 400(`schedule_cron` の `reason=format`) |
| 24 | スキップ記録の整理(CA-P-70) | 成功した文書・列挙されなかった文書の記録が消え、スキップした文書の `skip` 記録と原本サイズ超過だった文書の `oversize` 記録が残る。前回スキップして今回原本サイズ超過になった文書の `skip` 記録(と、その逆の `oversize` 記録)は消える。失敗したクロールでは整理されない |
| 25 | 取り消しと実行開始の競合 | `queued` の取り消しと Job Runner の実行開始が競合したとき、先に条件付き更新に勝った側が有効。取り消しが負けたら `running` として取り消し要求が伝わる |
| 26 | 取り消し要求の伝達 | `running` への要求が確認点で反映される。ジョブの終端後にフラグが消える。重ねた要求は 1 回と同じ |
| 27 | 再起動と取り消し要求 | 再起動で要求が消え、`running` のジョブは `failed`(`crawler_restart`)になる |
| 28 | ロック解放と Job Runner の競合 | リース切れの `running` をロック解放で `failed`(`lock_released`)にした後、Job Runner の更新が条件で外れ、Job Runner が所有権の喪失として止まる。Job Runner の更新が先なら、解放側が判定し直す |
| 29 | 解放しないロック | `queued` のジョブのロックと、受付途中のロック(ジョブ記録がなく `acquired_at` が直近)を解放しない |
| 30 | `send_started_at` の前後の取り消し | 記録の前は `enumeration_completed` を送らず `outcome=cancelled` を新たに固定して送る。記録の後は削除を止めず、リトライをやめる |
| 31 | 終了通知 `failed` の条件 | 開始通知の後で `send_started_at` の記録前なら、`lock_lost`・`maintenance`・想定外の例外で `failed` を送る。送信開始後(ポーリング中)の `lock_lost`・想定外の例外では `failed` を送らず、元の `failure_reason` が `finish_notice_failed` に上書きされない |
| 32 | ロック解放の基準 | 所有権の喪失を記録しているときは、ロック文書が自分の `owner`・`job_id` のままでも削除しない。ハートビート停止の待ちが上限を超えたら喪失として扱い、ロック文書を削除せずに終了処理を続ける |
| 33 | Store 層の書き込み失敗 | リトライを尽くしたら `failed`(`store_unavailable`)になる。ソース削除の順 3・5 でも同じ |
| 34 | ソース削除中のメンテナンスフラグ | 順 1・2・4 の送信の前にフラグが立っていれば、後続を止めて `failed`(`maintenance`)にし、ロックは終了処理まで保持する(案。CA-U-17) |
| 35 | 設定の 1 回の読み取り(CA-P-51) | 手順 6 の読み取りの後(手順 8 の前)に `loreley-sources` を更新しても、手順 8 の `validate_config`・`create` と開始通知は、手順 6 で読んだ同じ版の値(`ttl` など と `connector_config`)で行われる。`connector_config` はジョブ記録に保存されない。`settings_snapshot` は 6 項目だけで、`settings_source_updated_at`(別項目)が読んだ設定の `updated_at` と一致する。設定レコードがない・`status=deleting`・値の欠落・型違いでは、開始通知の前に `running` から `config_invalid` で `failed` になる。`running` のまま `settings_snapshot` が未書き込みの間に Crawler を止めると、再起動の回復で `failed`(`crawler_restart`)になる。再実行では設定を読み直す |
| 36 | 0 件列挙の警告(CA-P-52) | 前回(`partial=false` の直近のクロール)が 1 件以上で今回が 0 件のとき、`warnings` に警告が残る。前回も 0 件、または前回がないときは残らない。ジョブの status・終了通知は、警告の有無で変わらない |
| 37 | 10,001 件以上の記録での整理・ソース削除(CA-P-53・54) | 実 OpenSearch で、1 ソースにスキップ記録と原本サイズ超過記録を合わせて 10,001 件以上置く(同じ `document_id` の `skip` 記録と `oversize` 記録が共存するケースを含める。走査は `record_type` ごと)。(a) クロール終了時の整理(6.4)が、削除すべき記録をすべて削除し、残すべき記録を消さない、(b) ソース削除の順 3(8.1)が、そのソースの記録をすべて削除し、他のソースの記録・ロック文書・ジョブ記録を消さない。走査の PIT が終了後に閉じられている。バルク削除の部分失敗(一部の ID を失敗させる)では、失敗した ID だけがリトライされる(統合テスト) |
| 38 | 識別子エラーが混ざったクロールの削除判定(7.7。CA-U-7) | 識別子エラーの文書が混ざっても、件数照合が成り立ち(`enumerated_count` に含めない)、削除が `validation_failed` にならない。規則の変更を模擬して、以前は有効だった文書が不正になるケースでは、その文書の `last_seen_at` が更新されず、`ttl` の経過後に期限削除の対象になること(小さなソースでは割合ルールで守られないこと)と、`invalid_id_count` の警告が残ることを確認する(現行の案の挙動の確認。CA-U-7 は 2026-11-16 に解消し、警告のみを受け入れた) |
| 39 | 起動時の整合性検査(CA-P-55) | Indexer の上限を超える仮値(バッチの文書数・バッチの原本のバイト数・`last-seen` の分割の上限・`max_raw_bytes`・ID 一覧の警告閾値)のそれぞれ、バッチの原本のバイト数の 4/3 倍(base64 後)が `MAX_REQUEST_BODY_BYTES` を超える値、`max_raw_bytes` がバッチの原本のバイト数を超える値(自分の値どうし)で、Crawler の起動が失敗し、項目名と両方の値がログに出る。上限ちょうどの値では起動し、実 Indexer に対してバッチ登録・`last-seen` が 400 にならずジョブが通る(統合テスト) |
| 40 | 件数の不変条件(CA-P-71) | 不一致のとき、整理も `enumeration_completed` も行わず、`failed`(`internal_error`)になり `failed` の通知が送られる。確認は整理の前と送信の前の 2 か所で行われる |
| 41 | メンテナンスフラグの範囲(CA-P-65) | ソース削除は順 1・2・4(の各試行の前と待ちの間)だけ確認し、順 0・3・5 では確認しない。`crawl` は `enumeration_completed` の初回の送信の前に 1 回確認し、送信そのものでは確認しない。順 2 の最中にフラグが立っても順 3 は実行され、順 4 の前で `failed`(`maintenance`)になり、再実行で冪等に完了する。`crawl` は文書の区切りで Store 層を読まない |
| 42 | 停止(CA-P-74) | SIGTERM で終了コード 0。実行中のジョブは `running`、ロックも残り、次回の回復が `failed`(`crawler_restart`)にする。起動の途中の失敗で、開始したスレッドが止まる |
| 43 | 応答喪失後のリトライ(CA-P-58) | `AlreadyExists`・`Conflict` で記録を読み直し、自分の書き込みなら成功になる。スキップ記録の `consecutive_skips` が二重に増えない。他者のロックは取得に失敗する |
| 44 | データソースの説明(`description`。CA-P-78。v0.5) | (a) 登録・更新で、文字列・null・省略(null になる)が保存され、応答に常に含まれる。非文字列は 400 `type`、孤立サロゲートは 400 `format`。長さ・前後の空白は検証も加工もせず、そのまま保存される。(b) 項目のない旧レコードは null として読める(形式不正にならない)。文字列以外の保存値は形式不正になる。(c) 説明だけが違う登録の再送は 409、同じなら 200。説明だけを変えた更新は書き込まれ、同じなら書き込まれない(`updated_at` も変わらない)。(d) `settings_snapshot` は 6 項目のままで、ジョブ記録と開始通知に説明が出ない。(e) 実 OpenSearch(結合テスト `test_01_startup.py` の新規テスト。確認済み): `description` の無い旧定義の strict の `loreley-sources` は説明つきの書き込みを 400 で拒否する。`init-indices.sh` を再実行すると、`description` が `text`・`index: false` で足され、strict のまま、既存項目の型は変わらず、説明つきの書き込みが 201 で通る。Crawler の登録・更新が 500 になることは、この 400 拒否からの導出で、実機では確認していない |

---

## 13. 確認状況

### 13.1 確認した事実(2026-11-13)

- **ロック文書**(`apps/indexer/src/loreley_indexer/infrastructure/opensearch/jobs.py`、`common/locks.py`): Indexer は `loreley-jobs` の ID `lock-{source_id}` を ID で取得(GET。リアルタイム)する。項目は `owner`・`job_id`・`lease_expires_at`(すべて文字列)で、1 つでも文字列でなければ、または `lease_expires_at` にタイムゾーンのオフセットがなければ「所有していない」。所有は、要請の `owner`・`job_id` が一致し、現在時刻が `lease_expires_at` より前(厳密に小さい)こと。書き込みの所有確認は文書ごと、ソース削除 2・3(api の 4.7・4.8。本書 8.1 の順 2・4)は実行(再実行を含む)の前ごとに行う(`documents/ownership.py`、`crawl_runs/deletion/source_deletion.py`)。ソース削除 1 が所有を確認しないことは、api 4.6 の記述と、`discard_source_crawls`(`source_deletion.py` L52〜70。ロックの確認を呼ばない)で確認した。
- **メンテナンスフラグ**(同上): ID `maintenance`、項目 `enabled`。文書がなければ「立っていない」、`enabled` が真偽値の `False` のときだけ「立っていない」、それ以外は「立っている」(初回だけ WARNING)。
- **`loreley-jobs` の現行マッピング**(`infra/opensearch/schema/jobs.json`、`deploy/compose/README.md`): `owner`・`job_id` は keyword、`lease_expires_at` は date、`enabled` は boolean の 4 項目だけで `dynamic: false`。「結合テスト用の仮定義で、Crawler の設計確定時に置き換える」と README に書かれている。型に合わない値は書き込みが拒否される。`loreley-sources` の索引は作成物にない(`init-indices.sh` は検索インデックス・`loreley-deletions`・`loreley-jobs` を作る)。
- **Indexer 実装の Store 層**(`infrastructure/opensearch/store.py`): 取得・一覧・無条件の保存・条件付きの置き換え・無条件の削除。`create` と条件付きの削除はない。
- **Indexer の既定の上限(仮値。`apps/indexer/README.md` 3章)**: `MAX_RAW_BYTES` 20 MiB、`MAX_BATCH_DOCUMENTS` 50、`MAX_BATCH_BYTES` 64 MiB、`MAX_REQUEST_BODY_BYTES` 100 MiB、`MAX_LAST_SEEN_IDS` 1,000、`SKIP_OVERSIZE_ID_LIMIT` 10,000、`OS_DELETE_BY_QUERY_TIMEOUT_SECONDS` 600、`DELETE_BY_QUERY_MAX_RERUNS` 5。すべて設定で、設計書の値ではない。
- **`crawl_id` の一意性**(README 9章): 同じ `crawl_id` を別の `source_id` で同時に開始通知すると、結果の作成が競合しうる。`job_id` は全ソースで一意にする。
- **README の記述が古い**: `apps/indexer/README.md` は冒頭で `indexer-api-v0.9.md` などを参照し、6章で「API-U-13 は設計上未決」「api 3.2 は運び方(`DELETE` の `lock`)を決めていない」と書くが、api v0.10 は両方を確定(K66、K60)している(I-7)。
- **compose**(`deploy/compose/compose.yaml`): OpenSearch・`opensearch-init`・Indexer だけを定義している。Indexer は既定のポート 8000。
- `DELETE` の JSON ボディ、`document_id` の算出とサンプルベクタ(interface 5.2 が `API_EXAMPLE_VECTORS` と一致を確認済み)、孤立サロゲートの扱いは、api 3.2・3.3 と interface に従う。

確認していないこと: OpenSearch の実機での `create`・`if_seq_no` の挙動(Indexer の実機確認は README 10章の範囲)、Crawler 側の HTTP クライアントの実装、ロック文書を Crawler が書いた場合の Indexer 実機での読み取り。これらは未決として CA-U-18 に登録した(module-structure の CM-U-1 のスレッド安全性の確認とも関係する)。v0.2 で加えた、PIT・`search_after`・条件指定の削除・バルク削除の部分失敗・refresh の実機の挙動(3.1。CA-P-53・54)も、同じく未確認で CA-U-18 に含める。

2026-11-16 の補足: 実装(`apps/crawler/`)は、メモリ上の fake・ローカルのスタブ・一時ディレクトリを使った単体テストまでを通している。上の「確認していないこと」のうち実機に関わるもの(実 OpenSearch・実 Indexer・実機のファイルシステム・実 compose)は未確認のままで、結合テスト(別タスク)に持ち越している(`apps/crawler/README.md` 8章)。

**v0.6 の作成時に確認した事実(2026-12-05)**: (1) 読んだもの: タスク `20261202_review_timeout_design`(GitHub Issue #13)の、値の棚卸し・計算による整合確認・実測の結果・ユーザーの承認の記録。(2) 現行の `apps/crawler/src/loreley_crawler/` の設定(`config.py` のタイムアウト・リトライ・ハートビート・Indexer クライアントの接続 10 秒、`common/conflict.py` の 3 回、`sources/source_store.py` の 5 回、`jobs/records/document_records.py` の 3 回、`infrastructure/opensearch/settings.py` の全件走査の 60 秒、`jobs/settings.py` の猶予 60 秒)を**読んだだけ**で、11章の値と一致することを確認した(コードは変えていない)。(3) 実測は、1 台の開発用 Mac(Docker VM は CPU 2・メモリ約 3.8 GiB)に compose 一式(OpenSearch 3.9.0)を起動し、`web` の公開ポートからの curl と、各コンテナのアクセスログ・ログで測った(通常時の桁の確認)。測れなかったものは 11章の「根拠(v0.6)」の末尾に書いた。(4) 本書の記述のうち、v0.5 までの「実測ではない」「未確認」が、上の実測で更新されたのは 5.8・6.1・9章・10章・11章(10,000 文書の初回クロール、再起動・停止、障害の注入)。上の「確認していないこと」(OpenSearch の `create`・`if_seq_no`、ロック文書の相互読み取りなど)は、本タスクでは追加の確認をしておらず、CA-U-18 のまま。

**v0.7 の作成時に確認した事実(2026-12-18。変更前のコード。パスは `apps/crawler/src/loreley_crawler/` 配下)**: `crawl/start.py:114-115` は `create(source_id, connector_config)` を Store 層と同じリトライの中で呼ぶ(`interrupt` を渡していない)。`crawl/constants.py:8` の `LOCAL_CHECKS` は所有と取り消しの 2 つで、`jobs/context.py:116-124` の `check` は所有 → 取り消し → メンテナンスの順に確かめて例外で知らせる(所有と取り消しはメモリ上の確認)。`crawl/run.py:411-419` の列挙の読み取りは `ConnectorError` と列挙数の上限超過だけを捕まえ、`Completed` を受けたら区切りを返す。`crawl/executor.py:98-100` は想定外の例外を `_end_abnormally`(157-174 行)に渡し、そこでは `CancellationRequested` だけを `cancelled` にし、それ以外は理由に写して `failed` にする。想定外の例外の変換 `connectors/interface/errors.py:116`(`converting_unexpected_errors`)は `ConnectorError` 以外の `Exception` をすべて `connector_internal_error` にする(interface v0.4 11.1)。connector-web 18.1 の確認事項も参照した。

### 13.2 確定(CA-K)

確定にしたのは、Indexer 設計書・PD でユーザーが承認済みの事項と、ユーザー回答(Q1〜Q3、2026-11-13 の 2 点、v0.7 でタスク `20261217_create_web_connector` のユーザー回答)の内容だけ。2026-11-16 の承認では CA-K は増やしていない(承認済みの案は CA-P のまま。冒頭の v0.4 の改訂)。

| ID | 内容 | 出典 |
| --- | --- | --- |
| CA-K-1 | Crawler と Indexer は別コンテナで、メッセージブローカーを介さず HTTP で直接通信する | arch K13、api 3.1 |
| CA-K-2 | 書き込み役: `loreley-jobs` は Crawler のみ、`loreley-deletions` と検索インデックスは Indexer のみ。Admin API は読み取りのみ。例外(メンテナンスフラグの書き込み手段)は確定でなく案(CA-U-3) | arch K2、2.2、2.3 |
| CA-K-3 | 呼び出し順: ロック取得 -> 開始通知(列挙前)-> `last-seen`(取得より前)-> バッチ登録 -> 全応答を確認して終了通知(202)-> Status API のポーリング(終端状態まで) | PD 5.1・5.2、arch K3・K12、api 2 |
| CA-K-4 | ジョブの status と削除結果は切り離す。ポーリングの失敗・上限時間の超過は、警告と確認結果の区分を残すだけで、ジョブの status を変えず、再確認しない。ジョブは削除結果が終端状態になる(または確認を打ち切る)まで完了しない。確認結果の区分は Crawler がジョブ記録に持つ | arch K3、PD 4.7・9.2 #11(ユーザー確定) |
| CA-K-5 | 設定スナップショット(`crawl_started_at`、`ttl`、`ratio_threshold`、`min_delete_count`、`force_delete`、`rewrite_mode`)をジョブごとに保持し、開始通知の再送で同一値を送る。型は strict(`ttl`・`min_delete_count` は整数、`ratio_threshold` は有限の数値、`force_delete`・`rewrite_mode` は真偽値)。範囲は検証されない | arch K24・K33・K37・K59、api 4.1 |
| CA-K-6 | 終了通知の最初の内容を `loreley-jobs` に保存して固定し、再送では同じ内容を送る | arch K25、api 4.4 |
| CA-K-7 | 件数照合の式 `enumerated_count == N_seen + E_missing`。FS の対象外のファイルは列挙も `enumerated_count` への算入もしない。(`enumerated_count` を Crawler が `document_id` で重複を除いて数える定義は api 4.4 の記述で、項目の定義は案。Indexer 実装で採用中) | arch K7(式)、ユーザー回答 Q2(FS)、api 4.4(定義) |
| CA-K-8 | 202 は受理の確認ではない。受理は Status API(`finish_received_at`、または `failed` + `outcome_*`)で確認する | arch K25、api 4.4・4.5 |
| CA-K-9 | 終了通知が Indexer に受理される前にクロールが失敗した場合は削除しない。受理された後は、応答喪失などでジョブが失敗扱いになっても削除処理が続きうる。(終了通知の受理後に Crawler が取り消しても Indexer の削除は止まらないことは Indexer の動作で、arch 9.11・api 4.4 に記載。ジョブ側の扱いは案) | arch K12(前半)、arch 9.11・api 4.4(後半) |
| CA-K-10 | `write_conflict`・`update_conflict` は、上限付きでリトライし、解消しなければジョブ `failed`・期限削除なし。スキップの対象にしない。連続 20 件の打ち切りの主体は Crawler(Indexer は数えない。件数 20 は案) | arch K51、api 3.5(ユーザー承認 2026-11-12) |
| CA-K-11 | ソース削除ジョブは `source_id` 単位のロックを最後まで保持し、ロック文書の削除を最後に行う。(1)リースを更新し続ける、(2)所有権を失ったら後続の削除を止める、(3)再実行で復旧する、(4)削除中のデータソースに新しいクロールを起動しない | arch K29 |
| CA-K-12 | ソース削除 2・3 は `lock`(`owner`・`job_id`)を JSON ボディで運ぶ(`DELETE` を含む)。ソース削除 1 は `lock` を受け取るが所有を確認しない | arch K60、api 3.2 |
| CA-K-13 | ID の検証: `source_id`・`crawl_id`・`lock.*` は空でなく、制御文字を含まず、UTF-8 で 256 バイト以内(256 は Indexer 側では検証規則としての仮値。api 3.3)。`external_id`・`content_hash`・ID 一覧・孤立サロゲートの規則は interface 5章(CI-K-3〜CI-K-5)。違反はリクエスト全体の 400 | arch K59 |
| CA-K-14 | 上限を超えた原本は Crawler(取得)と Indexer(登録)の両方で拒否する(二重防御)。すでに索引にある同じ文書は書き換えない。スキップでもリトライでもなく、`last_seen_at` は更新済みで削除されない | PD 4.2、arch K65 |
| CA-K-15 | 登録結果は Crawler が集計して `loreley-jobs` に持ち、Admin API が読み取りで返す。Status API は削除結果のみ。集計が 1 件もない段階の `failed` は 0 件・`partial=true`。バッチ応答の `change` は `created` / `updated` / `unchanged` で、`unchanged_count` も集計する | PD 9.2 #12(ユーザー確定)、SD v0.8 3.3(ユーザー確定と記載)、arch K50 |
| CA-K-16 | しきい値の範囲(0 以上 1 未満)の検証は Admin API だけ。Crawler と Indexer は検証しない | arch K10 |
| CA-K-17 | 強制削除(`force_delete`)は、手動実行のクロールの起動時にだけ指定できる | arch K5 |
| CA-K-18 | Indexer のメンテナンスフラグの読み取りは fail-closed(文書があり `enabled` が真偽値の `false` と明示されているときだけ「立っていない」)。Indexer は登録と `last-seen` でフラグを確認しない | arch K63 |
| CA-K-19 | crawler-api は Admin API が呼ぶ Crawler の口だけを定義する(起動・取り消し・ロック解放・データソース設定の登録/更新/削除・ソース削除の起動)。Crawler -> Indexer の呼び出し・リトライ・ポーリング・集計は本書に書く。Indexer の契約は参照のみ | ユーザー回答 Q1 |
| CA-K-20 | 各設計書は末尾に自文書分の未決・課題を持つ。既存設計との不整合は `I-n` で区別し、本書に課題の横断一覧(ID・一行要約・参照先のみ)を置く。Indexer 設計書は書き換えない | ユーザー回答 Q3 |
| CA-K-21 | 索引・マッピングの作成担当は、既存の `opensearch-init`(`infra/opensearch/schema/`)。`loreley-sources` の索引を追加し、`loreley-jobs` の定義を拡張して、作成・管理する。Indexer が読む 4 項目(`owner`・`job_id`・`lease_expires_at`・`enabled`)の型は維持し、Indexer の結合テストも同じ `jobs.json` を使うので同時に更新する。マッピングの個々の定義(CA-P-49)は案のまま | ユーザー回答(2026-11-13。判断事項の確認。作業記録 0010) |
| CA-K-22 | データソース設定の「削除」は、そのソースの索引済み文書も削除する操作で、ソース削除ジョブの起動に対応づける。設定だけを消す API・操作は置かない。設定の削除は手順の最後(K29 の順序は維持) | 同上、arch K29(順序) |
| CA-K-23 | (v0.7)列挙中の HTTP 取得に限り、Connector の中で上限つきのリトライをする(interface CI-P-5 の例外)。尽きたら列挙の `Failed`(Crawler はリトライしない)。`fetch` は Crawler のリトライのまま | タスク `20261217_create_web_connector` 作業記録 0008 Q-40-1(ユーザー回答)。connector-web CW-K-7、interface CI-K-11 |
| CA-K-24 | (v0.7)取り消しは中断の問い合わせ関数 (B): `crawl` が `create` に関数を渡し、真なら Connector が `ConnectorInterrupted` を送出する。例外の変換と保護ラッパで通し、取得中でも確認点を通してスキップ・リトライの対象にしない | 同 0011 回答 3(ユーザー回答。interface・architecture の変更を承認)。connector-web CW-K-16、interface CI-K-12 |
| CA-K-25 | (v0.7)認証値を含みうるため範囲外にした URL の件数を `Completed` に載せ、`crawl` がジョブ記録の `warnings` に記録する。列挙を `Failed` にはしない | 同 0013 追加回答 1(ユーザー回答)。connector-web CW-K-22、interface CI-K-14 |

### 13.3 案(CA-P)

`CA-P-1`〜`CA-P-55` は、2026-11-16 のユーザー承認により**承認済みの案**(変更にはユーザー判断が要る。確定(CA-K)ではない)。`CA-P-56`〜`CA-P-76` は、v0.4 で追加した、実装タスクで決めた内容(ユーザーの確定でも、承認済みの案でもない。冒頭の v0.4 の改訂)。`CA-P-77` は、追補(2026-11-16)で追加した提案(ユーザー未確認。承認済みの案でも確定でもない)。 `CA-P-78` は、v0.5 で追加した、説明(`description`)の追加で実装タスクが決めた内容(ユーザーの確定でも、承認済みの案でもない。ユーザー回答 2026-12-02 の部分は各行・冒頭の v0.5 の改訂に書いた)。`CA-P-79`・`CA-P-80` は、v0.7 で追加した、ユーザー未確認の案(connector-web の案 CW-P-38・42 に依存。設計 PR のマージで承認)。

| ID | 内容 | 章 |
| --- | --- | --- |
| CA-P-1 | `crawl_id` = `job_id`。形式は `job-{UTC 日時}-{16 進 8 桁の乱数}`、全ソースで一意 | 3.3、7.10 |
| CA-P-2 | ロック文書は Indexer の仮定義(`lock-{source_id}`、`owner`・`job_id`・`lease_expires_at`)をそのまま採用。Crawler が `record_type`・`source_id`・`heartbeat_at`・`acquired_at`(`create` 時に設定。更新しない)を足す。`queued` の間は `lease_expires_at` を null、リースの値はロック文書だけが持つ | 5.1 |
| CA-P-3 | `owner` は設定で与える安定した Crawler の ID(再起動の前後で同じ) | 5.1、10 |
| CA-P-4 | 受付: ソース確認 -> メンテナンス確認 -> ロック `create` -> ソース再確認 -> ジョブ `queued` を保存。ロックの取得は受付の時点 | 4.3、5.2 |
| CA-P-5 | ハートビートはジョブ実行と独立。リースの仮値 5 分、間隔 100 秒。版を条件に更新し、失敗時は短い間隔でやり直す | 5.3 |
| CA-P-6 | リース切れだけでは自動で引き継がない。引き継ぎは再起動時の回復と管理者の解放だけ | 5.4、5.6 |
| CA-P-7 | 所有権の喪失時は Indexer への要請を止め、`failed`(`lock_lost`)にする。終了通知 `failed` は、`enumeration_completed` の初回の送信を始める前に限り、可能なら送る | 5.7 |
| CA-P-8 | ロックの解放は、最終状態の記録の後、ハートビートを止めてから、読んだ版を条件に削除する。所有権の喪失を記録しているときは(ロック文書が自分のままでも)削除しない。ハートビート停止の待ちが上限を超えたら喪失として扱う | 5.5、5.7 |
| CA-P-9 | 起動時の回復: `running` -> `failed`、孤児ロックと終端ジョブのロックの削除、`queued` は実行 | 5.8 |
| CA-P-10 | ジョブ状態名(`queued`、`running`、`succeeded`、`partially_succeeded`、`failed`、`cancelled`)と遷移。`partially_succeeded` はスキップまたは識別子エラーがあるとき。理由コードの一式 | 4.2、4.8 |
| CA-P-11 | 直列実行: Job Runner が `queued` を `queued_at` の順に 1 件ずつ実行 | 4.3 |
| CA-P-12 | 定期起動(ユーザー回答 2026-11-16): cron 式(`schedule_cron`。標準の 5 項目、秒なし。タイムゾーンは Crawler の環境変数 1 つ。解釈にライブラリを使う)。Crawler が止まっていた間に過ぎた時刻の分は起動しない(取り返さない。再開後も起動しない)。旧: 間隔(秒)の形式と、「止まっていた間の複数回分は取り返さず、再開後に期限を過ぎていれば 1 回だけ起動する」は、置き換わった(CA-U-8 を解消)。ロックがあるときは見送り、取り返さない。別名の拒否・環境変数名・判定の実装などの細部は CA-P-77(提案) | 3.2、4.3 |
| CA-P-13 | `force_delete`・`rewrite_mode` は手動実行のみ、定期起動は常に `false`。受付時にジョブへ記録 | 4.4 |
| CA-P-14 | 設定スナップショットは `queued` -> `running` の遷移の直後に 1 度だけ確定して追記する。`crawl_started_at` は `running` への更新の時点の時刻。`loreley-sources` の読み取りも 1 回(`connector_config` を含む。CA-P-51) | 4.5 |
| CA-P-15 | `create` を開始通知の前に呼び、失敗なら開始通知を送らない。事前確認の専用操作は置かない | 4.5 |
| CA-P-16 | チャンク処理: 列挙を区切り、チャンクごとに `last-seen` -> 取得 -> バッチ登録 | 4.6 |
| CA-P-17 | バッチ化: 文書数・バイト数・`last-seen` の件数の仮値(Indexer の上限以下)。失敗した文書だけを再送 | 7.3 |
| CA-P-18 | リトライ: 最大 3 回、バックオフ 1 秒・2 倍・上限 30 秒・ジッタあり。v0.7: 列挙中の HTTP 取得の Connector 内リトライは例外(CA-K-23。値は connector-web 7.5) | 6.1 |
| CA-P-19 | 失敗種別ごとの扱い(`retry` 属性に従う)とエラー別の扱いの表 | 6.2、7.8 |
| CA-P-20 | 連続スキップ: 取得段階(取得の成功でリセット)と登録段階(`status: ok` でリセット)を別々に数え、どちらかが 20 件で `failed`。`connector_internal_error`(取得時)は取得段階。取得段階への拡張は本書の独自の拡張(CA-U-16) | 6.3 |
| CA-P-21 | 列挙済みで登録されなかった文書(`fetch_not_found` を含む)は、すべて終了通知の `skipped_document_ids`(または `oversize_document_ids`)に載せる。件数照合を成り立たせる規則。ID の集合は `crawl` の実行状態(ジョブ実行が保持)から作る | 7.5 |
| CA-P-22 | スキップ記録の項目と、クロールの最後に一覧して整理する規則 | 3.3.3、6.4 |
| CA-P-23 | 原本サイズ超過: Crawler の `max_raw_bytes`、`size_hint` の事前判定、別記録(`oversize`)、ジョブの status に影響しない、`oversize_document_ids` へ Crawler 側と Indexer 側の両方を載せる | 3.3.4、6.5 |
| CA-P-24 | `external_id` の衝突はジョブ `failed`(`external_id_collision`) | 4.6、6.2 |
| CA-P-25 | `invalid_external_id` の文書は、登録しない・`enumerated_count` と一覧に載せない・ジョブ記録に件数と例(規則適用前の `external_id` の切り詰め。`locator` は使わない)を残す・`partially_succeeded` | 6.2、7.7 |
| CA-P-26 | 共通処理が列挙済みの `document_id` と元の `external_id` の SHA-256 の集合を保持する(スキップ・サイズ超過の集合は持たない)。件数に上限を置き、超えたら `failed` | 7.7、11 |
| CA-P-27 | バッチ応答の `document_id` を実行時に照合し、不一致なら `failed` | 7.11 |
| CA-P-28 | 終了通知 `failed` / `cancelled` は、開始通知が成功した後で、`enumeration_completed` の初回の送信を始める前に限り、内容を固定して可能なら送る(送信開始後は送らない) | 4.8、7.5 |
| CA-P-29 | 受理の確認はポーリングの最初の応答で行い、根拠のない終端状態は警告を残す | 7.5 |
| CA-P-30 | 確認結果の区分(`confirmed` / `unconfirmed` / `unknown`)の名称と判定。ポーリングの間隔・失敗の連続回数 | 7.6 |
| CA-P-31 | 登録結果の項目名、最初の結果の保持、バッチ応答ごとの反映、`partial` の遷移、`error_count` の暫定定義 | 7.7 |
| CA-P-32 | 削除結果の要約をジョブ記録に写す | 7.6 |
| CA-P-33 | 取り消しは `crawl` ジョブのみ。`queued`・終了通知の前・後で扱いを分ける | 4.7 |
| CA-P-34 | メンテナンスフラグは Indexer の仮定義の形式を採用し、Crawler も fail-closed で読む。受付・実行開始・各リクエストの前に確認する | 7.9 |
| CA-P-35 | 「削除中」は `loreley-sources.status=deleting`。ソース削除の手順 0〜6 と、再実行・設定の削除はソース削除ジョブの中だけ | 8章 |
| CA-P-36 | `loreley-sources` の共通項目、`connector_type` の値(`file_system`・`web`。v0.7: `web` は登録される種別になった)、`connector_config` は不透明、実行中ジョブに設定変更を反映しない(`connector_config` も手順 6 で確定。CA-P-51) | 3.2、4.5 |
| CA-P-37 | `loreley-jobs` の記録の種類・ID・項目、Repository の操作(`create`、条件付き置き換え・削除ほか。全件走査・バルク削除は CA-P-53) | 3.1、3.3 |
| CA-P-38 | 時刻は UTC・ISO 8601・ミリ秒精度で書く | 2.5 |
| CA-P-39 | HTTP クライアントの要件(`DELETE` のボディ、strict な型、base64 の形式、タイムアウト) | 7.10 |
| CA-P-40 | コンテナの設定と起動順 | 10 |
| CA-P-41 | 終了通知の ID 一覧の合算件数が警告閾値(仮値)を超えそうなとき、ジョブ記録に警告を残す | 7.5、11 |
| CA-P-42 | 初回の送信の開始の記録(`send_started_at`)、固定後・初回送信前の取り消しの扱い(`outcome=cancelled` を新たに固定)、送信開始後の取り消し | 4.7、7.5 |
| CA-P-43 | ジョブ記録の書き手の分担(受付・`queued` の取り消し・ロック解放は API 側、`running` 以降は Job Runner、回復は起動時)と、すべて読んだ版を条件にした更新で競合を防ぐこと | 5.3 |
| CA-P-44 | 取り消し要求の伝達: `job_id` をキーにしたメモリ上のフラグ。Job Runner が確認点で参照。再起動で消えても `running` は回復で `failed`。リース切れの `running` はロック解放を使う | 4.7 |
| CA-P-45 | `failure_detail` に、列挙失敗・`create` 失敗では Connector の説明文(固定文 + errno 名 + 切り詰めた相対パス)、衝突では後に検出された 1 件の切り詰めた `external_id` と共有する `document_id` を載せてよい(先の 1 件は保持しない)。長さの上限は仮値 | 3.3.1、4.8、7.7 |
| CA-P-46 | Admin API が `loreley-sources` を読み取りのみで直接読む経路。ユーザー回答 2026-11-16 で案どおり承認(CAPI-U-2 を解消。Crawler に読み取り API は足さない)。Admin API の設計は CA-U-12 | 2.1〜2.3 |
| CA-P-47 | ロック解放の対象外: `queued` のジョブのロック、受付の途中のロック(ジョブ記録がなく `acquired_at` が直近)。`acquired_at` は `create` 時に設定しハートビートで更新しない | 5.1、5.4 |
| CA-P-48 | `failure_detail` と `warnings` に保存する表示用の文字列に、共通処理が文字数の切り詰め・制御文字のエスケープ・孤立サロゲートの置換を適用する(Connector の担保に加えた二重の防御) | 3.3.1、7.7 |
| CA-P-49 | `loreley-jobs`・`loreley-sources` のマッピングの案(項目・型・使う場面。Indexer が読む 4 項目の型は変えない)。作成担当は確定(CA-K-21)で、個々の定義と `dynamic` は案 | 3.1 |
| CA-P-50 | Store 層への書き込みがリトライを尽くしても失敗したときの理由コード `store_unavailable` を新設する(`internal_error` は流用しない。原因が Store 層であると分けるため) | 4.8、8.1、9 |
| CA-P-51 | 設定の読み取りを 1 回にする: 4.5 の手順 6 で、`running` への遷移の後に `loreley-sources` を 1 度だけ読み、`ttl`・`ratio_threshold`・`min_delete_count` と `connector_config` を同じ版で確定する。設定レコードがない・`deleting`・値の欠落・型違いは `config_invalid` で `failed`(`running` からの遷移)。`connector_config` はメモリ上の実行コンテキストだけに持ち、ジョブ記録に保存しない。診断用に、読んだ設定の `updated_at` を `settings_snapshot` の外の別項目 `settings_source_updated_at` に記録する(`settings_snapshot` は CA-K-5 の 6 項目のまま)。手順 8 は保持した値を使う | 3.2、3.3.1、4.5、7.4 |
| CA-P-52 | 今回の列挙が 0 件で、直前に列挙を完了したクロールの `enumerated_count` が 1 件以上のとき、ジョブ記録の `warnings` に警告を残す(観測性だけ。削除の挙動は変えない。保留は CA-U-19。(a) 現状維持で承認、(b)(c) は不採用) | 7.7 |
| CA-P-53 | Repository の全件走査(PIT + `search_after`、一意なタイブレーク、ページサイズ、PIT の解放)、ID のバルク削除(分割・部分失敗)、走査前の refresh。10,000 件を超える記録を扱うため。6.4 の整理が使う | 3.1、6.4 |
| CA-P-54 | ソース削除の順 3(スキップ記録・原本サイズ超過記録の削除)は、`source_id` と `record_type` を条件にした削除を案とする(一覧 -> バルク削除でもよい。実装時に決める) | 8.1 |
| CA-P-55 | 起動時の整合性検査: Indexer の設定名(`LORELEY_INDEXER_` を除いた名前)に対応する上限の値を、compose で Crawler にも渡し、Crawler が読んで、仮値が超えていれば起動を失敗させる(fail fast。Crawler が読む実際の名前は `LORELEY_CRAWLER_INDEXER_<名前>`。ユーザー回答 2026-11-16。CM-U-9 を解消。未設定は警告して検査を省略)。Indexer に上限を取得する API を追加する案は採らず、記録だけにする(CA-U-14) | 10、11 |
| CA-P-56 | Store 層の結果区分(成功・`Conflict`・`NotFound`・`AlreadyExists`・全体の異常)。全体の異常は例外 `StoreUnavailableError`(理由名)で伝播し、想定外の 4xx・応答の解釈失敗は `StoreUnexpectedResponseError`(種別名。`failed`(`internal_error`))。記録がない場合の版条件つき書き込みは `Conflict`。Indexer の 2xx の契約外は `IndexerRejected` の `malformed_response` | 3.1、7.8、9.1 |
| CA-P-57 | 一覧(`list_records`)も検索の前に refresh する。全件走査の並べ替えは呼び出し側が一意な `document_id` で終える。`pit_expired` は走査全体をやり直す。欠けた検索・一覧の取りこぼしを成功にしない | 3.1 |
| CA-P-58 | 応答喪失後のリトライ: `AlreadyExists`・`Conflict` は読み直し、自分の書き込みなら成功(ロック取得、ジョブ記録の作成・更新、スキップ記録の二重計上の防止) | 5.9、3.3.3 |
| CA-P-59 | 読み取りの規則: 読めない `lease_expires_at` は期限切れ、読めない `acquired_at` は古い、`job_id` が欠落したロックは孤児ロック、UTC の範囲を超える日時は読めない日時。作成時の `heartbeat_at` は null。所有の確認はメモリ上の状態と時計だけ | 2.5、5.1、5.3 |
| CA-P-60 | ジョブ状態の補足: `queued` -> `failed`(2 か所)、最終状態は 1 度だけ、最後の手段の理由(`store_unavailable` / `internal_error`)、他者が終端にしたジョブには通知も記録もしない、契約外の取得の分類は `internal_error`、設定エラーの `failure_detail` に項目名、失敗したジョブの `registration` は 0 件・`partial=true` | 3.3.1、4.2、4.8、7.7 |
| CA-P-61 | 受付の補足: `job_id` の衝突は巻き戻して 503(再試行可能)、`crawl` は `status` が読めない設定でも受け付けて `config_invalid` にする、`source_delete` は存在すれば形式不正でも受け付ける | 4.3 |
| CA-P-62 | ロック解放の判定と順序(ロック削除が先、ジョブの `failed` が後。ジョブ記録の `status` が形式不正なら `lock_in_use`)。最終状態を記録できていないジョブのロックは削除しない | 5.4、5.5 |
| CA-P-63 | 取り消しの補足: `running` への要求は記録後にジョブを読み直し、終端なら要求を消して 409。境界は `send_started_at` の記録の直後も「送信開始後」。`queued` の取り消し後のロック削除の失敗の限界 | 4.7 |
| CA-P-64 | 起動時の回復の補足: 判断できないロックは削除しない。ロックが指すジョブ記録の `status` が形式不正なら、削除も変更もせず警告して続行 | 5.8 |
| CA-P-65 | メンテナンスフラグの確認位置: `crawl` は実行開始・`create`・開始通知・`last-seen`・バッチ登録の各試行の前と、`enumeration_completed` の初回の送信の前の 1 回(終了通知の送信そのものでは読まない。文書の区切りでは Store 層を読まない)。確認点はリトライの待ちの間も約 1 秒ごとに通る。`source_delete` は順 1・2・4 だけ(順 0・3・5 は対象外) | 4.6、7.9、8.1 |
| CA-P-66 | ソース削除の補足: 順 0 は `updated_at` を変えない、順 3 は全件走査 + バルク削除(形式不正な記録も消す)、順 5 は `status=deleting` のときだけ削除、受付の後・順 0 の前に設定が消えても順 1〜4 は実行(設定だけが先に失われた場合の専用の復旧経路は置かない。CA-U-20 を解消)、順 1 の 409 `lock_not_owned` も喪失 | 8.1、7.8 |
| CA-P-67 | Scheduler: 形式不正な保存済み設定(`schedule_cron` が解釈できない場合を含む)はそのソースを警告して見送り。受付の拒否の見送りは、設定なしが INFO、ロック・メンテナンス・削除中が DEBUG。判定周期 30 秒(仮値)。起動の判定は、cron 式への置き換え(2026-11-16)で CA-P-77 に置き換わった(旧: 直近の `crawl` ジョブの `queued_at` を起点に、経過時間を間隔と比べる。読めない起点の見送りも不要になった) | 4.3、11 |
| CA-P-68 | 試行回数はリクエスト単位と文書単位を別枠で数え、文書単位の再送の待ちも同じバックオフ。連続スキップの計数は再送を終えてからバッチの文書の順に反映 | 6.1、6.3 |
| CA-P-69 | スキップ記録の `reason` は「分類名: 固定文」(固定文の表)、更新で `stage`・`reason` も書き換える | 3.3.3 |
| CA-P-70 | 記録の整理は種類ごとに判定する(`skip` は今回スキップした文書、`oversize` は今回原本サイズ超過だった文書の記録だけ残す) | 6.4 |
| CA-P-71 | 件数の不変条件(`enumerated_count` = 登録 + スキップ + 原本サイズ超過)の確認は、登録結果の確定の直後・整理の前と、終了通知の送信前。不一致は `failed`(`internal_error`) | 7.5、4.5 |
| CA-P-72 | 終了通知: `finish_notice` は `{content, send_started_at}`。`enumeration_completed` の送信前に所有・取り消し・メンテナンスを確認し、送信の確認点は取り消しだけ。リトライ尽き・409 は `finish_notice_failed`、それ以外は `indexer_rejected` | 3.3.1、7.5、7.8 |
| CA-P-73 | ポーリング・警告・要約: 上限時間は最初の要請からの経過で測り、最初の要請の前にも所有・取り消しを確認。`warnings` の形式と警告コード(v0.7 で `secret_urls_excluded` を追加。CA-P-80)。`deletion_summary` の `observed_at`、`confirmation` を書く条件 | 3.3.1、7.6 |
| CA-P-74 | 起動順(ログの設定・Indexer 上限の警告を追加。アプリケーションは回復とスレッドの起動の後)、停止(SIGTERM の扱い、接続を閉じない)、停止の時間予算(最悪約 20 秒)と `stop_grace_period` 30 秒以上、`HEALTHCHECK` の `--start-period` 180 秒 | 10、9 |
| CA-P-75 | 環境変数の名前の規則(`LORELEY_CRAWLER_` + フィールド名)、Indexer の上限は `LORELEY_CRAWLER_INDEXER_<名前>`(ユーザー回答 2026-11-16 で承認。CM-U-9 を解消)、起動時の整合性検査の追加項目(停止の待ち、ハートビートの大小関係、索引名の同一)、未設定の上限は警告して検査を省略 | 10 |
| CA-P-76 | 実装が採用した仮値(11章の空欄だった行と追加の行) | 11 |
| CA-P-77 | (**提案。ユーザー未確認**。ユーザー回答 2026-11-16(cron 式、標準の 5 項目(秒なし)、タイムゾーンは環境変数 1 つ、項目名 `schedule_cron`、解釈にライブラリを使う、止まっていた分は起動しない。CA-P-12)を受けて、メインが整理した細部と、実装で決めた細部。承認済みの案でも確定でもない)(a) タイムゾーン: 環境変数名 `LORELEY_CRAWLER_TIMEZONE`、IANA 名、未設定は UTC、不正な名前は起動失敗。`UTC` は OS の tzdata を使わず、ほかの名前は OS の tzdata を使う(実装で決めた内容)。(b) 起動の判定: Scheduler がメモリ上に「前回の判定時刻」を持ち(永続化しない)、各 tick で、それより後で最初に cron に合う時刻が現在以前なら 1 回だけ起動し(tick の間に複数過ぎても 1 回)、前回の判定時刻を現在に進める。ジョブ記録の `queued_at`・設定の登録・更新時刻は基準に使わない。ロックがあれば見送り(取り返さない)、`status=deleting` は起動しない。実装で決めた内容: 前回の判定時刻は生成時と `start()`(起動時の回復の後)に現在時刻で初期化する。ソース一覧の読み取りに失敗した tick は進めない(次の tick が同じ区間を判定する。Store 障害が続いた後に最大 1 回起動しうる)。個別ソースの受付で例外が出た tick は進める(その時刻は取り返さない。ログのみ)。時計が戻った tick は、前回の判定時刻を現在にそろえて起動しない(戻った区間を時計が再び通過すると、起動済みの時刻を再度起動しうる。既知の制約)。(c) 検証: `@daily` などの別名は受け付けない(提案)。空白 1 つ区切りの 5 項目だけ(前後・連続の空白、改行は拒否)、512 文字以内(実装で決めた内容)。秒つきの 6 項目、別名、合う時刻が探索の範囲にない式(例 `5 * */16 * 5#2`)は 400 `invalid_request`(`schedule_cron` の `reason=format`。文字列でなければ `type`)。cronsim が許す英語名(`MON`・`JAN`)・`L`・`LW`・`#` は、そのまま許す。(d) 夏時間(実装で決めた内容): ライブラリ(cronsim)に従う。春の存在しない時刻は 1 回起動する。秋の 2 回ある時刻(例 America/New_York 2026-11-01 の `30 1 * * *`)では、cronsim が 2 回目の時間帯の起点に起点より前の瞬間を返すことがあり、そのままだと同じ時刻が判定ごとに繰り返し起動したため、起点以前の結果を捨てて補正した(回帰テストあり)。(e) `schedule_cron` の型は keyword(マッピングの最終は infra の前提作業)。ユーザーが回答した事項は CA-P-12 | 3.1、3.2、4.3、10、11 |
| CA-P-78 | (**実装で決めた内容**。ユーザー回答 2026-12-02(0001 の Q1・Q2。説明は任意、上限 1,000 文字、改行可、前後空白の除去、空は null。MCP・Search View は実装しない)を受けて、実装タスクで決めた細部。ユーザーの確定でも承認済みの案でもない)データソース設定の説明 `description`: (a) 項目は string または null で、省略は null(更新は全置換)。(b) Crawler の検証は、文字列または null(`type`)と孤立サロゲートなし(`format`)だけ。長さ・空白の除去・空の null 化は Admin API の責務で、Crawler は値をそのまま保存する。(c) マッピングは `text`・`index: false`。strict の `loreley-sources` への項目の追加は `init-indices.sh` の `extend_mapping` で、既存の環境は `opensearch-init` の再実行で反映する。(d) 保存値は、項目なし・null を null として読み、文字列以外は形式不正。(e) 登録・更新の「同じ内容」の判定に含める。クロール・削除の判断に使わず、開始通知・`settings_snapshot` に含めない | 3.1、3.2、7.4、12 |
| CA-P-79 | (**v0.7。案。ユーザー未確認**。connector-web CW-P-38)中断の問い合わせ関数の中身と、`ConnectorInterrupted` の確認点への変換: 関数は `crawl` に置き、所有と取り消しの確認(`LOCAL_CHECKS`)を呼んで例外なら真を返す(メンテナンスフラグは含めない。I/O なし)。`ConnectorInterrupted` は異常終了の処理(`_end_abnormally`)の 1 か所で確認点を呼び直し、取り消しなら `cancelled`、所有権の喪失なら `failed`(`lock_lost`)、どちらでもなければ `failed`(`internal_error`)。代わりの案(列挙の読み取り・取得・列挙の開始の各場所で確認点に変える)は connector-web 17.2 | 4.7 |
| CA-P-80 | (**v0.7。案。ユーザー未確認**。connector-web CW-P-42)警告コード `secret_urls_excluded`(項目 `count`)。列挙が `Completed` を返した時点で件数が 1 以上なら 1 件記録し、0 なら記録しない。URL は載せない | 3.3.1、4.5 |

### 13.4 未決(CA-U)

2026-11-16 のユーザー承認で、次の行は**案どおり承認**された(内容の先頭に「案どおり承認」と付けた。ID は付け替えず、行も残す)。対象は、decisions v0.3 の 4章『ユーザー判断待ち』の表の ID 列(CA-U-15・6・2・16・17・7・4・19)と、CM-U-4・CA-U-3(作業記録 0021 §2 の12件)の本書分: CA-U-2、CA-U-3、CA-U-4、CA-U-6、CA-U-7、CA-U-15、CA-U-16、CA-U-17、CA-U-19(選択肢 (a) 現状維持で承認。(b)(c) は採用しない)。これらの行の「決める場所」の列と、行に残る「確定扱いにしない」などの旧文は承認前の記述である。

ID 列にない未決は、2026-11-16 の承認の時点では、対応する CA-P(承認済み)があっても新たに解消せず、未決のままとした。その後、**ユーザーの回答(2026-11-16。作業記録 0025)で、CA-U-4 の残り・5・8・9・13 を解消し、CA-U-14 は Crawler 側(CM-U-9)を解消した**(下の表。内容に「解消(ユーザー回答 2026-11-16)」と書いた)。なお未決のままのものと残る論点は、表の下の「なお未決のまま」に一文ずつ書いた。承認の時点で、CA-U-1 は数値が仮値で実測が要る(承認は仮値の確定ではない)とし、CA-U-10 は、並行モデル(CM-P-13・14)は承認済みの案で、残る論点はスレッド安全性・ブロッキング I/O 中のハートビートの実機確認(CM-U-1、CFS-U-4)と、Web の `next()` の最大ブロック時間(CM-U-8)とし、CA-U-12 は Admin API の設計時に決めるとし、CA-U-18 は実機(実 OpenSearch・実 Indexer)でしか確認できないとした。新規の未決として足した CA-U-20(v0.4。8.1 の設定が先に失われた場合の復旧手段)は、ユーザー判断(2026-11-16)で解消した(下の表)。

**なお未決のまま(2026-11-16 の回答の後。残る論点を一文で)**: CA-U-1(件数・容量の値と、バッチ登録のタイムアウトと抽出に時間がかかる文書の関係は実測後。時間・回数の値は v0.6 で確定した(Scheduler の判定周期は未確認・現行値維持)。CFS-U-6 も同じ。CAPI-U-10 は crawler-api v0.6 で解消)。CA-U-10(スレッド安全性・ブロッキング I/O 中のハートビートの実機確認。CM-U-1・CFS-U-4)と CA-U-18(実 OpenSearch・実 Indexer でしか確認できない項目)。CA-U-12(Admin API・Admin View の設計時。CAPI-U-1・5・6、CAPI-U-3 の残り(`ratio_threshold` の入力単位・Admin 側の既定値。`schedule_interval_seconds` の下限・上限は cron 式に置き換わったので該当なし)、CA-U-4 の「利用者への表示」(PD 9.2 #8)を含む)。CM-U-6(module-structure v0.7 で一部解消。Scheduler の判定周期は未確認・現行値維持、件数・容量の上限は実測後。CA-U-1 と同じ)。CM-U-8、CI-U-5・7・8(Web 分)・9・10・11 と CW 系(Web Connector の詳細設計時)。CA-U-14 の運用部分(compose で Indexer の上限と `loreley-jobs` の索引名を渡す定義)と infra の前提作業(別タスク)。CI-U-3(上限値などの数値(仮値)は実測後。`error_count` の定義は決まった)。

**v0.7 での状態(2026-12-18)**: Web Connector の詳細設計(connector-web v0.4)とタスク `20261217_create_web_connector` のユーザー回答で、CI-U-5(`source_updated_at` は null。interface CI-K-13)と CI-U-11(列挙中の一時失敗。CA-K-23)を解消した。CM-U-8 は module-structure v0.8 で回答した(transport は `connectors/web/` の中。中断の問い合わせで `next()` の長時間ブロック中も反映する。CA-K-24)。CA-U-10 の Web 分(`next()` の最大ブロック時間)は、中断の問い合わせで反映の遅れを「1 要求の期限 + 1 秒」に抑える(connector-web 11.3)。ハートビートは専用スレッドのままなので、`next()` のブロックでリースは切れない(CM-P-13)。CA-U-10 自体の残る論点(実機確認)は変わらない。CW 系の残りは 13.8 と connector-web 17.3。本書の CA-U の行は変えていない。

| ID | 内容 | 決める場所 |
| --- | --- | --- |
| CA-U-1 | (承認は仮値の確定ではない)数値の正式値(リース、ハートビート、バッチ、チャンク、タイムアウト、ポーリング間隔・上限時間、リトライ、連続スキップ件数、列挙の上限)。実測後に決める(arch K39 に準拠)。実測項目に、Indexer README 9章の「20 MiB 級の HTML の抽出に約 40 秒」と、バッチ 20 件 × 40 秒 = 800 秒がバッチ登録のタイムアウトの仮値(300 秒)を超えうる関係を含める。**一部解消(v0.6。ユーザー承認 2026-12-05)**: 時間・回数の値(タイムアウト・ハートビート・ポーリング・走査の間隔・停止と起動の時間)は、値を変えず、実測と計算で通常時の余裕を確認して確定した(11章の「根拠(v0.6)」。確定ではないもの: 猶予 60 秒と共通のリトライは暫定維持(#70・#71)、Scheduler の判定周期は未確認・現行値維持)。**残る論点**: バッチ・チャンク・列挙などの件数・容量の値と、バッチ登録のタイムアウト(300 秒)と抽出に時間がかかる文書の関係(通常の文書 20 件のバッチは最大 618 ms で、20 MiB 級の HTML は測っていない) | 実装後の実測(残る論点) |
| CA-U-2 | 案どおり承認(2026-11-16)。「削除中」状態の置き場所の最終決定(案は `loreley-sources.status`。他の候補はロック文書、ジョブの状態。arch U-4、K29 の要件(4)) | ユーザー判断 |
| CA-U-3 | 案どおり承認(2026-11-16。運用者の手動手順。Crawler は読み取りのみ)。メンテナンスフラグの書き込み手段(運用者の手動手順か、Crawler の固定経路。arch U-24)。案は手動手順 | ユーザー判断(運用) |
| CA-U-4 | **解消(ユーザー回答 2026-11-16)**。案 CA-P-23 のうち記録先・ジョブ status への影響は、2026-11-16 に案どおり承認(承認時点では一部承認)。残りの `error_count` の定義は、ユーザー回答で、抽出失敗(`extract_failed`)の件数のまま(`skipped_count`・`oversize_count` とは別。保持は CA-U-5 に従う)とした。「利用者への表示」(PD 9.2 #8)は Admin API・Admin View の設計の領域で、CA-U-12 に委ねる。旧: 原本サイズ超過の記録先・項目・ジョブの status への影響・利用者への表示(PD 9.2 #8)と、`error_count` の定義。案は 6.5・7.7 | 解消(ユーザー回答)。表示は CA-U-12 |
| CA-U-5 | **解消(ユーザー回答 2026-11-16)**。ジョブ記録は MVP では自動で消さない(運用で手動整理し、自動の整理は後から追加する。3.5)。スキップ記録・原本サイズ超過記録は 6.4 の規則で消える(変更なし)。旧: ジョブ記録・原本サイズ超過記録の保持期間 | 解消(ユーザー回答) |
| CA-U-6 | 案どおり承認(2026-11-16)。`external_id` の衝突時の扱いの最終決定(案はジョブ `failed`。interface CI-U-2) | ユーザー判断 |
| CA-U-7 | 案どおり承認(2026-11-16。現行の案 `partially_succeeded`・削除は止めない。「削除を抑止する」選択肢は採用しない)。`invalid_external_id` の文書の記録方法とジョブの status への影響の最終決定(interface CI-U-4)。あわせて、選択肢として「`invalid_id_count` が 1 件でもあれば削除を抑止する(終了通知を `failed` にするなど)」を挙げる。PD・Indexer にない新規の挙動で、1 件の不正な識別子でそのソースの期限削除が止まり続ける副作用がある(導出)。一方、規則や Connector の変更で以前有効だった文書が不正になると、期限削除の対象になるリスクが残る(7.7)。現行の案(`partially_succeeded`、削除は止めない)は維持し、確定扱いにしない(承認前の記述。2026-11-16 に案どおり承認)。**解消(ユーザー回答 2026-11-16)**: 識別子エラーは現状どおり警告のみ(`partially_succeeded`・削除は止めない)を受け入れる。管理者が `ttl` の経過前に `invalid_id_count` の警告に気づく運用とする(7.7) | 解消(ユーザー回答) |
| CA-U-8 | **解消(ユーザー回答 2026-11-16)**。定期起動の周期は cron 式に置き換えた(CA-P-12。3.2、4.3)。止まっていた間の分は再開後も起動しない(ユーザー回答)。細部は提案(CA-P-77。ユーザー未確認)。旧: 定期起動の周期形式(案は間隔(秒)。cron 式にするか) | 解消(ユーザー回答) |
| CA-U-9 | **解消(ユーザー回答 2026-11-16)**。テストベクタは Crawler 側だけに置く(Indexer 側のテストには置かず、`apps/indexer` は変更しない)。実 Indexer との `document_id` の一致は、別タスクの結合テストで確認する。共有ライブラリは作らない(CM-P-6)。実行時の照合は案(CA-P-27)のまま(7.11)。旧: `document_id` の二重実装対策のうち、共有テストベクタ・共有ライブラリの採否と、Indexer 側のテストにベクタを置くか(interface CI-U-1 の残り) | 解消(ユーザー回答。module-structure CM-P-6・CM-U-3) |
| CA-U-10 | Connector の呼び出し・Indexer の同期呼び出しと、ハートビートの並行モデル(スレッド・非同期など。interface CI-U-9) | module-structure(回答案: CM-P-13・CM-P-14) |
| CA-U-11 | 解消(CA-K-21 で確定)。`loreley-jobs`・`loreley-sources` の索引・マッピングの作成担当は `opensearch-init`(I-6)。マッピングの個々の定義(CA-P-49)と `dynamic` の設定は案のまま、実装時に決める | (解消済み。番号は残す) |
| CA-U-12 | Admin API の設計の不在。crawler-api は Admin API の設計より先に契約を定義するため、Admin API の設計時に再確認する(リース切れの `failed` 表示の判定方法、ジョブ・設定の読み取りを含む)。CA-U-4 の「利用者への表示」(PD 9.2 #8。原本サイズ超過・`error_count` の表示)もここで扱う | Admin API 設計時 |
| CA-U-13 | **解消(ユーザー回答 2026-11-16)**。回復時に確認結果の区分は書かない(案どおり。CA-P-9。5.8)。旧: ポーリング中の Crawler の停止と回復で `failed` になったジョブに、確認結果の区分を書くか(案は書かない。arch 9.11) | 解消(ユーザー回答) |
| CA-U-14 | **Crawler 側は解消(ユーザー回答 2026-11-16。CM-U-9)**: 未設定の Indexer の上限は、警告を出して、その項目の検査を省略する(環境変数名は `LORELEY_CRAWLER_INDEXER_<Indexer の設定名>` のまま)。**残る(運用部分。別タスク)**: compose で Indexer の上限と `loreley-jobs` の索引名を両者に同じ値で渡す定義。以下は元の記述: Crawler の仮値が Indexer の設定上限(バッチ・`last-seen` の件数、サイズ)以下であることを確認する手段(Indexer の上限は設定で、API から取得できない)。案は compose の環境変数で両者をそろえる運用に加え、Indexer の設定名に対応する上限の値を compose で Crawler にも渡し、Crawler が読んで、仮値が超えていれば起動を失敗させる(fail fast。CA-P-55。10章。名前と未設定のときの扱いは module-structure の CM-U-9。解消)。選択肢として、Indexer に上限を返す API を追加する案があるが、Indexer の変更を伴うので採らず、記録するだけにする(確定扱いにしない)。対象に、終了通知の ID 一覧の合算件数の上限(`SKIP_OVERSIZE_ID_LIMIT`。超えると削除が `validation_failed` になる)と、`loreley-jobs` の索引名(Indexer・`opensearch-init`・Crawler の 3 者に同じ値を渡す。10章)を含める。バッチ登録のタイムアウトと Indexer の抽出時間の関係(CA-U-1)も実測項目 | 運用部分は運用・インフラ設計(別タスク) |
| CA-U-15 | 案(CAPI-P-15)どおり承認(2026-11-16)。`source_id` の文字種の制限(URL のパスに使われる)。案は crawler-api の CAPI-P-15(半角英数字で始まり、半角英数字・`.`・`_`・`-` だけ)。最終決定は CAPI-U-4(解消。ユーザー回答 2026-11-16) | ユーザー判断(crawler-api。解消済み) |
| CA-U-16 | 案(CA-P-20)どおり承認(2026-11-16)。連続スキップの打ち切りを取得段階にも広げること(api 3.5・SD v0.8 3.1 にない本書の独自の拡張。案は CA-P-20)の是非 | ユーザー判断 |
| CA-U-17 | 案どおり承認(2026-11-16。実装での範囲の結論は CA-P-65)。ソース削除ジョブの実行中にメンテナンスフラグが立ったときの扱い。案は、8.1 の順 1・2・4(Indexer API のソース削除 1・2・3)の送信の前にフラグを確認し、立っていれば後続を止めて `failed`(`maintenance`)にする(ロックは終了処理まで保持し、再実行で復旧)。あわせて、Indexer arch 11章の開始前チェックの一覧に `source_delete` ジョブが含まれないことを確認事項とする | ユーザー判断(運用) |
| CA-U-18 | (承認で解消しない。実機でしか確認できない)OpenSearch の実機での `create`・`if_seq_no` の挙動(ロックの原子性)と、Crawler が書いたロック文書を Indexer が実機で読めることの確認(13.1 の「確認していないこと」。module-structure の CM-U-1 と関係)。あわせて、OpenSearch 3.9.0 の実機で、Repository の全件走査(PIT + `search_after`。一意なタイブレークは keyword 項目(`document_id`)を第一候補とし、`_shard_doc` が 3.9.0 で使えるかも確認する)、既存の索引への項目の追加(put mapping。`dynamic: false` で足りるか。3.1)、条件指定の削除、ID のバルク削除の部分失敗の応答、走査の前の refresh が、10,000 件を超える記録で期待どおりに動くことの確認(3.1、8.1。CA-P-53・54)。Indexer の削除対象の取得は PIT を使わない(arch K47)ので、PIT の実機の結果は Indexer 側にない | 実装時の実機確認 |
| CA-U-19 | 案 (a) 現状維持(警告 CA-P-52 で気づく)で承認(2026-11-16)。(b)(c) は採用しない。0 件列挙のときの削除の保留(共有のマウント外れなどで空に見えるソースの保護)。選択肢: (a) 現状維持。PD v0.19 5.2 のとおり 0 件を異常とせず、削除は Indexer の判断に任せ、運用手順(FS 3.4)と警告(CA-P-52。7.7)で気づけるようにする(推奨。案)。(b) 前回 1 件以上・今回 0 件のとき、`force_delete=true` でなければ、終了通知を `failed` にして削除させない(ジョブも `failed`)。PD 5.2「0 件列挙は異常としない」と食い違いうる(PD v0.19 8.2 の強制削除で空にする手順は満たすが、ファイルを全部消して `ttl` の経過を待つ運用ができなくなる。PD との不整合になりうるので、PD 側の確認が要る)。(c) Connector 固有の目印(FS のルート直下の目印ファイルなど)で、マウントされた共有かを確かめる。Web には効かず、設定・運用の手間が増える。確定扱いにしない(承認前の記述。(a) で承認、(b)(c) は採用しない) | ユーザー判断(承認前の記述) |
| CA-U-20 | ソース削除の途中で設定だけが失われ(受付の後・順 0 の前に設定が消える競合、または手作業での削除)、Indexer 側に文書・削除記録が残った場合の復旧手段(v0.4 で新設)。受付は設定がなければ `source_delete` も拒否する(4.3 の手順 1・8.3)ので再実行できない。実装は、競合で設定が消えた場合でも冪等な順 1〜4 を進めてジョブを成功させる(8.1。CA-P-66)が、設定なしで Indexer 側のデータだけを消す起動経路は置いていない。**解消(ユーザー判断 2026-11-16「滅多に起こらないので、シンプルな形がいい」)**: 専用の復旧経路は置かず、実装の現状のままとする。起きたときは運用で対処する(同じ `source_id` で設定を登録し直してソース削除ジョブを起動するか、Indexer 側のデータを手で削除する。前者は受付の条件からの導出で、実機では未確認) | 解消(ユーザー判断) |

### 13.5 既存設計との不整合(I-n)

I-1〜I-6 は Crawler 設計全体の既存設計との不整合で、定義は本節に置く(interface 11.5 は本節を参照する)。I-7・I-8 は本書で見つけた分。I-10・I-11 は interface の項目で、13.8 の横断一覧から参照する。Indexer 設計書(v0.10)は書き換えない。

| ID | 内容 | Crawler 設計での扱い |
| --- | --- | --- |
| I-1 | ソース削除でのロック文書の削除タイミング。SD v0.8 1.2・4.6(案)は、ソース削除ジョブが自分のロックを手順の途中で先に削除するとするが、Indexer の arch K29(確定)と api 4.6〜4.8 は、ロックを最後まで保持して最後に削除するとする | K29 に従う(8章)。SD は廃止予定で修正しない |
| I-2 | 突合ジョブ。SD v0.8 3.6・14.2 は定義するが、PD v0.19 は MVP から削除し(ユーザー確定)、Indexer API にもエンドポイントがない | Crawler 設計に含めない(4.1) |
| I-3 | `loreley-texts` の位置づけ。SD v0.8 1.3・3.2 と `loreley-texts-v0.5` は文書の正とするが、PD v0.19 4.2・4.8 と Indexer の arch K18 は、検索インデックスを唯一の正本とする | Crawler は `loreley-texts` に依存しない(2.3) |
| I-4 | SD v0.8 14.4 のクロール起動の指定に `rewrite_mode` の記載がない。Indexer は開始通知の任意項目として確定している(arch K26・K41) | 本書で起動の指定に追加する(4.4)。crawler-api の起動パラメータにも反映する |
| I-5 | Indexer が設計書の定義なしに仮に置いた事項: ロック文書の形式、メンテナンスフラグの形式、索引名、失敗種別名(`oversize` など)、削除結果の理由コード名(api の API-U-23・API-U-24、arch U-34) | ロック文書・メンテナンスフラグの形式は、Crawler 設計として採用する(5.1、7.9)。食い違いはなく、Indexer の修正課題はない。索引名は仮名のまま。`oversize` は Crawler の分類名にも採用する(interface CI-P-11)。Crawler 側は承認済みの案(2026-11-16)。Indexer 設計書側の記述は案のまま |
| I-6 | 解消(v0.2。CA-K-21)。v0.1 では、`loreley-jobs`・`loreley-sources` の索引・マッピングを作る担当が未定だった。Indexer は作らない。現行の `jobs.json` は Indexer が読む 4 項目だけの仮定義で、`loreley-sources` の索引は作成物にない(13.1) | 既存の `opensearch-init` が `loreley-sources` を追加し `loreley-jobs` を拡張して作成・管理する(確定。ユーザー回答 2026-11-13)。マッピングの追加は実装タスクの前提作業(3.1) |
| I-7 | Indexer の `apps/indexer/README.md` 6章が、設計書 v0.9 を参照したまま、v0.10 で確定した事項を「未決」「決めていない」と書く(API-U-13 の部分結果、`DELETE` の `lock` の運び方。13.1) | Crawler の実装は api v0.10 に従う。README の更新は Indexer 側の課題(本書では書き換えない) |
| I-8 | PD v0.19(4.2、4.1 付近)は、取得できない文書(権限エラーなど)や登録に失敗した文書を「数回リトライし、それでも失敗したらその文書だけスキップ」と書くが、本設計は `fetch_permission_denied`(`retry=permanent`)を、再試行しても直らないためリトライせず即時にスキップとしている | 本設計の案を維持する(6.2。PD の趣旨である「その文書だけスキップ」は満たす)。FS の 6.3・CFS-K-6 は FS 文書で整合させる |

I-9 は使わない(欠番。再利用しない)。

### 13.6 interface からの申し送りへの対応

| interface の項目 | 本書での対応 |
| --- | --- |
| CI-U-1 二重実装対策 | 実行時の照合は案(7.11。CA-P-27)。テストベクタは Crawler 側だけ、実 Indexer との一致は結合テストで確認する(ユーザー回答 2026-11-16。CA-U-9 を解消) |
| CI-U-2 `external_id` の衝突 | 案: ジョブ `failed`(4.6、CA-P-24)。最終決定は CA-U-6 |
| CI-U-3 原本サイズ超過 | 案: 6.5(方式・記録先・影響・ID 一覧への載せ方。CA-P-23)。CA-U-4 は解消(ユーザー回答 2026-11-16。`error_count` の定義が決まった)。上限値などの数値(仮値)は実測後 |
| CI-U-4 `invalid_external_id` の記録 | 案: 7.7(CA-P-25)。CA-U-7 は解消(ユーザー回答 2026-11-16。警告のみを受け入れた) |
| CI-U-6 事前確認の要否 | 事前確認の操作は置かない(4.5 の手順 8。CA-P-15)。ユーザー回答 2026-11-16 で、置かない(`check_source()` は追加しない)ことを承認し、CI-U-6 を解消 |
| CI-U-9 並行モデル | CA-U-10(module-structure。回答案: CM-P-13・CM-P-14) |
| CI-U-10 ID 集合の保持量 | 案: 7.7(CA-P-26) |
| `connector_internal_error`(取得時)の連続の打ち切り | 6.3(CA-P-20) |
| リトライ・スキップと interface 6章の属性の整合 | 6.2(`retry` の属性に従う。CA-P-19) |
| (v0.7)CI-U-11 列挙中の一時失敗 | 解消。6.1 の例外(CA-K-23)。6.2 の列挙の `Failed` をリトライしない方針は変えない |
| (v0.7)interface 3.2 の `interrupt`・`ConnectorInterrupted` | 4.5 の手順 8、4.6、4.7(CA-K-24、CA-P-79)、6.2、6.3 |
| (v0.7)interface 3.3 の 8 の `Completed` の件数 | 3.3.1、4.5 の手順 10(CA-K-25、CA-P-80) |
| (v0.7)interface 4章の `source_updated_at` の null | 本書の手順は変えない(送信の形は interface 4章と module-structure。Indexer を先に更新する) |

### 13.7 他文書への依頼

初版の依頼のうち、反映・回答済みのものは「反映済み」とする。v0.2 で新たに生じた依頼は、この節の末尾にまとめる。

- connector-file-system: 反映済み。`create` でルートの存在確認を行う(FS 3.2)、`size_hint` は返さない(FS 5.5)、マウント外れは errno で分類する(FS 3.3、7.2)。FS からの修正要望は、本書の 3.3.1・4.8(`failure_detail`。衝突は後に検出された 1 件と `document_id` を載せる。CA-P-45。FS 8.4・11.6 にも反映済み)、9章(FS 3.3 への参照)、13.8(`CFS-U`、I-30)に反映した。
- crawler-api: 反映済み(crawler-api 5.6 に対応表がある)。受付の拒否条件、`force_delete`・`rewrite_mode` の手動のみ、ロック解放の対象、`source_delete` が `status=deleting` を受け付けること、設定の削除とソース削除ジョブ起動の関係、設定レコードの `status` を登録・更新で変更しないこと。crawler-api から本書への修正要望(5.3 の書き手、4.7 の取り消しの伝達、3.3 の `record_type`、2.2・2.3 の `loreley-sources` の経路、5.1・5.4 の `acquired_at` と `queued` のロック、3.2・4.5 の `connector_config` の確定時点、`source_id` の文字種の案 CAPI-P-15、横断一覧)は、本書に反映した(CA-P-43〜47、CA-U-15、13.8)。
- connector-web: 本書への修正要望(I-43 の `warnings` の表示用の値、横断一覧)は、本書に反映した(7.7、13.8)。I-40(列挙中の一時失敗の扱い。interface の CI-U-11)は、6.2 の列挙のリトライしない方針にも関わる、Web の詳細設計の前の判断事項で、本書は変更していない(13.8 に掲載)。
- crawler-module-structure: 反映済み(module-structure 側。7.6 に回答がある)。ハートビートの並行モデル(CA-U-10)は専用スレッドと専用の Store 層のクライアント(CM-P-13・CM-P-14)、受付処理の共通化(CA-P-43)は `jobs` の受付を `api` と `scheduler` が呼ぶ(CM-P-5)、API と Job Runner が同一プロセスであること(取り消しのフラグ。CA-P-44)は CM-P-15、共通処理・Indexer クライアント・Repository(`create`・条件付き削除)の配置は CM-P-6・CM-P-11・CM-P-10、`document_id` の二重実装対策(CA-U-9)は CM-P-6 と CM-U-3。本書への修正要望(7.5 の ID 集合の保持主体、11章の仮値の行)は反映済み。13.8 に CM-U を追記した。
- interface への修正要望: 反映済み(interface 側で反映を確認済み)。11.5 は本書 13.5 を参照する形に差し替えられている。FS・Web からの要望も、6.1(説明文の緩和。CI-P-17)、9章の結論、3.3 の 2(I-41)、10章 #8(I-42)に反映されている。Web からの I-40 は、interface の新規の未決 CI-U-11 として記録されている(列挙中の一時失敗の扱い。本書 6.2 の方針にも関わる。13.8)。interface 自体は本書では変更していない。

**v0.2 での依頼と反映状況**(本書は他文書を直さない。「v0.2 で反映済み」は、各文書の v0.2 の改訂要約・本文で確認したもの):

- crawler-api: **v0.2 で反映済み**(`connector_config` の確定時点、設定の削除の解釈 CAPI-K-8、CAPI-U-1 の一部の解消、`settings_source_updated_at` への名称の追従)。残る依頼なし。
- crawler-module-structure: **v0.2 で反映済み**(`jobs` の設定の 1 回読み・`connector_config` の置き場 CM-P-22(手順 6 は `running` への遷移 -> 1 回読み -> `settings_snapshot` と `settings_source_updated_at` の追記)、Repository の全件走査・バルク削除・条件指定の削除 CM-P-24、起動時の整合性検査 CM-P-25、前提作業(put mapping か作り直し)、CM-U-6・CM-U-7・CM-U-9)。全件走査を `record_type` ごとに 1 回ずつ行う方針(3.1)も反映済み。残る依頼なし。
- connector-file-system: **v0.2 で反映済み**(3.4。CFS-P-23・24、CFS-U-7)。残る依頼なし。CA-U-19 の (b) は、本書で「終了通知を `failed` にして削除させない(ジョブも `failed`)」ことを明記し、FS 3.4.3 の (b) と同じ。
- connector-interface: **v0.2 で反映済み**(8章の `connector_config` の確定時点を手順 6 の 1 回読みに合わせた。7章に起動時検査(CA-P-55)、11.6 に識別子エラーと削除判定への参照を追記)。残る依頼なし。
- connector-web: **v0.2 で反映済み**(CA-U-19 を CW-U-9 の検討対象に追加、識別子エラーが削除判定に与える影響(CA-U-7)の参照、URL 正規化規則は安定させることが望ましいという導出の追記)。残る依頼なし。
- crawler-design-decisions: **v0.1 で反映済み**(CA-K-21・22、CA-P-51〜55、CA-U-19、手順 6 の順序、`settings_source_updated_at`、起動時検査の書き方、前提作業(put mapping か作り直し))。全件走査を `record_type` ごとに 1 回ずつ行う方針(3.1)も反映済み。残る依頼なし。

**v0.4 での他文書(2026-11-16)**: 本書の参照先は新版に更新した(crawler-api v0.4、module-structure v0.5、decisions v0.4、connector-file-system v0.3、connector-interface v0.3、connector-web v0.3。connector-web v0.3 も承認の反映と参照先の更新だけ)。実装で決めた内容のうち他文書に属するもの(Admin API の応答・検証、モジュール構成の公開型・ファサード・機械検査、FS の照合方式など)は、それぞれの新版が反映する。本書が前提にする crawler-api 側の点: 更新(PUT)で `api` が保存済みの設定を読むこと、ロックが指すジョブの `status` が読めないときの 409 `lock_in_use`、`running` への取り消しが 409 `job_already_finished` になりうること(4.7)、設定が形式不正のときの登録・更新の応答、リクエスト本文の上限 10 MiB(仮値。CAPI-P-29)、64 ビット範囲を超える整数(3.2。検証しない。CAPI-P-28 (b)。CAPI-U-11 を解消)。

**v0.6 での他文書(2026-12-05)**: 本書の参照先の crawler-api は v0.6 に更新した(CAPI-U-10 の解消。値の根拠と、受付の期限は別 Issue #70)。本書は他文書を直さない。他文書への追従が要る点: (a) crawler-module-structure の CM-U-6(「仮値のまま、実測は未決」)は、時間・回数の値が v0.6 で確定したこと(11章)に合わせて、**module-structure v0.7 で「一部解消」に更新した**(時間・回数の値は確定。Scheduler の判定周期(未確認・現行値維持)と件数・容量の上限は仮値のまま)。README の「仮値」の記述は同じ PR で更新する。(b) Indexer 側の根拠(OpenSearch のタイムアウト・再試行・`delete_by_query`・削除ワーカー・停止猶予)は、Indexer 設計書の改訂(同タスク)が扱う。(c) Admin API 側の根拠(猶予 60 秒・同時実行・ヘルスの 4 秒)は、Admin API 設計書の改訂(同タスク)が扱う。

**v0.7 での他文書(2026-12-18)**: connector-web v0.4 の 16章の一覧に従い、同じタスクで interface v0.4、connector-file-system v0.4、module-structure v0.8、decisions v0.6、crawler-api v0.7 を改訂した(本書の参照先も更新した)。本書が前提にする点: (a) interface 3.2 の `interrupt`・`ConnectorInterrupted` と 3.3 の 8 の `Completed` の件数(interface v0.4)。(b) `ConnectorInterrupted` を通す変換と、`crawl` の 1 か所での確認点への変換の置き場所(module-structure v0.8 の 4.5・4.7・4.10)。(c) Connector の補助スレッドが R9 の外にあること(module-structure v0.8 の 2.2・R9)。Indexer 側(`source_updated_at` の null の受け入れ、文字コードの回帰テスト)と Admin API・Admin View 側(`connector_type` の `web`、警告コードの表示)は、それぞれの設計書の改訂(同タスクの別の手順)が扱う。改訂後の版: indexer-api v0.11、indexer-architecture v0.12、search-index v0.11、admin-api v0.7、ui-admin-functions v0.5、ui-admin-frontend-architecture v0.8、ui-admin-frontend-module-structure v0.10、PD v0.23(存在を確認。内容の突き合わせは D5)。本書は他文書を直さない。

### 13.8 課題の横断一覧

Crawler 設計書全体の課題(未決と既存設計との不整合)を、ID・一行要約・参照先だけで示す(確定。CA-K-20)。本文の再掲はしない。この版は、本書(architecture)、interface、crawler-api(`CAPI-U`)、connector-file-system(`CFS-U`)、connector-web(`CW-U`)、crawler-module-structure(`CM-U`)と、I-1〜I-8、I-10、I-11、I-20、I-30、I-40〜I-44 を載せる(module-structure の I-50・I-51 は欠番で、載せない)。CA-U-11・I-6・CM-U-7 は解消済みの行として残す(CA-K-21)。CAPI-U-9・CM-U-5 も、v0.3 で解消済みの行にした(ヘルスチェック用の API を置くことの確定)。v0.4 では、2026-11-16 の承認で案どおりになった行に「案どおり承認」と付けた(ID は付け替えない。承認の対象は decisions v0.3 の 4章の表の ID 列と、CM-U-4・CA-U-3。出典は作業記録 0021 §2)。付いていない行は未決のまま。2026-11-16 のユーザーの回答(作業記録 0025)で解消した行は「解消」と付けた(CA-U-4・5・7・8・9・13、CA-U-14 の Crawler 側、CI-U-1・4・6、CAPI-U-2・4・7・8、CM-U-3・9。CAPI-U-3 は schedule の範囲のみ該当なし、CI-U-3 は `error_count` の定義のみ決まった)。crawler-api v0.4 の新設の CAPI-U-11・12 と、本書 v0.4 の新設の CA-U-20 を載せた。実装で決めた項目(CM-U-2、CFS-U-4 の一部)と採用値のある項目(CM-U-6)、仮置きのある項目(CM-U-9)は、行に注記した。v0.7 では、connector-web v0.4(18.4・18.5)に合わせて、CW-U-1〜20 の行に状態を付け、CW-U-21〜30、I-45〜I-49、interface v0.4 の I-12 を加えた。CI-U-5・CI-U-11・I-40・I-44・CM-U-8 は解消・対処済みにした(タスク `20261217_create_web_connector` のユーザー回答。13.4 の v0.7 の段落)。CW 系の状態の正本は connector-web 18.4・18.5 で、本表は一行要約だけを載せる。

| ID | 一行要約 | 参照先 |
| --- | --- | --- |
| CA-U-1 | 数値(リース、バッチ、タイムアウト、ポーリングなど)の正式値。**一部解消(v0.6)**: 時間・回数の値は確定(ただし猶予 60 秒と共通のリトライは暫定維持。#70・#71。Scheduler の判定周期は未確認・現行値維持)。件数・容量の値は未決 | architecture 13.4、11章 |
| CA-U-2 | 「削除中」状態の置き場所の最終決定(案どおり承認 2026-11-16) | architecture 13.4、8章 |
| CA-U-3 | メンテナンスフラグの書き込み手段(案どおり承認 2026-11-16) | architecture 13.4、7.9 |
| CA-U-4 | 原本サイズ超過の記録先・影響・表示と `error_count` の定義。**解消**(記録先・影響は案どおり承認 2026-11-16。`error_count` の定義はユーザー回答 2026-11-16: 抽出失敗の件数のまま。「利用者への表示」は CA-U-12 に委ねる) | architecture 13.4、6.5、7.7 |
| CA-U-5 | ジョブ記録などの保持期間。**解消**(ユーザー回答 2026-11-16。ジョブ記録は MVP では自動で消さない。運用で手動整理) | architecture 13.4、3.5 |
| CA-U-6 | `external_id` 衝突時の扱い(案どおり承認 2026-11-16) | architecture 13.4、4.6 |
| CA-U-7 | `invalid_external_id` の記録方法と影響(削除の抑止の選択肢を含む)。**解消**(案どおり承認 2026-11-16。抑止は採用しない。警告のみを受け入れる。ユーザー回答 2026-11-16) | architecture 13.4、7.7 |
| CA-U-8 | 定期起動の周期形式。**解消**(ユーザー回答 2026-11-16。CA-P-12。細部は提案 CA-P-77) | architecture 13.4、4.3 |
| CA-U-9 | `document_id` の二重実装対策(共有ベクタ・ライブラリ)。**解消**(ユーザー回答 2026-11-16。テストベクタは Crawler 側だけ。実 Indexer との一致は結合テストで確認) | architecture 13.4、7.11 |
| CA-U-10 | ハートビートと Connector・同期呼び出しの並行モデル | architecture 13.4、5.3(回答案: module-structure CM-P-13・CM-P-14) |
| CA-U-11 | 解消(CA-K-21 で確定)。`loreley-jobs`・`loreley-sources` の索引・マッピングの作成担当は `opensearch-init` | architecture 13.4、3.1 |
| CA-U-12 | Admin API 設計の不在(契約の先行定義)。CA-U-4 の「利用者への表示」(PD 9.2 #8)を含む | architecture 13.4、5.4 |
| CA-U-13 | ポーリング中の停止の回復時に確認結果の区分を書くか。**解消**(ユーザー回答 2026-11-16。書かない) | architecture 13.4、5.8、7.6 |
| CA-U-14 | Crawler の仮値と Indexer の上限設定の整合の確認手段(起動時の検査の案を含む)。Crawler 側は解消(ユーザー回答 2026-11-16。CM-U-9: 未設定は警告して検査を省略)。compose で上限を渡す定義は運用部分として別タスクに残る | architecture 13.4、7.3、10章 |
| CA-U-15 | `source_id` の文字種の制限(案どおり承認 2026-11-16) | architecture 13.4、7.10、crawler-api 3.2(CAPI-P-15、CAPI-U-4) |
| CA-U-16 | 連続スキップの打ち切りを取得段階にも広げること(独自の拡張)の是非(案どおり承認 2026-11-16) | architecture 13.4、6.3 |
| CA-U-17 | ソース削除ジョブの実行中にメンテナンスフラグが立ったときの扱い(案どおり承認 2026-11-16) | architecture 13.4、7.9、8章 |
| CA-U-18 | OpenSearch 実機での `create`・`if_seq_no`、ロック文書の読み取り、全件走査・条件指定の削除などの確認(承認で解消しない) | architecture 13.4、13.1、3.1(CM-U-1 と関係) |
| CA-U-19 | 0 件列挙のときの削除の保留(共有のマウント外れなどの保護。PD 5.2 との関係)(案 (a) 現状維持で承認 2026-11-16。(b)(c) は採用しない) | architecture 13.4、7.7 |
| CA-U-20 | ソース削除の途中で設定だけが失われ、Indexer 側にデータが残った場合の復旧手段(v0.4 で新設)。**解消**(2026-11-16。専用の経路を置かず運用で対処) | architecture 13.4、8.1 |
| CI-U-1 | `document_id` の二重実装対策の最終採否。**解消**(ユーザー回答 2026-11-16。CA-U-9 と同じ) | interface 11.4、architecture 13.6 |
| CI-U-2 | `external_id` 衝突の扱い(案どおり承認 2026-11-16) | interface 11.4、architecture 13.6 |
| CI-U-3 | 原本サイズ超過の方式・記録先・影響(決める側の CA-U-4 は解消。`error_count` の定義は決まった(ユーザー回答 2026-11-16)。ID 列にないため本行は解消せず、残る論点は上限値などの数値(仮値。実測後)。「利用者への表示」(PD 9.2 #8)は CA-U-12) | interface 11.4、architecture 13.6 |
| CI-U-4 | `invalid_external_id` の記録方法。**解消**(決める側の CA-U-7 は案どおり承認 2026-11-16。残るリスク(architecture 7.7)は、ユーザー回答 2026-11-16 で警告のみを受け入れた) | interface 11.4、architecture 13.6 |
| CI-U-5 | `source_updated_at` が取れないときの値。**解消(v0.7)**: null を許し、取れないときは null(interface CI-K-13。connector-web CW-K-14)。FS は従来どおり mtime | interface 11.4(FS・Web 文書で対応) |
| CI-U-6 | 事前確認の要否。**解消**(ユーザー回答 2026-11-16。置かない。`check_source()` は追加しない) | interface 11.4、architecture 13.6 |
| CI-U-7 | 認証情報の参照名の解決 | interface 11.4(Web 文書で対応) |
| CI-U-8 | `title`・`path` の欠落・長さ | interface 11.4(各 Connector 文書で対応) |
| CI-U-9 | Connector 呼び出しとリース更新の並行モデル | interface 11.4、architecture CA-U-10(回答案: module-structure CM-P-13・CM-P-14) |
| CI-U-10 | 共通処理の ID 集合の保持量 | interface 11.4、architecture 13.6 |
| CI-U-11 | 列挙中の一時失敗の扱い(I-40 の interface 側)。**解消(v0.7)**: 列挙中の HTTP 取得に限り Connector 内で上限つきのリトライ(CA-K-23、interface CI-K-11) | interface 11.4、architecture 6.1・6.2、connector-web 7.5 |
| I-1 | ソース削除でのロック文書の削除タイミング(SD と Indexer K29) | architecture 13.5 |
| I-2 | 突合ジョブ(SD にあり、PD で削除) | architecture 13.5 |
| I-3 | `loreley-texts` の位置づけ(SD と PD・Indexer K18) | architecture 13.5 |
| I-4 | 起動の指定に `rewrite_mode` がない(SD 14.4) | architecture 13.5 |
| I-5 | Indexer が仮に置いた形式・名前(ロック文書、フラグ、索引名、失敗種別名) | architecture 13.5 |
| I-6 | 解消(CA-K-21)。`loreley-jobs`・`loreley-sources` の索引・マッピングの作成担当 | architecture 13.5 |
| I-7 | Indexer README 6章の記述が古い(v0.10 で確定した事項を未決と記載) | architecture 13.5 |
| I-8 | PD が権限エラーも数回リトライと読めるのに対し、本設計は `permanent` をリトライしない(本設計の案を維持) | architecture 13.5、6.2 |
| I-10 | `\` の置換と NFC/NFD による `document_id` の衝突 | interface 11.5 |
| I-11 | 原本サイズ超過の Crawler 側の拒否に関する記述の食い違い(PD・K65 と api 4.9) | interface 11.5 |
| I-12 | (v0.7 で掲載)Web の正規化がクエリの `\` を残すと、共通処理の規則 2 が `external_id` の `\` を `/` に置き換えるため、`external_id` と `url` が食い違い、衝突しうる。**解消**(U3 の回答 1。2026-12-18。作業記録 0019): Web の正規化が、最初の `?`・`#` より前の `\` を `/` に置き換え、クエリの `\` を `%5C` に符号化する(フラグメントは除く。connector-web CW-K-28)。interface の規則 2 は変えていない | interface 11.5、connector-web 5.2・17.1 |
| CAPI-U-1 | Admin API 設計の不在(契約の先行定義)。メンテナンス中の応答(409 / 503)を含む。「設定の削除」の解釈の確認は解消(CA-K-22)。Crawler が 409 を返す案は承認 2026-11-16(Admin API 設計の不在は未決のまま) | crawler-api 5.4、architecture CA-U-12 |
| CAPI-U-2 | データソース設定の取得・一覧の経路。**解消**(ユーザー回答 2026-11-16。Admin API が `loreley-sources` を直接読む。CA-P-46 の案どおり。Crawler に読み取り API は足さない) | crawler-api 5.4、architecture 2.1(CA-P-46) |
| CAPI-U-3 | 設定項目の必須・既定値・範囲、`ratio_threshold` の入力単位、更新の全置換(必須・既定値なし・全置換の案は承認 2026-11-16)。`schedule_interval_seconds` の下限・上限は、cron 式に置き換わったので該当なし(ユーザー回答 2026-11-16)。残りは Admin API・Admin View の設計時(`ratio_threshold` の入力単位、Admin 側の既定値) | crawler-api 5.4 |
| CAPI-U-4 | `source_id` の文字種の最終決定と、表示名の要否。**解消**(文字種の案は承認 2026-11-16。表示名の項目は持たせない。ユーザー回答 2026-11-16。管理画面は `source_id` を表示) | crawler-api 5.4、architecture CA-U-15 |
| CAPI-U-5 | 重複起動(`lock_held`)の扱いと、無視された指定・リース切れの警告の通知 | crawler-api 5.4 |
| CAPI-U-6 | 終了通知送信後の取り消しが削除を止めないことの Admin View での示し方 | crawler-api 5.4 |
| CAPI-U-7 | ロック解放の細部(`queued` のロック、受付途中のロックの保護、`owner` が自分以外のロック)。**解消**(ユーザー回答 2026-11-16。現状の実装を承認: `acquired_at` が直近 60 秒(仮値)以内のロックは解放しない。受付と解放の直列化はしない) | crawler-api 5.4、architecture 5.4(CA-P-47) |
| CAPI-U-8 | `connector_type` を登録後に変更できないことの是非と、`external_id` に影響する設定の変更の扱い。**解消**(変更不可の案は承認 2026-11-16。影響する設定を変えたときは、移行処理・警告なし。ユーザー回答 2026-11-16。FS 2.4 のとおり) | crawler-api 5.4 |
| CAPI-U-9 | 解消(ユーザー回答 2026-11-13)。Crawler にヘルスチェック用の API を置く(CAPI-K-9)。`GET /healthz` というパス・メソッド、応答の形、動作は案(CAPI-P-19) | crawler-api 5.4、4.7 |
| CAPI-U-10 | Admin API から Crawler への HTTP タイムアウトなど数値の正式値。**解消(crawler-api v0.6。値は変えない。接続 3 秒は確定、応答 60 秒は暫定維持。受付の期限は別 Issue #70)** | crawler-api 5.4 |
| CAPI-U-11 | `ttl`・`min_delete_count`(旧: `schedule_interval_seconds` を含む。cron 式への置き換えで対象外)が int64 の範囲外のときの扱い(v0.4 で新設)。**解消**(2026-11-16。範囲外になるケースは考えない。検証を足さない) | crawler-api 5.4、architecture 3.2 |
| CAPI-U-12 | リクエスト本文の大きさの上限を設けるか(v0.4 で新設)。**解消**(2026-11-16。10 MiB(仮値)。crawler-api 3.2・CAPI-P-29) | crawler-api 5.4 |
| CFS-U-1 | パターン構文(glob)を確定にするか、`include_patterns` の意味(追加か置き換えか。名称変更の選択肢も)(案: glob・既定拡張子への追加を承認 2026-11-16) | connector-file-system 11.4 |
| CFS-U-2 | `follow_symlinks`・`include_hidden` の初期値(案どおり承認 2026-11-16) | connector-file-system 11.4 |
| CFS-U-3 | `title` を内容から取るか(案: ファイル名のみ、で承認 2026-11-16) | connector-file-system 11.4 |
| CFS-U-4 | 実機での確認(マウント外れの errno、取得中の変更の検出、エンコーディングの確認方式など)(確認方式のみ実装で決定。FS の CFS-P-27。残りは実機確認が要り未決) | connector-file-system 11.4 |
| CFS-U-5 | 衝突が 1 組でも残るとソース全体が毎回 `failed` になる影響の緩和(案: ジョブ `failed` を承認 2026-11-16) | connector-file-system 11.4、architecture CA-U-6 |
| CFS-U-6 | FS の数値(パターンの上限、読み取りの単位、説明文の長さ)の正式値と実測 | connector-file-system 11.4 |
| CFS-U-7 | 0 件列挙時の削除の保留の FS 部分(目印ファイルの案など。CA-U-19 と対)(CA-U-19 の (a) で承認 2026-11-16。目印ファイルの案は採用しない) | connector-file-system 11.4 |
| CW-U-1 | URL 正規化の規則と `external_id` に含める範囲、URL 長超過の扱い(v0.7: 一部確定) | connector-web 18.4、5.1〜5.3 |
| CW-U-2 | 同一内容の複数 URL・リダイレクトと、`external_id` の確定点(v0.7: 案) | connector-web 18.4、5.4、7.6 |
| CW-U-3 | 探索の範囲(起点、ホスト・パス、絞り込み、深さ、探索順、リンクの種類)(v0.7: 案) | connector-web 18.4、4.1、6.1〜6.2 |
| CW-U-4 | サイトマップの併用(v0.7: MVP の対象外が確定。CW-K-31。旧 CW-P-15) | connector-web 18.4、6.4 |
| CW-U-5 | robots.txt の扱い(v0.7: 既定で守ることは確定。CW-K-30。細部は案のまま CW-P-16) | connector-web 18.4、6.3 |
| CW-U-6 | 認証(v0.7: 確定済み。MVP の対象外) | connector-web 18.4、3.4 |
| CW-U-7 | レート制限・ペーシング(429・`Retry-After`)と、連続スキップ・バックオフとの関係(v0.7: 一部確定) | connector-web 18.4、7.3 |
| CW-U-8 | 列挙中の一時失敗の吸収(v0.7: 一部確定。CA-K-23。数値は案) | connector-web 18.4、7.5 |
| CW-U-9 | 判定不能・到達不能の判定表と、遮断・ログイン画面の検知(v0.7: 一部確定) | connector-web 18.4、8.1〜8.4 |
| CW-U-10 | `source_updated_at` が取れないときの値(v0.7: 確定済み。null) | connector-web 18.4、9.2、interface CI-U-5 |
| CW-U-11 | `title`・`path`・`url` の取得元と欠落時の値(v0.7: 案) | connector-web 18.4、9.3、interface CI-U-8 |
| CW-U-12 | `mime_type` の決定と文字コード(v0.7: 一部確定) | connector-web 18.4、9.4〜9.5 |
| CW-U-13 | 「原本」とするバイト列と `size_hint`・`max_bytes` の測定対象(v0.7: 一部確定。原本は変換後) | connector-web 18.4、9.1、9.6 |
| CW-U-14 | 列挙中に得た内容の再利用と、件数に比例する状態の見積もり(v0.7: 案) | connector-web 18.4、6.6 |
| CW-U-15 | 上限到達時の列挙の終端、クロールトラップ、件数上限との関係(v0.7: 案) | connector-web 18.4、6.5 |
| CW-U-16 | 所要時間、`next()` の長時間ブロック時の取り消しの反映(v0.7: 一部確定。CA-K-24) | connector-web 18.4、11章 |
| CW-U-17 | URL 内の秘密情報・セッション ID の除去(v0.7: 一部確定。件数の記録は CA-K-25) | connector-web 18.4、10章 |
| CW-U-18 | エラー分類の対応の確定(v0.7: 一部確定) | connector-web 18.4、8.1〜8.3 |
| CW-U-19 | `connector_config` の項目と `validate_config` の範囲、`create` での到達確認(v0.7: 一部確定) | connector-web 18.4、3章、4.2、7.1、7.4 |
| CW-U-20 | 起点 URL・ホスト・スキームを変更したときの文書の同一性(v0.7: 案) | connector-web 18.4、5.5 |
| CW-U-21〜30 | (v0.7 で掲載)実装時・実機で確かめる事項(DeadlineGuard の差し替え、`shutdown` の挙動、名前解決のスレッド、Indexer の `title` の上限、`read1`、compose のサブネット、lxml の打ち切りの検知、外部情報の原文確認など)。このうち CW-U-21・22(1 要求の期限の保証)は実装フェーズ冒頭の必須の技術検証のゲートで、成り立たなければ実装を止めてユーザーとの設計判断に戻る(逃げ道は未検証の候補で、設計 PR のマージによる承認に含まれない)。CW-U-27・29 は解消 | connector-web 18.4 |
| I-20 | SD v0.8 14.2 の中継操作の行に、ソース削除ジョブ起動と設定の登録・更新・削除がない | crawler-api 5.5 |
| I-30 | SD v0.8 3.1 の `os.walk` の `onerror` では一部の列挙エラーを検出できない | connector-file-system 11.5 |
| I-40 | **解消(v0.7)**: 列挙中の HTTP 取得に限り Connector 内で上限つきのリトライ(CA-K-23。connector-web CW-K-7。数値は案) | connector-web 2.2・18.5、architecture 6.1 |
| I-41 | interface に反映済み。「存在し続けた文書は必ず返す」の範囲の補足(低) | connector-web 2.2、interface 3.3 |
| I-42 | interface に反映済み。テスト観点 #8 と Web の保持量の補足(低) | connector-web 2.2、interface 10章 |
| I-43 | 解消済み。`warnings` の表示用の値を規則適用前の `external_id` の切り詰めに変更(interface 3.2 は変更なし) | connector-web 2.2、architecture 7.7 |
| I-44 | **対処方針が確定(v0.7)**: Connector が UTF-8 に変換して送る(connector-web CW-K-9・10・21。細部は案)。Indexer の回帰テストの追加は Indexer 側の改訂 | connector-web 2.2・18.5、9.5・9.6 |
| I-45 | (v0.7)中断の問い合わせ関数と `ConnectorInterrupted` の通し方を interface・architecture・module に反映(CA-K-24) | connector-web 16章、architecture 4.7 |
| I-46 | (v0.7)Web の原本は文字コードの変換後(interface 5.4・7章に注記) | connector-web 16章、interface 5.4・7章 |
| I-47 | (v0.7)Connector の内部の補助スレッドは R9 の対象外 | connector-web 11.4、module-structure 2.2・R9 |
| I-48 | (v0.7)I-40 の例外を architecture 6.1・6.2、interface 3.1 に追記 | architecture 6.1 |
| I-49 | 未決(別 Issue。CW-K-20)。登録されていない種類のソースの更新の応答(ロールバック時) | connector-web 15.1、crawler-api 4.4.3 |
| CM-U-1 | opensearch-py のクライアントを複数スレッドから使えるかの確認(ハートビート専用クライアントの要否の最終決定に関わる。v0.2 で全件走査・条件指定の削除・バルク削除の実機確認を追加) | module-structure 7.4 |
| CM-U-2 | 同期 HTTP クライアントのライブラリの選定(`DELETE` のボディ、API ごとのタイムアウト、スレッド)(解消: 実装時に決める事項として実装で決定。urllib3。module-structure の CM-P-29。承認ではない) | module-structure 7.4、architecture 7.10 |
| CM-U-3 | `document_id` のテストベクタを Indexer 側のテストにも置くか、実 Indexer での照合を結合テストにするか。**解消**(ユーザー回答 2026-11-16。Crawler 側だけ。実 Indexer との一致は別タスクの結合テストで確認) | module-structure 7.4、architecture CA-U-9、interface CI-U-1 |
| CM-U-4 | 停止(SIGTERM)時の扱い(実行中のジョブを待たず、次回の回復で `failed` にする案)(案どおり承認 2026-11-16。実装は 10章、CA-P-74) | module-structure 7.4、architecture 9章 |
| CM-U-5 | 解消(ユーザー回答 2026-11-13)。Crawler にヘルスチェック用の API を置く(module-structure に反映済み。CM-K-11。パス・メソッド、応答の形、動作は案。CM-P-27) | module-structure 7.4、crawler-api CAPI-U-9 |
| CM-U-6 | **一部解消(module-structure v0.7。2026-12-05)**: 時間・回数の値は確定。Scheduler の判定周期(未確認・現行値維持)と件数・容量の上限は仮値のまま。(実装の採用値は CA-P-76。旧: 仮値のまま、実測は未決)architecture 11章にない仮値(Scheduler の判定周期、Job Runner の走査間隔、ハートビート失敗時の再試行間隔、Store 層クライアントのタイムアウト、ハートビート停止の待ち上限。v0.2 で全件走査・条件指定の削除のタイムアウトを追加) | module-structure 7.4、architecture 11章、CA-U-1 |
| CM-U-7 | 解消(architecture CA-K-21)。索引・マッピングの作成は `opensearch-init` が担う(module-structure に反映済み。CM-K-9) | module-structure 7.4、architecture CA-U-11(I-6) |
| CM-U-8 | Web Connector を追加するときの構成(`next()` の最大ブロック時間、列挙中の一時失敗)。**回答(v0.7。module-structure v0.8)**: `connectors/web/` の構成と依存(transport は web の中。connector-web CW-P-31 の案)、中断の問い合わせ(CA-K-24)、列挙中のリトライ(CA-K-23) | module-structure 7.4、interface CI-U-9・CI-U-11、connector-web CW-U-16(I-40) |
| CM-U-9 | Indexer の上限の環境変数(起動時の整合性検査が読む名前と、未設定のときの扱い。CA-P-55)。**解消**(ユーザー回答 2026-11-16。名前は `LORELEY_CRAWLER_INDEXER_<名前>`、未設定は警告して検査を省略。CA-P-75。compose で同じ値を渡す定義は CA-U-14 の運用部分として別タスク) | module-structure 7.4 |
