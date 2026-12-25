# Chat View フロントエンド設計書 v0.1

- 版: v0.1(初版)
- 更新日: 2026-12-25
- 前版: なし
- 状態: 設計済み・未実装(タスク `20261225_create_chat_view`)。設計判断はすべてユーザーが承認した(区分は 9 章)。PR #147 のレビューの反映で補った細部は「導出」と示す
- 位置づけ: Chat View のコードの構成(ビルド・配信・ディレクトリ・依存の規則・受信・会話の状態・描画・テスト)と、Search View に導線を足すときの実装の正本
  - 機能は `ui-chat-functions-v0.1.md`(以下 CF)、見た目・操作・文言は `docs/v0.x/ui-design/chat-view-v0.1.md`(以下 CV)、API の契約は `../api/chat/chat-api-v0.1.md`(以下 CA)、安全性とテスト項目は `../api/chat/chat-api-architecture-v0.1.md`(以下 CAA)、サーバーの構成と CI は `../api/chat/chat-api-module-structure-v0.1.md`(以下 CMS)
  - Search View のフロントエンド設計は `../ui-search/frontend/`(以下 SFE)。書いていないことは、Search View の作り方に合わせる
  - 区分・ID・そのほかの略称の凡例は CA の 0 章。ファイル名は設計上の名前で、実装時に変えてよい(責務と依存の向きは変えない)

## 1. ビルドと配信(確定(G2)。CHAT-P-70)

`apps/web` の中の **3 つ目の別ビルド**にする。Search View と同じ型(事実。`apps/web/vite.search.config.ts`)。

| 項目 | 値 |
| --- | --- |
| 設定 | `vite.chat.config.ts`。`root: src/chat`、`base: '/chat/'`、`cacheDir: node_modules/.vite-chat`、`outDir: dist-chat` |
| 開発サーバー | ポート 5175、`npm run dev:chat` |
| `npm run build` | 型検査 → Admin → Search → Chat |
| 転送(`vite.shared.ts`) | `/api/chat` を `/api` より先に置く。転送先は `LORELEY_DEV_CHAT_API_TARGET`(CAA 6.3) |
| 配信 | `Dockerfile` で `vite.chat.config.ts` を `COPY` に足し、`dist-chat/` を `/usr/share/nginx/html/chat` に置く。Nginx の location は CAA 6.3・6.4。`/chat` の 301 はクエリを引き継がない(質問を URL に入れないため) |
| 除外の設定 | `dist-chat/` を、`dist-search/` と同じ場所(`.gitignore`・`.dockerignore`・`.prettierignore`・ESLint)に足す |

- 画面は 1 つで URL も 1 つなので、**`vue-router` を使わない**。サーバーの状態は CEP-02 だけなので、**`vue-query` も使わない**。
- 依存に `markdown-it`(15.2.1 以上。R2 論点 5)と `eventsource-parser`(4.1.3。R2 論点 4)を足す。Chat だけが使う。

## 2. 共有するコード(確定(G2)。CHAT-P-71)

アプリどうしは import できない(依存ルール SR-1)ので、Chat も使うものを `search/` から `shared/` に移す。**動作と見た目は変えない。**

| 移すもの | 移動先 | 変更 |
| --- | --- | --- |
| `search/lib/externalLink.ts`(`toLinkHref`) | `shared/lib/externalLink.ts` | なし |
| `search/components/SourceTag.vue` | `shared/ui/SourceTag.vue` | なし |
| `search/components/MascotImage.vue`・`StateIllustration.vue`、`search/assets/mascot/` | `shared/ui/`、`shared/assets/mascot/` | なし |
| `search/components/SearchLogo.vue` | `shared/ui/AppLogo.vue` | 副題(「検索」「チャット」)と大きさ(中央・上部バー)を引数にする |

- 新しく足すもの: `shared/theme/icons.ts` に `mdiStop`・`mdiMessageTextOutline`。`shared/api/chatStatus.ts`(4.3)。
- 採らなかった案: Chat に写しを持つ。Search のコードは変わらないが、リンクの安全判定が 2 か所になり、片方だけ直す事故が起きうる。
- **画像の置き場は、Search View の設計で確定した判断(SFE-P-31。`search/assets/mascot/`)の変更になる**。影響は `../ui-search/frontend/ui-search-frontend-v0.3.md` に書く。
- 注意・失敗の表示は、`shared/ui/PageAlert.vue` を使わず Chat に部品を持つ。`PageAlert` には灰色の種類がなく、失敗のアイコンも CV 4.5 と違うため。

