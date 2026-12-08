# 20261206_create_search_api_design

## 背景・目的

Crawler・Indexer・Admin API・Admin View の実装が一旦完了したので、次に Search API を実装する。
そのための設計書を作成する。

Search API は、Search View や MCP Server、外部 API クライアントが Loreley の文書を検索・取得するための共通のインターフェースとする。検索処理は Search API に集約し、各クライアントに独自の検索ロジックを持たせない。

## 要件

### 現状(As-Is)

- プロダクト設計と全体のシステム設計に Search API の概要が存在するが、Search API 固有の詳細設計は存在しない。
- `apps/api` には API 共通基盤と Admin API が実装されている。Search API・MCP Server は未実装である。
- Indexer により検索インデックスへの文書登録が行われ、本文・要約・メタデータ・処理状態が検索インデックスに保存されている。
- 全体のシステム設計には、廃止済みの `loreley-texts` や旧来の文書登録状態を前提とする記述が残っている。

### あるべき姿(To-Be)

- Search API の API 仕様、アーキテクチャ、モジュール構成の設計書が存在し、別タスクで実装に着手できる。
- 既存の API 共通基盤、Indexer・Crawler の設計・実装、OpenSearch の検索インデックス Schema と整合している。
- Search View と MCP Server が同じ Search API の機能を利用でき、検索の仕様や処理をそれぞれで再設計する必要がない。

### 具体的にやること

#### 1. 既存の設計・実装の確認

- プロダクト設計および全体のシステム設計から Search API に関する要件を抽出する。
- API 共通基本設計、Admin API、検索インデックス Schema、Indexer・Crawler の最新版の設計書と実装を確認する。
- 実際の OpenSearch の Mapping・Analyzer・エイリアス・設定を確認し、現行の実装で実現できることと変更が必要なことを整理する。
- 既存の申し送り・未決事項・関連 Issue を確認し、Search API の設計に必要なものを抽出する。設計上の不整合は独自に解消せず、判断が必要な事項として整理する。

#### 2. API 仕様書の作成

MVP で必要な以下の機能を設計する。

- ドキュメント検索
  - タイトル・要約・本文を対象とするキーワード検索。
  - データソース・文書形式・更新日による絞り込み。
  - 文書 ID、タイトル、要約、関連箇所(ハイライト)、出典、メタデータ、スコア、該当件数などの返却仕様。
  - 取得件数、ページングの要否・方式、検索結果の順序、空クエリ・0 件・不正な入力の扱い。
- ドキュメント取得
  - 文書 ID を指定して、検索インデックスから本文と必要なメタデータを取得する。
  - 長い文書を分割取得できるようにする。文字オフセット・取得長・続きの取得方法・本文更新時の整合性を設計する。
  - 存在しない文書、削除済みの文書、抽出失敗、空の本文、索引化時に切り詰められた本文の扱い。
- データソース一覧取得
  - Search View の絞り込みや、MCP の `list_sources` で利用できるようにする。
  - `source_id`、種別、説明(`description`。未設定なら null)、文書数、最終クロールの状態・時刻など、既存設計に基づき返却項目を定める。
  - 認証情報・接続の秘密情報・管理者向けの内部情報を返さない。件数やクロール状態の定義も既存仕様との整合を確認する。

各 API について、パス・HTTP メソッド・リクエスト・レスポンス・型・入力検証・上限・省略時の動作・エラー・具体例を定義する。パスは既存の URL 名前空間に合わせる(例: `/api/search/v1`。確定は本タスクで行う)。OpenAPI の生成・公開方針も既存の共通規約に従って整理する。

#### 3. アーキテクチャ設計書の作成

- 既存の `api` コンテナ・プロセス上に Search API を追加する構成とする。Admin API、将来の MCP Server との責務・依存方向・公開経路を設計する。
- OpenSearch へのアクセスは読み取り専用とし、検索インデックスはエイリアス経由で参照する。Crawler・Indexer の処理や書き込み責務に介入しない。
- 検索クエリを設計する。
  - MVP は 1 文書 = 1 検索レコードを基本とし、BM25 によるタイトル・要約・本文の検索とする。
  - フィールドの重み、クエリの組み立て、日本語・英語の解析、識別子や型番の検索、フィルタ、スコア・ソートの扱いを検討する。
  - 検索クエリはサーバー側で組み立て、任意の OpenSearch DSL を外部から実行できる API にはしない。
