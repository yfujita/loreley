# 20261223_implement_llm_summary

GitHub Issue: [#143 Indexer: OpenAI 互換 API によるサマリー生成を実装する](https://github.com/yfujita/loreley/issues/143)

## 背景・目的

実際の LLM に接続して文書のサマリーを生成し、Search View での表示や検索品質への効果を検証できるようにする。

## 要件

### 現状(As-Is)

- Indexer には、サマリー生成用のプロンプト、非同期ワーカー、有界キュー、再走査・リトライ、OpenSearch への書き戻しが実装されている。
- 実際の LLM プロバイダは未実装で、`DisabledLlmClient` を使用している。`SUMMARY_ENABLED=true` にすると起動できない。

### あるべき姿(To-Be)

- OpenAI API を設定すると、文書のサマリーが非同期で生成され、サマリーとモデル識別子を OpenSearch と検索結果で確認できる。
- 接続先・API キー・モデル名を、コード変更なしに切り替えられる。

### 具体的にやること

- 既存の `LlmClient` インターフェースを実装する OpenAI 互換 API クライアント(例: `OpenAICompatibleLlmClient`)を追加する。
- API は `POST /v1/chat/completions` を使用する。OpenAI を最初の実接続先とし、接続先・認証情報・モデル名を変えることで、Ollama や Claude の OpenAI 互換エンドポイントにも接続できる最小限の共通実装を目指す。
- 設定と Compose から、次の項目を指定できるようにする(名前は案)。
  - `LORELEY_INDEXER_SUMMARY_ENABLED`(既存。既定は false のまま)
  - `LORELEY_INDEXER_LLM_BASE_URL`
  - `LORELEY_INDEXER_LLM_API_KEY`
  - `LORELEY_INDEXER_LLM_MODEL`
  - `LORELEY_INDEXER_LLM_TIMEOUT_SECONDS`(既存)
- 有効時は設定の妥当性を起動時に確認し、無効時は LLM への通信を行わない。認証不要のローカルの接続先も設定できるようにする。
- 既存のサマリー生成フローを再利用し、LLM の出力テキストとモデル識別子を `summary`・`summary_model` に保存する。成功時は `summary_status=generated` に遷移する。
- 接続失敗・タイムアウト・API エラー・不正な応答は、既存の `LlmFailure` 等の契約に沿って扱う。SDK と既存ワーカーの二重リトライを避け、失敗時は既存の `pending`・再走査の仕組みを利用する。
- API キー、文書本文、プロンプト、生成結果、プロバイダの生のエラー応答などを、ログ・例外に漏らさない(既存の R9 を維持する)。
- 外部 LLM に本文が送信されることを明記し、明示的な有効化を必須とする。
- モデル・プロバイダ固有のオプション(reasoning effort、temperature など)は共通で必須にせず、必要に応じて対応を検討する。

## 対象範囲

- Indexer の LLM クライアント・設定
- Docker Compose、環境変数のサンプル
- Indexer のテスト
- Indexer・Compose の README、必要な設計書

## スコープ外

- 独自の Claude Messages API などのプロバイダ専用機能
- Embedding・ベクトル検索
- サマリー用の新規ジョブ管理や Admin View の設定画面
- プロンプトやモデルの最適化、大規模な検索品質評価(まず生成できる状態にする)

## 制約・前提条件

- サマリー生成は既定で無効のままとする。
- 通常の CI は、外部 API や実 API キーに依存させない。
- 動作確認には、機密情報を含まないサンプル文書を使う。

## 完了条件

- [ ] LLM 未設定・サマリー無効の既存構成が引き続き動作する。
- [ ] OpenAI API を設定してクロールすると、抽出済み文書が非同期で `pending` から `generated` になり、生成されたサマリーとモデル識別子を OpenSearch と既存の検索結果から確認できる。
- [ ] 接続先、API キー、モデル名をコード変更なしに切り替えられる。
- [ ] 既存文書のサマリー生成・再生成を `rewrite_mode=true` のクロールで行えることを確認する。
- [ ] ローカル HTTP スタブなどで、正常応答、認証・HTTP エラー、通信断、タイムアウト、空・不正な応答、秘密情報の非漏洩をテストする。既存の要約・登録・競合処理のテストを維持する。
- [ ] OpenAI の実 API で、機密情報を含まないサンプル文書を使った動作確認を行う。Claude / Ollama は利用可能な環境で互換性を確認し、未確認点や制限を記録する。
- [ ] Indexer・Compose の README、環境変数のサンプル、必要な設計書を更新する。起動手順、モデルの切り替え、再生成、料金・外部送信の注意点を記載する。

## 成果物

- OpenAI 互換 API クライアントの実装・テスト・compose・README・設計書の変更(PR)

## 補足・参考情報

- 初回の検証モデルは `gpt-6-luna` を候補とするが、モデルは固定せず設定で選べるようにする。
- [Indexer README(要約)](https://github.com/yfujita/loreley/blob/main/apps/indexer/README.md#7-要約)
- [既存の LlmClient](https://github.com/yfujita/loreley/blob/main/apps/indexer/src/loreley_indexer/infrastructure/llm/client.py)
- [OpenAI Chat Completions API](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create/)
- [Claude OpenAI SDK 互換 API](https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk)(検証用途向けの互換レイヤーであり、完全互換や本番利用の保証を前提にしない)
- [Ollama OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility)
