# Chat API 仕様書 v0.1

- 版: v0.1(初版)
- 更新日: 2026-12-25
- 前版: なし
- 状態: 設計済み・未実装(タスク `20261225_create_chat_view`)。設計判断はすべてユーザーが承認した(G1・D2・G2。区分は 6 章)
- 位置づけ: Chat View が呼ぶ **Chat API の契約の正本**(入出力・イベント・エラー)
  - 画面の機能、会話の状態、出典の見せ方は `../../ui-chat/ui-chat-functions-v0.1.md`(以下 CF)
  - 構成、回答生成の処理方式、上限、安全性、運用、テスト方針、検証項目は `chat-api-architecture-v0.1.md`(以下 CAA)

## 0. 凡例

| 区分 | 意味 |
| --- | --- |
| 確定(`CHAT-K-n`) | ユーザーが要件・回答・指示で決めた事項。一覧は CF 8.1 |
| 確定(G1-n) | ユーザーが G1(方式の承認。0009。6 番の上限は 0010)の n 番で決めた設計判断 |
| 確定(D2-n) | ユーザーが D2 の追加確認(0013。項目の内容は 0011 と 0012)の n 番で決めた設計判断 |
| 確定(G2) | ユーザーが G2(設計書の承認。0019)で承認した設計判断 |
| `CHAT-P-n` | 設計判断の ID。区分は、各文書の確認状況の表に書く |
| 事実 | コード・調査で確かめた事項。出典つき |
| 推測・導出 | 確かめていない推測、または他の事項からの導出 |
| 検証必須(`CHAT-V-n`)・未決(`CHAT-U-n`) | 実装の冒頭で確かめる事項、後で決める事項(CAA 1 章) |

ID は 5 文書で通し番号(P-1〜 CF、P-20〜 本書、P-40〜 CAA、P-70〜 CFE、P-90〜 CMS)。CFE は `../../ui-chat/ui-chat-frontend-v0.1.md`、CMS は `chat-api-module-structure-v0.1.md`。

| 略称 | 文書 |
| --- | --- |
| A | `../api-base-design-v0.11.md`(共通の HTTP 規約) |
| M・MA | `../mcp/mcp-server-v0.2.md`、`../mcp/mcp-server-architecture-v0.3.md` |
| 0000〜0019 | タスク `20261225_create_chat_view` の要件定義と作業記録 |
| R1・R2・R3 | 同タスクの `research/llm-streaming-and-tools.md`・`research/streaming-delivery-and-rendering.md`・`research/responses-api.md` |

文字数は、特に書かない限り Unicode のコードポイント数。

## 1. API 一覧

| ID | メソッドとパス | 用途 |
| --- | --- | --- |
| CEP-01 | `POST /api/chat/v1/answers` | 質問 1 件に対する回答を、逐次配信で返す |
| CEP-02 | `GET /api/chat/v1/status` | Chat が有効か、質問と文書をどこに送るかを返す |

- ほかに契約外の `GET /healthz`(CAA 7.2)がある。Nginx は中継しない。
- 会話を保存・一覧・削除する API、中止の API はない。中止は、ブラウザが CEP-01 の接続を閉じて行う(5 章)。
- 共通の規約は A 5 章に従う(UTF-8 の JSON、`snake_case`、値がない項目は `null`、末尾スラッシュは 404、`Cache-Control: no-store`、未知の項目は 400)。例外は、CEP-01 の成功時の本文が SSE 形式であること、FastAPI の逐次応答が `Cache-Control: no-cache` を付けること(事実。R2 論点 1)、要求本文の大きさ(2 章)。CEP-01 は POST なので、共有キャッシュの問題は起きない(導出)。

## 2. CEP-01 の要求(確定(G2)。CHAT-P-20)

```json
{
  "question": "それはいつから適用されますか?",
  "history": [
    {
      "question": "在宅勤務の手当はいくらですか?",
      "answer": "月 5,000 円です[出典1]。",
      "citations": [
        { "document_id": "<64 桁の 16 進>", "title": "在宅勤務規程" }
      ]
    }
  ]
}
```

