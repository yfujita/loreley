# Search View 機能設計書 v0.3(差分版: Chat View への導線)

- 版: v0.3(**差分版**。v0.2 に対する変更だけを書く。記載のない事項・節・ID は `ui-search-functions-v0.2.md`、そこにもなければ `ui-search-functions-v0.1.md` のまま。読む順は v0.1 → v0.2 → v0.3)
- 更新日: 2026-12-25
- 前版: `ui-search-functions-v0.2.md`(変更しない)
- 状態: 設計済み・未実装(タスク `20261225_create_chat_view`)。設計判断はユーザーが承認した(「Chat の G1-n・G2」は CA 0 章の凡例による)
- 改訂の要点: Chat が有効なときだけ、Chat View への導線を 1 つ出す。検索・プレビュー・URL の扱いは変えない
- 変更した節: 0 章の「範囲外」・2・3.7(新設)・6・8
- 関連: Chat View の機能は `../ui-chat/ui-chat-functions-v0.1.md`(以下 CF)、API は `../api/chat/chat-api-v0.1.md`(以下 CA)、位置と見た目は `docs/v0.x/ui-design/search-view-v0.3.md`、実装は `../ui-chat/ui-chat-frontend-v0.1.md` 7 章

## 0. この文書について(「範囲外」の変更)

「Chat View」は範囲外のまま。ただし、Chat View への導線(3.7)は本書の範囲に含める。

## 2. 機能一覧(変更と追加)

| ID | 機能 | 区分 | 章 | 出典 |
| --- | --- | --- | --- | --- |
| SF-15(変更) | Chat View | 別の View。機能は CF が正本 | 6 | PD v0.26 §4.6 |
| SF-16(追加) | Chat View への導線 | 追加機能(Chat が有効なときだけ) | 3.7 | CF 2.2 |

## 3. MVP の機能

### 3.7 Chat View への導線(SF-16。新設)

- 画面を開いたときに CEP-02(`GET /api/chat/v1/status`。CA 4 章)を 1 回読み、`enabled=true` のときだけ、`/chat/` へのリンクを出す(確定。Chat の G1-11。SF-P-25)。
- **応答待ち・失敗・`enabled=false` では何も出さない。** エラーも知らせない。検索の動作・表示・読み上げには影響させない。
- 検索の条件は Chat View に渡さない。Chat View は質問を URL に入れない設計のため(CF 2.1)。
- Admin View への導線を出さない判断(SF-P-20)は変えない。

これにより、Search View が呼ぶ API は、Search API と CEP-02 の 2 種類になる。Admin API は呼ばない。

## 6. 将来拡張・対象外(SF-15 の変更)

- Chat View は、Search View とは別の View として CF で設計した。Search View の機能を Chat View に流用する前提を置かないことは変わらない(共有するのは、リンクの判定などの部品だけ。`ui-chat-frontend-v0.1.md` 2 章)。

## 8. 確認状況(変更と追加)

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| SF-K-7(変更) | 認証・認可・Admin View の変更はスコープ外。Chat View への導線だけは範囲に含める | 確定(Chat の G1-11 により、範囲を変える) | 3.7 |
| SF-P-25(追加) | Chat が有効なときだけ導線を出す。失敗しても知らせない | 確定(Chat の G1-11)。条件を引き継がないことと、読むのを 1 回だけにすることは確定(Chat の G2) | 3.7 |
