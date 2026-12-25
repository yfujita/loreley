# LLM のストリーミングと Tool / 構造化出力の外部仕様調査

このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-25
- 依頼の要旨: Chat View(文書に基づく LLM 回答)の設計の事前調査。OpenAI 互換 Chat Completions のストリーミング、Tool / 構造化出力、`gpt-6-luna` の制約、切断時の生成と課金、互換サーバー(主に Ollama)との差、Responses API との関係を確認する。実 API は呼んでいない
- 対象バージョン: OpenAI の公式ドキュメント(調査日時点)、openai-python の main(クライアント実装の参考)、Ollama の main と公式ドキュメント、vLLM の latest ドキュメント
- 前提にした既存調査: `agent_tasks/20261223_implement_llm_summary/research/openai-compatible-api.md`(非ストリーミングの仕様、料金、エラーコード、Ollama のコンテキスト超過、httpx2)。本書は差分だけを書く
- 注意: ページは `WebFetch`(別モデルの要約)経由で読んでいる。引用は返ってきた原文の断片で、ソースコードの挙動は要約に依存する

## 結論

1. ストリーミングは SSE で、`choices[].delta` を連結し、`finish_reason` と `data: [DONE]` で終わる。**`[DONE]` だけでは成功と判定できない**。正常完了は「`finish_reason == "stop"` を受信」かつ「`error` を含むイベントがない」かつ「`[DONE]` を受信」とするのが安全(解釈)。
2. ストリーム途中のエラーの形式は、OpenAI の公式ドキュメントでは確認できなかった。公式 SDK は `data` の JSON に `error` キーがあれば例外にする。
3. 検索語の生成には、Tool 呼び出しより**構造化出力かプレーンテキスト**が向く(解釈)。`gpt-6-luna` は Chat Completions の function calling が reasoning effort `none` のときだけ使え(既定は `medium`)、Ollama は `tool_choice` に非対応。
4. 切断時に生成や課金が止まるという公式の保証は、**探した範囲では無かった**。Chat API は上流の接続を閉じることまでを保証し、課金停止は保証しない設計にする。
5. 互換サーバーは、Tool・構造化出力・途中エラーの挙動がサーバー、版、モデルで変わる。互換性を前提にせず、失敗時の代替(質問文をそのまま検索語にする等)を設ける(解釈)。
6. Chat Completions に非推奨化・停止予定の掲載はない。公式は新規には Responses を推奨している。

止めた理由: 全論点に、公式・一次の根拠か「公式記述は見つからない」という確認結果が付いた。残りは実機確認が必要。

## 論点ごとの根拠

### 1. ストリーミング

| 項目 | 内容 | 根拠 | 確度 |
|---|---|---|---|
| 形式 | SSE。`chat.completion.chunk` の `choices[].delta`(`role` / `content` / `refusal` / `tool_calls`) | [S1] "streamed to the client as it is generated using server-sent events"、[S3] | 高 |
| 終了理由 | `finish_reason`: `stop` / `length` / `tool_calls` / `content_filter` / `function_call` | [S3] `Choice` | 高 |
| 終端 | `data: [DONE]`。公式 SDK は `sse.data.startswith("[DONE]")` で打ち切る | [S1]、[S4] | 高 |
| 使用量 | `stream_options: {"include_usage": true}` で、`[DONE]` の前に追加の1チャンク。そのチャンクの `choices` は空配列、他のチャンクの `usage` は null。中断すると届かないことがある | [S1] "an additional chunk will be streamed before the `data: [DONE]` message"、[S3] | 高 |
| 難読化 | 既定で `obfuscation` フィールドが付く。`include_obfuscation: false` で省略 | [S3] | 高 |
| 途中のエラー | 公式 SDK は、`data` の JSON の `error`(truthy)を検出して `APIError` にする(メッセージは `error.message`)。`event: error` の明示的な判定は `thread.*` のみ | [S4] | 中(SDK の実装であり、API の仕様ではない) |
| 200 の後の失敗 | 接続エラー・タイムアウトは HTTP 200 の後にも起こりうる | [S9] "Either error can occur after HTTP `200` while you read a stream." | 高 |
| 途中切断 | SSE の規格では、空行で終わらないイベントは配信されない | [S18] "the incomplete event is not dispatched" | 高 |

解釈:
- クライアントは `choices` が空のチャンクと未知のフィールドを許容する。
- 上流の SSE をブラウザへそのまま流さず、Chat API が独自の終了・失敗イベントに変換すると、接続先の差を吸収できる。
- `length` / `content_filter` / `refusal` / `finish_reason` なしの終了は、正常完了にしない。

### 2. Tool 呼び出しと構造化出力

