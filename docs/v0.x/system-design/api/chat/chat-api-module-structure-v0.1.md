# Chat API モジュール構成設計書 v0.1

- 版: v0.1(初版)
- 更新日: 2026-12-25
- 前版: なし
- 状態: サーバー側は実装済み、画面は未実装(タスク `20261225_create_chat_view`)。設計判断はすべてユーザーが承認した(区分は 7 章)
- 位置づけ: Chat API のコードの置き場・モジュール分割・依存の規則・処理の流れ・テストと CI の配置。契約は `chat-api-v0.1.md`(以下 CA)、処理方式・上限・安全性・運用・テスト項目は `chat-api-architecture-v0.1.md`(以下 CAA)。画面のコードは `../../ui-chat/ui-chat-frontend-v0.1.md`(以下 CFE)。区分・ID・略称の凡例は CA の 0 章。ファイル名・関数名は設計上の名前で、実装時に変えてよい(責務と依存の向きは変えない)

## 1. コードの置き場(確定(G2)。CHAT-P-90)

**`apps/chat` を新設する。** パッケージ名は `loreley_chat`。1 コンテナ = 1 アプリの既存の並び(`api`・`mcp`・`crawler`・`indexer`・`web`)に揃える(配置は CHAT-P-40)。

- ツールと土台は `apps/mcp` に合わせる: Python 3.12、uv、ruff、pytest、非 root の実行ユーザー、`HEALTHCHECK` は `/healthz`。
- ログ設定・アクセスログ・設定の検証など、ほかのアプリと似た小さなコードは、共有パッケージを作らず `apps/chat` に持つ(既存のアプリと同じ流儀。CAA 5.4)。
- 依存は FastAPI・Uvicorn・pydantic・pydantic-settings・`mcp`(2.4 系)・httpx2(2.17 以上)・anyio。

## 2. モジュール(確定(G2)。CHAT-P-91)

`apps/mcp` と同じく、パッケージの中は階層を作らず平らに置く。

```text
apps/chat/
├── Dockerfile・.dockerignore・.python-version・pyproject.toml・uv.lock・README.md
├── src/loreley_chat/
│   ├── main.py            設定の読み込み、ログ設定、組み立て、uvicorn の起動
│   ├── config.py          環境変数(CAA 7.1)と検証
│   ├── logging_setup.py   ログの形式と、外部ロガーの固定(CAA 7.3)
│   ├── access_log.py      最も外側の ASGI の層。要求ごとのログと、想定外の例外の記録
│   ├── server.py          FastAPI アプリ、CEP-01・CEP-02・/healthz、送り先の照合(CA 2 章)、逐次配信、取り消し
│   ├── request_guard.py   Host・Origin の検証(CAA 6.1)
│   ├── contract.py        要求・イベント・エラーの型と固定の英語文(CA 2〜4 章)
│   ├── answer.py          回答生成の繰り返し(CAA 3.1)と、途中の文の扱い(CAA 3.6)
│   ├── prompt.py          固定の指示と、最初の input の組み立て(CAA 3.4)
│   ├── tools.py           渡す Tool 3 つの選別、引数の検査、呼び出し(Tool と引数の組)ごとの成否の記録(CAA 3.2・3.3)
│   ├── citations.py       出典の番号付け、印の抽出、確定(CAA 3.5)
│   ├── outcome.py         最終の結果の判定(CAA 3.3 の表)
│   ├── llm.py             Responses API のクライアント。要求の組み立て、イベントの解釈、大きさの上限(CAA 4.3・5.1・5.2)
│   ├── llm_errors.py      LLM のエラーの分類(CAA 5.3)
│   └── mcp_client.py      MCP の接続、Tool の定義の取得と実行(CAA 5.5)
└── tests/                 src と同じ並びの単体テスト + architecture/(依存の規則)
```

`llm.py` と `llm_errors.py` を分けるのは、エラーの分類が HTTP の応答・`error` イベント・`response.failed` の 3 か所から使われ、通信なしで全行を試せるため。

## 3. 依存の規則(確定(G2)。CHAT-P-91)

