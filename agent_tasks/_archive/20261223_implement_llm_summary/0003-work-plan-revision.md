# 作業プランの改訂(レビュー指摘への対応)

ユーザーが提示したプランレビュー(88 点。I-01〜I-04、S-01〜S-03)を確認し、「指摘が適切であれば対応して」の指示に従い全件を反映する。この指示をプランの承認として扱う。
有効なプランは `0002-work-plan.md` に本書の差分を適用したもの(矛盾する箇所は本書が優先)。

## 指摘ごとの判断

| ID | 判断 | 根拠 |
| --- | --- | --- |
| I-01 出力トークン上限 | 採用 | OpenAI・Ollama・Claude の互換 API が `max_completion_tokens` に対応(research 3・4 章)。0001 の前提 6(`model` と `messages` だけ)を変更 |
| I-02 キーの露出 | 採用 | シェルの環境変数は `--env-file` より優先される |
| I-03 検証環境の保護 | 採用 | 残ったインデックスの `pending` 文書が再走査で外部送信されうる |
| I-04 停止時の競合 | 採用 | `worker.stop()` の join は 10 秒で打ち切り。`SummaryProcessor` は停止要求後も書き戻しを 1 回試行する。0002 の「`pending` のまま残る」は不正確 |
| S-01 応答サイズ上限 | 採用 | 定数のみ(設定は増やさない) |
| S-02 `summary_model` の型 | 採用 | |
| S-03 HTTP の注意 | 採用 | README への記載のみ |

## プランへの差分

### 設定とリクエスト(I-01)
- `LORELEY_INDEXER_LLM_MAX_COMPLETION_TOKENS`(整数 1〜128000、既定 4096。仮値で実測後に調整)。Compose は `INDEXER_LLM_MAX_COMPLETION_TOKENS`。
- リクエスト本文は `model`・`messages`・`max_completion_tokens`。
- 推論トークンも上限に含まれる。`finish_reason=length` で本文が空なら `PROVIDER_ERROR` とし、ログに打ち切りと分かる固定文を出す。再走査で繰り返し課金されるため、README に「値を上げる」対処を書く。`length` で本文があれば採用。

### 応答の扱い(S-01・S-02)
- 応答はストリーム読み込みし、展開後 2 MiB を超えたら打ち切って `PROVIDER_ERROR`。
- `model`: 空でない文字列は採用。欠落・null・空白のみは設定値。それ以外の型は `PROVIDER_ERROR`。
- `refusal` はキーの有無でなく、null・空文字以外の値が入っているかで判定する。

### 停止時(I-04)
- P2 に、LLM の応答待ち中に停止するテストを追加する。確認するのは、クライアントを閉じたときの挙動、ログ(内容が漏れない)、文書が `pending` か正しい `generated` に収束すること、停止要求後に追加の LLM 呼び出しがないこと。
- 結果を見て停止時の仕様を確定し、記録と README に書く。既存ワーカーの変更が必要と分かった場合は、実装前にユーザーに確認する。

### 結合テストと検証コマンド(I-02)
- `it-common.sh` は `INDEXER_SUMMARY_ENABLED=false`、`INDEXER_LLM_BASE_URL`・`API_KEY`・`MODEL` は空、`TIMEOUT_SECONDS=60`、`MAX_COMPLETION_TOKENS=4096` をすべて export する。
- `compose config` の検証は `env INDEXER_LLM_API_KEY=dummy` などで LLM の変数をすべて上書きしてから実行する。
- 固定の確認は、シェルにダミーのキーと有効化を設定して行う(実キーは使わない)。

### 実 API 確認(I-03)
- 起動前に、プロジェクト `loreley-llm-check` のコンテナ(停止中を含む)・ボリューム・ネットワークがないこと、ポートとサブネットが競合しないことを確認する。あれば削除せず中止してユーザーに報告する。
- 途中で失敗しても、今回自分が作った環境は `down -v` で片付ける。

### README(S-03)
- 外部 LLM には HTTPS を使う。HTTP は信頼できるローカル・閉域環境だけ。環境変数のプロキシ設定により、プロキシ経由で通信することがある。

### 設計書(P1)
- 上記の上限設定・応答サイズ上限・応答の扱いも v0.13 / v0.5 に含める。