## 3. ディレクトリと依存の規則(確定(G2)。CHAT-P-72)

```text
apps/web/src/chat/
├── index.html・main.ts
├── app/          App.vue・setupVuetify.ts
├── api/          index.ts(公開口)・answerStream.ts(CEP-01 の送信と受信)・events.ts(型と形の検査)
├── lib/          conversation.ts(会話の状態遷移)・history.ts(送る会話の組み立て)・citations.ts(印の解析)
│                 markdown.ts(Markdown → 描いてよい要素の木)・failure.ts(失敗の分類 → 文言)
├── composables/  useConversation.ts・useChatStatus.ts・useExchangeScroll.ts
├── components/   ChatShell・QuestionForm・DisclosureNote・ExchangeItem・AnswerBody・CitationList
│                 ResultNotice・DisabledState・UnavailableState
└── pages/        ChatPage.vue
```

| 規則 | 内容 |
| --- | --- |
| CR-1 | `admin/`・`search/`・`chat/` は互いに import しない |
| CR-2 | `chat/api/` の中身は、公開口 `@/chat/api` からだけ使う |
| CR-3 | `lib` は `vue` を import しない。`@/chat/api` は型だけ使える |
| CR-4 | 層の向きは `api`・`lib` → `composables` → `components` → `pages` → `app` → `main.ts`。`components` は `@/chat/api` の型だけを使い、データは引数で受ける |
| CR-5 | `markdown-it` は `lib/markdown.ts`、`eventsource-parser` は `api/answerStream.ts` だけが import する |
| CR-6 | API のパス `/api/chat/v1` を書けるのは `chat/api/` と `shared/api/` だけ |

`eslint.config.js` に、次のゾーンを Search と同じ型で足す。どのゾーンでも、自分自身の import は許す。

| ゾーン | 許可 | このゾーンに固有の禁止 |
| --- | --- | --- |
| `chat/api` | `shared/api`、`fetch`、パス `/api/chat/v1`。`answerStream.ts` だけ `eventsource-parser` | `.vue`、ほかの `chat/` |
| `chat/lib` | `shared/`、`@/chat/api` の型。`markdown.ts` だけ `markdown-it` | `vue`(型も)、`.vue` |
| `chat/composables` | `@/chat/api`、`chat/lib`、`shared/` | `.vue` |
| `chat/components` | `chat/composables`、`chat/lib`、`shared/`、`@/chat/api` の型。`.vue` だけ `vuetify` | `@/chat/api` の値 |
| `chat/pages` | `chat/app` 以外の `chat/`、`shared/` | `vuetify` |
| `chat/app` | `chat/` のすべて、`shared/`。`setupVuetify.ts` だけ `createVuetify` | — |
| `chat/main.ts` | `chat/app`、`shared/theme`、`vuetify/styles` | ほかの `chat/` |

- すべてのゾーンで禁止するもの: `admin/`・`search/`、`vue-router`、`@tanstack/vue-query`、表にない場所での `vuetify`・`fetch`・`markdown-it`・`eventsource-parser`・API のパス。
- 既存のゾーンの変更: `admin/`・`search/`・`shared/` で `chat/` を禁止する。`shared/api` に、パス `/api/chat/v1` を許す(`chatStatus.ts`)。ESLint の `ignores` に `dist-chat/` を足す。
- テスト(`src/chat/**/*.test.ts`・`tests/support/chat/`)にも、Search と同じゾーンを足す。

相手のアプリを 1 つと仮定している箇所(`FOREIGN_APPS`、`buildTestsSupportAppRules`・`buildAppSourceTestRules` の `otherApp` など。事実)は、複数を受けるように直す。`tests/support/dependencyRules.test.ts`・`dependencyMatrix.test.ts` に CR-1〜6 の違反の例を足す。`localStorage` の禁止(R14)と `vue/no-v-html` は、そのまま Chat にも効く。

## 4. API の層(確定(G2)。CHAT-P-73)

### 4.1 型は手で書く

**OpenAPI からの生成を使わず、`chat/api/events.ts` に手で書く。** API は 2 本だけで、CEP-01 の応答は SSE なので、OpenAPI ではイベントの種類と順序を表せない。生成クライアントの SSE 機能は、失敗時に自動で再送するので使えない(R2)。

- 受け取った値は、使う項目の形を実行時に検査する。知っている 4 種類のイベントの形が違えば、結果を `server`(4.2)にする。知らない `event` と項目は無視する(CA 3.2)。形は正しいが code を知らない `error` は、結果は `error` のままで、`internal_error` と同じ文言にする。
- 画面とサーバーのずれは、実際の Chat API とつなぐスモーク(8.3)で見つける。

