# Chat View フロントエンド設計書 v0.2(v0.1 への追補: データソースの絞り込み)

- 版: v0.2
- 更新日: 2026-12-28
- 前版: `ui-chat-frontend-v0.1.md`(変更しない)
- 本書の形: **追補**。**v0.1 と本書を組で読む**。食い違うところは本書を正とし、本書にない節は v0.1 のまま。見出しの番号は v0.1 の章番号を指す(5.1 は新設)
- 状態: 実装済み(タスク `20261228_chat_source_filter`。GitHub Issue #168)
- 位置づけ: 機能は CF の 3.5、配置・文言・フォーカス・読み上げは `docs/v0.x/ui-design/chat-view-v0.3.md`(以下 CV3)が正本。区分・略称の凡例は `../api/chat/chat-api-v0.2.md` の 0 章。ファイル名・関数名は、実装時に変えてよい
- 改訂の要点: Search View の絞り込みの部品を `shared/` に移して共用し、一覧の取得と選択の状態を Chat に足す
- 変更した節: 2、3、4.4(新設)、5、5.1(新設)、8、9

## 2. 共有するコードへの追加(CHAT-P-79)

`search/` から `shared/` に移す(採用(#168-D12))。**Search View の見た目と動作は変えない。**

| 移すもの | 移動先 | 変更 |
| --- | --- | --- |
| `search/components/SourceMenu.vue`・`SourceFilter.vue` | `shared/ui/` | 下の 3 点 |
| `search/lib/searchParams.ts` の `MAX_SOURCE_IDS` | `shared/lib/sourceFilter.ts`(新設) | なし |
| `search/lib/sourceListState.ts` の型 `SourceListState` と `hasNoSources` | 同上 | `shared/` は `@/search/api` と `search/lib` を import できないので、部品が使う項目だけの型にする。一覧の項目は `source_id`・`status`・`description`・`document_count`、失敗は `isRetryable`・`note`。Search の生成型と `SearchErrorView` は、そのまま代入できる |

- `toSourceListState` は、Search のエラーの分類に依存するので `search/lib` に残す。
- **変更 1: 文言と表示の差を props で受ける。** 対象は、メニューの説明文、一覧の失敗のときに対象を示す文、一覧にない ID の印と注記、タグの欄の最大の高さ。既定値は Search View の今の表示とする。
- **変更 2: `commit()` を公開する**(5.1)。
- **変更 3: 下書きを 2 回反映しない。** 反映したら、比べる基準(`draftStartKey`)を反映した値に更新する。今の実装は、閉じるときに 1 回だけ比べる前提で、基準を更新しない(事実。`SourceMenu.vue`)。このまま `commit()` を足すと、メニューを閉じて選択を外した後の送信で、古い下書きが再び反映されうる(導出)。
- `data-testid` は変えない。Search の E2E をそのまま使って、移した後も動作が変わらないことを確かめるため。
- 部品の中の `PageAlert` は、そのまま使う。v0.1 の「Chat の注意・失敗には `PageAlert` を使わない」は、やり取りの中の表示についての判断で、変えない。

## 3. ディレクトリと依存の規則への追加(CHAT-P-80)

| 足すファイル | 責務 |
| --- | --- |
| `chat/api/sources.ts` | 一覧の取得と形の検査(4.4) |
| `chat/lib/sourceScope.ts` | 失敗の分類、一覧にない ID の判定 |
| `chat/composables/useSourceScope.ts` | 一覧の状態、選択、再試行(5.1) |
| `chat/components/ConversationSources.vue` | 会話中の読み取り専用の表示と「新しい会話で対象を変更」 |

- **CR-6 の改め**: API のパス `/api/search/v1` を、`search/api/` に加えて `chat/api/` にも書ける。`/api/chat/v1` の規則は変えない。
- `eslint.config.js`: `chat/api` のゾーンの `allowApiPaths` に `/api/search/v1` を足し、`API_PATH_PLACES` の説明を直す。テストのゾーンも同じにする。`dependencyRules.test.ts` に、許可と、`chat/lib`・`chat/components` などでの違反の例を足す。
- CR-1(アプリどうしは import しない)は変えない。Search の生成クライアントは使わない。

## 4.4 データソースの一覧の取得(新設。CHAT-P-80)

- `chat/api/sources.ts` に `fetchSources()` を置く。`GET /api/search/v1/sources`(SEP-03)を `createFetchWithTimeout` で呼ぶ。期限は Search View と同じ 45 秒(事実。`apps/web/src/search/api/client.ts` の `TIMEOUT_MS`)。
- 項目の型は `chat/api/sources.ts` に書く。`chat/api` は `shared/lib` を import できない(事実。`eslint.config.js` の `chat-api` のゾーン)ため。2 章の部品の型には、そのまま代入できる。
- 2 章の 4 項目の形を `findShapeProblem` で検査する。失敗は `normalizeFetchError` で `ApiError` にして投げる。
- 再試行できない失敗は、HTTP 4xx だけとする(Search View の一覧と同じ結果になる。`errorView.ts` の `sources` の場合)。分類は `chat/lib/sourceScope.ts` の小さな関数に書き、Search の `errorView.ts` は移さない(案。検索・本文のエラーの分類まで `shared/` に広げないため)。
- 型を手で書く理由は 4.1 と同じ方針(Chat は生成クライアントを持たない)。項目のずれは、実バックエンドのスモークで見つける。
- 自動では再試行しない。`vue-query` も使わない(v0.1 1 章のまま)。

## 5. 会話の状態への追加

- `Exchange` に `sourceIds`(送ったときの範囲。昇順。絞り込みなしは空の配列)を足す。どの状態に遷移しても保つ。
- `useConversation` は、送り先と同じように、選択を読む関数を引数で受ける。`send` の中で 1 回だけ読み、その値を `Exchange` と要求の両方に使う。
- 要求の `source_ids` は、範囲が空でないときだけ項目を足す。`[]` を送らない(CA 2 章で 400 になる)。
- 範囲つきの `not_found` の表示と読み上げは、`Exchange.sourceIds` で決める。

## 5.1 選択と一覧の状態(新設。CHAT-P-81)

`useSourceScope` は次を持つ。`useConversation` と `useChatStatus` を知らない。

| 状態 | 内容 |
| --- | --- |
| 選択 | 反映済みの ID の配列(昇順・重複なし) |
| 一覧の状態 | `SourceListState`(読み込み中・取得済み・失敗) |
| 一覧にない ID | 一覧が取得済みのときだけ計算する |
| 読み込みの番号 | 後から始めた読み込みを、前の遅れた応答で上書きしないため(`useChatStatus` と同じ方式) |

| きっかけ | 動き |
| --- | --- |
| 状態が「利用可」になり、まだ一度も読んでいない | 読み込む |
| 「新しい会話」「新しい会話で対象を変更」 | 一度でも読み始めていれば読み直す。取得済みなら、終わるまで前の一覧を表示し、失敗しても残す。失敗の状態なら「再試行」と同じ |
| 「再試行」 | 失敗の表示を残したまま読み込む(再試行中の表示にする) |
| 送信 | 選択だけを使う。一覧の状態は見ない |

- `ChatPage` が「新しい会話」で一覧を読み直すのは、送り先の読み直しで利用可と分かったときだけ。Chat が無効・利用不可の間は読まない(CF 3.5.3)。
- 初めての読み込みが終わる前に「新しい会話」を押したときは、番号の新しいほうの結果だけを使う。
- 選択は、一覧の読み直しの結果で変えない(CF 3.5.3)。

**画面のつなぎ(`ChatPage`)**

- 会話前は `SourceFilter`、会話中は `ConversationSources` を、入力欄の置き場(`composer`)に出す。**`QuestionForm` の要素を作り直さない**位置に置く(v0.1 と CV3 1 章)。
- 会話前の行は、入力欄の `form` の外に置く。
- **`submit()` の先頭で `SourceFilter` の `commit()` を呼ぶ**(採用(#168-D10))。メニューの外を押すとメニューは閉じるが、選択の反映は `watch` によるので次の更新まで遅れ、送信の処理が先に動く(Vuetify の click-outside は閉じる処理を `setTimeout` で呼ぶ。E2E で確かめる)。`commit()` は次を、非同期の待ちを挟まずに行う。
  1. 下書きと基準が違えば、`apply` を発火する。親は、その場で選択を更新する。
  2. 基準を更新し、メニューを閉じる。
- `commit()` は「メニューが開いているか」では判断しない。外側を押した時点で、開いている印だけが先に下りていることがあるため(同上)。
- 「新しい会話で対象を変更」は、v0.1 の「新しい会話」と同じ処理をし、フォーカスの移り先だけを変える(CV3 7 章)。送り先の読み直し(CF 3.1)も同じように行う。
- 生成中は `ConversationSources` のボタンを `aria-disabled` にし、押されても無視する。

## 8. テストへの追加

| 種類 | 内容 |
| --- | --- |
| 単体(`shared/ui`) | 移した部品のテストを一緒に移す(`search/` と `tests/support/search` に依存させず、失敗状態は共有の型で直接組み立てる)。`commit()`: 開いたまま・閉じた直後・変更なし・反映後に外した後の 4 つで、反映が 1 回以下で、古い下書きが戻らないこと |
| 単体(Chat) | 一覧の読み込み・再試行・読み直しの失敗・遅れた応答の破棄、一覧にない ID が残ること、範囲が後続の質問に使われること、送信の後に選択を変えても `Exchange` と要求が変わらないこと、未選択では `source_ids` の項目がないこと、「新しい会話」で選択が残ること、範囲つきの `not_found` の文と読み上げ |
| E2E(モック) | 既定のモックに一覧を足す。複数を選んで質問し、追加質問でも同じ `source_ids` が送られること。会話中は変えられず、「新しい会話で対象を変更」で選べるようになること。生成中は押せないこと。メニューを開いたまま「送信」を押したときに、チェックが要求に入ること(Enter はこの状態を作れる場合だけ)。一覧の失敗と再試行、一覧にない ID、登録 0 件。キーボードだけの操作。375px・320px で多数を選んだときの配置。既存のスクロールの spec が通ること |
| E2E(Search) | 既存の spec を変えずに通ること |
| スモーク(実バックエンド) | 既存の質問のテストに、データソースを選ぶ操作を足す |

- 開発サーバーで一覧を出すには、`LORELEY_DEV_API_TARGET` の先に `api` が要る。Chat の転送先(`LORELEY_DEV_CHAT_API_TARGET`)とは別の変数なので、同じ環境を指すようにする(v0.1 の CAA 6.3)。

## 9. 確認状況への追加

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| CHAT-P-79 | 絞り込みの部品を `shared/` に移し、違いを props で受ける。反映したら基準を更新する | 移すことと props は採用(#168-D12)。基準の更新は導出 | 2 |
| CHAT-P-80 | 一覧を `chat/api` が Search API から直接読む。CR-6 を広げる | 採用(#168-D11)。失敗の分類の置き場は案 | 3・4.4 |
| CHAT-P-81 | 選択と一覧の状態を `useSourceScope` が持つ。送信の先頭で `commit()` を呼ぶ | 採用(#168-D9〜D11)。状態の分け方と `commit()` の細部は導出 | 5・5.1 |
