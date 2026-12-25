# D2 確認レビュー

Critical 0、Important 0、Suggestion 2。D2 は完了。

残る指摘(D3 の設計書作業で直す):

- R-1: 1 イベント 1 MiB の上限に `response.completed`(応答全体を含む)が当たりうる。合計の 20 MiB にそろえるか、実 LLM の確認項目に足す。値を変える場合は G2 で確認する(D2-8 の確定値)。
- R-2: `invalid_prompt` の分類と `retryable` を API 仕様と合わせる(`llm_rejected` に寄せる案)。

## 次にやること

画面設計の完了後、system-designer で残りの設計書を作る。