### 4.2 `answerStream.ts`

`fetch` で POST し、本文を読みながらイベントを呼び出し側に渡す。結果は次のどれか 1 つで返す。CF 4.3 の表の行に対応する。

| 結果 | 条件 |
| --- | --- |
| `done` | 正しい形の `done` を受け取った |
| `error` | 正しい形の `error` を受け取った。`code` を渡す |
| `rejected` | 応答が 200 以外。JSON なら `code`、そうでなければステータスだけを渡す |
| `server` | 応答のヘッダーが届く前に、通信が失敗したか 60 秒たった。200 だが `text/event-stream` でない。`done`・`error`・`status`・`delta` の `data` が、JSON として読めないか、必須の項目がないか、型が違う |
| `disconnected` | 応答が始まった後に、終端のイベントなしに終わった、読み取りが失敗した、60 秒間 1 バイトも届かない |
| `aborted` | 自分で通信を閉じた。画面には反映しない |

- 終端のイベントか、形の違うイベントを受け取ったら、読むのをやめて通信を閉じる。その後の通信の失敗で結果を変えない。形の違う `done` を完了として扱わないので、やり取りは「失敗」になり、`history` に入らない。
- 60 秒は、イベントではなく**バイトが届くたびに**数え直す(`: ping` も数えるため)。
- 文字は、分割された UTF-8 を続けて復号できる `TextDecoder`(`stream: true`)で読む。
- `shared/api/fetchWithTimeout.ts` は、本文を最後まで読んでから返す(事実)ので使わない。
- 自動では再送しない。

### 4.3 CEP-02

`shared/api/chatStatus.ts` に、CEP-02 を読む関数 `fetchChatStatus()` を 1 つ置く。Chat View と Search View の導線(7 章)の両方が使う。`fetchWithTimeout` を使い、形を検査し、失敗は例外にする。

## 5. 会話の状態(確定(G2)。CHAT-P-74)

`lib/conversation.ts` は通信も Vue も知らない純粋な状態遷移、`useConversation` は要求の番号と通信の管理を持つ。

| 状態 | 内容 |
| --- | --- |
| やり取り(古い順) | `id`、`question`、`answer`(届いた文)、`state`(`generating`・`completed`・`cancelled`・`failed`)、`phase`、`result`(`done` の内容か、失敗の分類) |
| 現在の要求 | 番号と `AbortController`。なければ生成中でない |

| きっかけ | 遷移 |
| --- | --- |
| 送信 | 番号を進める。`history` を作り、`generating` のやり取りを足し、`useChatStatus` が持つ送り先(`DisclosureNote` に渡しているものと同じ値)を添えて、通信を始める |
| `status` | `answer` を空にし、`phase` を変える |
| `delta` | `answer` の末尾に足す。`phase` は「回答を書いています」 |
| `done` | `completed`。`result` に入れる |
| `error`・`rejected`・`server`・`disconnected` | `failed`。分類を入れる。`rejected` の `llm_destination_changed` だけは、下の手順の後に `failed` にする |
| 中止・離脱(`pagehide`) | CF 3.4 の 2 の順に、その場で `cancelled` にして通信を閉じる |
| 新しい会話 | 同じ手順の後、やり取りをすべて消す |

