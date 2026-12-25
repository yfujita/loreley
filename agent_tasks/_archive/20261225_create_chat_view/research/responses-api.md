# OpenAI Responses API の外部仕様調査(Chat API の Tool ループ向け)

このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-25
- 依頼の要旨: Chat API が Responses API(`gpt-6-luna`)を使い、LLM が選んだ Tool を `chat` が MCP クライアントとして実行するための仕様。実 API は呼んでいない
- 対象バージョン: OpenAI 公式ドキュメント(調査日時点)、openai-python の main(型定義)、Ollama の main と公式ドキュメント、vLLM の main と latest ドキュメント、LM Studio のドキュメント
- 前提にした既存調査: `llm-streaming-and-tools.md`(同じディレクトリ)。本書は差分だけを書く
- 注意: ページは `WebFetch`(別モデルの要約)経由で読んでいる。引用は返ってきた原文の断片で、ソースの挙動は要約に依存する

## 結論

1. ストリームの終端は `response.completed` / `response.incomplete` / `response.failed` / `error`。**正常完了は `response.completed` の受信だけ**とする。`[DONE]` に頼らない。終端イベントなしの終了は中断として扱う。
2. Tool 定義は平らな形 `{type:"function", name, description, parameters, strict}`。**Responses は `strict` を省くとスキーマを strict に正規化しようとする**。MCP の JSON Schema(任意引数あり)をそのまま使うなら `strict: false` を明示する。
3. 保存しない使い方は `store: false`。`previous_response_id` は使わず、`input` に「元の入力 + 各応答の全出力項目 + `function_call_output`」を順に足して送り直す。推論項目の `encrypted_content` は既定で返る。
4. `gpt-6-luna` の effort は `none`/`low`/`medium`(既定)/`high`/`xhigh`/`max`。Responses なら Tool と併用できる。出力上限は `max_output_tokens`(推論を含む)。`temperature`・`top_p` は effort が `none` 以外なら送らない。
5. 互換サーバーの `/v1/responses` は差が大きい。Ollama は非ステートフルのみで、`tool_choice`・`parallel_tool_calls`・`strict` を使わず、`response.incomplete` を出さない(長さ切れを検出できない可能性)。vLLM は版依存の不具合がある。「OpenAI 互換なら動く」とは言えない。

止めた理由: 全論点に公式・一次の根拠が付いた(3周)。残りは実機確認。

## 設計文書への影響(解釈)

`chat-api-architecture-v0.1.md` の 5.1〜5.3 は Chat Completions 前提なので、次の置き換えが要る。

| 現行 | Responses API では |
|---|---|
| `POST /chat/completions`、effort `none` | `POST /responses`。effort は任意設定にできる |
| `messages` の `system` / `tool` | `instructions`(または system/developer の入力)と `function_call` / `function_call_output` 項目 |
| `index` ごとに断片を連結 | `response.output_item.done` の完成した項目を使う |
| `finish_reason` + `[DONE]` | 終端イベントの種類と `incomplete_details.reason` |
| `store` は送らない(5.1 の表) | **`store: false` を必ず送る**(省くと保存される) |
| 最後の1回は `tool_choice: "none"` | OpenAI では有効。Ollama は使わないので、`tools` を省く方式も比較する(OpenAI で `tools` なし + 過去の `function_call` 項目が通るかは未確認)。どちらでも、最後の応答に `function_call` が来たら実行せず失敗扱いにする |
| 3.6「途中の文」 | 出力の `message` に `phase`(`commentary` / `final_answer`)が付く。判別の補助に使える。ただし互換サーバーは出さない前提で、現行の規則も残す |

## 論点ごとの根拠

### 1. ストリーミング

