# 実測の元データと計測スクリプト(Issue #13)

`../0009-measurement-results.md` の根拠となる生ログと、計測に使ったスクリプト。レビューで実測の読み違いが複数見つかったため、根拠を再検証できるように残している(PR #73 のレビューでの提案)。

## 環境条件

- ビルド元: ブランチ `feature/13-review-timeout-design`、コミット `5f15695`(main。`apps/` に未コミットの変更なし)
- Docker 20.10.13 / Compose v2.3.3、Docker VM は CPU 2・メモリ約 3.84 GiB、OpenSearch 3.9.0(単一ノード、ヒープ 512m)、ホストは macOS の開発用 Mac
- プロジェクト名 `loreley-timeout-measure`。測定用の `.env`(`deploy/compose/.env` は作らない): `OPENSEARCH_HOST_PORT=19200`、`INDEXER_HOST_PORT=18000`、`WEB_HOST_PORT=18090`、`OPENSEARCH_HEAP_SIZE=512m`、`CRAWLER_DOCUMENTS_DIR=<測定用データのディレクトリ>`
- 起動: `cd deploy/compose && docker compose -p loreley-timeout-measure --env-file <上の .env> -f compose.yaml up -d --build`(compose v2.3.3 は `up -d --wait` が戻らないので使わず、`ps` で確認する)
- 後始末: `docker compose -p loreley-timeout-measure --env-file <.env> -f compose.yaml down -v`
- ログの時刻は UTC(JST は +9 時間)

## スクリプト(`tools/`)

スクリプト中の `<scratchpad>` は、作業用ディレクトリに読み替える。

| ファイル | 用途 |
| --- | --- |
| `gen_docs.py` | 測定用データ(`.txt` 10,000 件)を、シード固定で生成する。`python3 -I gen_docs.py <出力ディレクトリ> 10000 20261205`。合計 31,202,549 バイト |
| `rep.sh` | `curl` で同じ URL を繰り返し、HTTP ステータスと所要時間を出す(M1・M2) |
| `seed_jobs.py` | `loreley-jobs` に合成のジョブ記録 10,000 件を bulk 投入する(A11) |
| `restart_probe.py` | コンテナの `docker restart` の前後に、ダッシュボードの状態・EP-06 の応答を繰り返し観測する(M5・M6)。**時刻の基準は、`docker restart` のコマンドが返った時刻(`t_ret`)か、ポーリング開始時刻(`t0`)で、ログごとに異なる** |
| `updown.py` | 全体の `down` → `up -d` の所要と、各サービスの healthy の観測時刻(M4)。**ポーリングは `up -d` が返ってから始まる**ので、サービスごとの時刻は、それぞれが healthy になった時刻ではない |

## ログ(`logs/`)

| ファイル | 内容 |
| --- | --- |
| `m1_baseline.log`・`m1_jobs10k.log`・`m1b_during_crawl.log` | 読み取り EP の所要(基準、ジョブ記録 10,001 件、クロール中) |
| `m2_writes_a/b/c.log` | 書き込み EP の受付の所要 |
| `m4_updown.log` | 全体の `down` → `up -d` の 3 回 |
| `m5_restart_crawler.log`・`m6_restart_indexer_api.log` | Crawler・Indexer・api の `docker restart` |
| `m9_stop_during_crawl.log` | クロール中の `docker stop` |
| `m10_source_delete.log` | 10,000 件のソース削除 |
| `f1_os_pause.log`・`f2_os_stop.log` | OpenSearch の `pause`・`stop` |
| `f4_f5_crawler_pause.log` | Crawler の `pause`(EP-06 の 504、EP-13) |
| `f6_os_pause_crawler_restart.log` | OpenSearch の `pause` 中の Crawler の `restart` |
| `f7_indexer_pause.log` | クロール中の Indexer の 100 秒 `pause` |
| `k2_os_pause_ep06.log` | OpenSearch の `pause` 中の EP-06(受付が api の 60 秒を超える) |
| `crawl1.log`・`crawler_access_crawl1.log`・`indexer_access_crawl1.log` | 10,000 文書の初回クロールと、Crawler・Indexer のアクセスログ |

## 読むときの注意

- 0009 の M4 の表の `opensearch` / `indexer` / `api` の時刻は、`up -d` が返った後の観測時刻で、各サービスが healthy になった時刻ではない(0013 の 3 章)
- `restart_probe.py` の `t+` の基準は、ログによって「コマンドが返った時刻」か「ポーリング開始」(0015)
- 1 台の開発用 Mac での通常時の桁の確認。統計的な保証でも負荷試験でもない
