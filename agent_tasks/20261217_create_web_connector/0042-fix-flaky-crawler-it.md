# 0042 Crawler の結合テストのタイミング依存の失敗を直す

日付: 2026-12-19
担当: メインエージェント

## 事象

PR #124(head `98d16f1`)の CI で `it (crawler)` が失敗した(39 件成功、1 件失敗)。`test_60_web_indexing.py::test_recrawl_without_changes_is_unchanged_with_and_without_last_modified` の 2 回目のクロールの起動が、409 `lock_held` になった。ロックを持つジョブは 1 回目のジョブで、状態は `succeeded`。

## 原因

ロックの解放は、ジョブ記録が終端になった後に行われる。共通の `run_crawl`(`tests/integration/crawler/support.py`)は解放を待たずに戻るので、続けて起動すると 409 になりうる。このテストは PR-1 で足したもので、PR #124 の変更とは関係しない。

## 対応

`run_crawl` で `wait_for_lock_released` を呼ぶ。テストのコードだけの変更で、本体は変えていない。PR #124 の CI を通すために必要なので、同じ PR に含める。

## 検証

`scripts/run-crawler-integration-test.sh` は 40 件成功。`tests/integration/crawler` の ruff check・format 成功。

## 次にやること

- push して CI の成功を確かめ、ユーザーがマージする