- ストリーミング時の Tool 呼び出しは `delta.tool_calls[]` で届く。`index` は必須、`id`・`type`・`function.name`・`function.arguments` は任意。`arguments` は断片なので `index` ごとに連結する。生成される JSON は不正でありうるので検証する([S3]。確度: 高)。
- strict な Tool: "`additionalProperties` must be set to `false`"、全プロパティを `required` にする(任意項目は型に `"null"` を足す)。`tool_choice` は `auto`(既定)/ `required` / 関数指定 / `none`。`parallel_tool_calls: false` で0件か1件([S6]。確度: 高)。Chat Completions の関数は既定で non-strict([S7])。
- 構造化出力: `response_format: {"type": "json_schema", "json_schema": {...}}`。全フィールドを `required` にする([S5]、[S1]。確度: 高)。拒否は `refusal` で返り、スキーマに従わないことがある([S5]。例は Responses API)。出力上限で切れると不完全な JSON になりうる([S5]。記述は Responses API についてで、Chat Completions では `finish_reason: "length"` と読むのは解釈)。

解釈: 検索語生成は、(a) `json_schema` で `{"query": string}` を非ストリーミングで取得し、(b) 解析失敗・空・100コードポイント超は利用者の質問文などで代替する、が移植しやすい。`response_format` 未対応の接続先向けにプレーンテキスト方式へ切り替える設定も検討に値する。

### 3. gpt-6-luna の制約

[S2] で確認(確度: 高)。

- streaming、structured outputs、function calling に対応。
- reasoning effort は `none` / `low` / `medium` / `high` / `xhigh` / `max`、既定 `medium`。
- **Chat Completions の function calling は effort `none` のときだけ**。推論と併用するなら Responses API。
- コンテキスト 1,050,000 / 最大入力 922,000 / 最大出力 128,000 トークン。長文割増は既存調査を参照。
- 出力上限の項目名は `max_completion_tokens`。`max_tokens` は置き換える扱い([S1] "remove `max_tokens` and set `max_completion_tokens`")。Ollama は両方を受け付ける([S10])。Claude 互換は既存調査を参照。
- 推論が上限を使い切ると、本文が出る前に終わりうる([S8] "This might occur before any visible output tokens are produced")。公式は実験開始時に推論と出力で 25,000 トークン以上の確保を提案している([S8])。
- `temperature` などのサンプリング指定の可否は、`gpt-6-luna` については公式記述を確認できなかった(送らないのが安全)。

解釈: 回答生成で `max_completion_tokens` を小さくしすぎない。effort を下げると最初の文字までの待ちは短くなると見込まれるが、実測が必要。effort は接続先によって非対応・値が違うので任意設定にする。

### 4. 切断時の生成と課金

| 内容 | 根拠 | 確度 |
|---|---|---|
| Responses API の同期応答は、接続を閉じることがキャンセル手段。課金の記述はない。Chat Completions についての記述ではない | [S19] "For a synchronous response, close the connection instead." | 高(記述の範囲内) |
| ストリームが中断されると、使用量のチャンクは届かないことがある | [S3] | 高 |
| 「切断すると少し遅れて生成と出力課金が止まる」「入力分は課金される」「非ストリーミングは切断しても完了まで処理される」というフォーラムの回答がある | [S20] 検索結果の抜粋のみ。原文は 403 で開けていない | **未確認**(結論の根拠にしない) |
| 第三者ゲートウェイの文書は、逆に「読み続けなくても全量が課金される」と主張している | [S21] 検索結果の抜粋のみ | **未確認** |

公式ドメインに絞った extended 検索でも、課金停止を述べる公式記述は見つからなかった。

解釈: ブラウザの中止は、Chat API が上流の HTTP ストリームを閉じるところまで伝える。検索語生成(非ストリーミング)の段階で中止した場合は、課金が発生する前提にする。中止時は使用量が取れない前提にする。

### 5. 互換サーバーとの差

**Ollama**