| 内容 | 根拠 | 確度 |
|---|---|---|
| 主なイベント: `response.created`、`response.in_progress`、`response.output_item.added/done`、`response.content_part.added/done`、`response.output_text.delta/done`、`response.function_call_arguments.delta/done`、`response.refusal.delta/done`、`response.reasoning_summary_text.*`、`response.completed`、`response.incomplete`、`response.failed`、`error`(union は59種) | [O1][T1] | 高 |
| 完了まで本文は暫定。"The `response.output_text.done` event finalizes one text part; it does not confirm that the whole response succeeded." | [O1] | 高 |
| `response.incomplete`・`response.failed`・`error` は別々に扱う。"The iterator can return without an exception even when the response is unfinished." | [O1] | 高 |
| 終端の3イベントは `response`(Response 全体)と `sequence_number` を持つ | [T1] | 高 |
| `error` イベントは `code`(任意)・`message`・`param`(任意)・`sequence_number`。`{"error":{...}}` の入れ子ではなく最上位にある | [T2] "Emitted when an error occurs." | 高(型定義) |
| `status`: `completed`/`failed`/`in_progress`/`cancelled`/`queued`/`incomplete`。`incomplete_details.reason`: `max_output_tokens`/`max_messages`/`content_filter`/`steered`/`reasoning_deadline_exceeded` | [T3] | 高 |
| `response.error.code`: `server_error`、`rate_limit_exceeded`、`invalid_prompt` など。型の列挙に `context_length_exceeded` はない | [T4] | 高(型定義) |
| `usage`(終端の `response.usage`): `input_tokens`(`cached_tokens`・`cache_write_tokens`)、`output_tokens`(`reasoning_tokens`)、`total_tokens`。`stream_options.include_usage` に相当する指定は不要(解釈) | [T5] | 高 |
| 200 の後にも接続エラー・タイムアウトは起こりうる | [O6] | 高 |

解釈:
- 未知のイベントと未知の出力項目は無視する。ただし項目は次の入力へそのまま返す(論点3)。
- `error` の後に `response.failed` が続くことがある([C1])。最初の失敗で打ち切る。
- `code` は自由な文字列として扱う。
- openai-python の SSE 処理は `[DONE]` があれば打ち切る [T6] が、OpenAI の Responses が `[DONE]` を送るかは確認していない。Open Responses 仕様では任意 [X1]、Ollama の Responses は送らない [L3]。

### 2. function calling

| 内容 | 根拠 | 確度 |
|---|---|---|
| 定義は `type:"function"`・`name`・`description`・`parameters`・`strict`(Chat Completions の `function` の入れ子はない) | [O2] | 高 |
| "If you omit `strict`, the default depends on the API: Responses requests will attempt to normalize your schema into strict mode when possible." 不可能なら non-strict に落ち、応答の tool に `strict: false` が出る | [O2] "Strict mode" | 高 |
| strict の条件: 全 object に `additionalProperties: false`、全プロパティを `required`、任意値は型に `"null"` を足す。`strict: true` で違反すると拒否 | [O2] | 高 |
| 呼び出し: 出力項目 `function_call`(`call_id`・`name`・`arguments`(JSON 文字列)・`id`・`status`・`namespace`) | [O2][T7] | 高 |
| 結果: 入力項目 `{type:"function_call_output", call_id, output}`。`output` は通常文字列 | [O2] | 高 |
| 配信: `output_item.added`(`name`)→ `function_call_arguments.delta`(`item_id`・`output_index`)→ `.done` → `output_item.done`(`call_id` を含む完成形) | [O2] | 高 |
| `parallel_tool_calls: false` で "exactly zero or one tool is called" | [O2] | 高 |
| `tool_choice`: `auto`(既定)/`required`/関数指定/`allowed_tools`/`none` | [O2] | 高 |

MCP の Schema(`apps/mcp/src/loreley_mcp/tools.py` を確認): `search_documents` と `get_document` は任意引数(`source_ids`・`limit`・`offset`・`max_length`)を持つ。

解釈: `inputSchema` を `parameters` に入れ、`strict: false` を明示する。正規化がどう書き換えるかは公式に詳細がなく、任意引数が必須化される可能性があるため。non-strict では引数がスキーマに合う保証がないので、`chat` 側の検査(設計 3.2)は残す。

### 3. 保存しない使い方と Tool ループ

