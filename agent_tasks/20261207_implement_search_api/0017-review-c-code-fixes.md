# 0017 R-C(code-reviewer)の指摘と対応

日付: 2026-12-07
比較基準: R-B 完了 `ad3cc39` から `17ac89d`(P6a〜P7)。code-reviewer の判定「修正後可」(Critical なし・Important 3・Suggestion 3・Nitpick 2)。対応は code-implementer(レビュアーと別)、文書はメイン。確認済みで問題なしの観点: 期待値の独立性、合成文書の安全条件(`it-search-`・所有の二重チェック・term の完全一致・refresh と残存 0 件・エイリアス経由の create・2 段の後始末)、test_90 の既存期待値の変更なし、skip の条件(S3)、機密(SC 11.2)、docker は引数リスト・`loreley-it` のみ、変更範囲(apps/api の src・Admin・設計書・.github・compose に差分なし)、README・test-results の数値。

## 指摘と対応

| 指摘 | 対応 |
| --- | --- |
| I-1 S1 の「429 以外の最終失敗」が `opensearch read failed` の行しか見ない(`rejected a request`・`mget had failed documents`・`unreadable fields` を数えない) | **採用**。集計を純粋関数 `count_read_failures` に分け、4 文言を `other` に数える(文言は実装で確認し文字列で持つ。出典を support.py と README に記載)。実測は余りの 429 の行数を `[observed]` に出す。単体テスト(試料の行)を追加 |
| I-2 実測の `long_corpus` が途中の `AssertionError` をすべて握りつぶす | **採用**。段階を止めるのは「不安定と判定した」ときだけ。S1 違反・書き込み失敗・安全条件の拒否は再送出して失敗 |
| I-3 1 段目が不安定だと実測全体が失敗する | **採用**。1 段目が不安定でもその段階を採用し、理由を `[observed]` に記録(2 段目以降は 1 つ前の段階) |
| S-1 `verify_loreley_it_opensearch`: localhost が `::1` に解決されうる・service ラベル未確認 | **採用**。ホストは `127.0.0.1` のみ(localhost は拒否)、`com.docker.compose.service=opensearch` を確認、`GET /` の `name` と `Config.Hostname` を照合(実機で一致を確認。macOS・compose v2.3.3)。拒否の単体テスト `test_05_guards.py` を 29 件追加(スタック不要) |
| S-2 `wait_for_idle` が裏付けのない 503 も待つ | **採用**。503 を回復待ちにするのは HEAVY・MEASURE が有効なときだけ(通常は Admin の既存の挙動のまま)。観測した 503 の回数を時間切れのメッセージに出す |
| S-3 `ContainerStatsSampler` の失敗時の扱い | **採用**。失敗時に 1 秒待ち、例外を捕捉して失敗回数を `summary` に出す |
| S-4 digest 256 行の実測スクリプトが残っていない | **一部採用**。スクリプトは残さず(使い捨て)、test-results 6 章に「スクリプトは保存していない・再現条件・設計書の改訂で使うときは再測定を勧める」を明記 |
| N-1 「256 = 8×7×4」の算術 | 採用(8 種に訂正) |
| N-2 README の古い記述 | 採用(結合テスト README 5 行目・結果の見方、apps/api/README の再試行の説明を実装(429・500・502・503・504・接続エラー・`OPENSEARCH_MAX_RETRIES`)に合わせた) |

## 変更したファイル

tests/integration/api/{support.py,test_86_search_measurements.py,README.md,test_05_guards.py(新規)}、apps/api/README.md、docs/v0.x/test-results/search-api-integration.md。アプリ・Admin・設計書の変更なし。

## 検証

- メイン: IT の `ruff check`・`ruff format --check`(16 files)通過、`test_05_guards.py` 29 passed(スタックなし)、後始末(`loreley-it` の残りなし・`data/` なし・ロックなし・ポート空き)確認。
- 実装担当の実機: 通常の全件(スクリプト経由)**86 passed / 19 skipped(HEAVY・MEASURE の 13+6。環境変数未設定のため意図どおり)/ 0 failed**、515 秒。HEAVY の `test_85` 13 passed(99.8 秒。429 由来の 503 が 1 件・api ログの `status=429` 1 行・`other` 0)。MEASURE の `test_86` 6 passed(893.7 秒。全段階が安定、`final_failures_other` 全 23 フェーズで 0)。
- 確かめていない: 別アプリが 127.0.0.1:9200 を使う状態での拒否(単体テストの模擬のみ)、Linux・Docker Desktop 以外でノード名がホスト名になる前提、S1 違反が 2 段目以降で起きたときの失敗(コードの変更のみ)、1 段目が不安定になる経路(実機では起きなかった)。`ps` の `caffeinate -i -t 300`(PID 62306)は本作業が起動したものではない。

## 未対応事項・次にやること

1. test-reviewer(R-C)。結合テストが対象のため、Docker・結合テストは回させない(静的レビューと、`test_05_guards.py`・純粋なヘルパへの変異確認のみ)。
2. 指摘対応後のメインによる最終の全件再実行(HEAVY あり)。
3. タスクレビュー → P8。
