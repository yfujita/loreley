# D2 方式と契約の設計(起草)

## 実施した作業

`system-designer` が新規 3 文書を起草した。判断(`CHAT-P-n`)はすべて未承認の案。

- `docs/v0.x/system-design/ui-chat/ui-chat-functions-v0.1.md`
- `docs/v0.x/system-design/api/chat/chat-api-v0.1.md`
- `docs/v0.x/system-design/api/chat/chat-api-architecture-v0.1.md`

推奨は、別コンテナの Chat API が上限つきの固定フローで Search API と LLM を呼び、出典はサーバーが確定する構成。モジュール構成は D3 で作る。

## D3 で改訂が必要な既存文書

プロダクト設計(1.1・1.5・4.6・5.2・5.3・6.1・6.2・8 章・末尾)、システム設計(5・6.1〜6.3・6.5・7.1〜7.3)、API 基本設計(2.1・2.2・5.5・申し送り)、Search View の設計(導線を足す場合)。

## 未解決事項

- 実 LLM での品質は全実装後まで分からない(`0005`)。検索語の質と出典の印の正確さが最大の手戻り要因。
- 切断が LLM の接続まで届くこと、Nginx 越しの逐次配信、CSP と Vuetify の相性は未検証(I1 の冒頭で確認)。
- `url` のない文書の本文を画面から開く手段は初期版の案にない。

## 次にやること

document-reviewer のレビュー、指摘の反映、G1。
