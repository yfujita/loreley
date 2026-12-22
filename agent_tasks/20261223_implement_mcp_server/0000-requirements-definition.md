# 20261223_implement_mcp_server

GitHub Issue: [#136 MCP Server を実装する](https://github.com/yfujita/loreley/issues/136)

## 背景・目的

MCP クライアントから、Loreley の文書の検索・取得と、データソースの確認ができるようにする。

## 要件

### 現状(As-Is)

- MCP Server の設計書は承認・マージ済み(#135、PR #139)。実装はなく、`apps/mcp/` は存在しない。
- Search API(`/api/search/v1` の 3 本)は実装済み。
- `apps/api` の README・`pyproject.toml`・コメント・docstring に、「MCP が同居する」前提の記述が残っている(HO-92、HO-102)。

### あるべき姿(To-Be)

- Docker Compose で MCP Server が起動し、対象の MCP クライアントから `search_documents`、`get_document`、`list_sources` を使って、文書の検索から本文の取得までできる。

### 具体的にやること

具体的な仕様は、承認済みの設計書に従う。

- 本実装の前に、実装の冒頭の検証項目(MCP-V-1〜7)を確かめる。失敗した場合は設計を見直し、ユーザーの承認を得てから本実装に進む(依存ライブラリの版の範囲の調整だけは承認不要)。
- MCP Server のモジュール、設定、起動・停止処理を実装する。
- Streamable HTTP のエンドポイントと Host・Origin の検証を実装する。
- `search_documents`、`get_document`、`list_sources` の 3 つの Tool を実装する。
- Search API との接続、入出力の変換、本文の分割取得、エラー・タイムアウト・再試行の扱い、呼び出し量の制限を実装する。
- Docker Compose、公開範囲、ログ・ヘルスチェックを整備する。
- 単体テスト・結合テストを追加し、CI に組み込む。
- MCP クライアントから、Tool の一覧取得、検索、文書の分割取得、データソース一覧の取得を実機で確認する。
- README に、接続設定・使い方・運用上の注意を記載する。
- `apps/api` の「MCP が同居する」前提の記述を直す(HO-92、HO-102。Admin API のモジュール構成設計書の分は、その次の改訂で直す)。
- 実装時に決める事項(MCP-U-1〜5)を決める。
- 設計と実装の差分があれば、設計書に反映する。

## 対象範囲

- `apps/mcp/`(新規)
- `deploy/compose/`
- `tests/integration/mcp/`(新規)、テストのスクリプト
- CI(`.github/`)
- README、`apps/api` の古い記述、CLAUDE.md の「未実装」の記述
- 差分があった場合の設計書

## スコープ外

- 書き込み系の Tool
- 認証・認可の本格実装(#12 など)
- 検索品質の本格評価・チューニング、ベクトル検索、チャンク分割
- 独自の検索ロジック(MCP Server は Search API の読み取り専用アダプタとする)
- #98(Search API の同時実行数・リソース制限の再評価)
- #131(節数の超過が 503 になる問題)。MCP の実装後に対応する

## 制約・前提条件

- 読み取り専用とする。
- localhost・信頼できる利用者向けという MVP の前提を維持する。
- MCP Server の公開によって、認証のない Admin API の公開範囲を広げない。
- 対象クライアントは Claude Code が必須。MCP Inspector は動作確認用。

## 完了条件

- [ ] Docker Compose で起動し、Claude Code から 3 つの Tool を利用できる
- [ ] MCP Inspector で、旧仕様と 2026-07-28 の両方を確認している
- [ ] 文書の検索から本文の取得まで実行できる
- [ ] 許可していない Origin の拒否、既定の公開範囲、機密情報を返さないことを確認できる
- [ ] 文書に埋め込んだ指示文に、エージェントが従わないことを確認している
- [ ] 追加したテストと既存の関連テストが成功し、PR の CI(`ci-result`)が成功する

## 成果物

- MCP Server の実装・テスト・compose・CI・README の変更(PR)

## 補足・参考情報

- `docs/v0.x/system-design/api/mcp/mcp-server-v0.1.md`(Tool の仕様)
- `docs/v0.x/system-design/api/mcp/mcp-server-architecture-v0.1.md`(持ち越し事項は 1 章、テスト方針は 9 章)
- `docs/v0.x/system-design/api/mcp/mcp-server-module-structure-v0.1.md`
- 関連する Issue: #135(設計)、#12、#98、#131
- #131 は、設計では MCP の実装の前か同時の対応を推奨(必須ではない)だが、MCP の実装後に対応する(ユーザー判断。2026-12-23)。