| 項目 | 内容 | 根拠 | 確度 |
|---|---|---|---|
| 対応 | Streaming、JSON mode、Tools、`response_format`、`stream_options.include_usage`、`max_tokens`、`max_completion_tokens`、`reasoning_effort`。**`tool_choice`、`logprobs`、`n`、`user` は非対応** | [S10] | 高 |
| 終端と使用量 | finish チャンクの後に、`include_usage` なら `choices` が空の使用量チャンク、最後に `[DONE]`。`finish_reason` は理由が空なら `stop`、Tool 呼び出しがあれば `tool_calls` | [S11]、[S12] | 中(main のソース要約) |
| 途中のエラー(現行 main) | HTTP 200 の後は、SSE 内でエラーイベントを送り、**続けて `[DONE]`** を送る | [S11] | 中 |
| 途中のエラー(過去の版) | Tool 解析の失敗で、`finish_reason: null`、`[DONE]` なし、エラーなしで終わる報告(0.40.16、0.40.17-rc2)。2026-12-24 に修正済みとして closed。利用中の版に含まれるかは未確認 | [S13] | 中 |
| 構造化出力 | `response_format` に対応。Ollama の cloud は非対応。`type: json_schema` は `json_schema` がある場合だけ適用され、未知の type は指定なし扱い(エラーにしない) | [S14] "Ollama's cloud currently does not support structured outputs."、[S12] | 中 |
| thinking と構造化出力 | 思考を無効にすると `format` が無視される不具合が 0.17.6〜0.30.7 で報告され、報告者は 0.31.2 で解消と述べる。0.34.4 で thinking モデルの構造化出力が1回の生成に変更 | [S15]、[S16] "now apply in a single pass" | 中 |
| 切断 | 生成の context はクライアントのリクエスト context から派生する(切断で生成がキャンセルされる) | [S17] `context.WithCancel(c.Request.Context())` | 中(実機未確認) |
| コンテキスト超過 | 既定では黙って切り詰める(モデルによって 400)。既存調査を参照 | 既存調査 | 中 |

**vLLM**(参考。依頼の主対象外)
- named `tool_choice` は、`--enable-auto-tool-choice` と `--tool-call-parser` でパーサーを読み込んでいないと 400 になる([S22] の検索要約のみで**未確認**)。
- `user` は無視される。`parallel_tool_calls: false` で0件か1件([S23]。確度: 高)。
- `response_format` とコンテキスト超過の挙動は確認できなかった。

解釈: OpenAI はコンテキスト超過を 400(`context_length_exceeded`)で返すが、Ollama は成功応答のまま切り詰めうる。Chat API 側でトークン予算を管理し、接続先のエラーに頼らない。

### 6. Responses API との関係

- "While Chat Completions remains supported, Responses is recommended for all new projects." [S7](確度: 高)
- 非推奨一覧に Chat Completions の停止予定はない。`gpt-6-luna` も非推奨ではなく、複数の旧モデルの推奨代替先になっている [S24](確度: 高)。
- 主な違い: 構造化出力は `response_format` ではなく `text.format`。Responses は既定で応答を保存し、Chat Completions は省略時 `store: false` [S7]。ストリームのイベントは `response.output_text.delta` 等で別形式。
- モデル側の制限: 新しいモデルでは、推論と Tool の併用が Responses のみ [S2]。

解釈: 固定フロー(Tool を使わない)なら、互換性の広い Chat Completions でよい。LLM が Tool を選ぶ方式を採り推論も使う場合は、Responses が必要になり、互換サーバーの範囲が狭まる。LLM クライアントを境界(インターフェース)で分けておくと移行しやすい。

## 補足

- Markdown や出典の扱い、フロントエンドの受信方式は本調査の範囲外。
- 接続先へ質問・文書を送るため、`store` は指定しないか `false` にする(解釈)。

## 実装の冒頭で検証する項目

実 LLM(`gpt-6-luna`):
1. ストリーミングの実際のチャンク列(最初のチャンク、finish、usage、`[DONE]`)。
2. `reasoning_effort` の値ごとの最初の文字までの時間と `reasoning_tokens`。`none` / `low` の品質。
3. `max_completion_tokens` を小さくしたときの形(`finish_reason: "length"`、本文が空か)。
4. 検索語生成の `response_format: json_schema` が effort の指定と併用できるか。
5. 途中で接続を閉じた後の、使用量ダッシュボードの値(任意。反映に時間がかかる可能性がある)。

スタブ(CI):
6. 途中の `error` イベント(直後に `[DONE]` あり・なし)、`[DONE]` なしの切断、`finish_reason` なし、`choices` が空のチャンク。
7. 中止時に上流の接続が閉じること(検索語生成中・回答生成中)。

互換サーバー(対応をうたう場合):
8. 対象の版とモデルでの `response_format`、`reasoning_effort`、途中エラーの実際の形、切断で生成が止まること、コンテキスト超過。

## 見つからなかったもの・取れなかったもの

- Chat Completions の途中エラーの形式を定めた公式記述(ストリーミングガイド、chunk のリファレンス、エラーコードのページを確認した範囲)。
- 切断時の課金の公式記述(通常検索、公式ドメインに絞った extended 検索、background ガイド)。
- community.openai.com のスレッドは 403 で取得できなかった。
- `gpt-6-luna` の `temperature` 等の制約。
- vLLM の `response_format` とコンテキスト超過。llama.cpp など他の互換サーバーは調べていない。

## 出典

