# 0008 測定環境とデータの準備(フェーズ 3)

- 日付: 2026-12-05(コンテナ内の時刻は UTC 表示。ログは 2026-12-04 22:24〜 UTC = 07:24〜 JST)
- 担当: メインエージェント
- 状態: 完了。**測定環境は起動したまま**(フェーズ 4 で使う。終了時に `down -v` する)

## 1. 事前確認

- `docker ps`: 稼働中のコンテナなし(他プロジェクトのコンテナを止める必要はなかった)
- ポート 19200・18000・18090・9200・8000・8001・8090: すべて空き(`lsof -iTCP -sTCP:LISTEN`)
- `deploy/compose/.env`: なし(作っていない)。`compose.yaml` は変更していない

## 2. 環境条件

| 項目 | 値 |
| --- | --- |
| ビルド元 | ブランチ `feature/13-review-timeout-design`、コミット `5f15695ed604d45f73d79872eddc98b14d5b27b2`(`apps/` に未コミットの変更なし) |
| Docker | Server 20.10.13、Compose v2.3.3 |
| Docker VM の資源 | CPU 2、メモリ 4,125,892,608 バイト(約 3.84 GiB) |
| OpenSearch | `opensearchproject/opensearch:3.9.0`、単一ノード、`OPENSEARCH_HEAP_SIZE=512m` |
| ホスト | macOS(Darwin 24.6.0)の開発用 Mac |
| プロジェクト名 | `loreley-timeout-measure` |
| ホスト側ポート | opensearch 19200、indexer 18000、web 18090(`127.0.0.1` のみ。crawler・api は公開なし) |

注意: 測定したのは CPU 2・メモリ約 3.8 GiB の Docker VM。本番より遅いとも速いとも限らない。確定値には余裕係数を掛ける(0003 の A3)。

## 3. 測定用データ

- 生成物: `.txt` 10,000 件(100 件ずつ `d0000`〜`d0099` に分割)。合計 31,202,549 バイト、平均 3,120 バイト、ファイルは 0644・ディレクトリは 0755
- 置き場所: スクラッチパッド `/private/tmp/claude-501/s/668456636000/scratchpad/measure/docs/src1`(Crawler のコンテナ内では `/data/documents/src1`)
- シード: 20261205(同じスクリプトを同じシードで実行すれば同じデータになる)
- 生成スクリプト(`/private/tmp/claude-501/s/668456636000/scratchpad/tools/gen_docs.py`。リポジトリには入れない)。実行は `python3 -I gen_docs.py <出力ディレクトリ> 10000 20261205`:

```python
"""測定用データの生成(シード固定)。

使い方: python3 gen_docs.py <出力ディレクトリ> [件数] [シード]
- 件数 N の .txt を、100 件ずつのサブディレクトリ(d0000 …)に分けて作る
- 1 ファイルは 2〜4 KB 程度の日本語・英語まじりのテキスト。文書ごとに内容が異なる
- ファイルは 0644、ディレクトリは 0755(Crawler は uid 10001 で読む)
"""
import os
import random
import sys

out = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 10000
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 20261205
rnd = random.Random(seed)

ja = ["検索", "文書", "社内", "手順", "設計", "運用", "障害", "復旧", "申請", "承認", "規程", "報告",
      "会議", "議事録", "仕様", "要件", "監視", "更新", "削除", "登録", "権限", "契約", "予算", "計画"]
en = ["index", "crawler", "timeout", "retry", "policy", "guide", "design", "review", "release",
      "backup", "incident", "runbook", "metric", "latency", "cluster", "shard", "report"]
words = ja + en
total = 0
for i in range(n):
    d = os.path.join(out, f"d{i // 100:04d}")
    os.makedirs(d, mode=0o755, exist_ok=True)
    os.chmod(d, 0o755)
    title = f"doc-{i:05d} " + " ".join(rnd.choice(words) for _ in range(4))
    body = [title, ""]
    size = 0
    target = rnd.randint(2000, 4000)
    while size < target:
        line = " ".join(rnd.choice(words) for _ in range(rnd.randint(8, 20))) + f" #{rnd.randint(0, 10**6)}"
        body.append(line)
        size += len(line.encode())
    path = os.path.join(d, f"f{i:05d}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(body) + "\n")
    os.chmod(path, 0o644)
    total += os.path.getsize(path)
print(f"files={n} total_bytes={total} avg={total // n} seed={seed}")
```

## 4. 起動手順

測定用 `.env`(`/private/tmp/claude-501/s/668456636000/scratchpad/measure/measure.env`。`deploy/compose/.env` は作らない):

