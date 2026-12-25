# 要件確認

## 実施した作業

- `requirements-clarifier` で 0000 を実装・設計書と照合した。
- `web-researcher` で外部仕様を調査した: `research/openai-compatible-api.md`(現在の判断根拠)。

## 確定した判断(2026-12-23、ユーザー回答)

- モデル識別子(`summary_model`)は OpenSearch で確認する。Search API・Web UI は変更しない(完了条件の「検索結果で確認」はサマリーを指し、モデル識別子は含まない)。
- OpenAI 実 API の確認は、ユーザーが `deploy/compose/.env`(gitignore 済み)に API キーを設定し、エージェントがサンプル文書数件で行う。キーはチャットに貼らない。
- Ollama・Claude の利用可能な環境は回答がなかった。使える環境がなければ「未確認」と記録する。

## 前提として置く事項(プランに明記する)

1. SDK は使わず `httpx2` を直接使う(`infrastructure.llm`)。
2. `LLM_BASE_URL` は `/v1` まで含む値。`http://` も可。認証情報入りの URL は拒否する。
3. 有効時は BASE_URL と MODEL を起動時に必須とする(形式の検証のみ。通信はしない)。空文字は未設定扱い。
4. API キーは任意。未設定なら `Authorization` を送らない。
5. `summary_model` は応答の `model`、なければ設定値。
6. 送るのは `model` と `messages` だけ。
7. 空・拒否・形式不正は失敗。長さで打ち切られても本文があれば採用する。
8. ログには失敗種別・HTTP ステータス・例外クラス名まで。応答本文・例外メッセージは出さない(0000 の明示を優先)。API キーは `configure_logging` の秘密値に加え、`httpx2` のロガーも制限する。

## 調査の要点

- `gpt-6-luna` は実在し、Chat Completions に対応する。
- Ollama は入力超過時に黙って切り詰めることがある(`/v1` からは変更不可。`OLLAMA_CONTEXT_LENGTH` などで設定)。README に注意を書く。
- httpx2 2.16.0 のタイムアウトは段階ごと(全体の期限なし)。`trust_env=True` が既定。
- 未確認: Claude で `max_tokens` を省略できるか、macOS の Docker から 127.0.0.1 待ち受けの Ollama に届くか、`<think>` が content に混ざるか。実機確認の対象で、実装は止めない。

## 次にやること

- planner で作業プランを作り、ユーザーの承認を得る。
