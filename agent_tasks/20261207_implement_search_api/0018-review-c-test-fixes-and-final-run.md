# 0018 R-C(test-reviewer)の指摘と対応、最終の全件再実行

日付: 2026-12-07
比較基準: `ad3cc39..c3d7593`。test-reviewer の判定「テストの信頼度: 十分(Important 2 件を直せば要件を満たす)」(Critical なし・Important 2・Suggestion 5・Nitpick 数件)。対応は code-implementer(レビュアーと別)。変異確認(`support.py` の純粋ヘルパ 40 件超)は、スタック・docker を使わず `test_05_guards.py` だけで実施(結合テストは回していない)。

## 指摘と対応

| 指摘 | 対応 |
| --- | --- |
| I-1 合成文書の削除側の安全条件(`term` の完全一致・所有確認・接頭辞・残存 0 確認・Bulk の `create`)にスタックなしの単体テストがなく、変異 M18〜M23 が生き残った | **採用**。記録用の偽 HTTP(`RecordingOpenSearch`)で、削除クエリ・パス・`refresh`・残存 count・拒否(6 種の ID × write/delete/count で HTTP 0 回)・Bulk の行(`create` のみ・`_index` なし)・接頭辞定数を固定。再度の変異(prefix・match_all・refresh 除去・所有確認除去・接頭辞のみ除去・接頭辞空・残存確認除去・index 化・`_index` 追加・パス変更)がすべて落ちることを確認(M2b は初回に生き残ったためテストを足して解消) |
| I-2 Linux の CI で安全条件(ノード名 = ホスト名、`HostIp` = 127.0.0.1)が通る前提が未確認。外れると SIT と AIT-90〜92 が ERROR | **採用(確認は初回の CI)**。compose は `127.0.0.1:${OPENSEARCH_HOST_PORT:-9200}:9200` で publish していることを確認。拒否メッセージが実際の値(publish の一覧、ノード名とホスト名)を出すことをテストで固定。README に「Linux の CI では初回で確認する・通らないと該当テストが ERROR(fail-closed)・原因は拒否メッセージで分かる」を追記 |
| S-1 SIT-87 が「digest に上限がない」挙動を assertion で固定(別タスクで設計改訂したときの意図が分かりにくい) | 採用。assertion のメッセージ・docstring に「digest の上限を入れる設計改訂のタスクでは変更する(0016・test-results 8 章)」「ハイライト設定の複製の更新漏れの可能性」を追記 |
| S-2 `docker ps` の絞り込み条件が未検証(M07〜M09) | 採用。3 つの `--filter` を検査するテストを追加(変異で落ちる) |
| S-3 `cleanup_all` が最初の失敗で残りを消さない | 採用。全件を試し、`finally` で閉じ、`ExceptionGroup` で送出。単体テスト 2 件 |
| S-4 13.5(ログの機密)・13.7 の一部が結合になし | **見送り**。結合では未確認で、api の単体テストが担当(README の「未実施」に 1 行)。**注意: 実装担当は「api の単体テストで確認した」とは確認していない**。単体テスト側は 0008・0011 の記録(機密センチネルを 200/400/404/503/500 と DEBUG・アクセスログ・ERROR ログで確認。`tests/search/routers/test_secret_output.py`)に基づく |
| S-5 test_86 のタイムアウト・接続エラーが「不安定」にならず失敗 | **コードは変えず、意図として明記**。応答が返らない失敗は 429 由来と裏付けられないので、失敗のままが正しい(docstring・README) |
| N-1 `make_long_text` の単体テストがない | 採用(8 件) |
| N-2 429 の裏付け集計が `operation=` で絞られない | **見送り**(HEAVY・MEASURE 限定・影響小。申し送り) |
| N-3 `ComposeControl` の許可リストが未検証(N04〜N06) | **見送り**(今回の変更範囲外の既存コード。申し送り) |
| N-4 SIT-94・95 が緩い assertion | 許容(設計が値を定めない箇所の観察。docstring に明記済み) |

## 最終の検証(メインが再実行)

| 検証 | 結果 |
| --- | --- |
| `apps/api`: `uv run pytest -q` | 5089 passed(R-B 後と同数) |
| `ruff check`・`ruff format --check`・`uv lock --check` | 問題なし(346 files) |
| 結合テスト全件(`LORELEY_IT_SEARCH_HEAVY=1`、`scripts/run-api-integration-test.sh`、`pytest-20261207-140730.log`) | **148 passed / 6 skipped(test_86 = MEASURE 未設定)/ 0 failed**、645.26 秒、終了コード 0。必須の機能テストの skipped は 0(S3) |
| IT の `ruff check`・`ruff format --check` | 通過(16 files) |
| 後始末 | `loreley-it` のコンテナ・`data/`・排他ロック・ポート占有なし。無関係な停止中 `opensearch-opensearch-1` は触っていない |
| `git diff ef99555..HEAD` の範囲 | apps/api は src(search 追加・main・config・common・infrastructure の最小変更)・tests・README のみ。`apps/web`・`.github`・`deploy`・`infra`・`scripts`・設計書に差分なし |

- 備考: `apps/api` の pytest を結合テストと同時に走らせたが、結合テストは全件成功した。
- MEASURE の実測(`test_86`)は、R-C の指摘対応(code-reviewer 分)の後に 1 回実行済み(0017: 6 passed)。今回の test-reviewer 対応は `test_86` に docstring のみ。

## 変更したファイル

tests/integration/api/{support.py(`cleanup_all`)、test_05_guards.py(29 → 78 件)、test_80_search.py(SIT-87 のメッセージ)、test_86_search_measurements.py(docstring)、README.md}、docs/v0.x/test-results/search-api-integration.md(最終実行の行)。

## 未対応事項・次にやること

1. タスクレビュー(task-reviewer)→ 指摘対応 → P8(push・PR・`ci-result`)。
2. 申し送り: 429 裏付けの `operation=` 絞り込み、`ComposeControl` の許可リストの単体テスト、13.5・13.7 の結合での確認。Linux の CI で安全条件が通るかは初回の CI で確認する。
