# D3 画面設計

## 実施した作業

`web-ui-designer` が次を起草した(見た目・文言・操作の大半は案)。メインがモックの撮影画像(完了・初期・生成中)を確認し、表示の崩れはなかった。

- `docs/v0.x/ui-design/chat-view-v0.1.md`、`mockups/chat-view-v0.1.html`
- `docs/v0.x/ui-design/search-view-v0.3.md`(Chat への導線の差分)

## G2 で確認する画面の案

1. 見た目は Search View に合わせる(吹き出しは使わない)
2. 会話中の「文書を検索」は新しいタブで開く
3. 初期・無効・接続不可にキャラクターを出す
4. Enter で送信、Shift+Enter で改行
5. 送信時に質問を上部へ寄せ、生成中は自動追従しない
6. 「新しい会話」は確認なし(入力欄の書きかけは残す)
7. Search View の導線は右上(狭い未入力画面は左上)

## 契約の不足(推奨の案を設計書に書く)

出典に `url` がない場合は `path` の文字表示のまま(制限として README へ)、会話途中の `chat_disabled` は会話を残して入力欄を注記に置き換える、`history.answer` は印を含む生の文を送る、応答開始前の通信失敗は「サーバーで問題」とする。

## 次にやること

system-designer で残りの設計書と既存設計書の改訂 → document-reviewer → G2。
