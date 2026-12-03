# 0016 タスクレビュー・追加レビューの対応・最終検証

実施日: 2026-12-04 / 比較基準 SHA: 6d39d7a。コミットはしていない。

## 1. document-writer の修正(0015 の 4 章の対応)の完了報告

document-reviewer の指摘(Important 4・Suggestion 6 ほか)を docs のみで修正した。主な内容: C の `%2e%2e` を「一部確認済み(テストなし、`%2E%2E` に大文字化)」に(AAA-U-11 含む)、E 6.8 と UI 仕様 9 章の 2 MiB 超の 413 を「コードの読解による。web の nginx を経由した確認は未実施」に、「メインエージェントの判断(ユーザー未確認)」の 3 件(整形ガード 8 MiB、2 MiB 超の制約、NDJSON のヘルプを足さない)を B・C・E・F・UI 仕様 9 章に記載、E・F の取り残し(「見込み」「実装時に確認」「まだない」)を更新、D 5.10 と C 3.8 の入口検証の層(ルーター=形、サービス=値)を実装に合わせた、更新日・出典(0015 参照)、E の a11y 行に `role=status` の既知の挙動、結合テスト結果 11 章の実施者・見出し。採用しなかった指摘: なし(Nitpick のうち D v0.1 由来の「admin 実装時」、A の HO-59・65、C 冒頭の「HO-1〜HO-51」は既存の古い記述のため今回も直していない)。

## 2. 再レビュー(document-reviewer)

前回の Important 4 件は 3 件解消・1 件(`%2e%2e`)が一部解消(B が C より古い書き方)。新たな Critical なし。残りの指摘(B の `%2e%2e`、B・C・D の更新日、実測値の出典、UI 仕様 8 章の NDJSON の判断の性質、E・C の細部)を document-writer が修正。表の列数・コードフェンス・ID の参照切れ・旧版の差分・UI 仕様の決定・文言・モックはいずれも問題なし。

## 3. task-reviewer(判定「軽微な修正で完了可」。Critical なし、Important 3)

承認の実在を transcript で確認(Q1〜Q3、UI の 6 点、読める範囲・副作用のある GET、`..` の受け入れ、「プランを承認する」)。サブエージェントが STATUS.md・作業記録を書いた形跡なし。EP-15 の多層防御は設計・実装・テストで一貫。

- I-1(結合テストにレビューが入っていない)→ test-reviewer を実施(4 章)。省略しなかった。
- I-2(Important 修正後の再レビュー未実施)→ document-reviewer は再レビュー済み(2 章)。Web のテスト検出漏れは test-reviewer が変異 8 件を再確認(5 章)。web-ui-reviewer の Important(599px 以下の 12px)は、375px の算出値を検証する E2E(`幅 375px(600px 未満)`)の新設と、変異で落ちる確認(5 章)で代替した。web-ui-reviewer による 375px の実機再確認は未実施(メインエージェントの判断。レビュアーの目による確認の代わりに、実ブラウザの算出値の自動検証を採用)。
- I-3(document-writer の最終修正の記録がなく STATUS と食い違い)→ 本書 1・2 章で記録。
- S-1 `CountTabs` の改修(count 任意化)を最終報告に追加。S-2 `GET /_flush` の副作用(承認時の説明の例は `_refresh`・scroll)を最終報告に追加。S-3 STATUS.md の未解決事項に追加(下の 7 章)。S-4 STATUS.md の表現を整える。N-1 は不変ルールどおり(0003 に承認を記録)で対応不要。

## 4. 結合テストのレビュー(test-reviewer。判定「十分」、Critical なし、Important 1)と対応

