# MCP Server モジュール構成設計書 v0.1

- 版: v0.1(初版)
- 更新日: 2026-12-23
- 前版: なし
- 改訂(2026-12-23): 4 章の手順 5(例外が持つ情報)と手順 7(失敗の記録)を、MA v0.2 の 7.1 に合わせた
- 改訂(2026-12-23。実装への追従): 実装に合わせて、2 章(`results`・`search_api` の責務)・3 章(`main` の `starlette`)・4 章の手順 5・6・5 章(結合テストのデータ)を直した
- 状態: 実装済み(エージェントによる実機確認は実施済み。ユーザーの対話確認は未実施)。設計判断はすべてユーザーが承認した(区分は 6 章)。実装に合わせて直した箇所は、実装で確認した事実
- 位置づけ: MCP Server のコードの置き場・モジュール分割・依存の規則・テストと CI の配置。Tool の契約は `mcp-server-v0.2.md`(以下 M)、構成・安全性・運用は `mcp-server-architecture-v0.2.md`(以下 MA)。区分・ID の凡例は M の 0 章。ファイル名・関数名は設計上の名前で、実装時に変えてよい(依存の向きと責務は変えない)

## 1. コードの置き場(確定(G1)。MCP-P-40)

**`apps/mcp` を新設する**。パッケージ名は `loreley_mcp`(SDK のパッケージ名 `mcp` と衝突させない)。

| 案 | 評価 |
| --- | --- |
| **`apps/mcp`(採用)** | 1 コンテナ = 1 アプリの既存の並び(`api`・`crawler`・`indexer`・`web`)と揃う。依存・ロック・イメージが独立し、SDK の更新が `api` に波及しない |
| `apps/api` に別の起動口を足す | HTTP で呼ぶので共有するコードがほとんどない。`mcp` のイメージに OpenSearch・Admin API のコードが入り、`api` のイメージに SDK が入る |

ログ設定など `api` と似た小さなコードは、共有パッケージを作らず `apps/mcp` に持つ(既存の 3 アプリと同じ流儀)。

## 2. 構成(確定(最終承認)。MCP-P-41)

小さなアダプタなので、パッケージの中は階層を作らず平らに置く。

```text
apps/mcp/
├── Dockerfile・.dockerignore・.python-version・pyproject.toml・uv.lock・README.md
├── src/loreley_mcp/
│   ├── main.py            設定の読み込み・ログ設定・組み立て・uvicorn の起動
│   ├── config.py          環境変数(MA 6 章)と検証
│   ├── logging_setup.py   ログの形式と、外部ロガーの固定(MA 7.1)
│   ├── server.py          MCPServer のサブクラス(未知の引数の拒否。M 2.1)と生成、Tool の登録、Host・Origin の検証、/healthz、lifespan
│   ├── access_log.py      最も外側の ASGI の層。要求ごとのログと、想定外の例外の記録(内容とトレースバックつき)と吸収。main が server のアプリを包む
│   ├── limits.py          同時数と回数の制限(MA 4.3)
│   ├── tools.py           3 Tool の処理。引数の変換 → 呼び出し → 応答の組み立て
│   ├── descriptions.py    Description と instructions の文面(M 6 章)
│   ├── results.py         一覧の Tool の応答の型、制御文字などの置換、応答の上限と next_offset、上限の超過の例外(M 3・4 章)
│   ├── errors.py          失敗の分類 → エラー文(M 5 章)
│   └── search_api.py      Search API のクライアント(固定の GET 3 本)とその生成・終了、応答の型(返す項目の限定を兼ねる)、失敗の分類
└── tests/                 src と同じ並びの単体テスト + architecture/(依存の規則)
```

直接の依存は `mcp`・`httpx2`・`anyio`・`pydantic`・`pydantic-settings`・`starlette`・`uvicorn`(範囲は調査 B 3.6)。FastAPI は使わない。Python・ruff・pytest の設定は `apps/api` に揃える。間接の依存の `cryptography` は、`pyproject.toml` の `[tool.uv]` の `constraint-dependencies` で、Intel Mac だけ `<49` にする。49 以降は Intel Mac 用の wheel がなく、`uv sync` が失敗するため(事実。タスク `20261223_implement_mcp_server` の作業記録 0005)。

## 3. 依存の規則

| モジュール | import してよい内部モジュール | 外部ライブラリ |
| --- | --- | --- |
| `main` | すべて | `uvicorn`・`starlette`(型だけ) |
| `server` | `tools`・`descriptions`・`limits`・`search_api`・`config`(型) | `mcp`・`starlette` |
| `tools` | `results`・`errors`・`limits`・`search_api` | `mcp`(`ToolError` と型だけ)・`anyio`(全体の期限)・`pydantic` |
| `results`・`errors` | `search_api`(型だけ) | `pydantic`(`results` だけ) |
| `limits` | なし | `anyio`(同時数の制限) |
| `search_api` | なし | **`httpx2` はここだけ**・`pydantic` |
| `access_log` | なし | `starlette`(型だけ) |
| `descriptions`・`logging_setup`・`config` | なし | `config` は `pydantic`・`pydantic-settings` |

