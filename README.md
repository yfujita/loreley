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

## CI

GitHub Actions(`.github/workflows/ci.yml`)で、テスト・品質検査を自動実行する。変更箇所の判定と結果の集約は `.github/scripts/` の Python スクリプト(標準ライブラリだけ)が行う。ローカルでの変更に対応する検証(各コンポーネントの README のコマンド)は、CI があっても続ける。

### 概要

| トリガー | 実行範囲 |
| --- | --- |
| `pull_request`(ブランチの絞り込みなし) | 変更箇所から選んで実行 |
| `push`(`main` のみ) | 変更箇所から選んで実行(比較基準は push 前のコミット) |
| `schedule`(毎日 2:15 JST。cron `15 17 * * *`) | 全件 |
| `workflow_dispatch`(手動) | 全件 |

- `pull_request` の判定は、PR の base ブランチ(通常は `main`)との差分で行う。PR に `.github/**` の変更を含む間は、後続の push が `.md` だけでも全件になる。差分が空の PR は、テストを実行せず(`changes` と `ci-result` だけが動き)、`ci-result` が成功する。
- 判定は `changes` ジョブ(`ci_changes.py`)が行う。判定に失敗したとき(git の失敗、比較基準を取得できない、未対応のイベントなど)も全件を実行する。判定の理由は、`ci-result` の Step Summary の「変更検知の判定理由」に出る。
- トリガーに `paths` フィルタは付けない。付けると、ドキュメントだけの PR で必須チェックが報告されず、マージできなくなる。
- Runner は `ubuntu-24.04`、uv は 0.13.7(`apps/*/Dockerfile` の `UV_VERSION` と同じ)、Node は `apps/web/.nvmrc` の版。

### 依存関係の表(どの変更で何を実行するか)

> **表の正本は `.github/scripts/ci_changes.py` の `RULES`**。表を変えるときは、`RULES` とこの表の両方を更新する(単体テストは `ci_changes.py` の挙動を確かめるが、この表は確かめない)。

判定はファイル単位で行う。変更された各ファイルに、次の規則を**上から順に**当てはめ、最初に当たった規則だけを使う(first-match)。変更された全ファイルの結果の**和集合**が、実行するものになる。

| 優先 | 変更ファイル | 実行するもの |
| --- | --- | --- |
| 1 | `.github/**` | 全件(`ci-scripts` を含む) |
| 2 | `apps/web/**/*.md` | `web` だけ(`apps/web` の Prettier は `.md` も検査するため。E2E・IT は実行しない) |
| 3 | `apps/indexer/**` | `python (indexer)`、`it` 3 種すべて |
| 3 | `apps/crawler/**` | `python (crawler)`、`it (crawler)`・`it (api)` |
| 3 | `apps/api/**` | `python (api)`、`openapi`、`it (api)` |
| 3 | `apps/web/**`(優先 2 を除く) | `web`、`openapi`、`e2e`(全件・4 シャード)と `e2e-report`、`it (api)` |
| 3 | `tests/integration/<x>/**`(`samples/*.md` などのデータを含む) | `it (<x>)` |
| 3 | `deploy/compose/**` | `it` 3 種すべて |
| 3 | `scripts/run-<x>-integration-test.sh` | `it (<x>)` |
| 3 | `scripts/lib/**` | `it` 3 種すべて |
| 3 | `infra/opensearch/**` | `python (api)`(単体テストがスキーマを読むため)、`it` 3 種すべて |
| 4 | `docs/**`、`agent_tasks/**`、`.claude/**`、リポジトリ直下の `*.md`、`scripts/new-task.sh`、`scripts/archive_task.sh` | テストは実行しない(`changes` と `ci-result` だけが動き、`ci-result` は成功する) |
| 5 | 上のどれにも当たらないファイル(例: リポジトリ直下の `.gitignore`・`LICENSE` など `*.md` 以外、新設したディレクトリ) | 全件(影響範囲を限定できないため) |

- `<x>` は `indexer`・`crawler`・`api`。`apps/<x>/README.md` など、コンポーネント配下の `.md` も優先 3 に当たり、そのコンポーネントのテストを実行する(拡張子では除外しない。安全側の仕様)。
- リネームは、変更前と変更後の両方のパスを数える。
- 変更ファイルが 0 件(空コミットなど)のときは、何も実行しない。差分を取れなかったときは、0 件ではなく判定の失敗として全件を実行する。
- 例: `docs/` と `apps/crawler/` を一緒に変えると、crawler の分だけが実行される。`apps/web/README.md` と `apps/web/src/` を一緒に変えると、`apps/web/src/` の分(E2E・api IT を含む)が加わる。