| 項目 | 型 | 必須 | 規則 |
| --- | --- | --- | --- |
| `question` | string | 必須 | 前後の空白を除いて 1 文字以上 |
| `history` | object[] | 必須(空配列可) | 完了したやり取りの**全件**を古い順に(確定(G1-4)) |
| `history[].question` | string | 必須 | 1 文字以上 |
| `history[].answer` | string | 必須 | `delta` をつないだ回答の全文。印 `[出典n]` も Markdown の記号も、加工せずに送る(印は Chat API が除く。CAA 3.4)。`outcome=not_found` のやり取りは空文字 |
| `history[].citations` | object[] | 必須(空配列可) | その回答の `citations` の `document_id`(`[0-9a-f]{64}`)と `title`。追加質問で、LLM が前の文書を読み直すために使う(CAA 3.4) |

- **件数と文字数の上限は設けない**(確定(G1-6))。
- **要求本文の大きさは、`web` の Nginx の既存の設定(2 MiB。CAA 4.1)に従う。** 超えると Nginx が HTML の 413 を返す。日本語だけなら約 70 万文字(導出)で、多くのモデルのコンテキストの長さに先に達する見込み。`chat` は独自の上限を持たない。
- **`history` は、ブラウザが改変できる非信頼の入力**として扱う。質問の意味を知るためにだけ使い、回答の根拠・出典には使わない。文書は、毎回 MCP Server から読み直す。
- 利用者を識別する値、会話の ID、データソースの指定、モデルの指定は受け取らない。

## 3. CEP-01 の応答

### 3.1 開始前の失敗(確定(G2)。CHAT-P-21)

逐次配信を始める前に分かる失敗は、A 5.2 の形式の JSON と HTTP ステータスで返す。LLM と MCP Server はまだ呼ばれていない。

| HTTP | `code` | `retryable` | 条件 |
| --- | --- | --- | --- |
| 400 | `invalid_request` | false | 2 章の規則の違反、JSON として読めない、`Content-Type` が `application/json` でない |
| 403 | `origin_not_allowed` | false | `Origin` がない、または `Host` と同じオリジンでない(CAA 6.1) |
| 421 | `host_not_allowed` | false | `Host` がループバックでない(CAA 6.1)。CEP-02 も同じ |
| 503 | `chat_disabled` | false | 設定で Chat が無効 |
| 404・405・500 | A 5.2 の共通 code | — | A と同じ |

Nginx が返す HTML の 413(本文の超過)と、502・504(Chat API の停止)もありうる。

### 3.2 逐次配信(CHAT-P-22)

POST の応答を SSE 形式で逐次返すことは確定(G1-3)。イベントの種類と意味は確定(G2)。

HTTP 200、`Content-Type: text/event-stream`。1 イベントの `data` は 1 行の JSON。無通信が 15 秒続くとコメント行(`: ping`)を送る。

| `event` | `data` | 回数と順序 |
| --- | --- | --- |
| `status` | `{"phase": "thinking"}` | 段階が始まるたびに 1 回。`thinking`(LLM の応答待ちと生成)、`searching`(`search_documents`・`list_sources` の実行)、`reading`(`get_document` の実行)。最初は `thinking`。**何度でも行き来する** |
| `delta` | `{"text": "在宅勤務の"}` | 0 回以上。`thinking` の間だけ |
| `done` | 3.3 | 終端 |
| `error` | 3.4 | 終端 |