| ID | 情報 | URL | 公開/更新日 | 種別 | 状態 |
|---|---|---|---|---|---|
| S1 | Chat Completions 作成リファレンス | https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create | 記載未確認 | 公式 | 開いて確認 |
| S2 | gpt-6-luna | https://developers.openai.com/api/docs/models/gpt-6-luna.md | 同 | 公式 | 開いて確認 |
| S3 | chunk の型と streaming events | https://raw.githubusercontent.com/openai/openai-python/main/src/openai/types/chat/chat_completion_chunk.py 、 https://developers.openai.com/api/reference/resources/chat/subresources/completions/streaming-events | main / 記載未確認 | 公式 | 開いて確認 |
| S4 | SDK の SSE 処理 | https://raw.githubusercontent.com/openai/openai-python/main/src/openai/_streaming.py | main | 公式 | 開いて確認 |
| S5 | Structured Outputs | https://developers.openai.com/api/docs/guides/structured-outputs.md?api-mode=chat | 記載未確認 | 公式 | 開いて確認(内容は主に Responses) |
| S6 | Function calling | https://developers.openai.com/api/docs/guides/function-calling.md?api-mode=chat | 同 | 公式 | 開いて確認 |
| S7 | Responses への移行 | https://developers.openai.com/api/docs/guides/migrate-to-responses.md | 同 | 公式 | 開いて確認 |
| S8 | Reasoning | https://developers.openai.com/api/docs/guides/reasoning.md | 同 | 公式 | 開いて確認 |
| S9 | エラーコード | https://developers.openai.com/api/docs/guides/error-codes | 同 | 公式 | 開いて確認 |
| S10 | Ollama 互換 API | https://docs.ollama.com/api/openai-compatibility | 同 | 公式 | 開いて確認 |
| S11 | Ollama middleware | https://raw.githubusercontent.com/ollama/ollama/main/middleware/openai.go | main | 公式 | 開いて確認 |
| S12 | Ollama openai.go | https://raw.githubusercontent.com/ollama/ollama/main/openai/openai.go | main | 公式 | 開いて確認 |
| S13 | Ollama Issue 19792 | https://github.com/ollama/ollama/issues/19792 | 2026-12-24 closed | 一次 | 開いて確認 |
| S14 | Ollama 構造化出力 | https://docs.ollama.com/capabilities/structured-outputs | 記載未確認 | 公式 | 開いて確認 |
| S15 | Ollama Issue 14645 | https://github.com/ollama/ollama/issues/14645 | 2026-07-07 closed | 一次 | 開いて確認 |
| S16 | Ollama v0.34.4 リリース | https://github.com/ollama/ollama/releases/tag/v0.34.4 | 9月23日(年の表示なし) | 公式 | 開いて確認 |
| S17 | Ollama routes.go | https://raw.githubusercontent.com/ollama/ollama/main/server/routes.go | main | 公式 | 開いて確認 |
| S18 | SSE の規格 | https://html.spec.whatwg.org/multipage/server-sent-events.html | 随時更新 | 公式 | 開いて確認 |
| S19 | Background mode | https://developers.openai.com/api/docs/guides/background.md | 記載未確認 | 公式 | 開いて確認 |
| S20 | フォーラムの回答 | https://community.openai.com/t/api-billing-for-streaming-if-i-close-connection-midway/624323 | 不明 | 記事 | 未確認 |
| S21 | ゲートウェイの文書 | https://www.truefoundry.com/docs/ai-gateway/stream-disconnect-cost-accounting.md | 不明 | 記事 | 未確認 |
| S22 | vLLM Tool Calling | https://docs.vllm.ai/en/latest/features/tool_calling/ | latest | 公式 | 未確認(検索要約のみ) |
| S23 | vLLM 互換サーバー | https://docs.vllm.ai/en/latest/serving/online_serving/openai_compatible_server/ | latest | 公式 | 開いて確認 |
| S24 | 非推奨一覧 | https://developers.openai.com/api/docs/deprecations.md | 記載未確認 | 公式 | 開いて確認 |

## 確度と不確かな点

- 高: チャンクの構造、usage の取得、`gpt-6-luna` の対応機能と function calling の制限、Ollama の対応フィールド、Chat Completions の継続サポート。
- 中: Ollama の途中エラー・切断・構造化出力の挙動(main のソースと Issue。利用者の版で異なりうる)。
- 未確認: OpenAI の途中エラーの形式(仕様として)、切断時の課金、vLLM の Tool の条件、`gpt-6-luna` のサンプリング指定。
- 版の食い違い: Ollama の途中エラーは、過去の版では「無言で終了」、現行 main では「エラーの後に `[DONE]`」。両方を失敗として扱える判定にする。
