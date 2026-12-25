# 逐次配信・中止・LLM 出力の安全な表示の調査

> このファイルは外部情報の調査結果と推奨であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-25
- 依頼の要旨: Chat View の逐次配信の方式、Nginx の設定、切断の検知と上流の取り消し、ブラウザでの受信と中止、LLM 出力の安全な表示を比べ、推奨と実装の冒頭で検証する項目を示す。
- 調べ方: 公式文書・リリースノートの閲覧と、**ロック済みの版のソース(`.venv`・`node_modules`)の読解**。コードの実行・通信の実測はしていない。「ソースで確認」はソースを読んだ結果で、動作確認ではない。

対象の版(すべてロックファイルか Dockerfile で確認):

| 対象 | 使用中 | 調査日の最新 |
|---|---|---|
| FastAPI | 0.165.0(`apps/api/uv.lock`) | 0.168.4 [S1] |
| Starlette | 1.10.0 | 1.11.2 [S2] |
| Uvicorn | 0.54.0(`httptools` なし = h11 で動く) | 0.58.0 [S3] |
| httpx2 / httpcore2 | 2.16.2(api・mcp)、2.16.0(indexer) | 2.17.0 [S4] |
| AnyIO / Python | 4.16.0 / 3.12 | 未確認 |
| Nginx | 1.30.8(`apps/web/Dockerfile`) | 未確認 |
| Vue / Vuetify / Vite | 3.5.46 / 4.3.4 / 8.3.8 | 未確認 |

## 結論と推奨

1. **配信は POST + fetch の逐次受信とし、本文は SSE 形式(`text/event-stream`)にする。** `EventSource` と WebSocket は使わない。サーバーは FastAPI 標準の `EventSourceResponse` で足り、15 秒の keep-alive と `X-Accel-Buffering: no` が付く。
2. **既存の生成クライアントの SSE 機能は使わない。** 既定で失敗時に無制限に再送するため、質問と LLM 呼び出しが重複しうる。受信処理は `eventsource-parser` を使って自作する。
3. **処理本体は、応答のジェネレータではなく通常のコルーチンに置く。** ジェネレータの中に上流の接続や期限を置くと、取り消し時に後始末が遅れる経路がある(論点 3)。
4. **Nginx は Chat API 専用の `location` を作り、`proxy_buffering off` を明示する。** `proxy_ignore_client_abort` は既定の `off` のままにする。
5. **終了は、サーバーが送る終端イベント(`done` / `error`)だけで判定する。** 受信が例外なしで終わっても、終端イベントがなければ途中切断とする。
6. **表示は、markdown-it で構文解析だけを行い、許可した要素だけを Vue の VNode にする。** HTML 文字列を作らないので、`v-html` も DOMPurify も要らず、既存の ESLint 規則 `vue/no-v-html: error` も守れる。画像は描かず、LLM が書いたリンクは押せない文字にする。`/chat/` だけに CSP を足し、二重に防ぐ。

## プロジェクトの前提

- `/api/` の `location` にはバッファリングの指定がない。読み取りの期限は 90 秒(`apps/web/nginx/default.conf`)。
- 共通の `createFetchWithTimeout` は `response.arrayBuffer()` で**本文を読み切ってから返す**ため、逐次受信には使えない(`apps/web/src/shared/api/fetchWithTimeout.ts`)。
- 対応ブラウザの下限は Chromium 119・Safari 16.4。`AbortSignal.any` は使わない方針(同ファイルと `apps/web/src/search/lib/externalLink.ts` のコメント)。
- リンクの検証には既存の `toLinkHref` がある(http/https だけ、認証情報つき URL は拒否)。出典リンクに再利用できる。
- `api` の `CommonHttpMiddleware` は `BaseHTTPMiddleware` で、逐次応答を使うなら純粋な ASGI middleware への置き換えなどを再検討すると明記されている(`apps/api/src/loreley_api/common/http/middleware.py`、HO-51)。`mcp` の `AccessLogMiddleware` は純粋な ASGI で、そのまま手本になる。
- `api` の検索処理はスレッドで動き、取り消されてもスレッドの終了を待つ。検索用の枠は 16(`apps/api/src/loreley_api/common/concurrency.py`)。
- `mcp` は `timeout_graceful_shutdown=10`、`api` は指定なし。compose の `stop_grace_period` は `mcp` が 30 秒。

