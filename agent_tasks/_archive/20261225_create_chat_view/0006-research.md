# D1 調査

## 実施した作業

調査 2 件を並列で実施した。

- R1 `research/llm-streaming-and-tools.md`(RESEARCH_COMPLETED)
- R2 `research/streaming-delivery-and-rendering.md`(RESEARCH_PARTIAL)

## 要約

- ストリームの正常完了は、`finish_reason == "stop"`、エラーなし、`[DONE]` の 3 つがそろうこと(解釈)。`[DONE]` だけでは判定しない。
- `gpt-6-luna` の Chat Completions の function calling は reasoning effort `none` のときだけ使える。出力上限は `max_completion_tokens`。
- 切断で生成・課金が止まる公式の保証は見つからない。保証の範囲に含めない。
- 配信の推奨は POST + fetch で本文を SSE 形式(FastAPI の `EventSourceResponse`)、Nginx は専用 `location` で `proxy_buffering off`。
- 表示の推奨は markdown-it を構文解析だけに使い、許可した要素だけを Vue で描画(`v-html` を使わない)。`/chat/` に CSP。

## 完了条件の確認

各論点に出典と確度があり、文献で確定できない点は「実装の冒頭で検証する項目」に挙がっている。R2 の残りは実測と最新版ソースの確認で、I1 の検証で扱えるため、D2 とプランの前提に影響しない。

## G1 で確認する候補(R2 の提起)

1. `/chat/` に CSP を付けるか(推奨: 付ける)
2. 回答を Markdown の一部として描くか(推奨: 描く)
3. 回答中の URL を押せない文字にするか(推奨: する)

## 次にやること

D2(system-designer による起草)、document-reviewer のレビュー、G1。
