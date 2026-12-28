# 0001 作業プラン: Chat のデータソース絞り込み(Issue #168)

- planner が作成し、メインが要約して保存した。
- 承認: ユーザー指示「本タスクはユーザー承認不要なのでPR作成まで進めて」(2026-12-28)により省略
- ブランチ `feature/chat-source-filter`、レビューの比較基準 `c195000`

## 受け入れ基準

1. 1件/複数件を選んで質問すると、LLM に渡る検索結果・一覧・本文と `done` の出典が選択範囲だけになる。
2. `source_ids` のない要求はこれまでと同じ動作。選択は後続の質問にも使う。
3. LLM が `source_ids` を省略・変更しても、範囲外の `document_id` を指定しても、範囲は広がらない。
4. 会話中の変更、対象の消失、0件、一覧の取得失敗が下の決定どおりに動く。
5. MCP Server の Tool の契約と Search API は変わらない。
6. 設計書・README・単体・結合・E2E を更新し、`ci-result` が成功する。

## 決定と理由(サーバー)

- D1: 範囲の強制は `chat` の `ToolRunner`(`apps/chat/src/loreley_chat/tools.py`)で行う。`mcp`・`api` のコードは変えない。LLM が Tool を使う経路はここだけ。`get_document` への引数追加は外部クライアントに見える契約変更になり、守りも強くならない。
- D2: CEP-01 に任意項目 `source_ids`。各要素 `^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$`、1〜50件、重複可(件数は重複込み)。Search API と同じ規則。
- D3: 項目の省略だけが「絞り込みなし」。`[]`・`null` は 400 `invalid_request`(黙って全件に広がるのを防ぐ)。
- D4: 内部は「絞り込みなし」= `None`、範囲 = 集合。空集合を `None` と扱わない(`mcp` の API クライアントは空の `source_ids` を指定なしとして送るため)。
- D5: `source_id` の存在は確かめない。削除済み・未登録は0件で `not_found`。
- 範囲があるときの Tool:
  - `search_documents`: `source_ids` を `chat` が必ず組み立て直す。省略・`null`・`[]` は選択範囲全部、文字列配列は積集合。積が空・その他の型は `mcp` を呼ばず固定の英語文を返す(MCP SDK の `pre_parse_json` が JSON 文字列を配列に読み替えるので素通し不可)。結果に範囲外文書があれば `McpFailureError` → `search_failed`。
  - `get_document`: 結果の `source_id` が範囲内のときだけ LLM に渡し出典に登録。範囲外・`source_id` なしは本文もタイトルも渡さず固定の英語文。
  - `list_sources`: `items` を範囲内だけにし `total` を除く。`next_offset` は残す。
  - 範囲外の拒否は確定した結果で、未回復の失敗・`has_found_documents`・`has_successful_search`・`queries` に入れない。ログの失敗回数には数える。失敗後の回復判定(CAA 3.3)は `mcp` に実際に送った引数で比べる。
  - LLM 入力: 範囲があるときだけ user メッセージの JSON に `selected_source_ids` を足し、固定指示に「範囲内しか検索できない。見つからなければ選択範囲では見つからないと書く」を足す(強制手段ではない)。
- 残る制約(設計書に書く): 範囲外の本文は一度 `chat` のメモリに届いて捨てる(LLM・ブラウザ・ログには出ない)。`history` の由来は検証できず、画面の固定で混入を防ぐ。`history` は根拠・出典にならない。

## 決定と理由(画面)

- D6: 選択を変えられるのはやり取りがないときだけ。会話中は読み取り専用表示と「新しい会話で対象を変更」ボタン(押すと会話を消し、選択を残し、選ぶボタンへフォーカス)。前の範囲の情報の混入を防ぎ、会話を不意に失わせない。
- D7: 「新しい会話」でも選択は残す。再読み込みで消える(メモリのみ)。
- D8: 生成中は「新しい会話で対象を変更」を `aria-disabled`。上部の「新しい会話」は従来どおり。
- D9: 送信時に選択を1回だけ読み、`Exchange.sourceIds` に保存する。
- D10: メニューを開いたまま「送信」でも、送信前に下書きを同期で確定する(`commit()` を公開し `submit()` 先頭で呼ぶ)。
- D11: 一覧は Chat View が `GET /api/search/v1/sources` を直接読む。Chat 有効と分かったときに読み、「新しい会話」で読み直す。読み直し失敗では前の一覧を残す。
- D12: `SourceMenu.vue`・`SourceFilter.vue` を `src/shared/ui/` に移して共用。用途で違う文言は props。
- 状態表示: 未選択は「すべて」 / 選択あり・会話前はタグ+「データソースを選ぶ」+解除 / 会話中はタグ(2行程度、超えたら欄内スクロール・キーボード可)+変更ボタン / 読み込み中は選ぶボタン無効・質問は送れる / 取得失敗はエラー+再試行と、何を対象に質問するかを明示 / 登録0件・未選択は行を出さない / 選択 ID が一覧にない場合は自動で外さず、その旨を示す / 範囲つき `not_found` は「選択したデータソースの中だけを探しました」を足す。