## 調査結果

### 論点 1: 配信方式

| 選択肢 | 利点 | 欠点・リスク | 相性 |
|---|---|---|---|
| **POST + fetch、SSE 形式(推奨)** | 質問と履歴を本文で送れる。開始前の失敗を通常の HTTP ステータスで返せる。中止は接続を閉じるだけ | ブラウザ側に解析処理が要る | 良い。FastAPI に標準実装がある |
| POST + fetch、JSON Lines | 解析が最も簡単(1 行 1 JSON) | FastAPI の JSONL 経路は keep-alive と `X-Accel-Buffering` を付けない(ソースで確認)ので自作が要る | 次点 |
| `EventSource` | ブラウザ標準の受信と解析 | 設定できるのは URL と `withCredentials` だけで [S5]、質問や履歴を本文で送れない。自動で再接続する。HTTP/1.1 では 1 ドメイン 6 接続まで [S6] | 不適 |
| WebSocket | 双方向 | Nginx に `Upgrade` の設定が要る [S7]。要求と応答の対応、エラー、上限をすべて自前で定める | 過剰。一方向の配信で足りる |

FastAPI の `EventSourceResponse`(0.135.0 で追加)は POST でも使える [S8]。公式文書とソース(0.165.0)で次を確認した。

- 無通信が 15 秒続くと `: ping` を送る。
- `Cache-Control: no-cache` と `X-Accel-Buffering: no` を付ける。
- `data` は必ず JSON にする。改行を含む回答の断片も 1 行に収まる。

**注意: 200 が先に確定する。** 応答ヘッダーは、ジェネレータの最初の値を待たずに送られる(ソースで確認)。入力の誤り・LLM 未設定・同時実行の超過を 4xx/5xx で返すには、依存関係(`Depends`)の段階で判定する。開始後の失敗は `error` イベントで伝える。

イベントの案(名前は設計で決める): `status`(検索中・生成中)、`delta`(回答の断片)、`done`(終了理由と確定した出典)、`error`(固定のコード)。`done` か `error` のどちらか 1 つを必ず最後に送る。

### 論点 2: Nginx

| 項目 | 公式の説明 | 推奨 |
|---|---|---|
| `proxy_buffering` | `off` なら届いた分をすぐ渡す。応答ヘッダー `X-Accel-Buffering` でも切り替えられる [S9] | `off` を明示する。ヘッダーだけに頼ると、別の応答経路で付け忘れたときに気づきにくい |
| `proxy_read_timeout` | 応答全体ではなく、**連続する 2 回の読み取りの間隔**。既定 60 秒 [S9] | 60 秒。keep-alive の 15 秒より十分長い。質問全体の時間上限はアプリが持つ |
| `proxy_ignore_client_abort` | 既定 `off` [S9] | 変えない。`on` にすると、中止が上流に伝わらない |
| `proxy_next_upstream` | POST は、送信後には既定で次へ再送しない [S9] | `non_idempotent` を付けない |
| `proxy_http_version` | 1.29.7 以降は既定が 1.1 [S9] | 既存の明示を踏襲 |

Nginx のソース(master)でも、`ignore_client_abort` が無効なら、クライアントの切断を検知して上流の接続を閉じる [S10](ファイルの前半だけを確認。1.30.8 の版そのものは見ていない)。

`/api/` より長い接頭辞(例: `/api/chat/`)は優先されるので、既存の `/api/` には影響しない。設定の案:

```nginx
location /api/chat/ {
    # resolver・proxy_set_header 群は /api/ と同じものを書く
    proxy_buffering off;
    proxy_read_timeout 60s;
}
```

開発時の Vite の転送は、ブラウザ側が閉じると上流の要求を破棄する実装になっている(`vite/dist/node/chunks/node.js` の `res.on("close")`。ソースで確認)。

### 論点 3: 切断の検知と取り消し

**伝わる経路(ソースで確認):** ブラウザの中止 → Nginx が上流の接続を閉じる → Uvicorn の `connection_lost` → `http.disconnect` → Starlette の `StreamingResponse` が応答の処理を取り消す → FastAPI が後始末で生成側のタスクを取り消す。

**既知の落とし穴:**

