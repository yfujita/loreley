# プロジェクト概要

Loreley。以下は、共通ワークフロー(agent-dev-workflow)を補う、このプロジェクト固有の情報。

## プロダクト概要

社内ドキュメントをクロール・索引化し、Web UIやAIエージェント(MCP)から検索できるようにするサービス。

## アーキテクチャ

MVPは単一ホスト・単一Crawler・単一Indexer・直列実行を前提とする(将来キュー化・複数化を見据えた疎結合構成)。認証は、ブラウザが Cookie のセッション、MCP クライアントが利用者ごとの API トークン。Admin View・Admin API はログインが必須。Search View・Chat View と検索・Chat の API は、組み込みの利用者 `guest` が有効ならログインなしでも使える(閲覧範囲は `guest` の設定)。

- **Crawler**(`crawler`): 社内ドキュメントソースを巡回して原本を取得する。ジョブ・ロック・リースの管理、Indexerへの開始・終了通知を行う
- **Indexer**(`indexer`): 抽出・正規化・要約生成を行い、検索インデックスとStore層に登録する。削除の判断・実行(Deletion Manager)も担当する唯一のコンポーネント
- **Auth API / Search API / Admin API**(`api`): ログイン・検索・管理操作の窓口。認証・認可もここで判定する
- **MCP Server**(`mcp`): AIエージェント向けインターフェース(Streamable HTTP)。Search API を HTTP で呼ぶ読み取り専用のアダプタ。外部の AI エージェントと、`chat` が使う
- **Chat API**(`chat`): Chat View の質問に、外部の LLM と MCP Server の Tool を使って回答と出典を返す。既定で無効。会話も文書も保存しない
- **Web UI**(`web`): 利用者向けSearch View・Chat Viewと、管理者向けAdmin View
- **OpenSearch**(`opensearch`): 検索インデックスと、Store層(設定・ジョブ・削除記録・抽出済みテキストなどのKVS)のバックエンドを兼ねる。Repositoryインターフェース経由のため将来差し替え可能

CrawlerとIndexerは別コンテナで、メッセージブローカーを介さずHTTPで直接通信する。バックエンドはPython。

compose のネットワークは `backend`(OpenSearch・Indexer・Crawler・`api`)と `frontend`(`web`・`api`・`chat`・`mcp`)に分け、信頼するのは `backend` の中だけとする。`chat`・`mcp` にはセッションを渡さず、検索にだけ使える代理トークンを渡す(`auth-design-v0.3` 9・13 章)。

## 参照先

- プロダクト設計: `docs/v0.x/product-design/`(版番号が最大のファイルが最新。改訂履歴は各文書の冒頭を参照)
- システム設計: `docs/v0.x/system-design/`(同上。実装レベルの詳細はこちら)
  - Admin View の機能設計: `docs/v0.x/system-design/ui-admin/`(同上。Admin 画面の機能一覧・MVP/将来拡張の区分)
  - Admin View のフロントエンド設計: `docs/v0.x/system-design/ui-admin/frontend/`(同上。アーキテクチャ・モジュール構成)
  - api の共通設計と Admin API の設計: `docs/v0.x/system-design/api/`(同上。`api/admin/` が Admin API の仕様書・アーキテクチャ・モジュール構成。他文書への追従改訂の申し送りは `api/api-base-design-v0.x.md` の申し送り章に集約)
  - Search API の設計: `docs/v0.x/system-design/api/search/`(同上。`search-api-v0.x`(仕様)・`search-api-architecture-v0.x`・`search-api-module-structure-v0.x`)
  - MCP Server の設計: `docs/v0.x/system-design/api/mcp/`(同上。`mcp-server-v0.x`(Tool の仕様)・`mcp-server-architecture-v0.x`・`mcp-server-module-structure-v0.x`)
  - Chat の設計: `docs/v0.x/system-design/ui-chat/`(`ui-chat-functions-v0.x`(機能)・`ui-chat-frontend-v0.x`(フロントエンド))と `docs/v0.x/system-design/api/chat/`(`chat-api-v0.x`(仕様)・`chat-api-architecture-v0.x`・`chat-api-module-structure-v0.x`)
  - 認証・認可の設計: `docs/v0.x/system-design/auth/`(同上。`auth-design-v0.x`。画面仕様は `docs/v0.x/ui-design/auth-views-v0.x.md`)
- UIデザイン仕様: `docs/v0.x/ui-design/`(仕様書・ワイヤーフレーム・静的HTMLモック(`mockups/`)。版番号が最大のファイルが最新。Web UI実装時の参照先。`web-ui-designer` が作成・更新する)
- CI: ワークフローは `.github/workflows/ci.yml`、変更検知と結果集約のスクリプトは `.github/scripts/`、運用はルート `README.md` の「CI」。依存関係の表(どの変更でどのテストを実行するか)の正本は `.github/scripts/ci_changes.py`(変えるときは README の表も更新する)
- Web UI の実装: `apps/web/`(テストと E2E の実行範囲は `apps/web/README.md`)
- 固有ルール: `.claude/rules/e2e-testing.md`(`apps/web` の E2E の実行ルール)

## 開発ルール

- 既存の設計・実装との整合性を優先する。プロダクト設計・システム設計の決定事項と矛盾する実装をしない
- 要件にない機能を追加しない
- ローカルの検証は変更に関係する範囲に絞る(E2E は `.claude/rules/e2e-testing.md`)。結合テストは、変更したコンポーネントのものと、認証・認可や API 契約の変更で影響するもの(`api`・`mcp`・`chat` など)を実行し、残りは PR の CI に任せる(CI の選び方はルート `README.md` の「CI」)
- 変更に対応する検証(ビルド・テスト・リントなど)を実施する
- デフォルトブランチは `main`(Ruleset `protect_main` で保護する。内容はルート `README.md` の「CI」)。必須チェックは CI の集約ジョブ `ci-result`(名前を変えない)。CI の失敗の調べ方も README の「CI」
- ビルド・テスト・リント・起動のコマンドは、各コンポーネントの README(`apps/<名前>/README.md`)とルート `README.md` に従う

## 設計書の書き方

- 保存先は上の「参照先」のとおり。ファイル名は `{対象}-v{版}.md`。版を上げるときは新しいファイルを作り、旧版は書き換えない
- UI の静的モックは `docs/v0.x/ui-design/mockups/{対象}-v{版}.html` に置く

## 開発時の注意

- 利用者は社内の検索・管理担当者。UI の判断はその使い方に根拠を置く
- 結合テストは OpenSearch にポート 9203 を使う。ポートが競合していても、他のプロジェクトのコンテナやプロセスは操作せず、報告する
- Web UI のレビューで変更操作(データソース登録・クロール実行・削除など)を行うのは、独立したテスト環境と、変更してよいデータの範囲を示した場合に限る
- `human-readable/` は人間向けに書き直した派生物で、設計・実装の根拠にしない
- 監査ログはプロンプト本文も記録する(`.claude/settings.json` の `AGENT_DEV_WORKFLOW_LOG_PROMPTS=1`)
