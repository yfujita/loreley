# 20261222_design_mcp_server

GitHub Issue: [#135 MCP Server の設計書を作成する](https://github.com/yfujita/loreley/issues/135)

## 背景・目的

AI エージェントが Loreley の文書を検索・取得できるように、MCP Server の設計を行う。Search API と日本語の全文検索は実装が完了しているため、既存の検索機能を利用する読み取り専用のアダプタとして設計する。

## 要件

### 現状(As-Is)

- MCP Server は未実装で、専用の設計書もない。プロダクト設計 v0.24(§4.5・§6・§8)とシステム設計 v0.10(§5.3・§6)に方針だけがある。
- Search API(`/api/search/v1` の 3 本)は実装済みで、仕様は Search API v0.2 と v0.3(差分)。検索の処理は HTTP から分けたサービス層にあり、MCP も使える形にしている。
- システム設計 v0.10 §5 には、現行の Search API と食い違う旧仕様が残っている(Search API v0.2 の 1.2)。例: `mime_types`・更新日の絞り込みはない、本文の取得元は検索インデックス、`pending_index` は存在しない。
- `deploy/compose/compose.yaml` では、`api` はホストに publish していない。ホストからの入口は `web`(`127.0.0.1` のみ)で、Admin API も同じ `api` プロセスにある(認証なし)。

### あるべき姿(To-Be)

- MCP Server の実装に必要な設計書がそろい、レビューと承認が済んでいる。
- 実装時に決める事項と、別 Issue に持ち越す事項が明確になっている。

### 具体的にやること

- 既存のプロダクト設計・システム設計・Search API の仕様と実装を確認し、現行仕様との差分を整理する。
- MCP Server のアーキテクチャ設計、Tool の仕様、モジュール構成を作成する。
- `search_documents`、`get_document`、`list_sources` の引数・返却項目・Tool Description・Search API との対応を定める。
- Streamable HTTP の接続方式、SDK の選定、Search API との接続方式、プロセス・コンテナの構成を検討する。
- 入力検証、ページング、本文の分割取得、応答サイズの上限、非信頼の文書データの取り扱い、エラー・タイムアウト・再試行の方針を定める。
- Origin 検証、既定の公開範囲、Admin API への影響、認証との境界を定める。
- Docker Compose、設定項目、ログ・ヘルスチェック、テスト方針と対象 MCP クライアントを定める。
- 関係する既存の設計書の更新要否を整理し、必要な改訂を行う。
- 関連する Issue(#12、#98、#111、#131)の対応要否と時期を整理する。

## 対象範囲

- MCP Server の設計書(新規。`docs/v0.x/system-design/` 配下)
- 改訂が必要な既存の設計書(プロダクト設計、システム設計、Search API、api の共通設計など)

## スコープ外

- MCP Server の実装
- 書き込み系の Tool
- 認証・認可の本格実装、ベクトル検索、チャンク分割
- 関連する Issue(#12、#98、#111、#131)の対応そのもの(本タスクでは要否と時期の整理まで。設計書の記載で足りるものは、改訂に含めてよい)

## 制約・前提条件

- 検索処理と日本語解析は Search API(とそのサービス層)に集約し、MCP Server は独自の検索ロジックを持たない。
- 読み取り専用とする。
- 現行 MVP の localhost・信頼できる利用者向けという前提を維持する。MCP の Origin 検証は MVP に含める。
- MCP Server を公開するために、認証のない Admin API の公開範囲を意図せず広げない。

## 完了条件

- [ ] MCP Server のアーキテクチャ設計、Tool の仕様、モジュール構成の設計書がある。
- [ ] 「具体的にやること」の各項目が、設計書または作業記録で決まっている。
- [ ] 関係する既存の設計書の更新要否を整理し、必要な改訂を済ませている。
- [ ] 設計書がレビューされ、ユーザーが承認している。
- [ ] 実装時に決める事項と、別 Issue に持ち越す事項が一覧になっている。

## 成果物

- MCP Server の設計書(アーキテクチャ、Tool の仕様、モジュール構成)
- 改訂した既存の設計書
- 持ち越し事項の一覧

## 補足・参考情報

- `docs/v0.x/product-design/product-design-v0.24.md`(§4.5・§6・§8)
- `docs/v0.x/system-design/system-design-v0.10.md`(§5.3・§5.4・§6)
- `docs/v0.x/system-design/api/search/search-api-v0.2.md`(1.2・1.3、SAPI-U-8)と `search-api-v0.3.md`(差分)
- `docs/v0.x/system-design/api/api-base-design-v0.9.md`
- 関連するコード: `apps/api/src/loreley_api/search/services/`、`deploy/compose/compose.yaml`
- 関連する Issue
  - #12: Admin API の認証
  - #98: Search API の同時実行数・リソース制限の再評価
  - #111: 非信頼テキストの対象に `url`・`path` を足す
  - #131: 節数の超過が 503(`retryable=true`)になる。AI エージェントが再試行を繰り返すおそれがある
