# 20261222_change_opensearch_port_to_9203

## 背景・目的

compose の OpenSearch は、ホストのポート `9200` を使う。他のプロジェクトの OpenSearch(や Fess)も `9200` を使うことがあり、競合すると起動や結合テストができない。ホスト側のポートを `9203` に変えて競合を避ける(Issue #137)。

## 要件

### 現状(As-Is)

- `deploy/compose/compose.yaml` は、OpenSearch を `127.0.0.1:${OPENSEARCH_HOST_PORT:-9200}:9200` で publish する。`deploy/compose/.env.example` も `9200`。
- 結合テストのスクリプト(indexer・crawler・api・admin の実バックエンド)は、ホスト側ポートを `9200` に固定する(`.env` で変えても上書きする)。テストコードの接続先の既定値も `http://127.0.0.1:9200`。
- README などの手順は、ホストからの接続先を `9200` と案内している。

### あるべき姿(To-Be)

- ホストから見た OpenSearch のポートが、開発用スタックでも結合テストでも `9203` になる。
- 他のプロジェクトが `9200` を使っていても、Loreley の起動と結合テストができる(OpenSearch のポートについて)。

### 具体的にやること

- compose のホスト側ポートの既定値を `9203` にする(`compose.yaml`・`.env.example`)。
- 結合テストのスクリプトが固定するポートと、テストコードの接続先の既定値を `9203` にする。
- ホストからの接続先として `9200` を案内している記述を `9203` にする(ルート・`deploy/compose`・各アプリ・`tests/integration/` の README、`.claude/` のルール・エージェント定義)。

## 対象範囲

- `deploy/compose/`
- `scripts/run-*-test.sh`
- `tests/integration/`
- 上記に関する README と `.claude/` の記述

## スコープ外

- コンテナ内部のポートの変更。コンテナ間の接続(`http://opensearch:9200`)は `9200` のまま。
- 他のポート(`8000`・`8001`・`8002`・`8080`・`8090`)の変更。
- 過去の記録の書き換え(`docs/v0.x/test-results/`、`agent_tasks/` の過去の記録)。
- 旧版の設計書の書き換え。
- 単体テストにある、実際には接続しないダミー URL(`opensearch.invalid:9200` など)の変更。
- `.env` で `OPENSEARCH_HOST_PORT` を変えた場合に結合テストも追従する仕組みの追加(固定のまま、値だけを変える)。

## 制約・前提条件

- ホストへの publish は `127.0.0.1` だけのまま。
- `OPENSEARCH_HOST_PORT` で変えられる仕組みは残す。
- リリース前のため、移行手順・後方互換は考慮しない。

## 完了条件

- [ ] `.env` がない状態の compose が、OpenSearch を `127.0.0.1:9203` で publish する
- [ ] 結合テストが `9203` を使って成功する
- [ ] ホスト側ポートとして `9200` を指す記述が、対象範囲に残っていない(コンテナ内部の `9200` は除く)
- [ ] PR の CI(`ci-result`)が成功する

## 成果物

- compose・スクリプト・テスト・README などの変更(PR)

## 補足・参考情報

- Issue: https://github.com/yfujita/loreley/issues/137
- `tests/integration/api/` は、接続先がテスト用の OpenSearch であることを確かめるガードを持つ(`support.py`、`test_05_guards.py`)。ホスト側の `9203` と、コンテナ側の `9200` を区別して直す必要がある。
- 設計書の最新版に、ホスト側ポート `9200` を前提とする記述があるかは、作業プランで確認する。あれば追従改訂の要否を判断する。