| モジュール | import してよい内部モジュール | 主な外部ライブラリ |
| --- | --- | --- |
| `main` | すべて | `uvicorn` |
| `server` | `answer`・`contract`・`request_guard`・`config`(型)・`llm`(生成関数)・`mcp_client`(生成関数) | `fastapi`・`starlette`・`anyio` |
| `answer` | `prompt`・`tools`・`citations`・`outcome`・`contract`・`llm`・`mcp_client` | `anyio` |
| `prompt`・`citations`・`outcome` | `contract` | なし |
| `tools` | `mcp_client`(型だけ) | `pydantic_core`(Tool の引数の解析) |
| `llm` | `llm_errors` | **`httpx2`**・`pydantic_core`・`anyio` |
| `llm_errors` | なし | なし |
| `mcp_client` | なし | **`mcp`・`httpx2`** |
| `request_guard`・`access_log` | `contract` | `starlette` |
| `contract`・`config`・`logging_setup` | なし | `pydantic`・`pydantic-settings` |

次を AST のテスト(`tests/architecture/`)で固定する。外部へ接続する経路を 2 つに限るため(CAA 6.2)。

- `httpx2` を import するのは `llm` と `mcp_client` だけ。
- `mcp` を import するのは `mcp_client` だけ。

`loreley_api`・`loreley_mcp`・`loreley_indexer` は依存に入れないので import できない。

## 4. 処理の流れ

1. `main` が設定を検証し、アプリを作り、`access_log` で包んで起動する。LLM の HTTP クライアントは lifespan で 1 つ作り、停止時に閉じる。Chat が無効なら作らない。
2. `request_guard` が Host と Origin を、`server` が有効かどうか、要求の形、送り先の一致を、この順に調べる(CA 3.1)。照合には、CEP-02 が返す値と同じ関数の結果を使い、2 か所で作り方がずれないようにする。**ここまでの失敗は、応答を始める前に JSON で返す**(CA 3.1)。無効のときは、本文を読む前に `chat_disabled` を返す。
3. `server` が回答生成(`answer`)を別のタスクで動かし、小さな固定長の待ち行列で受け取ったイベントを SSE で流す。配信が詰まると生成側も待つので、イベントが無制限にはたまらない。
4. ブラウザの切断・停止では、タスクを取り消す。`llm` と `mcp_client` の接続は、取り消しでも閉じる(非同期のコンテキストマネージャー)。
5. `answer` は質問ごとに `mcp_client` の接続を開き、`llm` を繰り返し呼ぶ。イベントは `contract` の型で送り、終端のイベントを必ず 1 つ送る(取り消しを除く)。
6. `answer` は、想定した失敗を `contract` の `error` の code に、想定外の例外を `internal_error` に変える。例外は ERROR で記録する(CAA 7.3)。

`llm` と `mcp_client` は組み立てるときに注入し、単体テストでは、`httpx2` のモックの transport と、メモリの中で動く MCP サーバーに差し替える。

## 5. テストの配置(確定(G2)。CHAT-P-92)

試験する内容は CAA 9 章が正本。ここでは置き場と道具だけを決める。

| 種類 | 置き場 | 実行 |
| --- | --- | --- |
| 単体 | `apps/chat/tests/` | `uv run pytest` |
| 結合 | `tests/integration/chat/` | `scripts/run-chat-integration-test.sh` |
| 画面の単体・E2E・スモーク | CFE 8 章 | 同左 |

### 5.1 LLM のスタブ

`tests/integration/llm-stub/` に、`POST /v1/responses` を返す小さな HTTP サーバーを置く。**結合テストと、ブラウザのスモーク(CFE 8.3)の両方で使う**ので、`tests/integration/chat/` の外に置く。

- Python の標準ライブラリだけで書き、compose のテスト用の上書きで、公式の Python イメージにマウントして起動する。
- 応答の筋書き(検索 → 本文 → 回答、0 件、無応答、途中切断、途中のエラー、終わらない応答など)は、要求に含まれる質問の中の目印で選ぶ。前の要求によらず決まるので、テストの順序に依存しない。
- 受け取った要求の本文と、切断を検知した時刻を記録し、テストが読み出せるようにする。中止の確認(CHAT-V-2)と、送った `input` の確認に使う。
- `127.0.0.1:8005` に publish する(テストだけ。8005 はリポジトリで使われていない。事実。2026-12-25 の grep)。

### 5.2 結合テスト