### ジョブ

| ジョブ | 実行する条件 | 内容 | timeout(分) |
| --- | --- | --- | --- |
| `changes` | 常に | 全履歴を取得し、`ci_changes.py` で実行するジョブを決める | 5 |
| `ci-scripts` | `.github/**` の変更、または全件 | `python3 -m unittest discover -s .github/scripts` | 5 |
| `python (<x>)` | 表の `python (<x>)` | `uv sync --locked`、`ruff check`、`ruff format --check`、`pytest -rs`(crawler は `LORELEY_REQUIRE_LINUX_NAMES=1` を付け、Linux 専用のテストが skip でなく失敗になるようにする) | 15 |
| `web` | 表の `web` | `npm ci`、`lint`、`format:check`、`build`(`typecheck` を含む)、`test` | 20 |
| `openapi` | 表の `openapi` | `apps/api` と `apps/web` の依存を入れ、`npm run gen:api:check` | 15 |
| `e2e (shard <i>)` | 表の `e2e` | Playwright を `--shard=<i>/4` で実行する。結果の blob を `blob-report-shard-<i>` として保存する(キャンセルを除き、成否にかかわらず) | 30 |
| `e2e-report` | `e2e` が必要なとき(`e2e` の成否によらない) | 全シャードの blob を結合して HTML・JSON にし、件数(成功・失敗・flaky・skipped)と欠損を集計する | 10 |
| `it (<x>)` | 表の `it (<x>)` | `sudo sysctl -w vm.max_map_count=262144` のあと、`scripts/run-<x>-integration-test.sh` を実行する | 45 |
| `ci-result` | 常に(`always()`) | 上のすべてのジョブの結果を集約して判定する(品質ゲート。次の節) | 5 |

- 並列化の単位は、Python と IT がコンポーネント、E2E が 4 シャード(ファイル単位ではなく、全件をテスト数で 4 分割)。コンポーネントやシャードの 1 つが失敗しても、残りは最後まで実行する(`fail-fast: false`)。
- `concurrency`: 同じ PR の古い実行だけをキャンセルする。`main` への push・定期実行・手動実行は、実行ごとに独立していて、キャンセルされない(夜間の全件実行が、別の実行に置き換えられて失われないようにするため)。
- 権限はワークフロー全体で `contents: read` だけ。

### 品質ゲート(`ci-result`)

- **必須チェックは `ci-result` ただ 1 つ**。条件で skipped になったジョブは、必須チェックでは合格(Success)として扱われるので、「必要なのにスキップされた」を検出できない。また、matrix のジョブの名前は動的に決まる。そのため、各ジョブの結果と「必要かどうか」を突き合わせる集約ジョブ 1 つ(`ci-result`)だけを必須にする。**ジョブ名 `ci-result` を変えると、Ruleset の必須チェックが報告されなくなり、すべての PR がマージできなくなる**。名前を変えるときは、Ruleset も同時に直す。
- `ci-result` が失敗する条件(`ci_result.py`):
  - `changes` が成功していない
  - いずれかのジョブが `failure` または `cancelled`
  - 必要なジョブが `success` 以外(`skipped` を含む)。不要で `skipped` なら成功
  - 入力が不正(ジョブが足りない、出力の値が想定外など)。成功を確認できないものは成功扱いにしない
- E2E が必要なときは、`e2e` と `e2e-report` の両方が必須になる(`e2e-report` が skipped のまま通ると、失敗の集計を飛ばして成功になってしまうため)。
- `e2e-report` が失敗する条件: blob がシャード数(4)に満たない(欠けたシャードの結果を集計できていない)、結合結果の JSON を読めない、**実行されたテストが 0 件**(何も確かめていない)。テストの失敗そのものは `e2e` ジョブの失敗として `ci-result` に伝わる。
- `ci-result` の Step Summary に、各ジョブの結果・必要かどうか・flaky の件数が出る。

### E2E の不安定さへの対処

- CI のときだけ(`CI` 環境変数あり)、`playwright.config.ts` が `retries: 2` と blob reporter を使う。ローカルは、失敗を隠さないよう、リトライなし・`list` reporter のまま。
- リトライで成功したテストは flaky として集計し、`e2e-report` と `ci-result` の Step Summary に件数を出す。flaky だけでは CI は失敗しない(Step Summary に件数が出るだけで、通知はしない)。
- flaky の修正は、このタスクの範囲外。見つかったら別の Issue にする。

### 失敗したときの調査

