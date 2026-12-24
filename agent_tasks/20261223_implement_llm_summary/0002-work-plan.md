# 作業プラン: OpenAI 互換 API によるサマリー生成

状態: ユーザーの承認待ち(planner が作成)

## 目的とゴール

`LlmClient` の実装として OpenAI 互換の `POST {BASE_URL}/chat/completions` クライアントを追加し、設定だけで接続先・キー・モデルを切り替えられるようにする。ワーカー・キュー・再走査・書き戻しは変えない。受け入れ基準は 0000 の完了条件(`summary_model` の確認は OpenSearch。0001)。

## 確定事項(0001 の判断と前提 1〜8 に追加)

1. `LlmClient`・`LlmFailure`・`LlmFailureKind`・`documents/summarization/` は変えない。HTTP ステータスと例外クラス名はクライアントがログに出す。
2. クライアントは 1 回だけ送り、再試行はワーカーに任せる。失敗の対応づけ:
   - タイムアウト(connect/read/write/pool)→ `TIMEOUT`
   - 接続不可・通信断・プロトコル異常 → `CONNECTION`
   - 2xx 以外(3xx を含む。リダイレクトは追わない)→ `PROVIDER_ERROR`
   - JSON 不正、`choices` なし、`content` が null・空白・文字列以外、`refusal` あり、`finish_reason=content_filter` → `PROVIDER_ERROR`
   - `finish_reason=length` で本文あり → 成功
3. 必須検査と形式検査は `summary_enabled=true` のときだけ。無効時は `DisabledLlmClient` のままで HTTP クライアントも作らない。
4. BASE_URL は http/https、ホストあり、認証情報・クエリ・フラグメントなし、ポート妥当。末尾の `/` は除く。
5. API キーに空白・制御文字・非 ASCII があれば起動時に拒否する(例外経由の漏洩防止)。
6. `trust_env` は httpx2 の既定(true)のまま(社内プロキシ・`SSL_CERT_FILE` のため)。
7. Compose の変数名: `INDEXER_SUMMARY_ENABLED`(既定 false)、`INDEXER_LLM_BASE_URL`、`INDEXER_LLM_API_KEY`、`INDEXER_LLM_MODEL`(既定は空)、`INDEXER_LLM_TIMEOUT_SECONDS`(既定 60)。
8. `extra_hosts` は追加せず、README に上書き例を「未確認」として書く。
9. 調査フェーズは置かない(`research/openai-compatible-api.md` で足りる)。

## 影響範囲

- `apps/indexer/src/loreley_indexer/`: `infrastructure/llm/openai_compatible.py`(新規)・`__init__.py`、`config.py`(3 項目・有効時の検証)、`main.py`(組み立て・クローズ・API キーを秘密値に登録)、`common/log_setup.py`(`httpx2`・`httpcore2` を ERROR 以上に制限)
- `apps/indexer/pyproject.toml`・`uv.lock`(`httpx2` を本番依存へ)、`Dockerfile`(コメント)
- `apps/indexer/tests/`: クライアントと HTTP スタブ(新規)、`test_config.py`、`test_main.py`、`test_startup_errors.py`、`common/test_log_setup.py`
- `deploy/compose/compose.yaml`・`.env.example`、`scripts/lib/it-common.sh`(結合テストで `INDEXER_SUMMARY_ENABLED=false` を固定。`.env` を引き継いで外部送信・課金するのを防ぐ)
- `apps/indexer/README.md`、`deploy/compose/README.md`
- 設計書: `indexer-architecture-v0.13.md`、`indexer-module-structure-v0.5.md`(新しい版。旧版は変えない)
- 変えない: api・web・mcp・crawler、OpenSearch のスキーマ、`system-design-v0.11.md`

## フェーズ

各フェーズの完了時に、メインが作業記録を作り `STATUS.md` を更新する。

### P0 準備(メイン)
- 作業ブランチ `feature/llm-summary` を作り、開始時点の SHA を記録する(レビューの比較基準)。
- 変更前に `cd apps/indexer && uv run pytest` の成功を確認する。

### P1 設計書の最小改訂(system-designer → document-reviewer)
- arch v0.13: 7 章の「未実装のため起動に失敗する」、起動時の検証、2.4 のログ制限対象、U-9(プロバイダは解消。モデル最適化・`failed` 遷移は未決)、改訂履歴。
- module v0.5: 4.5、4.3 の該当箇所、5.6、R9、M-11、「決めないこと」の表、改訂履歴。
- 完了条件: document-reviewer の Critical/Important が 0。現状説明に「プロバイダ未実装」が残らない。
- 検証: 旧版との `diff` が対象箇所のみ。

### P2 クライアント・設定・組み立て(code-implementer)
1. `httpx2` を本番依存へ移し `uv lock`(版は 2.16.0 のまま)。
2. クライアントとスタブのテスト。
3. `Settings` の項目と検証(`PydanticCustomError` の検証名だけを出し、値は出さない)。
4. `main.py` の組み立て・クローズ・秘密値登録、ロガー制限。
5. 「有効にすると必ず失敗する」前提の既存テストを直す。
- 検証(`apps/indexer`): `uv lock --check && uv run ruff check && uv run ruff format --check && uv run pytest`、`docker build -t loreley-indexer:llm-check .`、`docker run --rm loreley-indexer:llm-check python -c "import httpx2, loreley_indexer.main"`