## #166 との関係

対象は「閲覧権限 ∩ 選択」(未選択は閲覧可能な全件)。権限判定は Search API・MCP 側の責務で、本機能はさらに狭めるだけ。アクセス制御の代わりにしない。空の積は0件・拒否で、全件には戻らない。

## フェーズ(P1 → P2・P3 → P4 → P5)

- P1 設計書: 既存版は書き換えず、変わる箇所の追補を新版で作る。`system-designer`: `chat-api-v0.2`・`chat-api-architecture-v0.2`・`ui-chat-functions-v0.2`・`ui-chat-frontend-v0.2`・`ui-search-frontend-v0.4`(部品移動のみ)・`product-design-v0.28`、ほか矛盾する記述がある文書。`web-ui-designer`: `ui-design/chat-view-v0.3.md`(HTML モックなし)。レビュー `document-reviewer`(Critical/Important 0件)。
- P2 Chat API(code-implementer): `contract.py`・`tools.py`・`answer.py`・`prompt.py`・単体テスト。`uv run ruff check` / `ruff format --check` / `pytest`。
- P3 Web(code-implementer): まず部品移動だけ(ESLint の依存規則も)で既存テストを通し、次に一覧取得・選択状態・送信・会話中表示・文言。入力欄の要素は作り直さない。`eslint.config.js` で `chat/api` に `/api/search/v1` を許可、E2E の既定モックに一覧を追加。lint・format・test・build・`playwright test tests/e2e/search/ tests/e2e/chat/`。
- P4 結合テストと README(ルート・apps/chat・apps/web・tests/integration/chat)。
- P5 検証(メイン、同時実行しない): `scripts/run-chat-integration-test.sh`、`scripts/run-admin-real-backend-test.sh`、`playwright test tests/e2e/{admin,infrastructure,search,chat}/`。
- レビュー: `code-reviewer`(省略不可: 範囲の迂回・空範囲・本文の漏れ)、`test-reviewer`(強制を外すと落ちるか。変異確認中は E2E・結合を回さない)、`web-ui-reviewer`(LLM スタブで起動、データソース2件以上、1280px/375px、キーボード、会話中表示、一覧失敗、Search View の見た目不変)。
- PR 作成 → `ci-result` 成功確認 → `task-reviewer`。

## テスト方針

- 単体: 要求検証(省略可、`[]`・`null`・51件・形式違反・末尾改行・文字列は400、50件と重複は可)。LLM の `source_ids` の全パターンと `mcp` に届く引数、拒否時は呼ばない。範囲外/`source_id` なしの本文拒否。一覧の絞り込みと `total` 除去。範囲外混入は `search_failed`。拒否だけで失敗扱いにしない。503後の回復。絞り込みなしは指示文を除き従来と同じ。画面は引き継ぎ・送信時固定・維持・失敗/再試行/古い応答破棄・一覧にない ID・`commit()`。
- 結合: 2データソースに同じ固有語の文書。片方選択でその文書だけ/両方選択で両方。未登録 ID は `not_found`。`[stub:reread]` で範囲外文書は LLM にも出典にも出ない。不正な `source_ids` は400で LLM に届かない。実バックエンドのスモークは既存の質問テストに選択操作を足す。
- E2E: 複数選択→質問→追加質問で同じ `source_ids`、未選択は項目なし。会話中は変更不可とボタンの動作。メニューを開いたまま送信。一覧失敗/再試行、一覧にない ID、登録0件、範囲つき `not_found`。キーボード操作。375px・320px で多数選択しても崩れず、既存スクロール spec が通る。

## リスクとロールバック

空・型違いの `source_ids`(D3・D4・組み立て直し)、下書きの確定漏れ(D10、推測のため E2E で確認)、部品移動の影響(移動を先に)、固定入力欄の高さ。ロールバックは PR の revert(保存データ・設定の変更なし)。

## 未解決事項

実 LLM の応答は自動テストで確かめない(強制は LLM に非依存)。#166 の実装は対象外。
