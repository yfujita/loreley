# loreley

## プロジェクト概要

社内ドキュメントを巡回・索引化し、Web UI や AI エージェントから検索できるようにするサービスです。

現在は、ドキュメントの取り込みと、管理画面(Admin View)での運用までが動きます。検索 UI と MCP Server は未実装です。

## Quick Start

### 事前準備

- Docker と docker compose v2
- Docker に割り当てるメモリは 4GB 以上を推奨
- Linux では `sysctl -w vm.max_map_count=262144` が必要な場合がある(OpenSearch の要件。Mac では不要だった)
- ホストのポート `9200`・`8000`・`8090` が空いていること

### 起動

```sh
# 1. 検索対象のファイルを置くディレクトリを用意する(Crawler は uid 10001 で読むので、others が読める権限にする)
mkdir -p ~/loreley-docs/sample && chmod -R a+rX ~/loreley-docs
echo "Loreley のサンプル文書" > ~/loreley-docs/sample/hello.md

# 2. 起動する(初回はイメージのビルドで数分かかる)
cd deploy/compose
CRAWLER_DOCUMENTS_DIR=$HOME/loreley-docs docker compose up -d --build

# 3. opensearch・indexer・crawler・api・web が healthy になるまで待つ(opensearch-init は Exited (0) になる。数分かかることがある)
docker compose ps
```

`CRAWLER_DOCUMENTS_DIR` は、再起動のときも同じ値で指定してください(未指定だと空のディレクトリが対象になります)。毎回指定したくない場合は `deploy/compose/.env` に書きます。`up -d --wait` は、compose v2.3.3 で戻らないことがあるため使いません。設定を変えるときは [deploy/compose/README.md](deploy/compose/README.md) を参照してください。

### 使い方

1. ブラウザで <http://127.0.0.1:8090/admin/> を開く。
2. 「データソース」から「データソースを登録」を選び、次のように入力して登録する。
   - 識別子(`source_id`): 任意の名前(例 `sample`)
   - 種別: ローカルディレクトリ / ファイル共有(既定のまま)
   - 取得元のパス: `/data/documents/sample`(コンテナ内のパス。`CRAWLER_DOCUMENTS_DIR` が `/data/documents` に対応する)
   - 削除の判断: TTL `30`(日)、削除の割合しきい値 `20`(%)、最小件数 `10`(件)
3. データソースの詳細で「クロール起動」を実行する。
4. 「ジョブ」で成功を確認し、「文書の確認」で取り込まれた文書を確認する。

### 停止

```sh
cd deploy/compose         # 起動と同じディレクトリで実行する
docker compose down       # データは残る
docker compose down -v    # データも削除する
```

> **注意**: Admin View と各 API に認証はありません。ポートは `127.0.0.1` にだけ公開しているので、ホストの外には公開しないでください。

## サービス構成

| サービス | 役割 | ホストの公開 | 詳細 |
| --- | --- | --- | --- |
| `crawler` | 社内ドキュメントを巡回して原本を取得し、ジョブとロックを管理する | なし | [apps/crawler](apps/crawler/README.md) |
| `indexer` | 抽出・正規化を行い、検索インデックスに登録する。削除の判断・実行も担う | `127.0.0.1:8000` | [apps/indexer](apps/indexer/README.md) |
| `api` | Admin API(管理画面向け) | なし(`web` が中継) | [apps/api](apps/api/README.md) |
| `web` | Admin View(管理画面)の配信と `api` への中継 | `127.0.0.1:8090` | [apps/web](apps/web/README.md) |
| `opensearch` | 検索インデックスと、設定・ジョブなどの保存先 | `127.0.0.1:9200` | [deploy/compose](deploy/compose/README.md) |

`crawler` と `indexer` は、HTTP で直接通信します。設計は [docs/v0.x/](docs/v0.x/) にあります。
