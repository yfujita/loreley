# 0019 タスクレビュー(TR)・R-C の限定再レビュー・SC 13 の観点の対応表

日付: 2026-12-07

## タスクレビュー(task-reviewer。HEAD bdba9fa)

判定「軽微な修正で完了可」。Critical なし。自分で実行して確認: `apps/api` 5089 passed・ruff・`uv lock --check`、IT の ruff・`test_05_guards.py` 78 passed、`git diff ef99555..HEAD` の範囲(apps/api の src は最小限・`apps/web`・`.github`・`deploy`・`infra`・`scripts`・設計書・Indexer・Crawler に差分なし、`admin/`・`server/`・`common/http/`・`reading.py`・`failure.py` の差分は空)、既存テストの削除・変更行(Admin の期待値を変えた行なし)、0000 が書き換えられていないこと、作業記録の連番(0000〜0018 に欠落・重複なし)、code-implementer とレビュアーの分離(audit)。案 29 件・R1〜R6・S1〜S4・ユーザー判断(digest)は守られている。

| 指摘 | 対応 |
| --- | --- |
| I-1 R-C の Important 修正が、同じレビュアーで再レビューされていない(プラン 5.2) | **採用(下の再レビュー)**。code-reviewer による限定再レビュー(`17ac89d..bdba9fa`)を実施した |
| I-2 STATUS.md に古い記載(S1 が「P6 で確認」のまま・28 行目の重複)と申し送りの抜け | **採用**。S1 を「解決済み」に移し、「最終報告で伝えること」の節を独立させ、別タスク候補を補った |
| S 0014・0015 に「満たした SC 13 の観点」の節がない | 採用。下の対応表を本書に書く |
| S PR 本文に Linux の CI での初回確認を書く | 採用(P8 の PR 本文に書く。CI 失敗でコード・テストを変えたら R6 の再レビュー) |
| N test-results 冒頭の「状態」が中間値(70 passed) | 採用(「最終は 3 章の 148 passed」と追記) |
| N 0016 のユーザー判断が audit から辿れない | 対応不要(AskUserQuestion の回答。0016・STATUS・README・test-results は一貫) |

## R-C の限定再レビュー(code-reviewer。`git diff 17ac89d..bdba9fa`)

判定「可」。前回の Important 3 件(I-1〜I-3)と Suggestion 3 件(S-1〜S-3)はすべて**解消済み**。新しい Critical・Important なし。実行して確認: IT の ruff・`test_05_guards.py` 78 passed・collect 154 件(README の件数と一致)。4 つのログ文言がアプリの現行の文言と一致すること、503 になる経路でログが出ない経路がないこと(`Failed` の生成は `failed_from_exception` と mget の `classify_failure` だけで、いずれも直後にログを出す)を確認した。

新しい指摘への対応(すべて小さい変更。メインが直接対応):

| 指摘 | 対応 |
| --- | --- |
| Suggestion: ログの文言とアプリ側の文言のずれを検知できない | **採用**。`test_the_log_markers_still_appear_in_the_application_sources`(アプリのソース 4 ファイルを文字列として読み、各文言と `READ_FAILED_LOG_MARKER` が含まれることを確認。アプリは import しない) |
| Suggestion: 接続先の `GET /`・エイリアスの失敗が `SyntheticWriteRefusedError` にならない | **採用**。`httpx.HTTPError`・`ValueError`・200 以外・dict でない応答を拒否(`SyntheticWriteRefusedError` に包む)にした。テスト 6 件(root・alias × 接続不可・JSON でない・500) |
| Nitpick: `ContainerStatsSampler` が OSError で止まる | 採用(`OSError`・`subprocess.SubprocessError` を捕捉) |
| Nitpick: `long_corpus` の判定中の例外で段階の文書がセッション終了まで残る | **見送り**(発生可能性が低く、`cleanup_all` が最後に消す。直すなら `pop_all` 方式) |

変更後の検証: IT の `ruff check`・`ruff format`、`test_05_guards.py` **85 passed**、collect 161 件(通常 142 + 19 は HEAVY・MEASURE)。README の件数を更新。結合テスト全件の再実行の結果は下の「再実行の結果」。

## SC 13.3・13.6 の観点の対応(0014・0015 の補足。実機の結果は test-results)

| 観点(SC 13) | 対応するシナリオ |
| --- | --- |
| クエリの意味(AND・cross_fields・フレーズ加点・並び・`source_ids`・`total`・`offset+limit`) | SIT-80〜85(`test_80_search.py`。10,001 件の Bulk は R5) |
| ハイライト(プレーン・`extract_failed` は `[]`・キーワードなしは先頭・`includes` との併用) | SIT-86・88 |
| 句読点・語区切りのない長い連続(digest が切られない・応答が壊れない) | SIT-87(実機の挙動は本文全体。0015・test-results 6 章) |
| 取得(全文・範囲・範囲外・`extract_failed`・404・大文字の ID は 400) | SIT-89〜91 |
| SEP-03 の直読みとの一致・Admin EP-01 との一致 | SIT-92 |
| 実パイプラインのスモーク・`title` の NFC | SIT-93(SAPI-U-13) |
| 結合文字・絵文字・長い URL(観察) | SIT-94・95([observed]。SAA-U-6・8) |
| 障害系(Crawler・Indexer 停止中も Search は正常、OpenSearch 停止中は 3 EP が 503 `retryable`、復旧後に正常) | AIT-90〜92 への追加(R4。停止の周回は増やしていない) |
| 5 MiB 級の検索(ハイライト)・取得・切り出し(200 か 429 由来の 503) | SIT-100〜102(`test_85`。HEAVY) |
| 負荷・取り合い・最悪ケース(合否なし) | SIT-110〜115(`test_86`。MEASURE) |
| 安全条件(書き込み先・削除・ログ集計の単体) | `test_05_guards.py`(スタック不要) |
| **13.5(ログの機密)・13.7 の一部(`ー`・半角カナ・全角空白のみ・257 コードポイント)** | 結合では**未確認**(api の単体テストが担当。`tests/search/routers/test_secret_output.py` ほか) |

## 再実行の結果(メイン)

`LORELEY_IT_SEARCH_HEAVY=1 caffeinate -i scripts/run-api-integration-test.sh`(`pytest-20261207-142822.log`): **155 passed(Admin 41 + Search 16 + 基盤 85 + 5 MiB 級 13)/ 6 skipped(`test_86` = MEASURE 未設定)/ 0 failed**、629.41 秒、終了コード 0。必須の機能テストの skipped は 0。後始末(`loreley-it` のコンテナ・`data/`・ロック・ポート占有なし)を確認。`apps/api` は前回(5089 passed)から変更なし。

## 未対応事項・次にやること

1. P8: push・PR 作成・`ci-result` の成功まで確認。PR 本文に、範囲・案の一覧の承認・実測の記録先・範囲外・Linux の CI での初回確認を書く。マージはユーザー。
3. 最終報告(STATUS の「最終報告で伝えること」)。
