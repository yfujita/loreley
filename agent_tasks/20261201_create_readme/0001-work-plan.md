# 0001 作業プラン

## 調査結果(実装状況)

- 実装済み: `crawler`・`indexer`・`api`(Admin API のみ)・`web`(Admin View のみ)・`opensearch`。`deploy/compose/compose.yaml` で一括起動できる。
- 未実装: Search API・MCP Server・Search View(`apps/api/README.md` 3行目)。要件の「スコープ外」に従い、README では「サービス構成」に載せない(または未実装と一言だけ触れる。後述)。
- 起動: `cd deploy/compose && docker compose up -d --build`。Admin View は `http://127.0.0.1:8090/admin/`。`.env` は任意。
- 検索対象: `CRAWLER_DOCUMENTS_DIR`(既定 `./documents`)がコンテナの `/data/documents` に `:ro` で mount される。データソース設定の `connector_config.root` はコンテナ内パスで書く。
- Admin View の機能: ダッシュボード・データソース登録/参照・クロール手動起動・ジョブ・文書確認・OpenSearch 状態(`apps/web/src/admin/features/`)。
- 前提: Docker + docker compose v2、メモリ 4GB 以上推奨、ポート 9200/8000/8090。認証なし(127.0.0.1 のみ公開)。

## 方針

ルート `README.md` を、要件の仮構成どおり 3 章で書く。詳細は各 README・設計書へリンクし、重複させない。目標は 60 行前後。

| 章 | 内容 |
| --- | --- |
| プロジェクト概要 | 1〜2 文(社内ドキュメントを巡回・索引化する)。現状の提供範囲(Admin View で管理できる。検索 UI・MCP は未実装)を 1 行 |
| Quick Start | 事前準備(Docker・メモリ・空きポート) → 検索対象ファイルを置く → `docker compose up -d --build` → `docker compose ps` で healthy 確認 → Admin View を開く → データソース登録・クロール実行。停止コマンド。認証なしの注意を 1 行 |
| サービス構成 | 実装済みの 5 サービスの表(役割・ディレクトリ・ホスト公開ポート)。詳細は `deploy/compose/README.md`・各 `apps/*/README.md` へリンク |

## フェーズ

1. **README 作成**(メインエージェントが直接。1 ファイルの軽微な執筆のため):
   - 起動コマンド・ポート・パスは `compose.yaml`・`.env.example`・`deploy/compose/README.md` と突き合わせて記載する。
   - Admin View でのデータソース登録の入力項目(`source_id` など)は、画面・API 仕様と照合して書く。確認できない手順は書かない。
2. **検証**: リンク先ファイルの存在確認、コマンドの整合確認(`docker compose config` で構文確認)。実機でのフル起動は、既存の確認状況(`deploy/compose/README.md` 冒頭)が「サービス名なしの `up` は未実施」としているため、可能なら実施し、できなければ README に書かない/作業記録に未確認と明記する。
3. **レビュー**: `document-reviewer` で README を、正確性・簡潔さ・要件(スコープ外を書いていないこと)の観点でレビューする。
4. **タスクレビュー**: 省略(成果物が README 1 ファイルで、document-reviewer で足りるため)。
5. 作業記録・`STATUS.md` を更新して完了報告する。

## 判断が必要な点(推奨案つき)

- 未実装の Search API・MCP・Search View: **推奨は「概要に 1 行だけ現状として触れ、サービス構成の表には載せない」**(要件のスコープ外に沿う)。
- 実機での `docker compose up -d --build` の実行: ビルドに数分かかり、既定ポート(9200 など)を使う。Fess が 9200 を使っている場合があるので、実行前に確認する。