- 通信の側の処理は、状態を変える直前に番号を照合する(CF 3.4)。照合は `useConversation` の 1 か所の関数を必ず通す。
- `history` は、`completed` のやり取りの全件を CA 2 章の形にする。`answer` は届いた文のまま(印を除かない)、`not_found` は空文字。`answer` が空の `answered`・`no_citation` は起きない(CAA 5.2 の 6)。
- 入力欄の文は会話の状態に入れない。失敗・中止で欄が空なら質問文を戻す(CF 3.2)。
- 送り先の読み直し(CF 3.1)は `useChatStatus` が持つ。前の読み直しの応答が後から届いても、新しい結果を上書きしない。読み直すのは、「新しい会話」と、結果が `server`・`disconnected`・`rejected`(JSON の `code` が `chat_disabled`・`invalid_request`・`origin_not_allowed`・`host_not_allowed` のものと、413 を除く)のとき。`llm_destination_changed` は読み直しの対象に入る。
- **送り先が変わっていたとき**(CF 3.1。照合は確定(PR #147 のレビュー)、手順は導出): `rejected` の `llm_destination_changed` を受けたら、`useConversation` は `generating` のまま `useChatStatus` の読み直しを待ち、番号を照合してから `failed` にする。分類は、読み直しの結果で「送り先が変わった」「送り先が変わったが読み込めない」「無効」の 3 つに分ける。`useChatStatus` への依存は、読み直しの関数を引数で受ける形にする。読み直しは `fetchWithTimeout` の時間切れで必ず終わる(4.3)。
- 送信に添える値は、送信の時点の値を 1 回だけ読む。生成中に読み直しが届いても、送った要求は変わらない。
- `useChatStatus` は、やり取りがある間の読み直しで `llm_host` か `llm_model` が変わったら `destinationChanged` を立て、次の送信か「新しい会話」で下ろす。`DisclosureNote` は、これを引数で受けて「送り先が変わりました」を出す(導出)。やり取りの有無は `ChatPage` が渡す。
- **会話の途中で無効になったとき**(CF 4.4): `rejected` の `chat_disabled` を受けたら、`useConversation` がやり取りを `failed` にし、`useChatStatus` を「無効」にする。それより前に始めた読み直しの応答は捨てる。`ChatPage` は、「無効」のとき `QuestionForm` と `DisclosureNote` を出さず、やり取りがあれば入力欄の場所に無効の説明を、なければ `DisabledState` を出す。`enabled=false` の読み直しが次の回答の生成中に届いたら、その回答が終わってから反映する(「中止」の操作を消さないため)。

## 6. 回答の描画(確定(G2)。CHAT-P-75)

`lib/markdown.ts` が、文を**描いてよい要素だけの木**に変え、`AnswerBody.vue` がその木を Vue の要素にする。HTML の文字列は作らない(CF 5.1)。木の型にない要素は、描く手段がない。

| `markdown-it` の設定 | 理由 |
| --- | --- |
| `html: false` | 生の HTML を文字として扱う |
| `linkify: false` | URL を自動でリンクにしない |
| `reference` の規則を無効にする | `[出典1]: …` の行がリンクの定義とみなされて消えるのを防ぐ。印と形が同じなため |

- 画像は代替テキスト、リンクは「文字(URL)」の文字だけの節にする。文字と URL が同じなら 1 回だけ出す。対応を決めていない要素は、中の文字だけを残す。
- 見出しは `h3` 以下に下げる(CV 4.3)。
- **印**: 文字とコードの中身に、CA 3.3 の正規表現を `lib/citations.ts` の 1 つの関数で当てる。`citations` にある番号だけを印の節にし、ないものは除く。`done` の前は、すべて除く。
- **印が途中まで届いた文**(`[出` など)は、生成中の一瞬だけ文字として見える。表示を遅らせる処理は足さない(既知の制限)。
- **更新の間引き**: `delta` のたびに全文を解析し直すと、長い回答で重くなる。解析は 100 ms に 1 回までにし、`done`・中止・失敗では必ず最後の文で描き直す(100 ms は仮値)。

## 7. Search View の導線(確定(G2)。CHAT-P-76)

表示の条件は CF 2.2、位置と見た目は `docs/v0.x/ui-design/search-view-v0.3.md`。

- `search/queries/chatStatus.ts` が 4.3 の関数を `vue-query` で 1 回だけ読む(再試行なし、読み直しなし)。失敗の記録も通知もしない。
- `enabled=true` のときだけ、`search/components/ChatLink.vue`(`<a href="/chat/">`)を `SearchShell` に渡す。
- 開発サーバーは別ポートなので、`/chat/`・`/search/` の間の移動は compose の `web` で確かめる。

## 8. テスト(確定(G2)。CHAT-P-77・78)

項目は CAA 9 章が正本。ここでは置き場と、既存の仕組みの変更を決める。

### 8.1 単体

`src/chat/` の各ファイルの隣に置き、既存の Vitest で実行する。状態遷移・受信・描画は、`lib` と `api` の関数を直接試す。受信は、1 バイトずつなど任意に区切った `ReadableStream` を返す `fetch` の代役を使う。

`vue-query` を足す Search の単体テストと E2E では、**CEP-02 の既定のモックを「無効」にする**。既存のテストが、モックのない要求で失敗しないようにするため(`tests/support/search/mockApi.ts`)。

### 8.2 E2E(モック)

| 項目 | 内容 |
| --- | --- |
| spec | `tests/e2e/chat/`。補助は `tests/support/chat/` |
| Playwright | プロジェクト `chat-chromium` と、開発サーバー(ポート 15175)を足す。3 つの開発サーバーのすべてで、`LORELEY_DEV_API_TARGET` と `LORELEY_DEV_CHAT_API_TARGET` を `http://127.0.0.1:1` にする |
| 既存の `chromium` | `testIgnore` に `**/tests/e2e/chat/**` を足す |
| `globalSetup` | Chat の開発サーバーも温める |

Playwright の要求の差し替えは、応答を分割して送れない(推測。実装時に確かめる)。生成中・中止・途中切断など、時間をかけて届く場面は、ページに `fetch` の代役を入れて作る。代役は `tests/support/chat/` に 1 つだけ置く。

### 8.3 ブラウザ + Nginx のスモーク(CHAT-P-78)

CSP と、画面・Nginx・Chat API の組み合わせを確かめる(CAA 9 章の「ブラウザ + Nginx」)。**既存の実バックエンドのスモークに相乗りする。**

- spec は `apps/web/tests/real-backend/chat/` に数件だけ置き、`tests/real-backend/playwright.config.ts` に別のプロジェクトとして足す。
- `scripts/run-admin-real-backend-test.sh` を次のように変え、テスト用の上書き(`tests/integration/admin-real-backend/compose.test.yaml`)で Chat を有効にしてスタブにつなぐ。

  | 変数 | 足すもの |
  | --- | --- |
  | `IT_SERVICES` | `mcp`・`chat`・`llm-stub`(CMS 5.1) |
  | `IT_PORTS` | `mcp:8003`・`llm-stub:8005`。`chat` は publish しないので足さない |
  | `IT_WAIT_CHECKS` | `mcp:healthy`・`chat:healthy`・`llm-stub:healthy`(スタブの healthcheck は上書きに書く) |
  | 値の固定 | `MCP_HOST_PORT=8003` と `MCP_ALLOWED_HOSTS=""`(compose の既定の `mcp:8003` を使う。MA 7.3)を `export` する。後者は、開発者の `.env` の値で Chat が 421 になるのを防ぐため。冒頭のコメントの「固定する値」にも、ポート 8003・8005 と許可する Host を足す |
- 質問から出典まで、CSP のヘッダーと違反 0 件、差し込んだ外部の画像が止まること、Search View の導線から Chat View への移動を確かめる。
- 文書は、既存の補助と同じ方法でクロールして用意する。

| 案 | 評価 |
| --- | --- |
| **既存のスモークに足す(推奨)** | スタックの起動とビルドが 1 回で済み、CI のジョブと `EXPECTED_JOBS` も増えない。欠点は、名前が `admin-real-backend` のままで Chat を含むと分かりにくいこと(README に書く)と、Chat の失敗で同じジョブが失敗すること |
| Chat 用のスクリプトと CI ジョブを足す | 分担は明確だが、スタックの起動がもう 1 回増える |

CI の変更検知は CMS 6 章。`apps/web/` の変更で動くもの(`web`・`e2e`・スモーク)は、今の規則のままで Chat にも効く。

## 9. 確認状況

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| CHAT-P-70 | 3 つ目の別ビルド。`vue-router` と `vue-query` を使わない。`markdown-it` と `eventsource-parser` を足す | 確定(G2) | 1 |
| CHAT-P-71 | リンクの判定・ロゴ・タグ・キャラクターを `search/` から `shared/` に移す | 確定(G2)。SFE-P-30・31 の置き場が変わる | 2 |
| CHAT-P-72 | ディレクトリと依存の規則 CR-1〜6 | 確定(G2) | 3 |
| CHAT-P-73 | API の型は手で書き、受信を自作する。CEP-02 の読み取りは Search と共有する | 確定(G2) | 4 |
| CHAT-P-74 | 会話の状態遷移と要求の番号の持ち方。表示中の送り先を送信に添える | 確定(G2)。送り先を添えることは確定(PR #147 のレビュー)、409 の後の手順は導出 | 5 |
| CHAT-P-75 | 描いてよい要素だけの木に変えて描く。解析は 100 ms に 1 回まで | 確定(G2)。描画の方針は確定(G1-8・9) | 6 |
| CHAT-P-76 | Search の導線の実装 | 確定(G2)。有効なときだけ出すことは確定(G1-11) | 7 |
| CHAT-P-77 | 単体と E2E の置き場、`chat-chromium`、ポート 15175 | 確定(G2) | 8.1・8.2 |
| CHAT-P-78 | CSP のスモークを、既存の実バックエンドのスモークに足す | 確定(G2) | 8.3 |

実装時に確かめること: `eventsource-parser` の溜め込みの上限の既定が、1 つの大きな `delta`(CAA 3.6)を妨げないこと。`VTextarea` の自動の高さ調整が CSP の下で動くこと(CHAT-V-7)。
