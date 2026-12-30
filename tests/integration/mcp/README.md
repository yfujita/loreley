# 結合テスト(MCP Server)

compose で起動した実 `mcp`・実 `api`・実 OpenSearch に対して、ホストの pytest から MCP のクライアントで Tool を呼ぶ。引数の検証・エラー文・応答の上限などの細かい分岐は `apps/mcp` の単体テストに任せ、ここではつないだときの動作だけを確かめる。

Crawler・Indexer・web は起動しない。文書は、テストが OpenSearch に合成データを直接書く。

## 実行方法

リポジトリのルートで実行する。起動・待機・pytest・後始末(`down -v`)まで行う。

```sh
scripts/run-mcp-integration-test.sh              # 全件(43 テスト)
scripts/run-mcp-integration-test.sh -k test_10   # ファイル名の語で絞る
scripts/run-mcp-integration-test.sh --keep       # 終了後もスタックを残す
```

- `--keep` 以外の引数は pytest に渡る。絞り込みには `-k` を使う(パスを渡しても絞られない)。
- 所要時間は、pytest だけで約 1 分(2026-12-23 の実測で 59 秒)。イメージのビルドと起動の時間は含まない。
- 出力は `tests/integration/mcp/results/` にも残る(gitignore 済み)。
- 環境変数 `LORELEY_IT_WAIT_TIMEOUT_SECS` で、起動を待つ上限(既定 300 秒)を変えられる。
- 終了コードは `scripts/run-mcp-integration-test.sh --help` で見られる。

`--keep` で残したスタックには、pytest を直接実行できる。スクリプトを再び使う前に、スタックを消す。

```sh
LORELEY_IT_ALLOW_COMPOSE_CONTROL=1 \
  uv run --project tests/integration/mcp pytest tests/integration/mcp -v -rP
docker compose -p loreley-it -f deploy/compose/compose.yaml \
  -f tests/integration/mcp/compose.test.yaml down -v --remove-orphans
```

`LORELEY_IT_ALLOW_COMPOSE_CONTROL=1` を付けないと、`api` を止めるテストは skip される。

## 前提

- Docker、docker compose v2、uv
- ホストのポート `9203`(OpenSearch)と `8003`(mcp)が空いていること。テストの前提なので、スクリプトが固定し、`.env` では変えられない。
- **ほかの結合テスト(indexer・crawler・api)や `admin-real-backend` とは同時に実行できない**。同じプロジェクト名 `loreley-it` を使うため、排他ロックで拒否する。
- Intel Mac では `cryptography<49` に制約している(理由は [apps/mcp の README](../../../apps/mcp/README.md) の 4 章)。

## 確かめること

| ファイル | 内容 |
| --- | --- |
| `test_10_tools.py` | 日本語の検索、分割取得した本文の連結、101 文字の `query` のエラー、許される最大の入力(100 文字の `query` と 256 文字 × 50 件の `source_ids`)、存在しない文書、データソースの一覧に接続設定が出ないこと |
| `test_20_exposure.py` | `mcp` の publish が `127.0.0.1:8003` だけで、`api` は publish されないこと、8003 から Admin API・Search API に届かないこと、不正な Origin(403)・Host(421)の拒否、組み込みの guest が有効でも `mcp` を匿名で使えないこと |
| `test_80_load.py` | 同時 4・10・30 件の呼び出し。合否にするのは回数制限の効き方と回復だけで、待ち時間などは `[observed]` の行に記録する |
| `test_90_api_outage.py` | `api` の停止中は Tool がエラーを返し、`mcp` は healthy のままで、`api` が戻れば回復すること |

## テストを足すとき

- **Tool は `support.py` の `call_tool`・`call_successfully` で呼ぶ**。回数制限(毎秒 2 回・連続 10 回)はプロセス全体で効き、設定で変えられないため、これらが呼び出しの間隔を空ける。`call_concurrently` は間隔を空けないので、負荷の確認だけに使い、前後で枠の回復(`RATE_LIMIT_REFILL_SECONDS`)を待つ。
- **合成データは `SyntheticData` で書く**。接続先が `loreley-it` の OpenSearch だと確認できたときだけ書き、自分が作った `it-mcp-` で始まるデータソースの分だけを消す。
- CI はこのディレクトリの lint を実行しない。変えたら `tests/integration/mcp` で `uv run ruff check` と `uv run ruff format --check` を実行する。
