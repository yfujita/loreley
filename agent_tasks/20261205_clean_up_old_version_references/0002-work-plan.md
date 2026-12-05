# 0002 作業プラン: 設計書の旧版参照・未改版の文書を整理する(Issue #48)

作成: 2026-12-06(`planner` の報告を主エージェントが保存。Z-1 の根拠は主エージェントが実物で確認) / 工程: プラン作成。入力: 0000、0001(0000 と食い違う点は 0001 が優先)。
**承認状況: 承認済み(2026-12-06。ユーザーが Z-1「直さない」と、Z-2〜Z-6・タスクレビュー実施を含むプラン全体を承認。いずれも推奨どおり)。**

## 1. 目的と受け入れ基準

#11 以降に新版が出たのに旧版を指したままの文書・コメントを最新版に追従させる。設計の内容は変えない。

1. `docs/v0.x/system-design/crawler/crawler-design-decisions-v0.5.md` がある。v0.4 は変えていない。参照先が最新版で、各新版の改訂履歴にある区分の変化(4.1 の R-1〜R-12)をすべて写している。新しい決定・ID は持たない。冒頭に v0.5 の改訂(出典・変更した節・変えていないもの)がある
2. `crawler-integration.md`・`admin-api-integration.md` に #11 の実行の記録を新しい章として追記している。既存の章は書き換えない(冒頭の「状態」欄への一文だけ例外)。数値が #11 の 0008・0011 と一致する
3. 3.2 の「直す」の全行が最新版を指す。「直さない」の全行に、作業記録で 1 行ずつ理由を書く。差分は版の文字列の置き換えだけ(機械検査で確認)
4. 5 章のローカル検証が通る
5. document-reviewer・code-reviewer・task-reviewer が指摘なし、または Critical・Important を解消済み
6. 2 本の PR の `ci-result` が成功(マージはユーザー)

## 2. 前提