| # | 内容 | 対策 |
|---|---|---|
| P1 | 切断の監視は、Uvicorn が ASGI `spec_version` を 2.3 と申告することに依存する。2.4 以上なら Starlette は監視をやめ、送信時の `OSError` だけで検知する。**LLM の応答待ちの間は切断に気づけなくなる** | 切断のテストを CI に置き、依存の更新で壊れたら分かるようにする |
| P2 | 取り消しが「値を渡す待ち」で起きると、FastAPI は元のジェネレータを明示的に閉じない。中に置いた上流の接続は、ガベージコレクションまで残りうる | 処理本体を通常のコルーチンに置く(下の構成) |
| P3 | 非同期ジェネレータの中で、期限やタスクグループの範囲を `yield` にまたがせると、別のタスクが取り消されうる [S11][S12] | 同上 |
| P4 | 取り消された後の `await` は、保護(shield)しないと即座に取り消される [S12] | 枠の解放は `await` のない同期処理にする。必要な後始末だけ、短い期限つきの shield で囲む |
| P5 | 取り消しの例外を握りつぶすと動作が未定義になる [S12] | `except Exception` までにし、`BaseException` を捕まえない |
| P6 | 応答の開始後の例外はステータスに反映できず、Uvicorn がトレースバックを出す | 処理本体で捕まえ、固定コードの `error` イベントにする |
| P7 | 通常の JSON 応答の処理は、切断されても自動では取り消されない | Search API への要求を閉じても、OpenSearch の検索は終わるまで続く。中止で保証する範囲に含めない |
| P8 | `timeout_graceful_shutdown` がないと、停止時に実行中の応答を期限なしで待つ | `mcp` と同じく 10 秒を指定する |

**推奨する構成(未実行の案):** 要求の範囲の依存関係がタスクグループを持ち、処理本体はその中で動く。応答のジェネレータは受け取った値を流すだけにする。FastAPI 自身の SSE 実装も、同じ形でタスクグループを管理している。

```python
async def chat_run(body: ChatRequest) -> AsyncIterator[ObjectReceiveStream[ServerSentEvent]]:
    if not slots.try_acquire():        # 200 の前に判定する
        raise ChatBusyError
    try:
        send, receive = anyio.create_memory_object_stream[ServerSentEvent](8)
        async with receive, anyio.create_task_group() as tg:
            tg.start_soon(run_chat, body, send)   # 通常のコルーチン。全体の期限もこの中に置く
            yield receive
            tg.cancel_scope.cancel()
    finally:
        slots.release()                # await なし
```

- 全体の期限(`anyio.fail_after`)を `run_chat` の中に置けば、検索語の生成・検索・本文取得・回答生成と、受信が遅い相手への送信待ちまで一括で覆える。
- 検索中・取得中・生成中のどこで取り消しても、同じ経路で止まる。段階ごとの処理は要らない。
- FastAPI の要求の範囲の依存関係は、応答の送信後に逆順で後始末される(ソースで確認)。

**httpx2 の側(ソースで確認):**

- `async with client.stream(...)` を抜けると応答を閉じる。HTTP/1.1 で読み残しがあれば、接続を再利用せずに閉じる。この処理は取り消しから保護されている。
- 読み取りの期限は 1 回ごとで、全体の期限ではない。
- SSE の解析器(`httpx2.EventSource`)が同梱され、1 イベントの上限は既定 1 MiB。上流用の追加ライブラリは要らない。
- 2.17.0 で、取り消された `Response.aclose()` を再試行できるようになり、逐次応答を開いたまま終了したときの `RuntimeError` も直った [S4]。**Chat API は 2.17.0 以上を推奨する。**

**中止で保証できる範囲:** ブラウザの受信停止と、Chat API の処理・上流接続・枠の解放まで。LLM の生成と課金の停止は、公式の記載を見つけられなかった。OpenAI の文書にあるのは、中断や取り消しのときは最後の使用量が届かない場合があるという注意だけ [S13]。

**`api` に同居させる場合:** `BaseHTTPMiddleware` を通しても切断は内側へ伝わる作りになっている(ソースで確認)。ただし P6 の例外を捕捉できず、所要時間のログもヘッダー送信時点の値になる。別コンテナにして純粋な ASGI middleware を使う方が単純。

### 論点 4: ブラウザでの受信と中止