`server` は `httpx2` と `anyio` を import しない。`httpx2.AsyncClient` の生成と終了は `search_api` の生成関数(非同期のコンテキストマネージャー)が、同時数の制限の生成は `limits` が持ち、`server` の lifespan はそれらを呼ぶだけにする。

`httpx2` を `search_api` だけに限ることは、AST のテスト(`tests/architecture/`)で固定する。Search API 以外に接続する経路ができるのを防ぐため(MA 5.2)。`loreley_api` は依存に入れないので import できない。

## 4. 処理の流れ

1. `main` が設定を検証し、ログを設定し、`server` でアプリを作り、`access_log` で包んで起動する。
2. `server` の lifespan が、`search_api` の生成関数でクライアントを、`limits` で制限を 1 つずつ作り、終了時に閉じる。
3. SDK が Host・Origin を検証する。`server` の `call_tool` の上書きが未知の引数を拒否し、SDK が引数の型を検証して(整数は型変換を許す。M 2.1)、`tools` の関数を呼ぶ。
4. `tools` は回数の制限を確かめ、全体の期限(40 秒)の中で同時数の枠を取り、`search_api` の関数を 1 回呼ぶ。
5. `search_api` は成功なら型のある応答を、失敗なら分類(400・404・利用不可・長さ超過(16 KiB。送らない)・想定外)を持つ例外を返す。応答の型は MCP が返す項目だけを宣言し、ほかの項目は読み捨てる(M 4.2。検索結果は 5 項目)。400・404 の分類には `code` も使う(M 5 章)。例外は分類に加えて、ステータス、400 の `details` の項目、原因の例外を持つ。クライアントには HTTP の詳細を出さない。
6. `results` が制御文字などを置換し、続きの位置などの項目を足し、上限に合わせて応答を組み立てる。上限を超えて返せないときは、`results` の例外にする。失敗は `errors` がエラー文に変え、`tools` が `ToolError` で返す。
7. `tools` が Tool 名・分類・所要時間・文字数を 1 行記録する(引数は渡さない)。失敗は ERROR でメッセージとトレースバックを記録する(MA 7.1)。

`search_api` は組み立てるときに注入し、テストでは `httpx2` のモックの transport に差し替える。

## 5. テストと CI(確定(最終承認)。MCP-P-42)

- 単体テストは `apps/mcp/tests/`、結合テストは `tests/integration/mcp/` と `scripts/run-mcp-integration-test.sh`(既存の `scripts/lib/it-common.sh` を使う。ホスト側ポート 8003 を固定する)。起動するのは `opensearch`・`opensearch-init`・`api`・`mcp` だけで、文書はテストが OpenSearch に直接書く(MCP-U-4)。
- 変更検知(正本は `.github/scripts/ci_changes.py`)への影響:

| 変更箇所 | 内容 |
| --- | --- |
| `COMPONENTS`・`_COMPONENT_GROUP` | `mcp` を足す。`python (mcp)`・`it (mcp)` のジョブが増える。`COMPONENTS` 全体を使う規則(`deploy/compose/`・`scripts/lib/`・`infra/opensearch/`・`apps/indexer/`)にも自動で入る |
| `.github/scripts/ci_result.py` の `COMPONENTS` | `mcp` を足す。品質ゲートは、ここにない名前を含むコンポーネントの一覧を想定外として拒否するため(事実。`ci_result.py` のコンポーネント一覧の検証) |
| `apps/mcp/.*`(新しい規則) | `python (mcp)` と `it (mcp)`。OpenAPI・E2E・`admin-real-backend` には影響しない |
| `apps/api/.*` | `it (mcp)` を足す(Search API の契約のずれを見つけるため) |
| `apps/crawler/.*` | 足さない。`mcp` は Crawler の動作に依存せず、結合テストも Crawler を使わない |
| 同時に直すもの | `.github/scripts/test_ci_changes.py`・`test_ci_result.py`、ルート `README.md` の「CI」の表と「3 種」の記述 |

`COMPONENTS` に足さない限り `mcp` 自身のテストは実行されないので、最初の実装 PR に含める。

## 6. 確認状況

「G1-n」はタスクの作業記録 0007 の項目番号。

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| MCP-P-40 | `apps/mcp` を新設する。パッケージ名 `loreley_mcp` | 確定(G1-2) | 1 |
| MCP-P-41 | 平らなモジュール構成と依存の規則 | 確定(最終承認) | 2・3 |
| MCP-P-42 | 結合テストと CI の変更検知 | 確定(最終承認) | 5 |