- Important I1: EP-15 の 503 と Crawler・Indexer 非依存が結合テストで未確認(0014 で「要件外として見送り」としていたが、設計 7.2 の約束であり既存テストへの 1 行追加で足りるため方針を変更し対応)。AIT-90・91 の `reads` に EP-15(200)、AIT-92 に EP-15(503 `unavailable`・`retryable=true`、`message` が固定文で送ったパスを含まない、復旧後に 200)。
- Suggestion の対応: AIT-75 の docstring に前提の注記(POST 検出は `auto_create_index` 依存、DELETE は実在索引に向く)、AIT-77 の切り詰め本文の先頭が `{"detail":`、AIT-78 の flush 増分が `_shards.successful` 以上・`/_cluster/settings` の `persistent`/`transient`、新規 AIT-79(日本語の本文・応答の往復)、`[observed]` の出力(`support.py` に共有化)、AIT-73 の順序、README(テスト数 40、AIT-79、AIT-90〜92 の EP-15、データの分離節、未実施節)。
- 見送り: AIT-75 の DELETE を使い捨て索引に向ける構造変更(プローブに書き込みを足すことになり読み取り専用の方針と引き換え)、要求本文 1 MiB 超の結合テスト(単体と重複)、web(nginx)経由の EP-15(IT の範囲外)、AIT-71 の接続再利用の確認の強化(Nitpick)。
- メインエージェントの再実行: `scripts/run-api-integration-test.sh` が **40 passed in 457.33s、exit=0**。実行前に Web の変異確認が終わっていること(`apps/web` のソースが変異のない状態)を確認してから実行。実行後、コンテナ 0・ボリューム 0・ロックと `data/` なし。観測: AIT-92 の EP-15 の 503 の message は `the data store is unavailable`(パスなし)、AIT-78 の flush は 0 → 6(`_shards` total 6/successful 6/failed 0)。

## 5. Web テストの再確認(test-reviewer)

前回生き残った変異 8 件はすべて新しいテストで検出された(エスケープ、`clearCondition` の replace、失敗後の再実行中の結果、送信中のメソッド変更、サーバー 400 のフォーカス、`delete remaining.form`、`watch(method)`、整形ガードの閾値)。追加で composable の同期ガードの変異も検出。599px 以下の CSS は jsdom では検出できないが、E2E の `幅 375px(600px 未満)`(算出値で padding・gap・補足文・結果本文を検証)が 16px への変異で落ちることを確認。Nitpick(フェイクタイマーの後始末)は `afterEach(vi.useRealTimers)` で対応済み。`apps/web` の 40 ファイルの md5 が変異前と完全一致(元に戻したことを確認)。vitest(opensearch 関連 10 ファイル 232 件)成功、`opensearchRequest` の E2E を 2 回繰り返して 22 件成功。

## 6. 最終検証(メインエージェントが再実行)

- apps/web(2026-12-04): `gen:api:check`・`typecheck`・`lint`・`format:check`・`build`・`test` すべて exit 0、vitest 190 ファイル 3121 件成功。全 E2E(`npm run test:e2e`)**726 passed(20.5 分)**、失敗 0。実行後 vite・playwright のプロセスなし、ポート 15173 は空き。
- 結合テスト: 40 passed(4 章)。
- apps/api(2026-12-04): `ruff check` All checks passed、`ruff format --check` 258 files already formatted、`pytest -q` **3871 passed in 123.63s**(0012 の結果と同数。api の src は 0012 以降変更なし)。
- docs: 結合テスト 40 件の結果を `docs/v0.x/test-results/admin-api-integration.md` 11 章と B・C(AAPI-P-46・AAA-P-47)に反映済み(document-writer。表の列数・コードフェンスの機械チェックで不一致 0)。2026-12-04 の結合テストの実行は 1 回(同内容での連続成功の確認はしていない。11.4 に記載)。

## 7. 未対応事項・次のアクション

- ユーザーへの最終報告。コミットの要否の確認(コミットはしていない)。
- 未確認・見送り(STATUS.md の「未解決事項」に集約): web-ui-reviewer の未確認(静的モックとの並べた比較、実環境での 503・通信断・切り詰め、1 MiB 超の 400 と 2 MiB 超の nginx 413 の見え方、1024・840px 付近と 600px ちょうど、実スクリーンリーダー、コントラスト比の数値計測)、`verify_certs=False` 時の `InsecureRequestWarning`(0011)、AIT-78 の scroll コンテキストは 1 分で自動消滅(テスト側では閉じない)、`openssl` がない環境での TLS テスト 9 件の skip。