- **回答の全文は、最後の `status` より後の `delta` を、受信した順に連結したもの。** `status` を受け取ったら、ブラウザはそれまでの `delta` の文を捨てる。LLM が検索の前に書く途中の文(CAA 3.6)を、回答に混ぜないため。
- **Chat API は、処理を終えたら `done` か `error` のどちらか 1 つを最後に送り、その後は何も送らない。** 例外は、ブラウザが接続を閉じた(中止を含む)とき、`chat` が停止・再起動で処理を取り消したとき、プロセスが落ちたとき。このときは終端のイベントを送らずに接続が終わる。
- **ブラウザは、`done` を受け取らないまま接続が終わったら、正常完了とみなさない**(CF 4.3)。
- 接続先の LLM の SSE は、そのままブラウザに流さない。Chat API が上の 4 種類に変換する。接続先による形式の違い、Tool の引数と結果、エラーの内容をブラウザに出さないため。
- ブラウザは、知らない `event` と知らない項目を無視する。

### 3.3 `done`(CHAT-P-23)

出典を LLM に渡した文書に限ること、0 件なら「見つからない」とすること、出典のない回答を注意つきで示すことは確定(G1-5)。出典を、本文を開いた文書に限ることは確定(D2-5)。項目の形と `incomplete` は確定(G2)。

```json
{
  "outcome": "answered",
  "incomplete": false,
  "queries": ["在宅勤務 手当", "在宅勤務"],
  "citations": [
    {
      "number": 1,
      "document_id": "<64 桁の 16 進>",
      "source_id": "hr-docs",
      "title": "在宅勤務規程",
      "url": null,
      "path": "/data/documents/hr/remote-work.md"
    }
  ]
}
```

| `outcome` | 条件(判定の順は CAA 3.3) | `delta` | `citations` |
| --- | --- | --- | --- |
| `answered` | 回答が完了し、有効な出典が 1 件以上ある | あり | 1 件以上 |
| `no_citation` | 回答は完了したが、有効な出典がない。検索せずに答えた、読んだ文書では根拠が足りない、LLM が出典を書かなかった、のどれか | あり | 空 |
| `not_found` | 検索は成功したが、文書が 1 件も見つからなかった。LLM が書いた文は送らない | なし | 空 |

- `incomplete`: 調べきれていない可能性があるとき `true`。検索か取得の一部が失敗したまま回答した場合と、LLM の呼び出し回数の上限に達した場合(CAA 3.1・3.3)。
- `queries`: 成功した検索の語。実行した順で、重複と空の検索語を除く。
- `citations`: **この質問の中で本文を LLM に渡した文書のうち、回答の本文が `[出典n]` で参照したもの**。`number` の昇順で、重複なし。`number` は続き番号とは限らない(読んだが参照されなかった文書があるため)。`title` などは MCP Server から受け取った値で、LLM が書いた値は使わない。
- **出典の印の形は、正規表現 `\[出典([1-9][0-9]*)\]` に一致するものだけ**。サーバーと画面は同じ定義を使う。全角の数字や角括弧、`[出典1, 2]`、`[出典 1]` は印とみなさず、ただの文字として扱う。
- サーバーは、回答の全文(コードの中を含む)から印を数える。**LLM が存在しない番号を書いた印は、`citations` に入らない**。ブラウザは `citations` にない番号の印を表示しない(CF 5.1)。
- **保証の範囲**: Chat API が保証するのは「出典の文書が実在し、その本文を LLM に渡していた」ことまで。「その文書が回答の内容を裏付けている」ことは保証できない。利用者が出典を開いて確かめる前提とし、画面にも書く(CF 5.2)。

### 3.4 `error`(確定(G2)。CHAT-P-24)

`data` は A 5.2 と同じ形(`{"error": {"code", "message", "retryable"}}`)。`message` は固定の英語文で、LLM や MCP Server のエラーの内容を含めない。