1. 失敗したジョブのログを見る: Actions 画面、または `gh run view <run-id> --log-failed`。`ci-result` の Step Summary で、どのジョブが原因かが分かる。
2. 成果物(保存期間 14 日)をダウンロードする。`gh run download` は、`-D` を付けないとカレントディレクトリに直接展開するので、`-D` で出力先を指定する(`blob-report-shard-<i>`・`it-<x>-logs` も同様)。

```sh
gh run download <run-id> -n playwright-report -D /tmp/playwright-report
gh run download <run-id> -n it-api-logs -D /tmp/it-api-logs
```

| 成果物 | 中身 | 保存されるとき |
| --- | --- | --- |
| `blob-report-shard-<i>`(i=1〜4) | E2E のシャードごとの blob | `e2e` が必要なとき、常に(キャンセルを除く) |
| `playwright-report` | 結合した HTML レポート(Trace を含む) | E2E に失敗・flaky があるとき、または `e2e-report` が失敗したとき(blob の欠損、結合結果の JSON を読めない、実行されたテストが 0 件)。blob が 1 つもないときは、HTML を作れないので保存されない |
| `it-<x>-logs` | IT の出力(`it-<x>.log`)と `tests/integration/<x>/results/` | IT が失敗またはキャンセルされたとき |

- `it-<x>.log` には、失敗時に、後始末(`down -v`)の前に出力される `compose ps -a` と各サービスのログの末尾 100 行が入る。タイムアウトで強制終了されたときは、この診断出力が入らないことがある。
- Trace の開き方: ダウンロードした `playwright-report` を `apps/web` から開く(`cd apps/web && npx playwright show-report /tmp/playwright-report`)。HTML のテスト詳細から Trace を開ける。Trace のファイル(`data/` 内の zip)を直接開くときは `npx playwright show-trace <trace.zip>`。
- 同じ検査をローカルで再現する(コマンドは各 README を参照):

| CI のジョブ | ローカルでの再現 |
| --- | --- |
| `python (<x>)` | `apps/<x>` で `uv sync --locked` のあと `uv run ruff check`、`uv run ruff format --check`、`uv run pytest -rs`([indexer](apps/indexer/README.md)・[crawler](apps/crawler/README.md)・[api](apps/api/README.md))。crawler の Linux 専用テストは、`LORELEY_REQUIRE_LINUX_NAMES=1` を付けた実行の手順が [crawler の README](apps/crawler/README.md) にある |
| `web`・`openapi` | `apps/web` で `npm run lint`・`format:check`・`build`・`test`・`gen:api:check`([web の README](apps/web/README.md)の「品質ゲートの実行順」) |
| `e2e` | `apps/web` で `npx playwright test <範囲>`([web の README](apps/web/README.md)の「E2E の実行範囲」)。CI と同じリトライ・blob にするときは `CI=1` を付ける(blob は `apps/web/blob-report/` に出る) |
| `it (<x>)` | `scripts/run-<x>-integration-test.sh`([indexer](tests/integration/indexer/README.md)・[crawler](tests/integration/crawler/README.md)・[api](tests/integration/api/README.md))。3 種は排他で、同時には実行できない |
| `ci-scripts` | `python3 -m unittest discover -s .github/scripts` |

### シャード数を変えるとき

E2E のシャード数は `ci.yml` の次の **2 か所**にあり、一致させる。

1. `e2e` ジョブの `matrix.shard`(例: `[1, 2, 3, 4]`)。`--shard` の分母は `strategy.job-total`(この配列の要素数)から取るので、分母は直さなくてよい
2. `e2e-report` ジョブの環境変数 `E2E_EXPECTED_SHARDS`(blob の欠損の検知に使う)

2 か所が食い違うと、`.github/scripts/test_ci_workflow.py` が失敗する(`ci-scripts` ジョブで検出される)。

### 全件実行の所要時間

ローカルで直列に実行した過去の計測(比較用の目安):

- E2E の全件 約 18 分(`agent_tasks/20261204_improve_e2e/0008-p7b-full-e2e-runs.md`(アーカイブ後は `agent_tasks/_archive/` 以下)の全件実行 17.9〜18.5 分)
- api の IT 約 9 分(スクリプト全体。23 件の時点で、レビュー対応後は 7.8〜9.0 分(466〜542 秒)。41 件では、pytest のみの 467 秒の記録がある。`docs/v0.x/test-results/admin-api-integration.md`)

ローカルと Runner は環境が違うので、CI との差のすべてが並列化の効果ではない。