- **読み方:** `response.body.getReader()` で読む。届く塊の境界はイベントの境界と一致しないので、続きを保持して解析する。UTF-8 の文字も途中で切れるため、`TextDecoderStream` か `TextDecoder` の `stream: true` を使う。Safari 16.4 での `for await (… of response.body)` の対応は確認していないので、使わない。
- **解析:** `eventsource-parser` 4.1.3(MIT、実行時の依存なし)[S14]。`maxBufferSize` で溜め込みの上限を設定できる [S15]。SSE の仕様では、空行で終わっていない末尾のイベントは捨てる [S16]。
- **生成クライアントの SSE は使わない:** `serverSentEvents.gen.ts` は、`sseMaxRetryAttempts` を渡さない限り失敗のたびに再送する。HTTP エラーも再送の対象で、エラー本文は読めない。終端イベントなしの終了も正常終了と区別しない(生成コードで確認)。型の生成だけを使う。
- **中止:** `AbortController.abort()` は、応答本文の読み取りも中断する [S17]。中止用の API は作らない。
- **無通信の監視:** 60 秒ほどバイトが届かなければ失敗とする。解析後のイベントではなく受信したバイトで測る(`: ping` も数えるため)。

終わり方の判定:

| 受信の結果 | 扱い |
|---|---|
| `done` を受信 | 正常終了 |
| `error` を受信 | コードに応じた失敗 |
| 終端イベントなしで読み取りが終わる | 途中切断 |
| 読み取りが例外になる(自分で中止していない) | 途中切断。HTTP/1.1 では、終端の長さ 0 のチャンクが届かない本文は不完全とされる [S18] |
| 自分で中止した | 中止。失敗として表示しない |
| 2xx 以外、または `Content-Type` が `text/event-stream` でない | 開始前の失敗。Nginx の HTML の 502/504 もここに入る |

途中切断でも**自動で再送しない**(費用が重複するため)。

古いイベントの混入を防ぐには、送信ごとに番号を増やし、状態を更新する前に毎回照合する。`finally` での「生成中」の解除も照合の対象にする。`abort()` だけでは、すでに読み終えた塊の処理が後から走りうる。

### 論点 5: LLM 出力の安全な表示

| 選択肢 | XSS | 意図しない外部通信 | 保守 | 読みやすさ | 相性 |
|---|---|---|---|---|---|
| プレーンテキスト(`white-space: pre-wrap`) | 最も安全。Vue が自動でエスケープする [S19] | なし | 依存なし | `**` や表の記号が残る | 良い。工数を最小にするならこれ |
| **markdown-it の構文解析 → 許可した要素だけを VNode にする(推奨)** | HTML 文字列を作らない | 画像・リンクを描かないので起きない | 描画処理の自作が要る | 良い | 良い。`vue/no-v-html` を守れる |
| markdown-it か marked で HTML 化 → DOMPurify → `v-html` | サニタイザーの設定と更新に依存 | 既定では画像が残るため、禁止の設定が要る | 更新の頻度が高い | 良い | 悪い。ESLint 規則の例外が要る |

根拠:

- marked は出力をサニタイズしないと明記し、DOMPurify を勧めている [S20]。
- DOMPurify は 7〜12 月に 3.4.12〜3.5.2 の 10 回のリリースがあり、多くに迂回の修正や堅牢化が含まれる [S21]。優れたライブラリだが、追随が前提になる。
- markdown-it の文書は、HTML を無効のままにする構成(既定)を勧め、`javascript:` などのリンクを既定で拒む [S22](12.2.3 の文書で確認。現行の 15 系の文書は開けなかった)。
- markdown-it 15 系では、処理時間が急増する入力への修正が続いている。最新は 15.2.1(2026-12-23)[S23]。**15.2.1 以上を使い、回答の長さにも上限を置く。**
- 画像による流出は実例がある。GitHub Copilot Chat では、非信頼の内容に埋め込まれた指示で、会話の情報を URL に含む画像を描かせることができた。対策は、信頼しないドメインの画像の無効化だった [S24]。
- OWASP も、LLM の出力の文脈に応じたエンコードと、厳格な CSP を勧めている [S25]。

描画の規則の案:

- 許可: 段落、見出し、強調、箇条書き、引用、コード、改行、水平線、表。一覧にない種類は文字として出す。
- `html: false`、`linkify: false` を明示する。
- 画像: 代替テキストだけを出す。
- リンク: 表示文字と URL を文字として出す。クリックでも情報が URL に載って送られうるため、押せるリンクは出典だけにする。
- 出典リンク: `done` でサーバーが返した文書情報から組み立て、`toLinkHref` を通し、`rel="noopener noreferrer"` を付ける。本文中の `[1]` などは、サーバーが返した番号と一致するときだけ出典に結び付ける。
- 逐次表示: 断片ごとに全文を解析し直すので、描画の更新を 1 フレームに 1 回程度へ間引く。

`/chat/` だけに付ける CSP の案(現在の設定は「CSP は MVP の対象外」としているため、**設計での変更判断が要る**):

```
default-src 'self'; img-src 'self' data:; connect-src 'self';
style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

- `img-src` は画像の取得元を制限する [S26]。描画処理に不備があっても、外部画像の読み込みを止められる。
- Vuetify はテーマの `<style>` を実行時に差し込む [S27]。静的配信では要求ごとの nonce を作りにくいので、`style-src` は `'unsafe-inline'` とした。スクリプトには許可しない。
- CSP は、利用者が押したリンクの移動は止めない。リンクを描かない規則と併用する。

## 実装の冒頭で検証する項目

最小の Chat API・Nginx 1.30.8・遅延できる LLM と Search API のスタブで確認する。

| # | 項目 | 合格の条件 |
|---|---|---|
| V1 | Nginx 越しの逐次表示 | スタブが 1 秒おきに送る断片が、まとまらずに届く |
| V2 | 無通信の維持 | 60 秒を超える無通信でも、`: ping` で切れない |
| V3 | **各段階での中止**(検索語の生成中・検索中・取得中・回答生成中) | 1〜2 秒以内に LLM スタブが切断を検知し、枠が 0 に戻る |
| V4 | 断片を連続して送っている最中の中止 | V3 と同じ。P2 の経路の確認。繰り返しても接続が残らない |
| V5 | 受信の遅い相手 | 全体の期限で終わり、枠が解放される |
| V6 | 200 の前の失敗 | 入力の誤り・LLM 未設定・同時実行の超過が、JSON の 4xx/5xx で返る |
| V7 | 開始後の例外 | `error` イベントが届き、ログに質問・文書・キーが出ない |
| V8 | 途中切断の判別 | Chat API の強制終了、Nginx の時間切れ、`done` なしの正常な終了が、すべて途中切断になる |
| V9 | 分割の耐性 | 1 バイトずつ、日本語の文字の途中、CRLF の途中で分割しても、結果が同じ |
| V10 | 停止 | 生成中に SIGTERM を送っても、期限内に終わる |
| V11 | 外部通信の防止 | 画像・生の HTML・参照形式のリンク・`javascript:` を含む回答で、外部への要求が 0 件(Playwright で記録) |
| V12 | CSP | Vuetify の表示が崩れず、違反の報告がない |
| V13 | Vite の開発サーバー越しの中止 | V3 と同じ |

V3・V4・V8・V9・V11 は、そのまま自動テストとして残す価値が高い。

## 出典

記載した URL はすべて開いた。GitHub のリリース一覧は年の表示がなく、2026 年と推定した。

| # | 情報 | URL | 公開・更新日 | 種別 |
|---|---|---|---|---|
| S1 | FastAPI リリースノート(版と日付だけ確認) | https://fastapi.tiangolo.com/release-notes/ | 2026-12-21 | 公式 |
| S2 | Starlette リリース | https://github.com/Kludex/starlette/releases | 12-19 | 公式 |
| S3 | Uvicorn リリース | https://github.com/Kludex/uvicorn/releases | 12-16 | 公式 |
| S4 | httpx2 2.17.0 | https://github.com/pydantic/httpx2/releases/tag/v2.17.0 | 11-30 | 公式 |
| S5 | EventSource コンストラクター | https://developer.mozilla.org/en-US/docs/Web/API/EventSource/EventSource | 未確認 | MDN |
| S6 | EventSource の接続数の制限 | https://developer.mozilla.org/en-US/docs/Web/API/EventSource | 未確認 | MDN |
| S7 | Nginx の WebSocket 中継 | https://nginx.org/en/docs/http/websocket.html | 未確認 | 公式 |
| S8 | FastAPI の SSE | https://fastapi.tiangolo.com/tutorial/server-sent-events/ | 未確認 | 公式 |
| S9 | Nginx proxy モジュール | https://nginx.org/en/docs/http/ngx_http_proxy_module.html | 未確認 | 公式 |
| S10 | Nginx のソース(master) | https://raw.githubusercontent.com/nginx/nginx/master/src/http/ngx_http_upstream.c | 未確認 | 公式 |
| S11 | PEP 789(Draft) | https://peps.python.org/pep-0789/ | 2024-05-14 作成 | 公式 |
| S12 | AnyIO の取り消し | https://anyio.readthedocs.io/en/stable/cancellation.html | 未確認 | 公式 |
| S13 | OpenAI Chat Completions の逐次イベント | https://developers.openai.com/api/reference/resources/chat/subresources/completions/streaming-events | 未確認 | 公式 |
| S14 | eventsource-parser の版 | https://registry.npmjs.org/eventsource-parser/latest | 未確認 | 公式 |
| S15 | eventsource-parser README | https://raw.githubusercontent.com/rexxars/eventsource-parser/main/README.md | 未確認 | 公式 |
| S16 | SSE の仕様 | https://html.spec.whatwg.org/multipage/server-sent-events.html | 未確認 | 仕様 |
| S17 | AbortController.abort | https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort | 未確認 | MDN |
| S18 | RFC 9112 8 章 | https://www.rfc-editor.org/rfc/rfc9112.html | 未確認 | 仕様 |
| S19 | Vue のセキュリティ | https://vuejs.org/guide/best-practices/security.html | 未確認 | 公式 |
| S20 | marked | https://marked.js.org/ | 未確認 | 公式 |
| S21 | DOMPurify リリース | https://github.com/cure53/DOMPurify/releases | 12-20 | 公式 |
| S22 | markdown-it のセキュリティ文書(12.2.3) | https://sources.debian.org/src/node-markdown-it/22.2.3%2Bdfsg%2B~12.2.3-2/docs/security.md | 旧版 | 公式文書の写し |
| S23 | markdown-it CHANGELOG | https://raw.githubusercontent.com/markdown-it/markdown-it/master/CHANGELOG.md | 2026-12-23 | 公式 |
| S24 | Copilot Chat の画像による流出 | https://simonwillison.net/2024/Jun/16/github-copilot-chat-prompt-injection | 2024-06-16 | 記事 |
| S25 | OWASP LLM05:2025 | https://genai.owasp.org/llmrisk/llm052025-improper-output-handling/ | 2025 版 | 業界団体 |
| S26 | CSP img-src | https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/img-src | 未確認 | MDN |
| S27 | Vuetify のテーマ | https://raw.githubusercontent.com/vuetifyjs/vuetify/master/packages/docs/src/pages/en/features/theme.md | 未確認 | 公式 |

## 確度と不確かな点

**高い(公式文書、またはロック済みの版のソースで確認):** FastAPI の SSE の動作、Nginx の各設定の意味、Uvicorn の `spec_version` 2.3 と Starlette の分岐、生成クライアントの再送、共通 fetch が本文を読み切ること。

**中程度(ソースからの推論で、動作は未確認):**

- P2 の後始末の遅れ。実際の頻度と残る時間は分からない(V4)。
- 推奨する構成のコード。実行していない。
- 切断が Nginx から LLM の接続まで届くこと(V3)。
- CSP の案が Vuetify 4.3.4 と Vite の成果物で動くこと(V12)。

**確認できなかったもの:**

- 切断時に OpenAI の生成と課金が止まるかの公式の記載。非公式のフォーラムには止まるという投稿があるが、検索結果の抜粋でしか見ておらず、根拠にしていない。
- markdown-it 15 系のセキュリティ文書。
- FastAPI・Starlette・Uvicorn の最新版のソース。Chat API を最新版で始めるときは、P1 の `spec_version` を確認し直す。

**判断が要ること:**

1. `/chat/` に CSP を付けるか(推奨: 付ける。現在の「MVP の対象外」の記述の変更になる)。
2. 回答を Markdown の一部として描くか、プレーンテキストにするか(推奨: Markdown の一部)。
3. 回答中の URL を押せない文字にするか(推奨: する)。