| `code` | `retryable` | 条件 |
| --- | --- | --- |
| `search_failed` | true | MCP Server に接続できない、または検索か文書の取得が失敗したまま、出典のある回答を作れなかった(CAA 3.3)。**「文書が見つからない」とは区別する** |
| `llm_unavailable` | true | LLM への接続失敗、無応答、429(利用枠・残高の不足を除く)、5xx、配信の途中の切断・エラー(同) |
| `llm_rejected` | false | LLM が要求を拒否した(3xx、429 以外の 4xx、**利用枠・残高の不足**、入力の不受理(`invalid_prompt`)。判定は CAA 5.3)。多くは設定か契約の問題で、同じ要求を送り直しても直らない |
| `llm_invalid_response` | true | LLM の応答が使えない(回答が空、拒否、コンテンツフィルター、形の不正、大きさの超過(CAA 4.3)) |
| `llm_call_limit` | true | LLM の呼び出し回数の上限に達し、最後の 1 回でも回答が得られなかった(CAA 3.1) |
| `context_too_long` | false | 会話と、読んだ文書の合計が、モデルの受け付ける長さを超えた |
| `answer_truncated` | true | 回答が、接続先の出力の上限に達して途中で終わった |
| `internal_error` | false | 想定外の異常 |

- `error` より前に届いた `delta` は不完全な回答で、出典は付かない。
- `retryable=true` でも、Chat API とブラウザは**自動では再送しない**。LLM の費用が重複するため。

## 4. CEP-02(確定(G2)。CHAT-P-25)

```json
{ "enabled": true, "llm_host": "api.openai.com", "llm_model": "gpt-6-luna" }
```

| 項目 | 内容 |
| --- | --- |
| `enabled` | Chat が有効か。`false` なら残りは `null` |
| `llm_host` | 質問と文書の送り先のホスト名(ポートがあれば付ける)。画面が外部送信の説明に使う |
| `llm_model` | 設定されたモデル名 |

- API キー、接続先のパス、上限などの設定は返さない。
- **LLM と MCP Server に接続して確かめない**(費用と遅延を避ける)。`enabled=true` は設定が有効という意味で、LLM が使えることは保証しない。

## 5. 中止(確定(G2)。CHAT-P-26)

ブラウザが CEP-01 の接続を閉じると中止になる。中止用の API は作らない。1 つの要求が 1 つの質問に対応するので、接続を閉じれば対象が決まり、ID の管理が要らないため。

| 対象 | 保証すること |
| --- | --- |
| ブラウザ | 受信と表示をすぐに止める |
| Chat API | どの段階(LLM の応答待ち・Tool の実行・回答の配信)でも、切断を検知したら処理を取り消し、LLM と MCP Server への接続を閉じる。次の LLM と Tool の呼び出しはしない。目標は切断から 2 秒以内(CHAT-V-2 で確かめる) |
| MCP Server | 実行中の Tool を取り消し、同時数の枠を返す(CAA 5.5。CHAT-V-2 で確かめる) |
| Search API・OpenSearch | **保証しない**。実行中の検索は、終わるまで続きうる(事実。R2 の P7) |
| LLM の提供者 | **保証しない**。生成と課金が止まるかは接続先による。公式の保証は見つからなかった(R1 論点 4) |

中止した要求には `done` も `error` も送らない。

## 6. 確認状況

確定事項(`CHAT-K-n`)は CF 8.1。

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| CHAT-P-20 | 要求の形。完了したやり取りの全件を送る | 全件を送ることは確定(G1-4)。本文の大きさを Nginx の 2 MiB に従わせることは確定(D2-6)。前の出典の文書 ID を添えることは確定(G2) | 2 |
| CHAT-P-21 | 開始前の失敗を HTTP ステータスで返す | 確定(G2) | 3.1 |
| CHAT-P-22 | POST の応答を SSE 形式で返す | 確定(G1-3)。4 種類のイベントと、`status` で途中の文を捨てることは確定(G2) | 3.2 |
| CHAT-P-23 | `outcome` の 3 分類と、出典の決め方 | 確定(G1-5・D2-5)。項目の形と `incomplete` は確定(G2) | 3.3 |
| CHAT-P-24 | 配信中の失敗の 8 分類。自動では再送しない | 確定(G2) | 3.4 |
| CHAT-P-25 | 有効か無効かと送り先を返す API | 確定(G2) | 4 |
| CHAT-P-26 | 接続を閉じて中止する。保証の範囲 | 確定(G2) | 5 |
