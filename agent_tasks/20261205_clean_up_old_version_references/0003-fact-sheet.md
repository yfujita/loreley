# 0003 フェーズ 0: 事実シート

作成: 2026-12-06 / 工程: フェーズ 0(0002 の 4 章)。担当: 主エージェント(参照の確認と区分の洗い出しは調査用サブエージェントに依頼し、主エージェントが報告を受けて整理。test-results の事実は主エージェントが実物で確認)。開始時の main: `c3ffb5a`(PR-1 のブランチ `docs/issue-48-decisions-v0.5`)。

## 1. 結論(0002 との差)

- 0002 の 3.2 は「約 37 行・23 ファイル」としたが、実数は **64 行・32 ファイル**(README 16 行・7 ファイル、eslint 1 行、indexer のコード 5 行、IT の docstring 42 行・19 ファイル)。そのうち `apps/indexer/README.md` の L3・L159(2 行)を止めるので、直す行は **62 行・31 ファイル**。README は 8 ではなく 7 ファイル
- **`apps/indexer/README.md` L3・L159 は直さない(P-2 の「合わなければ止めて報告」)**。見出しは合うが、本文が新版と食い違う: L245「api 3.2 は運び方を決めていない」(v0.10 の 3.2 は `DELETE` の `lock` の運び方を確定 K60)、L227「API-U-13 は設計上未決」(v0.10 は部分結果の扱いを確定 K66)。L3 だけ v0.10 にするとこの 2 文が偽になる。直すなら記述の訂正になり範囲外(L3 を v0.9 のままにするのは、README 全体を次に見直すときまでの持ち越し)。L309「module の R1〜R9」も v0.4 では R10 が増えている(軽微)。**ユーザーへ報告する**(PR 本文)
- 3.2・3.3 のどちらにもなく、直すべき旧版参照の漏れは 0 件(リポジトリ全体を `v0.N` で grep。`docs/`・`agent_tasks/`・`.claude/` を除く 106 行・約 47 ファイルがすべて 3.2・3.3 の対象ファイル内)
- 「0001 の API 23→26(+3)」は誤り。実際は **API IT 24→26(+2)**、Crawler IT 14→17(+3)

## 2. 直す行(62 行・31 ファイル。置換の内容)

行ごとに旧版・新版の見出しを突き合わせ済み(見出し文字列は全件一致。新版で追記があるだけで、参照している節の内容は変わらない)。

| ファイル | 行 | 置換 |
| --- | --- | --- |
| `apps/api/README.md` | 3 | A v0.1→v0.6 |
| 同 | 35 | B v0.4→v0.6(1.1) |
| 同 | 104 | C v0.1→v0.6(7.2・7.3) |
| `apps/crawler/README.md` | 3 | crawler arch・api v0.4→v0.6、module v0.5→v0.7、decisions v0.4→v0.5(connector v0.3 は変えない。**decisions v0.5 は PR-1 のマージ後**) |
| 同 | 191 | crawler api v0.4→v0.6 |
| `apps/web/README.md` | 137 | F v0.2→v0.7(6 章。R1〜R17 は同じ) |
| 同 | 175 | E v0.2→v0.6、F v0.2→v0.7 |
| `deploy/compose/README.md` | 110 | A v0.1→v0.6(8 章) |
| 同 | 118 | A v0.1→v0.6(6 章・9.2 HO-45) |
| 同 | 143 | crawler arch v0.4→v0.6(10 章) |
| 同 | 159・161 | crawler arch v0.4→v0.6(3.1・3.2)。159 の「13 件」は当時の記録として残す |
| `tests/integration/crawler/README.md` | 120 | crawler arch・api v0.4→v0.6、Indexer arch v0.10→v0.11(略称の定義替え。文書内の節参照は全件一致を確認) |
| `tests/integration/indexer/README.md` | 129 | indexer arch v0.10→v0.11(9.x は完全同一) |
| `apps/web/eslint.config.js` | 3 | F v0.2→v0.7(6 章) |
| `apps/indexer/src/loreley_indexer/crawl_runs/lifecycle/admission.py`・`records.py` | 1 | loreley-deletions v0.9→v0.10 |
| `apps/indexer/src/loreley_indexer/documents/search_document.py`・`summarization/status.py`、`apps/indexer/tests/documents/summarization/conftest.py:144` | 1 / 1 / 144 | search-index v0.9→v0.10 |
| `tests/integration/crawler/test_01_startup.py:10・11`、`test_10_source_registration.py:10・11`、`test_20_crawl.py:12・14・16`、`test_30_ttl_deletion.py:10・11`、`test_40_source_deletion.py:9・10`、`test_50_maintenance.py:10・11` | 13 行 | crawler arch・api v0.4→v0.6、indexer arch v0.10→v0.11 |
| `tests/integration/api/test_01_startup.py:10・11`、`test_10_sources.py:15・17`、`test_20_crawl.py:14・16・17`、`test_30_queries.py:15・16`、`test_40_documents.py:16・18・20`、`test_50_cancel_and_lock.py:15・17・19`、`test_60_source_deletion.py:13・15・16`、`test_70_opensearch_request.py:18・19`、`test_90_component_failures.py:20〜24` | 25 行 | A・B・C v0.1/v0.3/v0.4→v0.6、crawler arch・api v0.4→v0.6、indexer arch v0.10→v0.11 |
| `tests/integration/indexer/test_10_registration.py:12`、`test_20_crawl_lifecycle.py:12`、`test_30_deletion.py:14`、`test_40_source_deletion.py:13` | 4 行 | indexer arch v0.10→v0.11 |

