# 0001 作業プラン: OpenSearch のホスト側ポートを 9203 に変える

planner が作成(コードの確認のみで、テスト・コンテナは未実行)。状態: ユーザーの承認待ち。

## 1. 目的とゴール

ホストから見た OpenSearch のポートを、開発用スタックと結合テストの両方で `9203` にする(Issue #137)。完了条件は `0000-requirements-definition.md` のとおり。

## 2. 前提

- 変えるのはホスト側のポートだけ。コンテナ内部の `9200` は変えない。
- `127.0.0.1` だけへの publish と、`OPENSEARCH_HOST_PORT` で変えられる仕組みは残す。
- 結合テストのスクリプトはポートを固定したまま、値だけを変える。
- 移行手順・後方互換は書かない(リリース前)。調査フェーズは置かない。

## 3. 影響範囲

一括置換はしない(同じファイルにホスト側とコンテナ側の `9200` が混在する)。行番号は `887445f` 時点。

### 3.1 直す箇所(ホスト側。22 ファイル)

| ファイル | 行 |
| --- | --- |
| `deploy/compose/compose.yaml` | 25(コメントの例を `"9203:9200"` に)、117(既定値を `:-9203}:9200` に) |
| `deploy/compose/.env.example` | 13 |
| `deploy/compose/README.md` | 17、30、50、75、97、168、254、256 |
| `scripts/run-indexer-integration-test.sh` | 31、44、58、60、62 |
| `scripts/run-crawler-integration-test.sh` | 26、40、57、61 |
| `scripts/run-api-integration-test.sh` | 26、41、62、67 |
| `scripts/run-admin-real-backend-test.sh` | 31、56 |
| `tests/integration/indexer/support.py` | 35 |
| `tests/integration/indexer/README.md` | 24、46、47、90、99、103 |
| `tests/integration/crawler/support.py` | 35 |
| `tests/integration/crawler/README.md` | 27、34、52、108、225 |
| `tests/integration/api/support.py` | 53(接続先の既定値だけ) |
| `tests/integration/api/test_05_guards.py` | 3.3 を参照 |
| `tests/integration/api/test_01_startup.py` | 140(docstring) |
| `tests/integration/api/README.md` | 28、34、36、88、320、321 |
| `README.md` | 16、108 |
| `apps/indexer/README.md` | 22 |
| `apps/crawler/README.md` | 55 |
| `apps/api/README.md` | 85 |
| `apps/web/README.md` | 141、157、181 |
| `.claude/rules/e2e-testing.md` | 57 |
| `.claude/agents/web-ui-reviewer.md` | 31 |

スクリプトの事前確認、`OPENSEARCH_HOST_PORT`、`LORELEY_IT_OPENSEARCH_URL` は `OPENSEARCH_PORT` から作られるので、`scripts/lib/it-common.sh` は変えない。

文言の注意:

- `deploy/compose/README.md:254` と `tests/integration/crawler/README.md:34` は 9200 のときの実測。番号だけを変えると 9203 で実測したように読めるので、「以前の既定ポートで確認した」と分かる書き方にする。
- `.claude/agents/web-ui-reviewer.md:31` と `tests/integration/api/README.md:36` の Fess の例は、「9203 を別のアプリが使用」のような一般的な例にする。

### 3.2 変えない箇所(コンテナ内部・ダミー)

- `compose.yaml` 125(ヘルスチェック)、141・163・201・256(`http://opensearch:9200`)
- `infra/opensearch/init-indices.sh`
- `tests/integration/api/support.py` 968(`OPENSEARCH_CONTAINER_PORT`)、1009
- `tests/integration/api/test_01_startup.py` 76、`tests/integration/api/README.md` 274
- `tests/integration/crawler/test_62_web_boundaries.py` 143
- 各 README の `http://opensearch:9200`
- `apps/*/tests/` のダミー URL
- `.github/`(`9200` への依存はない)

### 3.3 接続先ガード(`tests/integration/api`)

ガード `verify_loreley_it_opensearch` は、URL のポートをコンテナの `9200/tcp` の publish 先と比べるので、ロジックは変えない。`test_05_guards.py` は次のとおり直す。

| 行 | 対応 |
| --- | --- |
| 42 `ALLOWED_URL` | `9203` |
| 73 `host_port` の既定値 | `"9203"` |
| 85・235・256 の `"9200/tcp"` | 変えない(コンテナ側) |
| 149〜153、155、156 の拒否する URL | `9203`(拒否の理由がホスト・スキームだけになるようにそろえる) |
| 218 `other-port` | URL の `9201` は残し、`host_port` を `"9203"` |
| 220・244・250 の `9300` | 変えない |
| 248 | `127.0.0.1:9203` |

### 3.4 設計書(要ユーザー確認。推奨: 直さない)

ホスト側ポート `9200` に触れる、現在も有効な記述:

| 文書 | 内容 | 版 |
| --- | --- | --- |
| `api-base-design-v0.9.md` 340 | web の 8090 が 9200 などと重ならない | 最新 |
| `ui-admin-frontend-module-structure-v0.11.md` 986 | 結合テストの固定ポートの列挙 | 最新 |
| `connector-web-v0.5.md` 109 | `host.docker.internal` で届くポートの例 | 旧版(v0.6 と組で読む) |
| `search-api-architecture-v0.2.md` 833 | 固定ポートの列挙 | 旧版(v0.3 と組で読む) |
| `ui-admin-frontend-architecture-v0.8.md` 413・1178・1339 | 重ならないポート・固定ポートの列挙 | 旧版(v0.9 と組で読む) |

- 案 A(推奨): 直さない。当時の値の説明で、番号を設計として決めた記述ではない。値の正本は `compose.yaml` と `deploy/compose/README.md`。直さなかった箇所は作業記録に残す。
- 案 B: 最新版の 2 か所だけ、版を上げずに訂正する。`document-reviewer` のレビューを足す。

## 4. 実装フェーズ

- フェーズ 1(`code-implementer`): `main` から作業ブランチを作り(メインエージェント。開始時の SHA を記録)、3.1・3.3 を直して 5.1 を実施する。`.claude/` の編集が権限で止まったら、回避せずメインエージェントに返す。
- レビュー(6 章)
- フェーズ 2(メインエージェント): 5.2 を実施して結果を記録する。

## 5. テスト方針

### 5.1 スタックを起動しない検証

- `env -u OPENSEARCH_HOST_PORT docker compose -f deploy/compose/compose.yaml config` で、`127.0.0.1`・ホスト側 `9203`・コンテナ側 `9200`(`.env` がない状態)。
- `OPENSEARCH_HOST_PORT=9299` でホスト側が変わる。
- `uv run --project tests/integration/api pytest tests/integration/api -k test_05`
- 4 本のスクリプトの `bash -n`、結合テスト 3 ディレクトリの `ruff check`・`ruff format --check`、`apps/web` の `npm run format:check`
- `git grep -nE '920[0-9]' -- . ':!agent_tasks' ':!docs' ':!*.lock' ':!*package-lock.json'` の残りが、3.2 の箇所、`other-port` の `9201`、変更後の `9203` だけ

### 5.2 結合テスト(1 本ずつ)

`run-indexer-integration-test.sh` → `run-crawler-integration-test.sh` → `run-api-integration-test.sh` → `run-admin-real-backend-test.sh`

- プロジェクト名・ポート・排他ロックを共有するので同時実行できない。`caffeinate -i` を付ける。
- ポートが使用中で中止したら、使用元を確認してユーザーに報告する。他のコンテナは止めない。
- 1 本目は `127.0.0.1:9200` が使用中の状態で実行する。空いていれば `python3 -m http.server 9200 --bind 127.0.0.1` を空のディレクトリで自分で起動し、終了後にそのプロセスだけを止める。

## 6. レビューフェーズ

- `code-reviewer` と `test-reviewer` を並列で実施(対象: 3.1 の 22 ファイル、比較基準: フェーズ 1 の開始 SHA)。
- 重点: ホスト側とコンテナ側の取り違え、直し漏れ、実測の記述の正確さ。ガードのテストが変更前と同じ拒否の理由を確かめているか。
- `web-ui-reviewer` は省略(画面に影響しない)。`document-reviewer` は省略(README は番号と短い文言だけ。案 B の場合は実施)。
- Critical / Important は修正して再レビュー。解消するまでフェーズ 2 に進まない。フェーズ 2 で修正が出たら再レビューし、影響するテストをやり直す。

## 7. PR と CI

PR を作り Issue #137 に紐づける。マージはユーザー。動く CI は `python`・`it`(各 3 種)、`web`、`openapi`、`admin-real-backend`。`ci-result` の成功を確認して完了を報告する。

## 8. タスクレビュー

省略する。値の置き換えで、認証・データ削除・セキュリティ設定の変更を含まず、完了条件はコマンドと結合テストで直接確かめられる。

## 9. リスクと対策

| リスク | 対策 |
| --- | --- |
| コンテナ内部の `9200` まで変えて壊れる | 一括置換をしない。`git grep` と結合テスト 4 本で確認 |
| `9203` も使用中 | 事前確認が中止する。開発用スタックは `OPENSEARCH_HOST_PORT` で変更 |
| 問題が出た | PR を revert(データ形式は変わらない) |

## 10. 未解決事項

- 設計書の扱い(3.4)。プラン承認時にユーザーが決める。