- `tests/integration/chat/` は、`tests/integration/mcp/` と同じく独立した uv のプロジェクトにし、`pyproject.toml`(`package = false`、`requires-python` は `>=3.12,<3.14`)と **`uv.lock` をコミットする**。CI の `it` が `tests/integration/<コンポーネント>/uv.lock` をキャッシュの鍵に使うため(事実。`.github/workflows/ci.yml`)。依存は `httpx2`・`pytest`、開発用に `ruff`。`loreley_chat` は import しない。
- `compose.test.yaml`・`README.md` も同じ構成で置く。`llm-stub/` は標準ライブラリだけなので、`pyproject.toml` も `uv.lock` も持たない。
- 起動するのは `opensearch`・`opensearch-init`・`api`・`mcp`・`chat`・`web`・`llm-stub`。文書は、`tests/integration/mcp/` と同じく、テストが OpenSearch に直接書く。
- 呼び出しは `web`(`127.0.0.1:8090`)を経由する。Nginx の設定も同時に確かめるため。
- `chat` は、テスト用の上書きで有効にし、接続先をスタブに、API キーを架空の値にする。無効のときと、送り先が変わったとき(CAA 9 章)の確認は、値を変えて `chat` を作り直して行う。
- スクリプトで `MCP_ALLOWED_HOSTS=""` を `export` し、compose の既定の `mcp:8003` を使う(MA 7.3)。開発者の `.env` の値で、`chat` から `mcp` への接続が 421 になるのを防ぎ、compose の既定で動くことも確かめるため。
- `mcp` の回数の制限(毎秒 2 回、連続 10 回)に当たらないよう、制限そのものの試験以外では、テストの間に待ちを入れる。
- **`scripts/lib/it-common.sh` で、`CHAT_ENABLED=false` と `CHAT_LLM_*` の空の値を固定する**(既存の `INDEXER_LLM_*` と同じ。513〜519 行)。ほかの結合テストとスモークを含め、開発者の `.env` の実キーがコンテナに渡らないようにするため。Chat を使うテストだけが、上書きファイルでスタブの値を入れる。

## 6. CI(確定(G2)。CHAT-P-93)

変更検知の正本は `.github/scripts/ci_changes.py`。

| 変更箇所 | 内容 |
| --- | --- |
| `COMPONENTS`・`_COMPONENT_GROUP`、`ci_result.py` の `COMPONENTS` | `chat` を足す。`python (chat)`・`it (chat)` が増え、全コンポーネントを対象にする規則(`apps/indexer/`・`deploy/compose/`・`scripts/lib/`・`infra/opensearch/`)にも自動で入る |
| `apps/chat/.*`(新規) | `python (chat)`・`it (chat)`・`admin-real-backend`(スモーク。CFE 8.3) |
| `tests/integration/llm-stub/.*`(新規) | `it (chat)`・`admin-real-backend` |
| `apps/mcp/.*` | `it (chat)` と `admin-real-backend` を足す。前者は Tool の契約と Host の許可のずれを見つけるため、後者はスモークが `mcp` も起動するようになるため(「スモークは、つなぐどのコンポーネントの変更でも実行する」という今の規則に合わせる) |
| `apps/api/.*` | `it (chat)` を足す |
| `apps/web/.*` | `it (chat)` を足す。Nginx の中継を確かめるため |
| `ci_changes.py` のコメント | 事実と合わなくなる 2 か所を直す。スモークがつなぐ経路の説明(「web → api → crawler / indexer → OpenSearch」)に、web → chat → mcp → api を足す。`apps/mcp/` の規則の「実バックエンドのスモークには影響しない」を削り、OpenAPI と E2E だけに影響しないと書く |
| 同時に直すもの | `test_ci_changes.py`・`test_ci_result.py`、ルート `README.md` の「CI」の表と、コンポーネントの数の記述 |

- 必須チェック `ci-result` と、集約するジョブの一覧(`EXPECTED_JOBS`)は変えない。
- `COMPONENTS` に足さない限り `chat` 自身のテストは動かないので、`apps/chat` を足す最初の変更に含める。
- OpenAPI の書き出しと型の生成には `chat` を足さない(CFE 4.1)。

## 7. 確認状況

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| CHAT-P-90 | `apps/chat` を新設する。パッケージ名 `loreley_chat` | 確定(G2)。コンテナを分けることは確定(G1-1) | 1 |
| CHAT-P-91 | 平らなモジュール構成と依存の規則 | 確定(G2) | 2・3 |
| CHAT-P-92 | LLM のスタブを結合テストとスモークで共有する。結合テストは `web` を経由する。実キーを渡さないよう共通スクリプトで固定する | 確定(G2) | 5 |
| CHAT-P-93 | CI の変更検知 | 確定(G2) | 6 |