- 最新版(2026-12-06 確認): crawler-architecture v0.6、crawler-api v0.6、crawler-module-structure v0.7、crawler-design-decisions v0.4(→v0.5 を作る)、connector 3 本 v0.3、indexer-architecture v0.11、indexer-api v0.10、indexer-module-structure v0.4、search-index v0.10、loreley-deletions v0.10、A v0.6、B v0.6、C v0.6、D v0.4、E v0.6、F v0.7。画面仕様(admin-view・sources・opensearch)は**差分版**の連鎖(v0.1→v0.2→v0.3)
- P-1 版の置き換えは参照ごと。sed の一括置換はしない。事実シートで「新版にも同じ節番号があり、見出し・内容が同じ」と確かめた行だけ直す
- P-2 略称の定義を替える README(`apps/crawler/README.md:3`、`apps/indexer/README.md:3`、`tests/integration/{crawler,indexer}/README.md` の「設計書」列)は、文書内の節参照がすべて新版に合うかを、旧版・新版の見出し一覧の突き合わせで確かめる(見出し数 crawler arch 76→76、api 31→31、module 35→35、indexer arch は 15.8 が増えるだけ、api 22→22、module 18→19)。合わなければその README は止めて報告
- P-3 差分版の画面仕様の参照は、v0.2 の節を指すなら v0.2 のままが正しい(Z-1)
- P-4 当時の記録・出典は直さない(`apps/crawler/README.md:5・7`、`tests/integration/api/README.md:139`、`deploy/compose/README.md:159` の「13 件」、test-results の既存の章、`document_id_vectors.json` の origin)
- P-5 docs 内の設計書どうしの相互参照は範囲外(#39 の A-16。「次の改訂で追従」と記録)
- P-6 サブエージェントへの指示は `/bin/cp -f`・`/bin/rm -f`
- P-7 PR は 2 本。PR-1=docs、PR-2=コード・README。PR-2 は PR-1 のマージ後に main から作る(`apps/crawler/README.md:3` が decisions v0.5 を指すため)

## 3. 影響範囲(2026-12-06 の grep。行番号はこの時点)

### 3.1 PR-1(docs のみ。CI のテストジョブは動かない)
- 新規 `crawler-design-decisions-v0.5.md`(v0.4 を `/bin/cp -f` でコピーして直す)
- 追記 `test-results/crawler-integration.md`(L5 の状態欄に一文+10 章)、`admin-api-integration.md`(L5 の状態欄に一文+13 章)

### 3.2 PR-2: 直す(約 37 行・23 ファイル)
- README: `apps/api/README.md` L3(A v0.1→v0.6)・L35(B v0.4→v0.6)・L104(C v0.1→v0.6)/`apps/crawler/README.md` L3(arch・api→v0.6、module→v0.7、decisions→v0.5)・L191(api→v0.6)/`apps/indexer/README.md` L3(arch→v0.11、api→v0.10、module→v0.4)・L159(api→v0.10)/`apps/web/README.md` L137(F→v0.7)・L175(E→v0.6、F→v0.7)/`deploy/compose/README.md` L110・L118(A→v0.6)・L143・L159・L161(arch→v0.6)/`tests/integration/crawler/README.md` L120/`tests/integration/indexer/README.md` L129
- `apps/web/eslint.config.js:3`(F v0.2→v0.7。6 章)
- apps/indexer 5 ファイル: `crawl_runs/lifecycle/admission.py:1`・`records.py:1`(loreley-deletions v0.9→v0.10)、`documents/search_document.py:1`・`documents/summarization/status.py:1`・`tests/documents/summarization/conftest.py:144`(search-index v0.9→v0.10)
- IT の docstring: api 9 ファイル・約 22 行、crawler 6 ファイル・13 行、indexer 4 ファイル・4 行(A・B・C v0.1/v0.3/v0.4→v0.6、crawler arch/api v0.4→v0.6、indexer arch v0.10→v0.11)

### 3.3 直さない(作業記録に理由)
- 差分版で今も正しい参照(Z-1): `apps/web/README.md:5`(admin-view v0.1)、Web のコメント 12 か所(`OpenSearchPage.vue:2`、`OpenSearchRequestTab.test.ts:1・3`、`SourceFormAlerts.vue:3`、`SourceSettingsCard.test.ts:1`、`fromSettings.test.ts:48`、`fromSettings.ts:7`、`settingsView.test.ts:131`、`SourceCreatePage.test.ts:325`、`SourceEditPage.test.ts:517`、`opensearchRequest.spec.ts:1`、`sourceForm.spec.ts:376`)
- 版だけ替えると文意が変わる(Z-2): `apps/api/README.md:5`
- 履歴・出典・データの出所: `apps/crawler/README.md:5・7`、`tests/integration/api/README.md:139`、`document_id_vectors.json:2・9・16・23`、`.claude/agents/web-ui-designer.md:53`
- 新版でも節が合わない(元から古い記述): `tests/integration/indexer/test_01_startup.py:10`(「9.8 起動時の整理」。v0.10・v0.11 とも 9.8 は別の節)
- すでに最新: connector v0.3、indexer-api / search-index / loreley-deletions v0.10、`apps/indexer/README.md:70`

## 4. 実装フェーズ

共通: 各フェーズの開始時に `ls docs/v0.x/system-design/...` で最新版が 2.2 のままか確かめる。サブエージェントの報告は `diff -u`・grep・`git status` で検証し直す。

- **フェーズ 0 事実シート(主エージェント)**: (1) 3.2・3.3 の全行の「旧版の節・見出し/新版の節・見出し/判定/理由」。P-2 の README は見出し一覧の突き合わせも。(2) 区分の変化の洗い出し: arch v0.5・v0.6、api v0.5・v0.6、module v0.6・v0.7(冒頭の v0.7 注記を含む)、indexer arch v0.11、connector の改訂履歴と 13.8 横断一覧の CA-U-1・CM-U-6・CAPI-U-10 の行・12 章 #44。(3) test-results の事実: #11 の 0008・0011 の数値、`tests/integration/{crawler,api}/results/` のログの有無、#11 で足したテスト名(crawler 3 件・api 3 件)、PR #44 のマージコミット(取れなければ「未確認」)。作業記録 `NNNN-fact-sheet.md` に保存
- **フェーズ 1 decisions v0.5(`document-writer`)**: 4.1 の表の変化を写す。R-1 arch v0.5 のユーザー回答 2026-12-02(説明 `description`。確定でも承認済みの案でもない)→冒頭・3 章。R-2 CA-P-78 新設・R-3 CAPI-P-31 新設/CAPI-P-8 更新・R-4 CM-P-39 新設→5 章のポインタ表。R-5 12 章 #44 追加→8 章。R-6 上限 1,000 文字などは Admin API の責務→9 章。R-7 arch v0.6 のユーザー承認 2026-12-05(値を変えない)と「確定の区分」(**値の妥当性の確認であって CA-K ではない**)。R-8 CA-U-1 一部解消(判定周期 30 秒は未確認・現行値維持)。R-9 CAPI-U-10 解消(応答 60 秒は暫定維持 #70)。R-10 CM-U-6 一部解消。R-11 暫定維持 #70・#71。R-12 indexer arch v0.11 への参照更新。冒頭(版・前版・v0.5 の改訂・出典 Issue #48・ユーザー回答 Q1)、10 章の参照先を最新に。**禁止**: 新しい ID・決定・案を作らない、新版にない区分を書かない、値の「確定」を CA-K と書かない、改訂履歴にない古い記述(4 章前提作業の「状態」、9 章の時制、5 章「実機確認が要る項目」と IT のずれ)は直さず報告に挙げる。依頼文に `/bin/cp -f` を明記。メイン検証: `diff -u v0.4 v0.5` が改訂履歴の「変更した節」と一致、残った旧版の文字列が履歴・出典のみ、R-1〜R-12 の grep、v0.4 無変更
- **フェーズ 2 test-results 追記(主エージェント。フェーズ 1 と並行可)**: `crawler-integration.md` に「10. データソースの説明の追加(#11。再実行の記録。2026-12-02)」(3 件、implementer 17 passed・38.08s、主エージェントの再実行 17 passed・40.24s、初回起動が E2E の過負荷で 2 回失敗した旨、出典 0008・0011、記録が後になった旨)、`admin-api-integration.md` に「13. データソースの説明の追加(#11。2026-12-02)」(test_10_sources の 3 件、implementer 26 passed・456.44s、再実行 26 passed・580.41s、**実施日が 11 章(2026-12-03)より前で追記が後になったこと**、11.1 の「残り 26 テスト」に #11 の 3 件が含まれること)。状態欄に一文。再実行はしない。確かめられないものは「未確認」と書く
- **フェーズ 3 PR-1(主エージェント)**: 5-1 のレビュー後にコミット・PR・`ci-result` 確認。マージはユーザー
- **フェーズ 4 コード・README の追従(主エージェント。PR-1 のマージ後)**: main を最新にしてブランチを作り、開始 SHA を記録。事実シートの「直す」行だけを 1 行ずつ Edit。機械検査(`git diff -U0` の `-`/`+` の組が `v0\.[0-9]+` を同じ記号にすると一致)。旧版の文字列の grep で、残りがすべて 3.3 にあることを確認。5 章のローカル検証
- **フェーズ 5 レビュー**: 6 章
- **フェーズ 6 PR-2(主エージェント)**: コミット・PR・`ci-result` 確認。E2E・IT が失敗したらログで原因を調べる。flaky の修正は範囲外(別 Issue)
- **フェーズ 7 タスクレビューと完了**: 8 章。完了記録と STATUS の done は PR-2 に含める(間に合わなければ記録だけの小さな PR)

## 5. 検証方針

| 対象 | ローカル | CI に任せる |
| --- | --- | --- |
| PR-1(docs) | 差分の目視、grep、v0.4 無変更の確認 | なし(`ci-result` のみ) |
| `apps/web/README.md`・`eslint.config.js` | `apps/web` で `npm run lint`・`npm run format:check`、`vitest run tests/support/dependencyRules.test.ts tests/support/dependencyMatrix.test.ts` | web・openapi・e2e(4 シャード)・it(api)。コメントだけの変更なので E2E はローカルで回さない |
| `apps/indexer/**` | `uv run ruff check`・`ruff format --check`・`pytest -rs` | python(indexer)・it 3 種 |
| `apps/api/README.md`・`apps/crawler/README.md`・`deploy/compose/README.md` | なし(Markdown の検査ツールなし) | python・it |
| `tests/integration/{api,crawler,indexer}` | `ruff check`・`ruff format --check`・`pytest --collect-only -q`(件数 api 41・crawler 17・indexer 40 のまま) | it(各) |
| PR-2 全体 | 機械検査(版の文字列だけの差分) | `ci-result` |

IT・E2E はローカルで回さない(ポート 9200・8000・8001 固定で別プロジェクトと衝突しうる、時間が長い、挙動が変わらないため)。

## 6. レビュー

- **5-1 document-reviewer(PR-1)**: decisions v0.5・test-results の追記分。比較基準は作業開始時の main(`c3ffb5a` ではなく、フェーズ 1 開始時の SHA を記録)、decisions は `diff -u v0.4 v0.5` も渡す。渡す文脈: 0000・0001・本プラン・事実シート・各新版の冒頭の改訂履歴・0008・0011。観点: R-1〜R-12 の漏れと誤写(特に値の「確定」と CA-K の混同、承認済みの案とユーザー回答・実装で決めた内容の区別)、新しい決定を作っていないか、数値と出典の一致、既存の章を書き換えていないか
- **5-2 code-reviewer(PR-2)**: 3.2 の全ファイルと 3.3 の除外一覧。比較基準はフェーズ 4 の開始 SHA。観点: 参照先の新版で節番号・見出し・内容が合うか(全行。略称を替えた README は文書内の節参照も)、版の文字列以外の変更がないか、除外の理由の妥当性、直し漏れ(docs の外を旧版の文字列で grep)
- test-reviewer は省略(テストの変更は docstring・コメントだけで挙動・アサートは変わらない。機械検査と `--collect-only` の件数で確認)。web-ui-reviewer は省略(見た目・挙動に影響しない)
- Critical・Important は修正して再レビュー。結果ごとに作業記録を作る

## 7. ユーザー承認が要る判断(推奨案)

- **Z-1(推奨: 直さない)**: Web のコメント 12 か所と `apps/web/README.md:5` は直さない。0001 では「sources v0.2・opensearch v0.2 → v0.3」としたが、v0.3 は差分版で「v0.2 のすべての節は変えていない」。v0.2 の節を指すコメントは今も正しく、v0.3 に替えると別の節を指す(例: sources v0.2 の 2.5 は「説明が読めないとき」、v0.3 の 2.5 は「保存の挙動」)。**Q2 の回答の対象から外す変更**
- **Z-2(推奨: 直さない)**: `apps/api/README.md:5` は、版だけ替えると文意が変わる(記述の古さとして範囲外。作業記録に残す)
- **Z-3(推奨: 含める)**: `deploy/compose/README.md` の 5 行(0001 の列挙にない)は Q2 の「docs の外はすべて」に当たる
- **Z-4(推奨: PR を 2 本)**: PR-1(docs)→ マージ後に PR-2(コード・README。E2E・IT が動く)。代案は 1 本
- **Z-5(推奨: 13 章として追記)**: admin-api-integration は時系列の注記つきで 13 章
- **Z-6(推奨: 省略)**: test-reviewer・web-ui-reviewer は省略

## 8. タスクレビュー

実施する(フェーズ・PR が複数)。前段のレビュー完了後、タスクディレクトリ配下すべてと 2 本の PR の差分を渡す。観点: 要件・プラン・作業記録・実際の変更の突き合わせ、3.3 の除外と Z の扱い、検証・レビューの記録。Critical・Important は差し戻して再レビュー。

## 9. リスクと対策

- 節が合わない参照を直す→フェーズ 0 で全行を確認、合わなければ直さず記録、code-reviewer が全行確認
- 置換の誤爆→sed を使わず 1 行ずつ、機械検査と grep
- decisions v0.5 の誤写・漏れ・決定を持つ→R 表、ID の grep、禁止事項、document-reviewer の重点観点
- test-results の時系列・件数の誤解→13 章で明記、11 章は書き換えない
- PR-2 の CI が重い(約 30〜45 分。flaky)→ログで原因確認、flaky は別 Issue
- PR-2 を先に作ると decisions v0.5 への参照が先に入る→P-7 の順序
- ロールバック=各 PR の revert(動作変更なし)

## 10. 未解決事項(範囲外。作業記録に残し、次の改訂または別 Issue の候補)

docs 内の相互参照(arch v0.6 などが decisions v0.4 を指す。#39 の A-16)、`test_01_startup.py:10` の 9.8、`apps/api/README.md:5`、decisions の「実機確認が要る項目」と IT の結果のずれ、`setup.ts`・`playwright.config.ts:5`(持ち越し)、`deploy/compose/README.md:159` の「13 件」、`tests/integration/api/README.md` 冒頭の古い確認状況。