- ハイライトの対象フィールド、方式、断片の長さ・件数、長文・特殊文字・マークアップの扱いを設計する。既存の Mapping とオフセット保存方針との整合を確認する。
- `indexed` / `extract_failed` の検索対象としての扱い、要約が存在しない文書、更新・削除と読み取りが競合した場合の動作を定める。
- データ取得・レスポンスへの変換の責務、OpenSearch のクライアント・Repository 等の再利用範囲を定める。検索のためだけに Admin API の HTTP エンドポイントを呼び出す構成にしない。
- 設定項目、タイムアウト、リトライ、同時実行制御、入力・応答サイズの制限、障害時の動作(部分結果やタイムアウトを含む)、ログ、ヘルスチェックとの関係を設計する。検索負荷による Admin API や `/healthz` への影響を考慮する。
- セキュリティ上の境界を設計する。MVP の Search API は既存の認証なし・信頼環境の前提を引き継ぐ。Admin API の認証追加(#12)との関係、Nginx 経由の公開範囲、将来の Search API/MCP 共通の認証・認可の適用箇所を整理する。クエリ・本文・秘密情報がログやエラーに不用意に出ないようにする。
- テスト方針を設計する。単体テスト・実 OpenSearch を用いた結合テスト・既存 API との共存の検証、検索品質の評価方法(Recall@10・MRR)、異常系・長文の確認を含める。品質目標や調整値は根拠なく確定しない。

#### 4. モジュール構成設計書の作成

- API 仕様・アーキテクチャを整理した後、最後にモジュール構成を設計する。
- `apps/api/src/loreley_api/` 配下の既存構成をベースに、Search API 固有のパッケージ、ルーター、Schema、サービス、検索クエリ組み立て、データアクセス、設定、エラー処理、テストの配置と依存方向を定義する。
- 既存の `server`・`common`・`infrastructure`・`health` 等を再利用する。Search API と Admin API の機能固有部分が相互に依存しないようにする。共通化は責務と再利用の必要性に基づき、将来のためだけの過度な抽象化は行わない。
- 外側のアプリへの組み込み、OpenAPI の分離、依存性注入、クライアントのライフサイクルを既存の API 基盤と整合させる。MCP は Search API の機能を利用する側とし、具体的な接続方式や実装は MCP の設計タスクに委ねる。

## 対象範囲

- `docs/v0.x/system-design/api/search/` 配下の Search API 設計書。
- Search API の設計に直接必要な既存設計書の整合確認、未決事項・不整合・申し送りの整理。
- API 共通基本設計や検索インデックス Schema に変更が必要な場合は、変更案と影響範囲を提示する。ユーザーが承認した範囲に限り、新版として反映する。

## スコープ外

- Search API の実装、実装用テストの追加、OpenAPI 生成物の追加、Compose・Nginx・OpenSearch 設定の実変更。
- Search View・MCP Server・Chat View の詳細設計および実装(利用する API の境界の整理は対象内)。
- Embedding・ベクトル検索・ハイブリッド検索・Reranking・チャンク分割、回答生成などの将来拡張の詳細設計および実装。
- Search API の認証・認可や ACL の詳細設計・実装、Admin API の認証追加(#12)そのもの。
- 既存の Crawler・Indexer・Admin API・Admin View の機能改善や、Search API に直接関係しない既存 Issue の対応。
- 検索品質評価用データセットの本格的な作成・性能試験の実施。設計判断に必要な小規模の技術検証は、作業プランで範囲を明確にしたうえで実施してよい。

## 制約・前提条件

- 技術スタックは既存の `apps/api` (Python、FastAPI、Pydantic、opensearch-py、uv、pytest 等)と揃える。API 共通基本設計にある HTTP 規約、エラー形式、設定の命名、OpenAPI の方針を引き継ぐ。
- 全体の `system-design-v0.x.md` は将来的に個別設計書に置き換える方針であるため、Search API の設計内容を全体のシステム設計に書き戻す必要はない。Search API の詳細は新規の個別設計書を正本とする。
- 本文の正本は検索インデックスの `_source.content` とする。廃止済みの `loreley-texts` を参照・復活させない。全体のシステム設計の旧仕様をそのまま引き継がない。
- 既存のプロダクト要件・ユーザー決定事項を尊重する。確定事項、承認済みの案、未確認の案、実装で確認した事実、未決事項を区別して記載し、既存設計との矛盾は根拠とともに整理する。
- 数値の既定値は既存の設計方針に従って扱う。仕様上必要な上限・制約と、実装時に調整可能な設定の既定値を区別する。設計書への記載方針に例外が必要な場合は、ユーザーに確認する。
- 重要な設計判断(検索対象と検索方式、ページング、抽出失敗文書、本文分割取得の整合性、API の公開・互換性、既存 Schema の変更等)について、既存設計で未確定のものはユーザーの承認を得る。無回答を承認として扱わない。
- 既存の `.claude/rules/task-workflow.md` に従い、要件確認、作業プランの承認、設計書レビュー、作業記録・`STATUS.md` の更新を行う。ドキュメントの変更は既存の版番号管理に従い、過去版は変更しない。

## 完了条件

- [ ] 指定した 3 つの設計書が作成されている。
- [ ] MVP の検索・文書取得・データソース一覧取得の API 契約と処理方式が明確になっている。
- [ ] API 共通基盤、現行の検索インデックス Schema、Indexer・Crawler の設計・実装と整合している。変更が必要な点は承認済みの変更または明示的な申し送りとなっている。
- [ ] 将来の Search View・MCP Server からの利用方法と Admin API との責務・依存関係が明確になっている。
- [ ] 検索品質、長文ハイライト、文書の状態、障害時の動作、安全性について必要な検証観点が整理されている。
- [ ] 各設計書の責務が明確で、内容・参照・ID に矛盾や不要な重複がない。
- [ ] 実装に着手するために必要な設計判断がユーザー承認済みである。残る未決事項・実装時確認事項・別タスクへの申し送りが明示されている。
- [ ] `document-reviewer` によるレビューを実施し、指摘に対応している。作業記録・`STATUS.md` と成果物が整合している。

## 成果物

- `docs/v0.x/system-design/api/search/search-api-v0.1.md` (API 仕様書)
- `docs/v0.x/system-design/api/search/search-api-architecture-v0.1.md` (アーキテクチャ設計書)
- `docs/v0.x/system-design/api/search/search-api-module-structure-v0.1.md` (モジュール構成設計書)

※ 初版は v0.1 とする。改訂する場合は既存の版管理方針に従う。

## 補足・参考情報

以下は 2026-12-06 時点の参照先。作業開始時には各文書の最新版を確認すること。

- プロダクト設計: `docs/v0.x/product-design/product-design-v0.21.md` (特に §4.3〜4.6、§5.3、§6、§8、§9)
- 全体のシステム設計: `docs/v0.x/system-design/system-design-v0.10.md` (特に §2、§5、§6。旧仕様の混在に注意)
- API 共通基本設計: `docs/v0.x/system-design/api/api-base-design-v0.8.md` (特に §2、§4〜§9、BAPI-U-3、HO-16)
- Admin API 設計: `docs/v0.x/system-design/api/admin/` (API v0.6、アーキテクチャ v0.6、モジュール構成 v0.4)
- 検索インデックス Schema: `docs/v0.x/system-design/opensearch/schema/search-index-v0.10.md`
- Indexer 設計: `docs/v0.x/system-design/indexer/`、Crawler 設計: `docs/v0.x/system-design/crawler/`
- 既存 API 実装: `apps/api/`、検索インデックスの初期化・実行環境: `deploy/`、`infra/`
- 関連 Issue: #12 (Admin API の認証)、#72 (API 処理全体の期限・上限)、#88 (旧版参照の整理で残った古い記述)
- API 申し送りの確認結果: `agent_tasks/20261206_verify_api_handoff_items_status/0003-ho-verification-result.md`
- 過去の設計タスク: `agent_tasks/_archive/20261109_create_indexer_design/`、`agent_tasks/_archive/20261113_create_crawler_design/`、`agent_tasks/_archive/20261122_create_admin_system_design/`