| 内容 | 根拠 | 確度 |
|---|---|---|
| "Response objects are saved for 30 days by default."。`store: false` で無効 | [O4] | 高 |
| `/v1/responses` の application state は既定30日。学習には使わない(opt-in しない限り)。不正監視ログは `store` と別で最大30日。ZDR 組織では `store` は常に false 扱い | [O5] | 高 |
| プロンプトキャッシュは暗号化テンソルを GPU ローカルに最長24時間置くことがある | [O5] | 高 |
| "Reasoning output items include encrypted content by default"。`include: ["reasoning.encrypted_content"]` は不要(互換のため受け付ける) | [O3] "Stateless" | 高 |
| Tool 呼び出しと共に返った推論項目は、結果と共に返す。"include the original input and all output items from each response in the input of the next request." 順序は保つ | [O3] | 高 |
| 配信では `output_item.added` の `encrypted_content` が不完全なことがあるので、`output_item.done` の項目を使う | [T8] | 高 |
| 推論項目を変えて返すと `invalid_encrypted_content` | [O6] | 高 |
| `phase` は手動で履歴を返すとき保持する | [O3][T9] | 高 |
| `previous_response_id` + `store:false`: WebSocket では接続内キャッシュだけが頼りで、無ければ `previous_response_not_found`。HTTP で `store:false` のとき使えるとする記述は確認できなかった | [O7] | 中 |
| `previous_response_id` を使っても、過去分の入力トークンは課金される | [O4] | 高 |

解釈: HTTP + `store:false` では `previous_response_id` を使わない。出力項目は未知のフィールドも落とさず生の JSON のまま返す(型に詰め替えない)。`store:false` は「提供者が一切保持しない」ではないことを README に書くとよい(不正監視ログ)。

### 4. gpt-6-luna、上限、拒否、エラー

| 内容 | 根拠 | 確度 |
|---|---|---|
| effort: `none`〜`max`、既定 `medium`。Chat Completions/Responses/Batch に対応。context 1,050,000 / 入力 922,000 / 出力 128,000 | [M1] | 高 |
| "Function calling in Chat Completions works only when reasoning effort is `none`."。Tool は Responses を使う | [M1] | 高 |
| 出力上限は `max_output_tokens`。"including reasoning tokens"。超えると `status: incomplete`・`reason: max_output_tokens` で、出力が空のこともある | [O3] | 高 |
| 推論モデルのサンプリング指定は、条件外だと 400("remove both sampling fields")。Luna は effort `none` のときだけ使えるという整理は移行ガイドの検索要約による | [O3]、検索要約 | 中 |
| 拒否は `message` の content に `{type:"refusal", refusal}`。配信は `response.refusal.delta/done`。`status` は completed でも拒否でありうる(解釈) | [T9][T10][O8] | 高 |
| コンテキスト超過: コードは `context_length_exceeded`(400 の項)。`truncation` の既定 `disabled` では超過が 400 | [O6][T3] | 高 |
| 同じ超過が HTTP 200 の後の `error` + `response.failed`(`code: context_length_exceeded`・`param: input`)で届いたという投稿がある | [C1] | 低(単一の利用者報告) |
| 429 のコード: `rate_limit_exceeded`、`slow_down`、`credit_balance_exhausted`、各 `*_spend_limit_exceeded`、`organization_usage_limit_exceeded`。503 は `server_is_overloaded`。`insufficient_quota` は `error.type` に残ることがある | [O6] | 高 |
| 1回の応答に `message` が複数(`commentary` と `final_answer`)入ることがある。Luna で余分な `message` が混ざる報告もある(構造化出力、100回中3〜5回) | [T9]、[C2] | 型は高、報告は低 |

解釈:
- 回答の本文は「最初の message の最初の content」に固定せず、全項目を走査する。`phase: commentary` は回答に含めない。
- 設計 5.3 の分類は、HTTP 前段・`error`・`response.failed` の3経路に同じ規則を当てる。`server_is_overloaded`/`server_error`/`rate_limit_exceeded` は `llm_unavailable` でよい。
- `incomplete` は `max_output_tokens` を `answer_truncated`、`content_filter` を `llm_invalid_response`、ほかは `llm_invalid_response`。
- `max_output_tokens` を送らない現行方針は維持できる。