CI の実測値(2026-12-04、PR #63 の全件実行 run 47287816206。環境のばらつきがあるので目安。壁時計は run の開始から終了まで):

| 指標 | 値 |
| --- | --- |
| 全件実行の全体(壁時計) | 8 分 04 秒 |
| 各ジョブの実行時間の合計 | 33 分 05 秒(ジョブの開始から終了まで。セットアップを含む) |
| E2E の各シャード(1〜4) | 3 分 12 秒 / 4 分 08 秒 / 4 分 04 秒 / 4 分 08 秒(ジョブ全体。Playwright の実行は 2.5〜3.4 分) |
| IT(indexer・crawler・api) | 1 分 22 秒 / 1 分 43 秒 / 7 分 47 秒 |

同じ全件実行の別の 2 回(2026-12-04): `main` への push(run 47348516208)は壁時計 8 分 23 秒・ジョブの合計 34 分 29 秒、手動実行(run 47352520657)は壁時計 8 分 37 秒・ジョブの合計 35 分 36 秒。E2E の最長シャードは 5 分 11〜12 秒、api の IT は 7 分 59 秒〜8 分 04 秒。3 回の壁時計は 8 分 04 秒〜8 分 37 秒に収まる。

全体の時間は、最も長い api の IT(3 回で 7 分 47 秒〜8 分 04 秒)で決まる。E2E の最長シャードは 3 回で 4 分 08 秒〜5 分 12 秒で、IT(api)より短く、全体の時間を決めていない。シャード間の差は 3 回で 56〜100 秒だった。IT(api)を短縮できるまでは、E2E のシャードを増やしても全体は短くならないので、シャード数は 4 のままにしている。

### Ruleset の設定(ユーザーが手動で行う)

エージェントは設定しない。GitHub の Settings → Rules → Rulesets で、`main` を対象にするブランチの Ruleset を作り、有効(Active)にする。

1. **Require status checks to pass**: 必須チェックに `ci-result` を追加し、チェックの提供元(source)を **GitHub Actions** に限定する(同名のチェックを別のアプリが報告して、ゲートを通せないようにするため)。そのチェックが一度も実行されていないと、候補の検索に出ないことがある。出ないときは、先に PR で CI を 1 回実行するか、名前 `ci-result` を直接入力する。
   - 「Require branches to be up to date before merging」は任意(ユーザーが決める)。有効にすると、base が進むたびに CI の再実行が要る。
2. **Require a pull request before merging**: `main` への直接 push を禁止し、PR を必須にする。
3. **Bypass list** は原則として空にする。入れた対象(ロール・チームなど)には、「直接 push の禁止」が効かなくなる。入れる場合は、バイパスのモード(Always allow と For pull requests only がある)を選べるので、直接 push の禁止を保つなら For pull requests only にする。緊急時は、バイパスではなく、必須チェックを外す手順(「緊急時の無効化とロールバック」の節)を使う。
4. (推奨。所有者が複数いるときだけ)**`.github/**` を変更する PR は、レビューを必須にする**。`CODEOWNERS` に `.github/` の所有者を書き、Ruleset の「Require a pull request before merging」の中にある「Require review from Code Owners」を有効にする。理由: CI は `pull_request` で動くので、PR 自身が `ci.yml` や `ci_result.py` を書き換えると、`ci-result` を無条件に成功させられる。レビューなしでマージできると、品質ゲートが形だけになる。
   - 注意: GitHub では、PR の作成者は自分の PR を承認できない。コードオーナーがユーザー 1 人だけだと、`.github/` を変更する PR を自分では承認できず、マージできなくなる(バイパスすれば回避できるが、形だけになる)。単独で運用するときは、この項目を設定しない(または自分を Bypass list に For pull requests only で入れる)。
   - **`CODEOWNERS` ファイルは、このタスクでは追加していない**(任意の運用。導入するかはユーザーが決める)。

現在の設定(2026-12-04 に確認): Ruleset `protect_main`(Active、Bypass なし)。必須チェック `ci-result`(GitHub Actions)、base との同期(strict)は有効、PR 必須(必要な承認数は 0。単独運用のため)、削除禁止・force push 禁止。

設定後の確認(読み取りだけ):

```sh
gh api repos/{owner}/{repo}/rulesets        # 一覧。enforcement が active であること
gh api repos/{owner}/{repo}/rulesets/<id>   # 詳細。ルールの内容
gh api repos/{owner}/{repo}/rules/branches/main   # main に実際に効いているルール
```

詳細で、`ci-result` が必須チェックとして入っていること(提供元の `integration_id` を含む)と、PR 必須のルールがあることを確かめる。

### `ci-result` が報告されず、PR がマージできなくなるとき

必須チェックが報告されない PR は、マージできない。次の場合に起きる。

- 最後(HEAD)のコミットのメッセージに、CI をスキップする指定がある。キーワードは `[skip ci]`・`[ci skip]`・`[no ci]`・`[skip actions]`・`[actions skip]`、またはトレーラー `skip-checks: true`。対象は `push` と `pull_request` のイベントで、PR では HEAD コミットのメッセージが見られる。コミットメッセージを直して push し直す(GitHub のドキュメントによる。実 Runner では未確認)。squash マージのメッセージにこれらが混ざると、`main` への push の実行もスキップされる。
- PR に `main` とのコンフリクトがある。`pull_request` の実行は merge ref を使うので、コンフリクトがあると実行されない。解消して push する。
- 将来、merge queue を有効にする場合は、`ci.yml` に `merge_group` トリガーの追加が必要(今はない)。加えて、`ci_changes.py` は `merge_group` を未対応のイベントとして全件に倒す動きになる。トリガーを確かめる単体テスト(`test_ci_workflow.py`)も更新する。

### 定期実行

- **失敗の通知**: 定期実行の失敗の通知(メール・Web)は、`ci.yml` の cron の行を**最後に変更したユーザー**に届く(GitHub の仕様)。cron を変えたら、そのユーザーの通知設定(Settings → Notifications → Actions)を確認する。外部通知(Slack など)は導入していない。通知に頼らず、週 1 回程度、`gh run list --workflow ci.yml --event schedule --limit 7` で結果を確認する運用にする。定期実行は、ワークフローがデフォルトブランチ(`main`)にマージされてから動く。
- **失敗したとき**:
  1. `gh run list --workflow ci.yml --event schedule` で失敗した実行を探し、`gh run view <run-id> --log-failed` で原因を見る(調査は「失敗したときの調査」と同じ)。
  2. 切り分け: 直近の `main` の push の実行(`gh run list --branch main`)が成功しているか。`gh run rerun <run-id> --failed` で再実行して再現するか。再現しなければ一時的な障害や flaky の可能性が高い。再現するなら、`main` の変更、依存・Runner イメージの更新、外部サービスの障害を疑う。
  3. 原因が `main` にあるときは、修正を PR で出す。
- **無効化されたとき**: 公開リポジトリでは、60 日間リポジトリに更新がないと、定期実行が自動で無効になる。Actions 画面の CI ワークフローから再有効化するか、`gh workflow enable ci.yml` を実行する。

### 緊急時の無効化とロールバック

- **緊急時の無効化**: `gh workflow disable ci.yml` で CI の実行を止める。無効にすると `ci-result` が報告されず、必須チェックが待機中(Pending)のまま残り、PR をマージできなくなる(ワークフローの挙動からの推論。実際の挙動は、導入後の実 Runner での検証で確かめる)。マージするには、先にユーザーが Ruleset の必須チェック `ci-result`(または Ruleset 全体)を一時的に外す。
  - 復旧: `gh workflow enable ci.yml` で戻し、必須チェックも戻す。無効化中に作られた・更新された PR には `ci-result` の実行がないので、空コミットの push か、PR の close / reopen で CI を再実行する(これも推論。実 Runner での確認の対象)。
- **ロールバック**(CI の導入コミットの revert。導入 PR #63 は squash マージの `eeb5a9e` で、README・`CLAUDE.md`・`.claude/rules/` の変更も同じコミットに含まれるので、revert するとそれらも戻る。CI 以外を残したいときは、`ci.yml` と `.github/scripts/` だけを削除する PR にする): revert の PR は `ci.yml` を削除するので、その PR では `ci-result` が報告されない(同じく推論。導入後の検証で確かめる)。次の順に行う。
  1. ユーザーが、Ruleset の必須チェック `ci-result`(または Ruleset 全体)を一時的に外す。
  2. CI の導入 PR を revert する PR を出し、マージする。
  3. revert 後は `ci-result` が報告されないので、Ruleset から `ci-result` を削除したままにする(PR 必須・直接 push の禁止は、残してよい)。

### 運用上の注意

- リポジトリは公開なので、ワークフローに秘密情報を使わない。権限は `contents: read` だけにする。
- `pull_request_target` は使わない(`test_ci_workflow.py` が検査する)。
- Action はすべてコミット SHA で固定し、コメントに版を書く。更新はユーザーが判断して行う。Dependabot などの自動更新は導入していない。
- `it` ジョブは OpenSearch を起動するため、Runner で `vm.max_map_count` を引き上げている(ローカルの Linux でも同じ設定が要る。「事前準備」)。
- `ci.yml` や `.github/scripts/` を変えると、全件が実行される(優先 1)。変更後は `python3 -m unittest discover -s .github/scripts` を通す。
