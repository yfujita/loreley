# P1: 外部調査の結果とゲートの確認

## 調査ファイル(現在の判断根拠)

- `research/mcp-spec-and-clients.md`(web-researcher。RESEARCH_COMPLETED)
- `research/python-sdk-integration.md`(tech-advisor。RESEARCH_PARTIAL)

## 要点

- MCP 仕様の現行は 2026-07-28(セッション・initialize・GET ストリームは廃止)。Claude Code は 2.1.323 以降で対応。MCP Inspector の既定は旧方式なので両世代に対応する。
- SDK は公式 `mcp` 2.x(PyPI 最新 2.4.0)。`stateless_http=True`・JSON 応答・`httpx2`・`mcp` を 127.0.0.1 に直接 publish する構成が推奨。
- `0.0.0.0` バインドでは SDK の Host・Origin 検証が自動で有効にならないので、許可リストを明示する。
- Claude Code は `structuredContent` があると `content` のテキストを渡さない(確度は中〜高)。出力は警告 10,000・上限 25,000 トークン。
- `document_id` は形式を限定し、呼び出し先が Admin API に変わらないようにする。httpx2 は URL を INFO で記録するので、検索語が残らないようにする。
- 仕様はサーバーに「レート制限」と「出力のサニタイズ」を MUST としている(方法は示していない)。MVP での扱いを設計で決める。認証なしは SHOULD からの逸脱として理由を残す。

## ゲートの確認

- 0001・0003 の確定事項と矛盾しない。同じコンテナに置けないかの確認は、別コンテナ化で不要になった。
- RESEARCH_PARTIAL の未確定分(Claude Code の実接続、Origin 送信など V-1〜V-5)は、実装の冒頭で検証する必須項目にする。構成の設計は進められるため、追加調査はしない。
- Nginx の具体設定は、直接 publish を採る場合は不要。G1 で経由案を選んだ場合に扱う。

## 次にやること

P2(system-designer で新規設計書 3 本を起草し、改訂要否を整理する)。
