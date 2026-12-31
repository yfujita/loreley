# loreley

## プロジェクト概要

Loreley は、社内ドキュメントを巡回して索引を作り、Web UI や AI エージェントから検索できるようにするサービスです。

現在動くのは、ドキュメントの取り込み、管理画面(Admin View)での運用、検索画面(Search View)での検索、AI エージェントからの検索(MCP Server)、質問に回答する画面(Chat View。既定は無効)です。検索画面と Chat は、組み込みの利用者 `guest` が有効なら、ログインしなくても使えます([ログインなしで使う](#ログインなしで使うguest))。管理画面はログインが、MCP は利用者ごとの API トークンが必要です。検索できるデータソースは利用者(`guest` を含む)ごとに決めます。

## Quick Start

### 事前準備

- Docker と docker compose v2 が必要です。
- Docker に割り当てるメモリは 4GB 以上を推奨します。
- Linux では、`sysctl -w vm.max_map_count=262144` の実行が必要な場合があります。これは OpenSearch の要件です(Mac では不要でした)。
- ホストのポート `8090`・`8003` が空いている必要があります。
- 初回のビルドでは、OpenSearch の日本語解析プラグインを `artifacts.opensearch.org` から取得するので、接続が必要です。

### 起動

まず、検索対象のファイルを置くディレクトリを用意します。Crawler はコンテナ内で uid 10001 のユーザーとしてファイルを読むので、所有者以外(others)にも読み取り権限を付けておきます。

```sh
mkdir -p ~/loreley-docs/sample && chmod -R a+rX ~/loreley-docs
echo "Loreley のサンプル文書" > ~/loreley-docs/sample/hello.md
```

次に、環境変数 `CRAWLER_DOCUMENTS_DIR` に用意したディレクトリを指定して起動します。初回はイメージのビルドがあるので、数分かかります。

```sh
cd deploy/compose
CRAWLER_DOCUMENTS_DIR=$HOME/loreley-docs docker compose up -d --build
```

最後に、`docker compose ps` で状態を確認します。`opensearch`・`indexer`・`crawler`・`api`・`web`・`mcp`・`chat` の 7 つが healthy になれば起動完了です。初期化用の `opensearch-init` は、処理を終えると `Exited (0)` になります。healthy になるまで数分かかることがあります。

```sh
docker compose ps
```

`CRAWLER_DOCUMENTS_DIR` は、再起動するときも同じ値を指定してください。指定しないと、空のディレクトリが取り込みの対象になります。毎回指定したくない場合は、`deploy/compose/.env` に書いておけます。

起動の完了を待つ `up -d --wait` は使いません。compose v2.3.3 では、このコマンドが戻らないことがあるためです。設定を変えるときは、[deploy/compose/README.md](deploy/compose/README.md) を参照してください。

### 使い方

1. ブラウザで <http://127.0.0.1:8090/admin/> を開くと、ログイン画面に移ります。最初の管理者は、ユーザー名 `admin`、パスワード `admin` です(起動前に `deploy/compose/.env` の `LORELEY_INITIAL_ADMIN_PASSWORD` で 12 文字以上の値にしておくこともできます)。
2. 初回は、新しいパスワード(12〜128 文字)への変更が必須です。変更すると管理画面に移ります。
3. 「データソース」から「データソースを登録」を選び、次のように入力して登録します。
   - 識別子(`source_id`): 任意の名前(例: `sample`)
   - 種別: ローカルディレクトリ / ファイル共有(既定のまま)
   - 取得元のパス: `/data/documents/sample`。これはコンテナ内のパスで、ホストの `CRAWLER_DOCUMENTS_DIR` がコンテナ内の `/data/documents` に対応します。
   - 削除の判断: TTL `30`(日)、削除の割合しきい値 `20`(%)、最小件数 `10`(件)
4. データソースの詳細画面で「クロール起動」を実行します。
5. 「ジョブ」でクロールが成功したことを確認し、「文書の確認」で取り込まれた文書を確認します。

クロールが停止や障害で途中で終わったときは、「クロール起動」で「中断したクロールがあれば途中から再開する」を選ぶと続きから実行できます。定期起動や、この指定をしない起動は、中断した状態を破棄して最初から実行します。指定しても、設定や起動オプションが中断したクロールと違うなどの理由で最初からになった起動は、中断した状態を置き換えます。条件と限界は [apps/crawler の README](apps/crawler/README.md#中断したクロールの再開) を参照してください。

### ユーザーと閲覧できるデータソース

利用者は、管理画面の「ユーザー」で登録します(ユーザー名・仮パスワード・ロール・閲覧できるデータソース)。仮パスワードは本人に伝え、本人が初回ログインで変更します。

- **ロール**: `admin` は管理画面も使えます。`user` は検索・Chat・MCP だけです。
- **閲覧できるデータソース**: 「すべて」か、選んだものだけです。**新しい利用者は、選ばなければ何も見えません**。ロールは閲覧範囲を広げないので、管理者の検索も自分の閲覧範囲に従います(最初の `admin` は「すべて」)。

失効の条件、管理者がログインできなくなったときの復旧、バックアップは [deploy/compose/README.md の「認証とユーザー」](deploy/compose/README.md#認証とユーザー) を参照してください。

### ログインなしで使う(guest)

ログインしていない人は、組み込みの利用者 `guest` として、検索と Chat(有効なとき)を使えます。見えるのは `guest` の閲覧範囲の文書だけです。管理画面の「ユーザー」の `guest` で、有効・無効と閲覧範囲を変えます。

> **注意**: 手元(ローカル構成)の新規セットアップでは、`guest` は**有効・すべてのデータソース**です。ログインなしで全部の文書を検索できます。外に公開する前に `LORELEY_PUBLIC_ORIGIN` を必ず設定してください。設定しないまま公開すると、到達できる全員が `guest` の閲覧範囲を読めます。

- 公開構成(`LORELEY_PUBLIC_ORIGIN` を設定)では、公開構成で有効にして保存するまで使えません。その後にローカル構成で `guest` を保存すると、公開の許可は取り消されます。保存していなければ、公開構成に戻した直後から有効になります。
- 認証を導入済みの環境を更新したときは、`guest` は無効で作られます。
- `guest` と Chat の両方を有効にすると、画面を開ける人は誰でも LLM の料金を発生させられます。LLM の提供者側で利用上限を設定してください。
- 利用者の索引を作り直した後は、`guest` の設定を確かめてください。

詳しい条件は [deploy/compose/README.md の「ログインなしの利用(guest)」](deploy/compose/README.md#ログインなしの利用guest) を、管理画面に `guest` が出ないときや「組み込みのゲストではありません」と出るときの対処は [同「組み込みの guest が出ない・使えないとき」](deploy/compose/README.md#組み込みの-guest-が出ない使えないとき) を参照してください。

### Web サイトを取り込む

認証なしでアクセスできる社内の Web サイトも取り込めます(JavaScript の描画は未対応です)。Admin View の「データソースを登録」で種別「Web サイト」を選んで登録します(Admin API でも登録できます)。手順・設定・制約は [apps/crawler/README.md の 11 章](apps/crawler/README.md#11-web-connector) を参照してください。

> **注意**: データソースを登録できる人は、信頼できる人に限ってください。Docker Desktop では、Web のデータソースから `host.docker.internal` を経由して、ホストの `127.0.0.1` にだけ公開したサービス(Loreley 以外の、認証のないサービスなど)にも接続できます。

### 検索画面(Search View)を使う

上の手順で文書を取り込んだあと、ブラウザで <http://127.0.0.1:8090/search/> を開きます(`guest` が無効なら、ログインが必要です。検索できるのは、自分(ログインしていなければ `guest`)の閲覧できるデータソースの文書だけです)。<http://127.0.0.1:8090/> を開いても、検索画面に移ります。

- **検索**: キーワード(100 文字まで)を入力して「検索」を押します。結果は 1 ページに 10 件ずつ表示します。
- **絞り込み**: 「データソースを選ぶ」で対象を選びます(50 件まで)。キーワードを空にして、データソースだけを指定することもできます。
- **原文を開く**: URL を持つ文書は、結果のタイトルを押すと別のタブで開きます。
- **本文を確認する**: 「本文をプレビュー」を押すと、取り込んだ本文を画面内で確認できます。
- **条件の保持**: 検索の条件は URL に残るので、再読み込みやブラウザの「戻る」で同じ条件に戻れます。

検索画面を開発するときは、開発サーバー(`npm run dev:search`)で起動できます。手順は [apps/web/README.md](apps/web/README.md) を参照してください。

### AI エージェントから検索する(MCP)

`docker compose up` で MCP Server(`mcp`)も起動し、`127.0.0.1:8003` で待ち受けます。利用には API トークンが必要です。ログインして <http://127.0.0.1:8090/account/tokens> で発行し(表示されるのは発行直後の 1 回だけです)、Claude Code に次のように登録します。

```sh
claude mcp add --transport http loreley http://127.0.0.1:8003/mcp \
  --header "Authorization: Bearer lrly_…"
```

検索できる範囲は、トークンを発行した利用者の閲覧範囲です。本人がパスワードを変えると、トークンは無効になります。

> **注意**: MCP の URL(`http://127.0.0.1:8003/…`・`http://localhost:8003/…` など)は、ブラウザで開かないでください。Cookie はポートを区別しないので、画面のログインの Cookie が `mcp` に送られます。

登録すると、エージェントが文書の検索、本文の取得、データソースの一覧の取得をできるようになります。文書の中身は信頼できないデータなので、エージェントへの指示を装った文が含まれている可能性があります。使い方と注意は [apps/mcp/README.md](apps/mcp/README.md) を参照してください。

### 社内文書についての質問に回答する(Chat)

Chat は、外部の LLM と MCP Server の Tool を使って、社内文書についての質問に出典つきで回答します。画面(Chat View)は <http://127.0.0.1:8090/chat/> で、有効にすると検索画面にも「チャットで質問」の導線が出ます。画面は Chat API(`chat`。`web` が `/api/chat/v1/` で中継)を使います。OpenAI は `gpt-6-luna` で回答と出典を確認しました(2026-12-26。架空の短い文書 4 件)。

**既定では無効です**。有効にするには、`deploy/compose/.env` に接続先(OpenAI の Responses API に対応したもの。動作を保証するのは OpenAI だけ)、API キー、モデル名を設定します。手順は [deploy/compose/README.md の「Chat」](deploy/compose/README.md#chat) を参照してください。有効にする前に、次を確認してください。

- **機密情報が外部に送られます**。質問、会話、LLM が読んだ文書の内容が接続先に送られます。どの文書が送られるかは LLM の選択で決まります(データソースを絞り込んだ質問では、選んだ範囲の中の文書だけです)。
- **料金がかかります**。制限するのは 1 質問あたりの LLM の呼び出し回数だけで、同時の質問数や総額は制限しません。`guest` が有効なら、ログインしていない人の質問でも料金がかかります。提供者側の利用上限を設定してください。
- **API キーは、`docker inspect` や `docker compose config` の出力にそのまま出ます**。
- ログインするか、`guest` が有効なら使えます。回答に使うのは、質問した利用者(ログインしていなければ `guest`)が閲覧できる文書だけです。`guest` にも、接続先のホスト名とモデル名が見えます。

画面の使い方と制約は次のとおりです。

- **質問する**: 入力欄で Enter を押すと送信し、Shift+Enter で改行します。回答の作成中は「中止」で止められます。中止や失敗になったやり取りは、次の質問に引き継ぎません。
- **会話**: 続けて質問すると、前のやり取りを踏まえて回答します。「新しい会話」で最初に戻ります。会話はどこにも保存しないので、再読み込みしたりページを離れたりすると消えます。長くなって送れなくなったら、新しい会話を始めます。
- **出典**: URL を持つ出典は、タイトルを押すと別のタブで開きます。URL のない出典はパスを示すだけで、開けません。
- **絞り込み**: 「データソースを選ぶ」で、回答に使うデータソースを限定できます(50 件まで)。選ばなければ、すべてのデータソースが対象です。選択を変えられるのは会話を始める前だけで、会話中は「新しい会話で対象を変更」を押します。「新しい会話」を押しても選択は残り、再読み込みすると消えます。絞り込みは調べる対象を狭める機能で、閲覧できる範囲はこの選択にかかわらず利用者の権限で決まります。
- **回答内のリンクと画像**: リンクは押せない文字(文字と URL)にし、画像は読み込まずに代わりの文字だけを出します。
- **できないこと**: 回答の再生成はできません。
- **回答の正しさ**: 回答は誤ることがあります。出典を開いて確かめてください。

### ログ

ログは `deploy/compose` ディレクトリで `docker compose logs <サービス名>` を実行して確認します。コンテナログは自動でローテーションし、既定では **1 コンテナあたり 50 MB × 5 ファイル(約 250 MB)** まで保持して、古いものから消します。

上限は `deploy/compose/.env` の `LOG_MAX_SIZE`・`LOG_MAX_FILE` で変えられます。`docker compose up -d` で反映しますが、このときコンテナが作り直され、それまでのログは消えます。`docker compose down` でもログは消えます。詳しくは [deploy/compose/README.md の「コンテナログの上限」](deploy/compose/README.md#コンテナログの上限) を参照してください。

### 停止

停止のコマンドは、起動と同じ `deploy/compose` ディレクトリで実行します。`down` だけならデータは残り、`-v` を付けるとデータも削除されます。

```sh
cd deploy/compose
docker compose down       # データは残る
docker compose down -v    # データも削除する
```

**日本語の全文検索に対応する前の版から更新するときは、データを作り直す必要があります**。検索インデックスの定義が変わり、既存の索引は自動では変わらないためです。作り直さずに起動すると、キーワード検索がエラーにならず 0 件になります。

```sh
cd deploy/compose
docker compose down -v          # データをすべて削除する
docker compose up -d --build    # 起動し直す(CRAWLER_DOCUMENTS_DIR は起動時と同じ値を指定する)
```

`down -v` は、検索インデックスだけでなく、**データソースの設定・ジョブの履歴・削除の結果・利用者もすべて削除します**。起動後に、`admin` でログインし直して、データソースを登録し直してクロールしてください。コードを以前の版に戻す場合も、同じ手順で作り直してください。開発環境向けの手順です。

上記に当てはまらない場合でも、**以前の版から更新するときは、新しい版を取り込む前に `docker compose down` を実行してください**(`-v` を付けなければ、データは残ります)。compose のネットワークを 2 つに分けたためです。`up` だけで更新すると、古いネットワークと範囲が重なり、起動に失敗します。そのときは、`docker compose down` のあとに起動し直してください。詳しくは [deploy/compose/README.md](deploy/compose/README.md#内部ネットワークと-web-connector) を参照してください。

### 公開範囲

ホストに公開するのは `web`(`127.0.0.1:8090`)と `mcp`(`127.0.0.1:8003`)だけです。認証のない OpenSearch(9200)と Indexer(8000)は、ホストの 9203・8000 を含めて公開しません。

コンテナの間も 2 つのネットワークに分けてあり、`web`・`chat`・`mcp` からは、OpenSearch・Indexer・Crawler に接続できません。分け方と残るリスクは [deploy/compose/README.md の「内部ネットワークと Web Connector」](deploy/compose/README.md#内部ネットワークと-web-connector) を参照してください。

> **注意**: `LORELEY_PUBLIC_ORIGIN` を設定せずにホストの外に公開すると、`guest` が有効な間は、到達できる全員がログインなしで `guest` の閲覧範囲を読めます。
>
> 認証があるだけでは、ホストの外に公開してよいことにはなりません。公開するには、同じホストの TLS 終端プロキシ、`LORELEY_PUBLIC_ORIGIN` と `LORELEY_INITIAL_ADMIN_PASSWORD` の設定などの条件をすべて満たす必要があります([deploy/compose/README.md の「外部に公開するときの条件」](deploy/compose/README.md#外部に公開するときの条件))。

## サービス構成

Loreley は次の 7 つのサービスで構成されています。

| サービス | 役割 | ホストへの公開 | 詳細 |
| --- | --- | --- | --- |
| `crawler` | 社内ドキュメントを巡回して原本を取得する。ジョブとロックも管理する | なし | [apps/crawler](apps/crawler/README.md) |
| `indexer` | 抽出と正規化を行い、検索インデックスに登録する。削除の判断と実行も担う | なし | [apps/indexer](apps/indexer/README.md) |
| `api` | Auth API(ログインと API トークン)・Admin API(管理画面向け)・Search API(検索向け)。認証と認可を行う | なし(`web` が中継する) | [apps/api](apps/api/README.md) |
| `web` | Search View(検索画面)・Chat View(質問の画面)・Admin View(管理画面)・ログインの画面を配信し、`api`・`chat` へのリクエストを中継する | `127.0.0.1:8090` | [apps/web](apps/web/README.md) |
| `mcp` | AI エージェント向けの MCP Server。Search API を呼ぶ読み取り専用の窓口 | `127.0.0.1:8003` | [apps/mcp](apps/mcp/README.md) |
| `chat` | 質問に、外部の LLM と MCP Server の Tool を使って回答する Chat API。既定は無効。会話も文書も保存しない | なし(`web` が中継する) | [apps/chat](apps/chat/README.md) |
| `opensearch` | 検索インデックスと、設定・ジョブ・利用者などの保存先(日本語解析のプラグインを加えた独自イメージ) | なし | [deploy/compose](deploy/compose/README.md) |

`crawler` と `indexer` は、メッセージブローカーを使わず、HTTP で直接通信します。設計書は [docs/v0.x/](docs/v0.x/) にあります。

## 開発ワークフロー(agent-dev-workflow)

このリポジトリの開発には、Claude Code 向けのタスクワークフロー [agent-dev-workflow](https://github.com/yfujita/agent-dev-workflow) を使います。サブエージェント、タスクの進め方、監査ログの Hook、タスク管理スクリプトなどは、そこから導入したものです。

導入したファイルはこのリポジトリにコミットしてあるので、clone すればそのまま使えます。インストールの操作は要りません。前提は macOS か Linux、Bash、Python 3.10 以上、Claude Code です。タスクは `scripts/new-task.sh <タスク名>` で作ります。

### ファイルの分担

- agent-dev-workflow が管理するファイルの一覧は `.agent-dev-workflow.lock.json` にあります。これらはこのリポジトリで直接編集しないでください(編集すると更新が競合で止まります)。共通の改善は agent-dev-workflow 側で行います。
- Loreley 固有の情報は `CLAUDE_PROJECT.md` と、固有のルール(`.claude/rules/e2e-testing.md`)に書きます。
- `.claude/settings.json` の `env` で、監査ログにプロンプト本文を保存する設定(`AGENT_DEV_WORKFLOW_LOG_PROMPTS=1`)を有効にしています。監査ログは Git の管理対象外です。

### インストールと更新

agent-dev-workflow を clone し、このリポジトリのルートで実行します。更新する前に、作業ツリーに未コミットの変更がないことを確かめてください。

```sh
git clone https://github.com/yfujita/agent-dev-workflow.git /path/to/agent-dev-workflow

# 更新(導入済みのこのリポジトリはこちら)
/path/to/agent-dev-workflow/update.sh --dry-run
/path/to/agent-dev-workflow/update.sh

# 新規インストール(未導入のプロジェクト向け)
/path/to/agent-dev-workflow/install.sh --dry-run
/path/to/agent-dev-workflow/install.sh
```

clone 済みの場合は、先に `git -C /path/to/agent-dev-workflow pull` で最新にします。更新後は差分を確認して PR を出し、Claude Code を起動し直します。詳しくは agent-dev-workflow の README を参照してください。

## CI

CI は GitHub Actions で動きます。ワークフローは `.github/workflows/ci.yml` にあり、テストと品質検査を自動で実行します。どの変更でどのテストを実行するかの判定と、結果の集約は、`.github/scripts/` にある Python スクリプトが行います。これらのスクリプトは標準ライブラリだけを使っています。

CI があっても、ローカルでの検証は省略しません。変更に対応する検証(各コンポーネントの README に書かれたコマンド)は、これまでどおりローカルでも実行してください。

### CI が動くタイミング

CI は次の 4 つのトリガーで動きます。PR と `main` への push では、変更箇所に応じて必要なテストだけを選んで実行します。定期実行と手動実行では、すべてのテスト(全件)を実行します。

| トリガー | 実行範囲 |
| --- | --- |
| `pull_request`(ブランチの絞り込みなし) | 変更箇所から選んで実行する |
| `push`(`main` のみ) | 変更箇所から選んで実行する(比較の基準は push 前のコミット) |
| `schedule`(毎日 2:15 JST。cron は `15 17 * * *`) | 全件 |
| `workflow_dispatch`(手動) | 全件 |

`pull_request` では、PR の base ブランチ(通常は `main`)との差分で、実行するテストを判定します。PR が `.github/**` の変更を含んでいる間は、その後の push が `.md` の変更だけでも、全件を実行します。差分が空の PR では、テストを実行しません。このとき動くのは `changes` と `ci-result` の 2 つのジョブだけで、`ci-result` は成功します。

判定は `changes` ジョブが `ci_changes.py` を使って行います。判定に失敗したとき(git のコマンドが失敗した、比較の基準を取得できない、未対応のイベントだった、など)も、全件を実行します。どう判定したかは、`ci-result` の Step Summary の「変更検知の判定理由」で確認できます。

トリガーには `paths` フィルタを付けていません。付けると、ドキュメントだけを変えた PR では CI が動かず、必須チェックが報告されないので、PR をマージできなくなるためです。

Runner は `ubuntu-24.04` です。uv は 0.13.7 で、`apps/*/Dockerfile` の `UV_VERSION` と同じ版です。Node は `apps/web/.nvmrc` に書かれた版を使います。

### 依存関係の表(どの変更で何を実行するか)

> **この表の正本は `.github/scripts/ci_changes.py` の `RULES` です**。表を変えるときは、`RULES` とこの表の両方を更新してください。単体テストは `ci_changes.py` の挙動を確かめますが、この表の内容までは確かめません。

判定はファイルごとに行います。変更された各ファイルに、下の表の規則を**上から順に**当てはめ、最初に当てはまった規則だけを使います(first-match)。そして、変更されたすべてのファイルの結果を**合わせたもの(和集合)**を実行します。

| 優先 | 変更ファイル | 実行するもの |
| --- | --- | --- |
| 1 | `.github/**` | 全件(`ci-scripts` を含む) |
| 2 | `apps/web/**/*.md` | `web` だけ。`apps/web` の Prettier は `.md` も検査するためです。E2E・IT・`admin-real-backend` は実行しません |
| 3 | `apps/indexer/**` | `python (indexer)`、`it` の 5 種すべて、`admin-real-backend` |
| 3 | `apps/crawler/**` | `python (crawler)`、`it (crawler)`、`it (api)`、`admin-real-backend` |
| 3 | `apps/api/**` | `python (api)`、`openapi`、`it (api)`、`it (mcp)`・`it (chat)`(Search API との契約のずれを見つけるため)、`admin-real-backend` |
| 3 | `apps/mcp/**` | `python (mcp)`、`it (mcp)`、`it (chat)`(Tool の契約と許可する Host のずれを見つけるため)、`admin-real-backend` |
| 3 | `apps/chat/**` | `python (chat)`、`it (chat)`、`admin-real-backend` |
| 3 | `tests/integration/llm-stub/**` | `it (chat)`、`admin-real-backend` |
| 3 | `apps/web/tests/real-backend/**`(優先 2 に当たるものを除く。次の行より先に判定する) | `web`、`admin-real-backend`。モック E2E・`openapi`・IT は実行しません |
| 3 | `apps/web/**`(優先 2 と上の行に当たるものを除く) | `web`、`openapi`、`e2e`(全件を 4 シャードで実行)と `e2e-report`、`it (api)`・`it (chat)`(Nginx の中継を確かめるため)、`admin-real-backend` |
| 3 | `tests/integration/<x>/**`(`samples/*.md` などのデータを含む) | `it (<x>)` |
| 3 | `tests/integration/admin-real-backend/**` | `admin-real-backend` |
| 3 | `deploy/compose/**` | `it` の 5 種すべて、`admin-real-backend`、`ci-scripts`(`test_compose.py` が本番用の compose を読むため) |
| 3 | `scripts/run-<x>-integration-test.sh` | `it (<x>)` |
| 3 | `scripts/run-admin-real-backend-test.sh` | `admin-real-backend` |
| 3 | `scripts/lib/**` | `it` の 5 種すべて、`admin-real-backend`(スモークのスクリプトも `scripts/lib/it-common.sh` を使うため) |
| 3 | `infra/opensearch/**` | `python (crawler・api)`(単体テストがスキーマを読むため)、`it` の 5 種すべて、`admin-real-backend` |
| 4 | `docs/**`、`agent_tasks/**`、`.claude/**`、リポジトリ直下の `*.md`、`scripts/new-task.sh`、`scripts/archive_task.sh`、`.agent-dev-workflow.lock.json` | テストは実行しない。動くのは `changes` と `ci-result` だけで、`ci-result` は成功する |
| 5 | 上のどれにも当てはまらないファイル(例: リポジトリ直下の `.gitignore` や `LICENSE` など `*.md` 以外のファイル、新しく作ったディレクトリ) | 全件。影響範囲を限定できないためです |

- `<x>` は `indexer`・`crawler`・`api`・`mcp`・`chat` のいずれかを表します。
- `apps/<x>/README.md` のように、コンポーネントの下にある `.md` ファイルも優先 3 に当たり、そのコンポーネントのテストを実行します。拡張子による除外はしていません。これは安全側に倒した仕様です。
- ファイルをリネームした場合は、変更前と変更後の両方のパスを判定の対象にします。
- 変更ファイルが 0 件の場合(空コミットなど)は、何も実行しません。一方、差分を取得できなかった場合は、0 件とは扱わず、判定の失敗として全件を実行します。

例えば、`docs/` と `apps/crawler/` を同時に変えた場合は、`docs/` ではテストが選ばれないので、crawler の分だけが実行されます。`apps/web/README.md` と `apps/web/src/` を同時に変えた場合は、`apps/web/src/` の分(E2E、api の IT、`admin-real-backend` を含む)も実行されます。

### ジョブ

「実行する条件」の列にある「表の〜」は、前の節の依存関係の表でそのジョブが選ばれた場合を指します。

| ジョブ | 実行する条件 | 内容 | timeout(分) |
| --- | --- | --- | --- |
| `changes` | 常に | 全履歴を取得し、`ci_changes.py` で実行するジョブを決める | 5 |
| `ci-scripts` | 表の `ci-scripts` | `python3 -m unittest discover -s .github/scripts` | 5 |
| `python (<x>)` | 表の `python (<x>)` | `uv sync --locked`、`ruff check`、`ruff format --check`、`pytest -rs`。crawler では `LORELEY_REQUIRE_LINUX_NAMES=1` を付けて、Linux 専用のテストが skip ではなく失敗になるようにする | 15 |
| `web` | 表の `web` | `npm ci`、`lint`、`format:check`、`build`(`typecheck` を含む)、`test` | 20 |
| `openapi` | 表の `openapi` | `apps/api` と `apps/web` の依存をインストールし、`npm run gen:api:check` を実行する(Admin と Search の OpenAPI・生成コードが、API の現在の実装から再生成した結果と一致するかを検査する) | 15 |
| `e2e (shard <i>)` | 表の `e2e` | Playwright を `--shard=<i>/4` で実行する。結果の blob を `blob-report-shard-<i>` として保存する(キャンセルされた場合を除き、成否にかかわらず保存する) | 30 |
| `e2e-report` | `e2e` が必要なとき(`e2e` の成否によらない) | 全シャードの blob を結合して HTML と JSON を作り、件数(成功・失敗・flaky・skipped)と、欠けているシャードを集計する | 10 |
| `it (<x>)` | 表の `it (<x>)` | `sudo sysctl -w vm.max_map_count=262144` を実行してから、`scripts/run-<x>-integration-test.sh` を実行する | 45 |
| `admin-real-backend` | 表の `admin-real-backend` | 実バックエンドに接続した Admin View・Chat View のスモークテスト(15 件)。`sysctl`、`apps/web` の `npm ci`、Playwright(Chromium)の準備(`e2e` と同じ手順)をしてから、`scripts/run-admin-real-backend-test.sh` を実行する。成果物 `admin-real-backend-logs` を成否にかかわらず保存する | 45 |
| `ci-result` | 常に(`always()`) | 上のすべてのジョブの結果を集約して、合否を判定する(品質ゲート。次の節で説明します) | 5 |

- Python のジョブと IT のジョブは、コンポーネントごとに並列に実行します。E2E は、ファイル単位ではなく、テスト数を基準に全件を 4 つのシャードに分けて、並列に実行します。
- コンポーネントやシャードの 1 つが失敗しても、残りは最後まで実行します(`fail-fast: false`)。
- `concurrency` の設定により、同じ PR の古い実行だけをキャンセルします。`main` への push、定期実行、手動実行は、実行ごとに独立していてキャンセルされません。夜間の全件実行が別の実行に置き換えられて失われないようにするためです。
- ワークフローの権限は、全体で `contents: read` だけです。

### 品質ゲート(`ci-result`)

**必須チェックは `ci-result` ただ 1 つです**。各ジョブを個別に必須チェックにせず、集約ジョブ 1 つだけを必須にしているのには、2 つの理由があります。

1 つ目の理由は、条件によって skipped になったジョブを、GitHub の必須チェックは合格(Success)として扱うことです。そのため、個々のジョブを必須にしても、「本当は必要なのにスキップされた」状態を検出できません。2 つ目の理由は、matrix のジョブの名前が動的に決まることです。そこで、各ジョブの結果と「そのジョブが必要だったかどうか」を突き合わせる `ci-result` だけを必須にしています。

**ジョブ名 `ci-result` を変えると、Ruleset の必須チェックが報告されなくなり、すべての PR がマージできなくなります**。名前を変えるときは、Ruleset も同時に直してください。

`ci-result`(`ci_result.py`)は、次のいずれかに当てはまると失敗します。

- `changes` が成功していない。
- いずれかのジョブが `failure` または `cancelled` になっている。
- 必要なジョブが `success` 以外(`skipped` を含む)になっている。不要なジョブが `skipped` なのは問題ありません。
- 入力が不正である(ジョブが足りない、出力の値が想定外である、など)。成功したと確認できないものは、成功として扱いません。

E2E が必要なときは、`e2e` と `e2e-report` の両方が必須になります。`e2e-report` が skipped のまま通ってしまうと、失敗の集計を経ずに成功になってしまうためです。

`e2e-report` 自体は、次の場合に失敗します。

- blob の数がシャード数(4)に満たない。つまり、欠けたシャードの結果を集計できていない。
- 結合した結果の JSON を読めない。
- **実行されたテストが 0 件である**。この場合は何も確かめていないことになるためです。

なお、テストそのものの失敗は、`e2e` ジョブの失敗として `ci-result` に伝わります。

`ci-result` の Step Summary には、各ジョブの結果、そのジョブが必要だったかどうか、flaky の件数が表示されます。

### E2E の不安定さへの対処

CI で実行するとき(環境変数 `CI` があるとき)だけ、`playwright.config.ts` は `retries: 2` と blob reporter を使います。ローカルでは失敗を隠さないように、リトライなしで `list` reporter のままにしています。

リトライして成功したテストは flaky として集計し、その件数を `e2e-report` と `ci-result` の Step Summary に表示します。flaky があるだけでは CI は失敗しません。件数は Step Summary に出るだけで、通知もしません。

`admin-real-backend`(実バックエンドのスモーク)も、CI でだけ `retries: 2` です。ただし、その flaky の件数は Step Summary には集計しません。ジョブのログ(Playwright の `list` の出力)か、成果物の HTML レポートで確かめてください。

flaky なテストの修正は、CI を導入した作業(PR #63)の範囲外としました。見つけたら別の Issue にしてください。

### 失敗したときの調査

最初に、失敗したジョブのログを確認します。ログは Actions 画面で見るか、`gh run view <run-id> --log-failed` で取得できます。どのジョブが失敗の原因かは、`ci-result` の Step Summary で分かります。

次に、成果物をダウンロードします。成果物の保存期間は 14 日です。`gh run download` は、`-D` を付けないとカレントディレクトリに直接展開するので、`-D` で出力先を指定してください(`blob-report-shard-<i>`、`it-<x>-logs`、`admin-real-backend-logs` も同様です)。

```sh
gh run download <run-id> -n playwright-report -D /tmp/playwright-report
gh run download <run-id> -n it-api-logs -D /tmp/it-api-logs
```

保存される成果物は次の 4 種類です。

| 成果物 | 中身 | 保存されるとき |
| --- | --- | --- |
| `blob-report-shard-<i>`(i=1〜4) | E2E のシャードごとの blob | `e2e` が必要なときは常に(キャンセルされた場合を除く) |
| `playwright-report` | 結合した HTML レポート(Trace を含む) | E2E に失敗または flaky があるとき。または `e2e-report` が失敗したとき(blob が欠けている、結合結果の JSON を読めない、実行されたテストが 0 件)。ただし、blob が 1 つもないときは HTML を作れないので、保存されない |
| `it-<x>-logs` | IT の出力(`it-<x>.log`)と `tests/integration/<x>/results/` | IT が失敗したとき、またはキャンセルされたとき |
| `admin-real-backend-logs` | スクリプトの出力(`admin-real-backend.log`。失敗したときは compose の診断情報を含む)、失敗した試行の trace(`apps/web/test-results/real-backend/`。リトライで成功したときも残る)、HTML レポート(`apps/web/playwright-report/real-backend/`)、Playwright の出力ログ(`tests/integration/admin-real-backend/results/`) | `admin-real-backend` が動いたときは常に(成否・キャンセルによらない) |

`it-<x>.log` には、IT が失敗したときの診断情報として、`compose ps -a` の出力と、各サービスのログの末尾 100 行が入ります。これらは後始末(`down -v`)の前に出力されます。ただし、タイムアウトで強制終了された場合は、この診断情報が入らないことがあります。`admin-real-backend.log` も同じです。

Trace を見るには、ダウンロードした `playwright-report` を `apps/web` から開きます(`cd apps/web && npx playwright show-report /tmp/playwright-report`)。HTML のテスト詳細から Trace を開けます。Trace のファイル(`data/` 内の zip)を直接開くときは、`npx playwright show-trace <trace.zip>` を使います。
`admin-real-backend-logs` の HTML レポートも、展開した中の `apps/web/playwright-report/real-backend/` を同じように `show-report` で開きます(trace は `apps/web/test-results/real-backend/` にあります)。複数のパスをアップロードした成果物は、それらの共通の親(リポジトリのルート)からの階層で保存されるためです。

CI と同じ検査は、ローカルでも再現できます。コマンドの詳細は、それぞれの README を参照してください。

| CI のジョブ | ローカルでの再現方法 |
| --- | --- |
| `python (<x>)` | `apps/<x>` で `uv sync --locked` を実行してから、`uv run ruff check`、`uv run ruff format --check`、`uv run pytest -rs` を実行する([indexer](apps/indexer/README.md)・[crawler](apps/crawler/README.md)・[api](apps/api/README.md)・[mcp](apps/mcp/README.md)・[chat](apps/chat/README.md))。crawler の Linux 専用テストを `LORELEY_REQUIRE_LINUX_NAMES=1` 付きで実行する手順は、[crawler の README](apps/crawler/README.md) にある |
| `web`・`openapi` | `apps/web` で `npm run lint`・`format:check`・`build`・`test`・`gen:api:check` を実行する([web の README](apps/web/README.md) の「品質ゲートの実行順」) |
| `e2e` | `apps/web` で `npx playwright test <範囲>` を実行する([web の README](apps/web/README.md) の「E2E の実行範囲」)。CI と同じリトライと blob にするときは `CI=1` を付ける(blob は `apps/web/blob-report/` に出力される) |
| `it (<x>)` | `scripts/run-<x>-integration-test.sh` を実行する([indexer](tests/integration/indexer/README.md)・[crawler](tests/integration/crawler/README.md)・[api](tests/integration/api/README.md)・[mcp](tests/integration/mcp/README.md)・[chat](tests/integration/chat/README.md))。5 種は排他なので、同時には実行できない |
| `admin-real-backend` | リポジトリのルートで `scripts/run-admin-real-backend-test.sh` を実行する([web の README](apps/web/README.md#実バックエンドのスモークテスト) の「実バックエンドのスモークテスト」)。`it` の 5 種とは排他なので、同時には実行できない |
| `ci-scripts` | `python3 -m unittest discover -s .github/scripts` を実行する |

### シャード数を変えるとき

E2E のシャード数は、`ci.yml` の次の **2 か所**に書かれています。変えるときは、両方を同じ値にしてください。

1. `e2e` ジョブの `matrix.shard`(例: `[1, 2, 3, 4]`)。`--shard` の分母はこの配列の要素数(`strategy.job-total`)から取るので、分母を別に直す必要はありません。
2. `e2e-report` ジョブの環境変数 `E2E_EXPECTED_SHARDS`。blob が欠けていないかの検知に使います。

2 か所の値が食い違うと、`.github/scripts/test_ci_workflow.py` が失敗します。この失敗は `ci-scripts` ジョブで検出されます。

### 全件実行の所要時間

#### ローカルでの計測

過去にローカルで直列に実行したときの計測値です。比較用の目安にしてください。

- E2E の全件: 約 18 分。`agent_tasks/20261204_improve_e2e/0008-p7b-full-e2e-runs.md`(アーカイブ後は `agent_tasks/_archive/` の下)にある全件実行で、17.9〜18.5 分でした。
- api の IT: 約 9 分(スクリプト全体)。テストが 23 件の時点で、レビュー対応後は 7.8〜9.0 分(466〜542 秒)でした。41 件の時点では、pytest だけで 467 秒という記録があります(`docs/v0.x/test-results/admin-api-integration.md`)。

ローカルと GitHub の Runner は環境が違います。そのため、ローカルと CI の時間の差が、すべて並列化の効果というわけではありません。

#### CI での実測値

2026-12-04 に、PR #63 で全件を実行したとき(run 47287816206)の実測値です。環境によるばらつきがあるので、目安として見てください。壁時計の時間は、run の開始から終了までを測っています。

| 指標 | 値 |
| --- | --- |
| 全件実行の全体(壁時計) | 8 分 04 秒 |
| 各ジョブの実行時間の合計 | 33 分 05 秒(各ジョブの開始から終了まで。セットアップを含む) |
| E2E の各シャード(1〜4) | 3 分 12 秒 / 4 分 08 秒 / 4 分 04 秒 / 4 分 08 秒(ジョブ全体の時間。Playwright の実行自体は 2.5〜3.4 分) |
| IT(indexer・crawler・api) | 1 分 22 秒 / 1 分 43 秒 / 7 分 47 秒 |

同じ日(2026-12-04)に、全件実行をさらに 2 回計測しました。

- `main` への push(run 47348516208): 壁時計 8 分 23 秒、ジョブの合計 34 分 29 秒
- 手動実行(run 47352520657): 壁時計 8 分 37 秒、ジョブの合計 35 分 36 秒

この 2 回では、E2E の最も長いシャードが 5 分 11〜12 秒、api の IT が 7 分 59 秒〜8 分 04 秒でした。3 回の壁時計は、8 分 04 秒〜8 分 37 秒の範囲に収まっています。

2026-12-08 に、`admin-real-backend` ジョブを追加した PR #105 で全件を実行しました(run 47968888451)。`admin-real-backend` はジョブ全体で 2 分 45 秒(Playwright の実行自体は 23.3 秒、8 件ともリトライなし)で、他のジョブと並列に動くため、全体の時間は api の IT(8 分 15 秒)で決まったままでした。壁時計は 8 分 32 秒です。

#### シャード数を 4 にしている理由

全体の時間は、最も長いジョブである api の IT(3 回で 7 分 47 秒〜8 分 04 秒)で決まっています。E2E の最も長いシャードは、3 回で 4 分 08 秒〜5 分 12 秒で、api の IT より短く、全体の時間を決めていません。シャード間の時間の差は、3 回で 56〜100 秒でした。

api の IT を短縮できるまでは、E2E のシャードを増やしても全体の時間は短くならないので、シャード数は 4 のままにしています。

### Ruleset の設定(ユーザーが手動で行う)

`main` を保護する Ruleset は、ユーザーが手動で設定します。エージェントは設定しません。

GitHub の Settings → Rules → Rulesets で、`main` を対象とするブランチの Ruleset を作り、有効(Active)にして、次の項目を設定します。

1. **Require status checks to pass**: 必須チェックに `ci-result` を追加し、チェックの提供元(source)を **GitHub Actions** に限定します。限定するのは、別のアプリが同じ名前のチェックを報告して、ゲートを通過できてしまうのを防ぐためです。
   - そのチェックが一度も実行されていないと、候補の検索に出てこないことがあります。その場合は、先に PR で CI を 1 回実行するか、名前 `ci-result` を直接入力してください。
   - 「Require branches to be up to date before merging」を有効にするかは任意で、ユーザーが決めます。有効にすると、base ブランチが進むたびに CI の再実行が必要になります。
2. **Require a pull request before merging**: `main` への直接 push を禁止し、PR を必須にします。
3. **Bypass list**: 原則として空にします。ここに入れた対象(ロール・チームなど)には、直接 push の禁止が効かなくなります。
   - 入れる場合は、バイパスのモード(Always allow と For pull requests only がある)を選べます。直接 push の禁止を保つなら、For pull requests only を選んでください。
   - 緊急時は、バイパスを使わず、必須チェックを外す手順を使います(「緊急時の無効化とロールバック」の節を参照)。
4. **`.github/**` を変更する PR のレビュー必須化**(推奨。ただし、所有者が複数いる場合だけ): `CODEOWNERS` に `.github/` の所有者を書き、Ruleset の「Require a pull request before merging」の中にある「Require review from Code Owners」を有効にします。
   - CI は `pull_request` イベントで動くので、PR 自身が `ci.yml` や `ci_result.py` を書き換えると、`ci-result` を無条件に成功させることができます。そのような PR がレビューなしでマージできると、品質ゲートが形だけになってしまいます。これが、レビューの必須化を推奨する理由です。
   - ただし、GitHub では PR の作成者が自分の PR を承認できません。コードオーナーがユーザー 1 人だけだと、`.github/` を変更する PR を承認できず、マージできなくなります。バイパスすれば回避できますが、それではゲートが形だけになります。そのため、1 人で運用するときは、この項目を設定しないか、自分を Bypass list に For pull requests only で入れてください。
   - **`CODEOWNERS` ファイルは、CI を導入した作業(PR #63)では追加していません**。導入は任意の運用で、導入するかどうかはユーザーが決めます。

2026-12-04 に確認した現在の設定は次のとおりです。

- Ruleset `protect_main`(Active、Bypass なし)
- 必須チェック `ci-result`(提供元は GitHub Actions)。base との同期(strict)は有効
- PR 必須(必要な承認数は 0。1 人で運用しているため)
- ブランチの削除禁止、force push 禁止

設定した後は、次のコマンドで内容を確認できます。いずれも読み取りだけのコマンドです。

```sh
gh api repos/{owner}/{repo}/rulesets        # 一覧。enforcement が active であること
gh api repos/{owner}/{repo}/rulesets/<id>   # 詳細。ルールの内容
gh api repos/{owner}/{repo}/rules/branches/main   # main に実際に効いているルール
```

詳細の出力で、`ci-result` が必須チェックとして入っていること(提供元の `integration_id` を含む)と、PR を必須にするルールがあることを確かめてください。

### `ci-result` が報告されず、PR がマージできなくなるとき

必須チェックが報告されない PR は、マージできません。これは次の場合に起きます。

- **最後(HEAD)のコミットのメッセージに、CI をスキップする指定が含まれている場合**。スキップのキーワードは `[skip ci]`・`[ci skip]`・`[no ci]`・`[skip actions]`・`[actions skip]` と、トレーラーの `skip-checks: true` です。これらは `push` と `pull_request` のイベントで有効で、PR では HEAD のコミットのメッセージが見られます。対処するには、コミットメッセージを直して push し直してください。この挙動は GitHub のドキュメントに基づくもので、実際の Runner では確認していません。また、squash マージのメッセージにこれらのキーワードが混ざると、`main` への push での実行もスキップされます。
- **PR に `main` とのコンフリクトがある場合**。`pull_request` の実行は merge ref を使うので、コンフリクトがあると CI が実行されません。コンフリクトを解消して push してください。

将来 merge queue を有効にする場合は、`ci.yml` に `merge_group` トリガーを追加する必要があります(現在はありません)。なお、現状の `ci_changes.py` は `merge_group` を未対応のイベントとして扱い、全件を実行します。トリガーを確かめる単体テスト(`test_ci_workflow.py`)も合わせて更新してください。

### 定期実行

#### 失敗の通知

定期実行が失敗したときの通知(メール・Web)は、`ci.yml` の cron の行を**最後に変更したユーザー**に届きます。これは GitHub の仕様です。cron を変えたら、そのユーザーの通知設定(Settings → Notifications → Actions)を確認してください。

Slack などへの外部通知は導入していません。通知に頼らず、週に 1 回程度、`gh run list --workflow ci.yml --event schedule --limit 7` で結果を確認する運用にしています。

なお、定期実行が動き始めるのは、ワークフローがデフォルトブランチ(`main`)にマージされてからです。

#### 失敗したときの対応

1. `gh run list --workflow ci.yml --event schedule` で失敗した実行を探し、`gh run view <run-id> --log-failed` で原因を調べます。調べ方は「失敗したときの調査」の節と同じです。
2. 原因を切り分けます。まず、直近の `main` への push の実行(`gh run list --branch main`)が成功しているかを確認します。次に、`gh run rerun <run-id> --failed` で再実行して、失敗が再現するかを確かめます。再現しなければ、一時的な障害か flaky の可能性が高いです。再現する場合は、`main` の変更、依存関係や Runner イメージの更新、外部サービスの障害を疑います。
3. 原因が `main` にある場合は、修正を PR で出します。

#### 定期実行が無効になったとき

公開リポジトリでは、リポジトリに 60 日間更新がないと、定期実行が自動で無効になります。Actions 画面の CI ワークフローから再び有効にするか、`gh workflow enable ci.yml` を実行してください。

### 緊急時の無効化とロールバック

#### 緊急時の無効化

CI の実行を止めるには、`gh workflow disable ci.yml` を実行します。

ただし、CI を無効にすると `ci-result` が報告されないので、必須チェックが待機中(Pending)のまま残り、PR をマージできなくなります。そのため、マージする前に、ユーザーが Ruleset の必須チェック `ci-result`(または Ruleset 全体)を一時的に外す必要があります。この挙動はワークフローの動きからの推論です。実際の挙動は、導入後の実 Runner での検証で確かめる対象です。

復旧するときは、`gh workflow enable ci.yml` で CI を有効に戻し、必須チェックも元に戻します。無効にしている間に作られた PR や更新された PR には `ci-result` の実行がないので、空コミットを push するか、PR を close して reopen して、CI を再実行してください。これも推論で、実 Runner での確認の対象です。

#### ロールバック

CI を導入する前の状態に戻すには、CI の導入コミットを revert します。導入した PR #63 は、squash マージのコミット `eeb5a9e` です。

このコミットには、README・`CLAUDE.md`・`.claude/rules/` の変更も含まれているので、revert するとそれらも元に戻ります。CI 以外の変更を残したいときは、revert ではなく、`ci.yml` と `.github/scripts/` だけを削除する PR を出してください。

revert の PR は `ci.yml` を削除するので、その PR 自身では `ci-result` が報告されません(これも推論で、導入後の検証で確かめる対象です)。そのため、次の順に作業します。

1. ユーザーが、Ruleset の必須チェック `ci-result`(または Ruleset 全体)を一時的に外します。
2. CI の導入 PR を revert する PR を出し、マージします。
3. revert した後は `ci-result` が報告されないので、Ruleset から `ci-result` を削除したままにします。PR の必須化と直接 push の禁止は、残してかまいません。

### 運用上の注意

- リポジトリは公開されているので、ワークフローでは秘密情報を使いません。権限は `contents: read` だけにします。
- `pull_request_target` は使いません。使っていないことは `test_ci_workflow.py` が検査しています。
- Action はすべてコミット SHA で固定し、コメントに版を書いています。更新するかどうかはユーザーが判断します。Dependabot などによる自動更新は導入していません。
- `it` ジョブは OpenSearch を起動するので、Runner で `vm.max_map_count` を引き上げています。ローカルの Linux でも同じ設定が必要です(「事前準備」を参照)。
- `ci.yml` や `.github/scripts/` を変えると、全件が実行されます(依存関係の表の優先 1)。変更した後は、`python3 -m unittest discover -s .github/scripts` が通ることを確認してください。
