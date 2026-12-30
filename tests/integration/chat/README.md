# 結合テスト(Chat API)

compose で起動した実 `web`(Nginx)・実 `chat`・実 `mcp`・実 `api`・実 OpenSearch に対して、ホストの pytest から Chat API を呼ぶ。LLM はスタブ([tests/integration/llm-stub](../llm-stub/server.py))で、外部には通信しない。応答の判定やエラーの分類などの細かい分岐は `apps/chat` の単体テストに任せ、ここではつないだときの動作だけを確かめる。

Crawler・Indexer は起動しない。文書は、テストが OpenSearch に合成データを直接書く。

## 実行方法

リポジトリのルートで実行する。起動・待機・pytest・後始末(`down -v`)まで行う。

```sh
scripts/run-chat-integration-test.sh              # 全件
scripts/run-chat-integration-test.sh -k test_10   # ファイル名の語で絞る
scripts/run-chat-integration-test.sh --keep       # 終了後もスタックを残す
```

- `--keep` 以外の引数は pytest に渡る。絞り込みには `-k` を使う(パスを渡しても絞られない)。
- 出力は `tests/integration/chat/results/` にも残る(gitignore 済み)。
- 環境変数 `LORELEY_IT_WAIT_TIMEOUT_SECS` で、起動を待つ上限(既定 300 秒)を変えられる。
- 終了コードは `scripts/run-chat-integration-test.sh --help` で見られる。

`--keep` で残したスタックには、pytest を直接実行できる。スクリプトを再び使う前に、スタックを消す。

```sh
LORELEY_IT_ALLOW_COMPOSE_CONTROL=1 \
LORELEY_COMPOSE_SUBNET=10.231.48.0/24 LORELEY_COMPOSE_FRONTEND_SUBNET=10.231.50.0/24 \
  uv run --project tests/integration/chat pytest tests/integration/chat -v -rP
docker compose -p loreley-it -f deploy/compose/compose.yaml \
  -f tests/integration/chat/compose.test.yaml down -v --remove-orphans
```

`LORELEY_IT_ALLOW_COMPOSE_CONTROL=1` を付けないと、コンテナを止めたり作り直したりするテストは skip される。2 つのサブネットは、スクリプトが作ったネットワークと同じ値にする(違うと、`chat` の作り直しが失敗する)。

## 前提

- Docker、docker compose v2、uv
- ホストのポート `9203`(OpenSearch)・`8003`(mcp)・`8090`(web)・`8005`(LLM のスタブ)が空いていること。テストの前提なので、スクリプトが固定し、`.env` では変えられない。
- **ほかの結合テスト(indexer・crawler・api・mcp)や `admin-real-backend` とは同時に実行できない**。同じプロジェクト名 `loreley-it` を使うため、排他ロックで拒否する。
- `deploy/compose/.env` で Chat を有効にしていても、テストはスタブの値を使う。

## 確かめること

| ファイル | 内容 |
| --- | --- |
| `test_10_answers.py` | Nginx 越しの逐次配信、出典のある回答、追加質問で前の文書を読み直すこと、0 件 |
| `test_15_source_scope.py` | `source_ids` で選んだデータソースだけが検索・出典の対象になること、未登録の ID で全件に広がらないこと、範囲の外の文書を読もうとしても本文と題名が LLM に届かないこと、不正な `source_ids` の 400 |
| `test_20_failures.py` | `mcp`・`api`・LLM の停止、`mcp` の回数の制限、LLM の無応答の切断・途中切断・途中のエラー、API キーが応答・状態・ログに出ないこと |
| `test_30_cancel.py` | LLM の応答待ち・Tool の実行中・回答の配信中の中止と、直後の質問の成功 |
| `test_40_auth.py` | 利用者の閲覧範囲が回答に効くこと、使えないセッション(と guest が無効なときの未ログイン)の要求が LLM に届かないこと、回答中のログアウト・無効化・閲覧範囲の変更が次の Tool の呼び出しから効くこと |
| `test_45_guest.py` | ログインしていない人(組み込みの guest)の回答と出典、guest の閲覧範囲の外が出ないこと、回答中の guest の無効化、代理トークンが応答・ログ・LLM に出ないこと、`mcp` の回数の枠を共有するときの出方(`[observed]` の行に記録) |
| `test_50_isolation.py` | `chat`・`mcp`・`web` から OpenSearch に、名前でも IP でも接続できないこと(対照として、`api` からは接続できること) |
| `test_55_untrusted_chat.py` | `chat` を偽物(`untrusted_chat.py`)に差し替え、ブラウザの Cookie と `Authorization` が届かないこと、応答のヘッダーでブラウザを操れないこと、届いた代理トークンで Admin API を使えないこと |
| `test_80_availability.py` | 2 MiB を超える要求の 413、モデルを変えた後の 409、無効時と `chat` 停止時に検索が動くこと |

LLM が黙ったままになる場合の期限(300 秒)は、時間がかかるので単体テストで確かめる。

## テストを足すとき

- **LLM の応答の筋書きは、質問の目印 `[stub:名前]` で選ぶ**。一覧はスタブの冒頭にある。
- **スタブの記録は、テストの前の件数より後ろを読む**(`stub_records_since`)。テストは直列に実行する前提。
- **`mcp` の回数の制限(毎秒 2 回・連続 10 回)はプロセス全体で効く**。テストの間は自動で待つが、1 つのテストで続けて何度も質問するときは間隔を考える。
- **guest の状態に依存するテストは、`SyntheticData.set_guest` で毎回指定する**。このスタックの guest の初期状態は有効・全データソース。`cleanup` が元の設定に戻す。
- **合成データは `SyntheticData` で書く**。自分が作った `it-chat-` で始まるデータソースの分だけを消す。
- CI はこのディレクトリの lint を実行しない。変えたら `tests/integration/chat` で `uv run ruff check` と `uv run ruff format --check` を実行する。`llm-stub` は `uv run ruff check ../llm-stub` と `uv run ruff format --check ../llm-stub` で確かめる。