注意: `tests/integration/api/test_60_source_deletion.py` は L13 と L15 の両方が B v0.6 になる(L15 は `rerun_of` の 3.5 を名指しするので、そのままでよい)。`test_30_queries.py:16` の「AAA-U-1」と `tests/integration/crawler/test_30_ttl_deletion.py:12` の「9.8(割合ルール)」は元から誤り(下の 3 章)で、版の置換とは無関係。

## 3. 直さない行(理由)

- 差分版で今も正しい(Z-1): `apps/web/README.md:5`(admin-view v0.1 の画面一覧。v0.3 の 4.1 は「変更なし」)、Web のコメント 12 か所。確認: sources v0.2 の 1.1・1.2・2 章・2.5・2.7 は v0.3 に存在しないか別内容(v0.3 は 1.2・1.3・1.9・1.10・1.4・1.5・1.8・2.2・2.4・2.5〔保存の挙動〕・2.6 のみ)。opensearch v0.2 の 1 章・2 章・3 章は v0.3 にない
- 文意が変わる(Z-2): `apps/api/README.md:5`(D v0.1 と実装の差の申し送り。D v0.4 は追従改訂そのもの)
- 本文が新版と食い違う(P-2): `apps/indexer/README.md:3・159`(上の 1 章)
- 履歴・出典・データの出所: `apps/crawler/README.md:5・7`、`tests/integration/api/README.md:139`、`apps/crawler/tests/documents/document_id_vectors.json`(:2 は connector-interface v0.2 の出所、:9・16・23 は v0.10 で最新)、`.claude/agents/web-ui-designer.md:53`(命名例)
- 元から節が合わない: `tests/integration/indexer/test_01_startup.py:10`(arch 9.8「起動時の整理」。v0.9・v0.10・v0.11 とも 9.8 は「削除の実行」)
- すでに最新(直す必要なし): connector v0.3 の行、indexer-api・search-index・loreley-deletions v0.10 の行、`apps/indexer/README.md:70`、`deploy/compose/README.md:158`、`tests/integration/api/test_10_sources.py:48`

**範囲外の元からのずれ(作業記録に残す。直さない)**: `tests/integration/crawler/test_30_ttl_deletion.py:12`(「9.8(割合ルール)」。割合ルールは 9.3)、`tests/integration/api/test_30_queries.py:16`(AAA-U-1 は `cluster.health`・`cat.*` の話で、`terms` の `size` は AAA-U-2)、`tests/integration/indexer/README.md` の IT-01 行の「arch 9.8」、`apps/indexer/README.md` の L227・L245・L309。

## 4. 区分の変化(decisions v0.5 に写す内容。0002 の R-1〜R-12 の照合結果)

R-1〜R-12 はすべて実物の改訂履歴と一致(arch v0.5 L8-13・v0.6 L7-24、api v0.5 L10-13・v0.6 L9-20、module v0.6 L13・v0.7 L10-19)。照合で分かった、書き方の注意:

- R-1(ユーザー回答 2026-12-02): 範囲は「説明は任意・上限 1,000 文字・改行可・前後の空白を除去・空なら null・MCP Server と Search View は実装しない」だけ。確定(CA-K)でも承認済みの案でもない
- R-2〜R-4: CA-P-78・CAPI-P-31(CAPI-P-8 更新)・CM-P-39 は「案(実装で決めた内容。v0.5)」。「ユーザー回答の範囲外の細部」(Crawler は検証・加工しない、マッピングは text・index:false、同じ内容の判定に含める、開始通知・settings_snapshot に含めない)は承認済みでもユーザー確定でもない
- R-5(#44): (e)「Crawler の登録・更新が 500 になる」は 400 拒否からの導出で、実機では未確認
- R-6: 1,000 文字・空白除去・空の null 化=ユーザー回答。それを Admin API が行い Crawler は値をそのまま保存する分担=実装で決めた案(ユーザー未確認)
- R-7(arch v0.6): ユーザー承認 2026-12-05 は「見直しの対象 58 項目の値をすべて変えない」こと。「値を変えないことの承認と、各値の妥当性が確認されたこととは別」の文言が 3 文書にある。値の区分は 4 つ(確定=実測・計算で妥当性を確認/暫定維持・別 Issue=受付途中の猶予 60 秒 #70、共通のリトライ 3 回・待ち 1→2 秒 #71/未確認・現行値維持=Scheduler の判定周期 30 秒/対象外=件数・容量の上限)。**新規 ID なし・CA-K ではない**(arch v0.6 L17 の「新規 ID: なし」、凡例の「確定」の定義が不変、13.2 が不変)。ただし新版自身が「確定」を 2 つの意味で使うので、v0.5 では書き分ける
- R-8 CA-U-1 は一部解消(判定周期 30 秒は未確認・現行値維持、件数・容量は仮値のまま。残る論点はバッチ登録 300 秒と 20 MiB 級 HTML の関係)。R-9 CAPI-U-10 は解消(接続 3 秒と競合の読み直しは確定、**応答 60 秒は暫定維持 #70**)。R-10 CM-U-6 は一部解消
- R-11: #70(受付に全体の期限)・#71(Indexer 再起動に耐える再試行)は別 Issue の案で、設計内容は新版のどこにも決まっていない。#72 は Crawler に関係しない。運用の注意(クロール中に Indexer を再起動・停止すると約 3〜5 秒後にジョブが `failed(indexer_unavailable)`)はユーザー承認 2026-12-05(J1=A)
- R-12: Indexer は **api v0.10 と arch v0.11 の組み合わせ**(一括で v0.11 にしない)。IA v0.11 の追加は 15.8・K72 など(Indexer 側。契約は変更なし)。decisions が引く Indexer の節(api 3.5、arch 11 章ほか)は v0.11 でも同じ
- 参照先の組み合わせ: arch v0.6、api v0.6、module v0.7、connector 3 本 v0.3、indexer-api v0.10、indexer-arch v0.11(indexer-module-structure は decisions が参照していない)

### 判断(主エージェント。依頼文に入れる)

- (3)-A: 「確定」の 2 義 → v0.5 は「v0.6 の確定の区分の『確定』(実測・計算で妥当性を確認。CA-K ではない・ID なし)」と書き分ける。「実装で確定」は Crawler 側の語ではないので持ち込まない
- (3)-B: v0.4 の「仮値(承認済みの案/実装で決めた内容)」の区分(CA-P-74 など)は維持し、値の区分は別軸と注記する(L88・L108・L124 の文言は書き換えず、4 章末に注記を 1 つ足す)
- (3)-C: #70・#71 は 5 章の「なお未決」に、区分「暫定維持・別 Issue(ID なし)」の行を足す
- (3)-D・E・F: Admin API 設計の不在(CAPI-U-1・CA-U-12)・前提作業の「状態」と CA-U-18・実機確認の項目は**直さない**(新版が正。持ち越しに挙げる)。v0.6 の実機未確認の一覧は写さず、arch v0.6 の該当箇所への参照だけを足す
- (3)-G: CFS-U-6 は未決のまま(解消扱いにしない)
- (3)-H: L22 の「承認を受けた版」は承認時点の版(arch v0.4・api v0.4・module v0.5・connector v0.3)を履歴として残し、新版は承認の対象外と明記する
- (3)-I: CAPI-U-10 の「解消(ユーザー承認)」の「承認」は「値を変えない」承認で、応答 60 秒は確定ではない

## 5. test-results の事実(主エージェントが実物で確認)

- #11 のマージコミット: `6d39d7a`(PR #44。2026-12-03 07:20 +0900)。実行(2026-12-02)はマージの前日。
- `--collect-only` の件数(worktree で確認): Crawler IT = 14(`6d39d7a^`)→ 17(`6d39d7a`)、**+3**。API IT = 24(`6d39d7a^`)→ 26(`6d39d7a`)、**+2**(現在 41)。**0001 の「API 23→26(+3)」は誤り。**
- 追加テスト — Crawler: `test_01_startup.py::test_init_adds_the_description_field_to_an_existing_sources_index`、`test_10_source_registration.py::test_register_source_with_a_description_is_stored_and_compared_on_resend`、`::test_update_source_replaces_the_description_and_a_same_update_is_unchanged`。API: `test_10_sources.py::test_description_is_normalized_stored_and_read_back_by_ep02_to_ep04`、`::test_description_over_the_limit_is_rejected_and_the_limit_counts_code_points`。
- ログ(`tests/integration/*/results/` は gitignore。手元にある): crawler `pytest-20261202-142105.log`=17 passed 38.08s(implementer)、`-143453.log`=17 passed 38.40s、`-143715.log`=17 passed 40.24s(0008 の主エージェント再実行)。api `pytest-20261202-142504.log`=26 passed 456.44s(implementer)、`-144042.log`=26 passed 580.41s(主エージェント再実行)。0008・0011 の数値と一致。
- 既存の記録: `crawler-integration.md` 状態欄=13→14 件(最終 14)、9 章まで。`admin-api-integration.md` は 12 章(2026-12-04。41 passed)まで。11.1 の「残り 26 テスト」と 1〜10 章の記録件数(23)の関係は追記時に注意(24 件 collect の時点との差は未確認)。