### 5. 互換サーバー

| サーバー | 対応と制限 | 根拠 | 確度 |
|---|---|---|---|
| Ollama(0.13.3 以降) | streaming・tools・reasoning summaries。"Only the non-stateful flavor is supported."。`previous_response_id`・`conversation` は非対応 | [L1] | 高 |
| Ollama(main) | `store`・`tool_choice`・`parallel_tool_calls` のフィールドがない。`include` は無視。`strict` は変換で使わない。`phase` は読まず捨てる。`item_reference` はエラー | [L2] | 中(ソース要約) |
| Ollama(main) | 推論項目は `summary`/`content` の平文だけ利用。出力の `encrypted_content` は平文の thinking | [L2] | 中 |
| Ollama(main) | 終端は `response.completed` か `response.failed`。`response.incomplete`・`error`・`[DONE]` を出さない。`status` は `completed` 固定で `incomplete_details` は常に nil。拒否は出さない。`reasoning_tokens` は常に 0 | [L2][L3] | 中。長さ切れが completed になるかは実機未確認 |
| vLLM | `/v1/responses` を提供。`store` の既定は `true` で、保存が無効なサーバーでは黙って false にする。保存は `VLLM_ENABLE_RESPONSES_API_STORE` で有効化(検索要約) | [V1][V2][V3] | 中 |
| vLLM(main) | 型付きの推論項目に `encrypted_content` があると "Encrypted content is not supported." | [V4] | 中 |
| vLLM(main) | 長さ切れは `response.incomplete`。生成エラーは error イベント。`parallel_tool_calls` は出力を絞る形で適用 | [V2] | 中 |
| vLLM(不具合) | `0.34.0rc1.dev` で、配信中の Tool 呼び出しで例外になり、終端イベントなしで切れる(Open) | [V5] | 中 |
| llama.cpp | `/v1/responses` で長さ切れの Tool 呼び出しが `completed` になり、`arguments.done` が出なかった。2026-12-13 に修正して closed | [P1] | 中 |
| LM Studio | `/v1/responses`、streaming、`previous_response_id`。制限の一覧はない | [S1] | 低(詳細なし) |

