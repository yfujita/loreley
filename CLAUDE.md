# Loreley

## プロダクト概要

社内ドキュメントをクロール・索引化し、Web UIやAIエージェント(MCP)から検索できるようにするサービス。

## アーキテクチャ

MVPは単一ホスト・単一Crawler・単一Indexer・直列実行を前提とする(将来キュー化・複数化を見据えた疎結合構成)。全 View・全 API はログインが必須(ブラウザは Cookie のセッション、MCP クライアントは利用者ごとの API トークン)。

- **Crawler**(`crawler`): 社内ドキュメントソースを巡回して原本を取得する。ジョブ・ロック・リースの管理、Indexerへの開始・終了通知を行う
- **Indexer**(`indexer`): 抽出・正規化・要約生成を行い、検索インデックスとStore層に登録する。削除の判断・実行(Deletion Manager)も担当する唯一のコンポーネント
- **Auth API / Search API / Admin API**(`api`): ログイン・検索・管理操作の窓口。認証・認可もここで判定する
- **MCP Server**(`mcp`): AIエージェント向けインターフェース(Streamable HTTP)。Search API を HTTP で呼ぶ読み取り専用のアダプタ。外部の AI エージェントと、`chat` が使う
- **Chat API**(`chat`): Chat View の質問に、外部の LLM と MCP Server の Tool を使って回答と出典を返す。既定で無効。会話も文書も保存しない
- **Web UI**(`web`): 利用者向けSearch View・Chat Viewと、管理者向けAdmin View
- **OpenSearch**(`opensearch`): 検索インデックスと、Store層(設定・ジョブ・削除記録・抽出済みテキストなどのKVS)のバックエンドを兼ねる。Repositoryインターフェース経由のため将来差し替え可能

CrawlerとIndexerは別コンテナで、メッセージブローカーを介さずHTTPで直接通信する。バックエンドはPython。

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
- タスク管理: `agent_tasks/`(新規タスクは `scripts/new-task.sh` で作成する)
- 作業ワークフロー: `.claude/rules/task-workflow.md`
- CI: ワークフローは `.github/workflows/ci.yml`、変更検知と結果集約のスクリプトは `.github/scripts/`、運用はルート `README.md` の「CI」。依存関係の表(どの変更でどのテストを実行するか)の正本は `.github/scripts/ci_changes.py`(変えるときは README の表も更新する)
- 監査ログ: Hooks(`.claude/settings.json`)が `.claude/hooks/audit.py` で実行イベントを `agent_tasks/{タスク名}/audit/events.jsonl` に自動記録する(gitignore対象。タスク未特定時は `.claude/audit/events.jsonl`)
- 人間向けの文書: ユーザーが人間向けの文章や既存文書の読みやすい版を求めたときは `human-readable-writing` スキル(`.claude/skills/human-readable-writing/`)を使う。出力先の `human-readable/` は gitignore 対象の派生物で、設計・実装の根拠として参照しない

## 開発ルール

- 既存の設計・実装との整合性を優先する。プロダクト設計・システム設計の決定事項と矛盾する実装をしない
- 要件にない機能を追加しない
- 変更に対応する検証(ビルド・テスト・リントなど)を実施する
- `main` への直接 push は禁止し(Ruleset をユーザーが設定して有効にする。手順はルート `README.md` の「CI」)、変更はすべて PR 経由にする。必須チェックは CI の集約ジョブ `ci-result`(名前を変えない)。CI があっても、ローカルでの変更に対応する検証は省かない
