# PR #145 の外部レビューへの対応

## 概要

ユーザーから渡された PR #145 のレビュー(91 点。Important 1、Suggestion 2)を確認し、3 件とも対応した。比較基準は `1b168bd`。

| 指摘 | 対応 |
| --- | --- |
| I-01 `error.type`・`error.code` の形の検査では、機密の語を防げない | 正規表現をやめ、既知の値の一覧 `KNOWN_ERROR_LABELS` にある値だけを出す |
| S-01 2xx の本文の読み取りに全体の期限がない | `LLM_TIMEOUT_SECONDS` を本文の読み取りの期限にも使い、超えたら `TIMEOUT` |
| S-02 単独のサロゲートを含む応答を受理する | `content`・`model` が UTF-8 にできなければ `PROVIDER_ERROR` |

修正前に、足したテスト 4 件が失敗することを確認した。

## 判断

- S-01 はレビューで必須でないとされたが、少しずつ届く応答でワーカーが占有され続けるため入れた。設定項目は増やしていない。期限は本文が届くたびに確かめるので最大で約 2 倍かかり、ヘッダーまでの時間は含まない(ヘッダーが少しずつ届く場合は、引き続き段階ごとのタイムアウトだけ)。
- 一覧の値の出典: `api_error`・`not_found_error` は Ollama(`research/openai-compatible-api.md`)。`credit_balance_exhausted`・`insufficient_quota` は実 API でも観測した。ほかは https://developers.openai.com/api/docs/guides/error-codes (2026-12-25 に HTML を取得し、値が載っていることを確認)。
- code-reviewer の指摘(Important 1: 支出上限・レート制限の値の抜け、Suggestion 1: 構成書 R9 の旧表現、Nitpick: テスト名)は対応した。Nitpick の「`type` 側のテストは一部の値だけ」は、`code` と同じ関数を通るので対応しない。
- 一覧にない値は `-` になる。原因の区別には HTTP ステータスも使える。

## 変更したファイル

- `apps/indexer/src/loreley_indexer/infrastructure/llm/openai_compatible.py`
- `apps/indexer/tests/infrastructure/llm/test_openai_compatible.py`
- `apps/indexer/README.md`、`deploy/compose/README.md`、`deploy/compose/.env.example`
- `docs/v0.x/system-design/indexer/indexer-architecture-v0.13.md`、`indexer-module-structure-v0.5.md`(この PR で作った版なので、その版を直した)

## 検証

- `ruff check`・`ruff format --check` 成功、Indexer の pytest 2300 件成功
- 結合テストと実 API の確認はローカルでは再実行していない(結合テストは PR の CI で確認する)

## 未対応事項

`STATUS.md` の未解決事項から変化なし。