vLLM にはツールパーサー依存の配信不具合の Issue がほかにもある(#36435、#39574、#50768。検索要約のみで未確認)。

解釈:
- `function_call_arguments.done` に依存せず `output_item.done` を使う。
- 引数の JSON は常に解析して検査する(completed でも壊れうる)。
- 要件「接続先を変えられる」に対しては、OpenAI を保証対象とし、ほかは実機確認した版とモデルだけを対応とするのが安全。Chat Completions より互換の幅は狭い。

## 実装の冒頭で検証する項目

実 LLM(`gpt-6-luna`):
1. `store:false`・`stream:true` の実際のイベント列(終端、`[DONE]` の有無、`usage`、`phase` が `output_item.added` の時点で付くか)。
2. Tool ループ2回以上: 出力項目(推論を含む)をそのまま返して 400 にならないこと。
3. `strict:false` で MCP の 3 Tool の `inputSchema` がそのまま通ること。
4. 上限最後の呼び出し(`tool_choice:"none"`、または `tools` 省略)が通ること。
5. effort ごとの Tool の選び方・出典の印の質・最初の文字までの時間(CHAT-U-1)。
6. `max_output_tokens` を極小にしたときの `response.incomplete` の形(送らない方針でも判定の確認に使う)。

スタブ(CI):
7. `error` のみ / `error` + `response.failed` / `response.failed` のみ / `response.incomplete` / 終端なしの切断 / 未知のイベントと項目 / `message` 複数(`commentary` + `final_answer`)/ `refusal` / `function_call` の引数が壊れた JSON。
8. 2回目の要求に推論項目が変化せず含まれ、`store:false` が毎回付くこと。

互換サーバー(対応をうたう場合):
9. 版とモデルごとに、ループ2回、長さ切れ、途中エラー、切断で生成が止まること。

## 出典

すべて取得日 2026-12-25。ページの更新日は記載を確認していない。「開いて確認」以外は注記した。

| ID | URL | 種別 |
|---|---|---|
| O1 | https://developers.openai.com/api/docs/guides/streaming-responses.md | 公式 |
| O2 | https://developers.openai.com/api/docs/guides/function-calling.md | 公式 |
| O3 | https://developers.openai.com/api/docs/guides/reasoning.md | 公式 |
| O4 | https://developers.openai.com/api/docs/guides/conversation-state.md | 公式 |
| O5 | https://developers.openai.com/api/docs/guides/your-data.md | 公式 |
| O6 | https://developers.openai.com/api/docs/guides/error-codes.md | 公式 |
| O7 | https://developers.openai.com/api/docs/guides/websocket-mode.md | 公式 |
| O8 | https://developers.openai.com/api/docs/guides/structured-outputs.md | 公式 |
| M1 | https://developers.openai.com/api/docs/models/gpt-6-luna.md | 公式 |
| T1 | https://raw.githubusercontent.com/openai/openai-python/main/src/openai/types/responses/response_stream_event.py (同ディレクトリの `response_incomplete_event.py`・`response_failed_event.py`) | 公式 |
| T2 | 同 `response_error_event.py` | 公式 |
| T3 | 同 `response.py` | 公式 |
| T4 | 同 `response_error.py` | 公式 |
| T5 | 同 `response_usage.py` | 公式 |
| T6 | https://raw.githubusercontent.com/openai/openai-python/main/src/openai/_streaming.py | 公式 |
| T7 | 同 responses 配下 `response_function_tool_call.py` | 公式 |
| T8 | 同 `response_reasoning_item.py` | 公式 |
| T9 | 同 `response_output_message.py` | 公式 |
| T10 | 同 `response_refusal_delta_event.py` | 公式 |
| X1 | https://openresponses.org/specification | 公式(OpenAI 互換の別仕様) |
| C1 | https://community.openai.com/t/responses-api-large-mcp-binary-result-overflows-context-inside-a-length-only-program/1417565.md | 一次(利用者の報告) |
| C2 | https://community.openai.com/t/gpt-6-luna-occasionally-returns-an-additional-message-item-for-structured-outputs/1401886.md | 一次(利用者の報告) |
| L1 | https://docs.ollama.com/api/openai-compatibility | 公式 |
| L2 | https://raw.githubusercontent.com/ollama/ollama/main/openai/responses.go | 公式 |
| L3 | https://raw.githubusercontent.com/ollama/ollama/main/middleware/openai.go | 公式 |
| V1 | https://docs.vllm.ai/en/latest/serving/online_serving/openai_compatible_server/ | 公式 |
| V2 | https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/entrypoints/openai/responses/serving.py | 公式 |
| V3 | https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/entrypoints/openai/responses/protocol.py | 公式 |
| V4 | https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/entrypoints/openai/responses/utils.py | 公式 |
| V5 | https://github.com/vllm-project/vllm/issues/70053 | 一次 |
| P1 | https://github.com/ggml-org/llama.cpp/issues/30773 | 一次 |
| S1 | https://lmstudio.ai/docs/developer/openai-compat/responses | 公式 |

## 見つからなかったもの・取れなかったもの

- API リファレンス(create・streaming-events)は巨大で、冒頭しか読めていない。型定義で代替した。
- OpenAI の Responses が `[DONE]` を送るか。
- HTTP + `store:false` での `previous_response_id` の扱いの明記。
- strict 正規化が任意引数をどう書き換えるかの詳細。
- llama.cpp の README の `/v1/responses` の節(取得範囲の外)。
- `gpt-6-luna` 固有の非対応パラメータ一覧(latest-model ページは別モデルの内容が返った)。

## 確度と不確かな点

- 高: 終端イベントと型、Tool の形式と strict の既定、推論項目の引き継ぎ、保持期間、effort の値。
- 中: 互換サーバーの挙動(main のソース要約。利用する版で異なりうる)、サンプリング指定の条件。
- 低・未確認: コンテキスト超過が配信内で届くこと、LM Studio の制限、`[DONE]`。