```
OPENSEARCH_HOST_PORT=19200
INDEXER_HOST_PORT=18000
WEB_HOST_PORT=18090
OPENSEARCH_HEAP_SIZE=512m
CRAWLER_DOCUMENTS_DIR=/private/tmp/claude-501/s/668456636000/scratchpad/measure/docs
```

起動(`deploy/compose` で実行。compose v2.3.3 は `up -d --wait` が戻らないので使わず、`ps` で確認する):

```
docker compose -p loreley-timeout-measure --env-file <上の .env> -f compose.yaml up -d --build
```

- ビルド+起動に要した時間は約 3 分(07:2x 開始〜07:24:26 に `up` が終了)。全サービスが healthy になったのは `up` の終了から約 20 秒後(07:24:45 JST の確認時点)
- 状態: opensearch・indexer・crawler・api・web が `healthy`、opensearch-init が `exited (0)`
- Crawler の起動時の回復: `startup recovery finished: failed_jobs=0 deleted_locks=0 kept_locks=0`(何もない最小構成。操作 2 回)。コンテナ内でデータの mount を確認した(`ls /data/documents/src1` で `d0000` …)

## 5. 初回クロール(10,000 文書)

- データソース登録: EP-03 `POST /api/admin/v1/sources`(`connector_type: file_system`、`root: /data/documents/src1`、`ttl_seconds: 600`)→ 201、curl の計測 0.083 秒(Crawler のアクセスログは 42.4 ms)
- クロール起動: EP-06 `POST /sources/src1/crawl-jobs`(本文 `{}`)→ 202、curl の計測 0.102 秒(Crawler のログは 74.5 ms)
- ジョブの経過: `started_at` 22:24:53.766Z → `finished_at` 22:28:49.226Z。**所要 235.5 秒(約 3 分 56 秒)**、`succeeded`。10 秒ごとの EP-10 の応答は 0.03〜0.12 秒
- 結果: EP-01 `document_count=10000`、OpenSearch の `loreley-documents` の `_count` = 10,000。索引 `loreley-documents-000001` は 39.3 MB
- EP-01(ソース 1 件)の応答: 0.258 秒

### Indexer の API 別の所要時間(アクセスログ。M7 の初回分)

集計元: `indexer_access_crawl1.log`・`crawler_access_crawl1.log`(スクラッチパッドの `measure/`)。

| API | 件数 | 中央値 | p95 | 最大 | 外側(Crawler)のタイムアウト | 外側 ÷ 最大 |
| --- | --- | --- | --- | --- | --- | --- |
| `POST /crawls/start` | 1 | 132 ms | — | 132 ms | 30 秒 | 約 227 倍 |
| `POST /sources/{id}/documents:batch`(20 文書) | 500 | 225 ms | 376 ms | 618 ms | 300 秒 | 約 485 倍 |
| `POST /sources/{id}/last-seen`(500 件の 1 チャンク) | 20 | 1,923 ms | 3,642 ms | 4,728 ms | 60 秒 | 約 12.7 倍 |
| `POST /crawls/{id}/finish` | 1 | 20 ms | — | 20 ms | 30 秒 | 約 1,500 倍 |
| `GET /crawls/{id}`(状態確認) | 2 | 33 ms | — | 61.5 ms | 30 秒 | 約 490 倍 |
| `GET /healthz` | 18 | 5.7 ms | 11.9 ms | 13.1 ms | — | — |

- `last-seen` は 500 件のチャンクあたり OpenSearch を約 1,001 回呼ぶので、最大 4.7 秒は **1 呼び出しあたり約 4.7 ms**。0007 K6 の必要平均(約 60 ms)に対して約 12.7 倍の余裕がある(この環境・この件数・この負荷での 1 回の測定)
- ログは `n` が少ないもの(start・finish・status)は p95 が意味を持たない

## 6. 次のアクション

- フェーズ 4(実測)へ。測定項目: M1〜M10、F1〜F9(0002 のフェーズ 4 と 0007 の 4 章)
- M7 の追加分(10,000 件のクロールの再実行、`last-seen` の再測定)と、A11 のジョブ記録の投入(EP-01・02・09 の負荷)は、フェーズ 4 の中で行う

## 7. 未対応事項・注意

- **測定環境が起動したまま**。中断するときは STATUS.md に残っていることを書く。終了時は `docker compose -p loreley-timeout-measure --env-file <.env> -f deploy/compose/compose.yaml down -v` を実行し、`docker ps -a` と `docker volume ls` に `loreley-timeout-measure` のものが残っていないことを確認する
- 測定データ(10,000 件)はスクラッチパッドにある。再起動で消えた場合は、上のスクリプトとシードで再生成できる