### P3 Compose・スクリプト・README(code-implementer)
1. `compose.yaml`・`.env.example` に 5 変数(例のキーは空)。
2. `it-common.sh` で要約を無効に固定。
3. README: 外部送信(タイトルと本文先頭、既定 30,000 文字)と明示的有効化、OpenAI/Ollama/Claude の設定例、モデル切り替え、料金、`rewrite_mode=true` での生成・再生成、直らない失敗も再走査で繰り返し課金されうること(止めるには無効化して再起動)、タイムアウトは段階ごと、Ollama の切り詰めと `OLLAMA_CONTEXT_LENGTH`、Claude 互換は検証用途、キーは `docker inspect`・`compose config` で見えること。
- 検証: `cd deploy/compose && docker compose --env-file .env.example config | grep -E "SUMMARY_ENABLED|LLM_"`、`bash -n scripts/lib/it-common.sh`、`scripts/run-indexer-integration-test.sh`、`scripts/run-crawler-integration-test.sh`。シェルで `INDEXER_SUMMARY_ENABLED=true` を付けても、結合テストのコンテナ内が `false` であること。

### P4 レビュー
- `code-reviewer`・`test-reviewer`(並列)、README は `document-reviewer`。UI 変更がないため `web-ui-reviewer` は省略。
- 比較基準は P0 の SHA。重点: 秘密情報・本文の漏洩、無効時に通信しない、二重リトライなし、例外の対応づけ。
- Critical/Important は修正して再レビュー・再検証。Suggestion/Nitpick は対応可否を記録。
- test-reviewer の変異確認中は結合テストと Docker ビルドをしない。

### P5 実 API 確認(メイン)
- ユーザー作業: `deploy/compose/.env` に `INDEXER_LLM_API_KEY=...` だけを設定する(なければ `.env.example` をコピー)。キーはチャットに貼らない。未設定なら `blocked` にして依頼する。
- 安全: `.env` を開かない・表示しない。`.env` を読む状態で `docker compose config` や環境変数を出す `docker inspect` をしない。有効化・BASE_URL・MODEL・文書ディレクトリ・ポート・サブネットはシェルの環境変数で渡す。プロジェクト名は `loreley-llm-check`。他のコンテナは止めない。サンプルは機密を含まない短い文書 3 件程度(日英)。
- 手順:
  1. 無効で起動・クロールし、`disabled` と検索できることを確認。
  2. 有効・`https://api.openai.com/v1`・存在しないモデル名で Indexer を作り直し `rewrite_mode=true`。`pending` のまま、ログは `PROVIDER_ERROR` とステータスのみ。
  3. `gpt-6-luna` に変えて作り直す。再走査で `generated`。OpenSearch の `summary`・`summary_model`、Search API と Search View のサマリーを確認。
  4. もう一度 `rewrite_mode=true` で再生成を確認。
  5. ログにキー・本文・サマリーがないこと(一致件数だけ表示)。
  6. Ollama・Claude は使える環境があれば 1 件。なければ「未確認」。
  7. `docker compose -p loreley-llm-check down -v`。
- 完了条件: 1〜5 と 7 が成功し、モデル・件数・所要時間・未確認点を記録。コードを直したら P2 の検証と P4 の該当分をやり直す。

### P6 PR 作成(メイン)
- キーや `.env` が差分にないことを確認してコミット・push、PR 作成(`Closes #143`)。`gh pr checks` で `ci-result` 成功。マージはユーザー。

### P7 タスクレビュー(task-reviewer)
- 外部送信と秘密情報を扱うため実施。Critical/Important は差し戻して修正し、CI 成功を確認して再レビュー。

## テスト方針

通常の CI は 127.0.0.1 の HTTP スタブだけを使う。

| 観点 | 内容 |
| --- | --- |
| リクエスト | パス、本文は `model` と `messages` だけ、キーありで Bearer、なしで `Authorization` なし、末尾 `/` |
| 正常応答 | 本文とモデル識別子。`model` がなければ設定値。`length` でも本文があれば採用 |
| 失敗 | 401・404・429・500・3xx、通信断、接続不可、タイムアウト、不正な応答。送信は 1 回だけ |
| 漏洩 | DEBUG でもキー・プロンプト・生成結果・エラー応答がログと例外に出ない |
| ロガー | 制限名が実際の httpx2・httpcore2 のロガー名と一致 |
| 設定 | 無効時は未設定・不正値でも起動。有効時は欠落・空・不正形式で起動失敗(値は出ない) |
| 組み立て | 無効時は通信なし。有効時はスタブで `pending` → `generated`。停止時にクローズ |
| 既存 | 要約・登録・競合・依存ルールのテストを維持 |

## リスクと対策

- 直らない失敗の繰り返し課金: 既存方針(K64)は変えず、README に注意と止め方を書く。
- 推論が遅く 60 秒でタイムアウト: 設定(上限 600)で変更。P5 の所要時間を記録。
- 停止時に応答待ちが 10 秒超: `pending` のまま残り次回再開。README に書く。
- 結合テストが実 API を呼ぶ: `it-common.sh` で固定。手動起動には効かないので README に書く。
- ロールバック: 無効に戻して Indexer を作り直す。コードは revert(スキーマ変更なし)。

## 未解決事項

- Claude で `max_tokens` を省略できるか、macOS の Docker から 127.0.0.1 の Ollama に届くか、`<think>` が本文に混ざるか。
- `failed` への遷移、入力上限、モデル最適化は対象外(U-9)。
