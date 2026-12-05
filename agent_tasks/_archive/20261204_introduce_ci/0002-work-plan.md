# 0002 作業プラン: CI の導入(Issue #56)

作成日: 2026-12-04
参照: `0000-requirements-definition.md`、`0001-clarify-requirements.md`(Q1〜Q3 の回答、確定した要件、前提事項 A・B)
状態: ユーザー承認待ち(planner が作成。メインエージェントが保存)
改訂: 2026-12-04 プランレビュー(Important 5件・Suggestion 4件)を反映(「改訂履歴」参照)

## 0. ユーザー承認が必要な前提

承認されたら確定事項として扱います。変更があれば、該当するフェーズを直します。

### A. 実装方針のデフォルト(0001 から転記)
1. 型検査は Web の `vue-tsc` だけにする(`npm run build` が `typecheck` を含む)。mypy・pyright は入れない。
2. crawler の単体テストは `LORELEY_REQUIRE_LINUX_NAMES=1` を付けて、非 root で実行する。GitHub-hosted Runner の `runner` ユーザーは非 root なので、そのまま条件を満たす。
3. IT は既存スクリプトをそのまま使い、事前に `sudo sysctl -w vm.max_map_count=262144` を実行する。失敗時のログは成果物として保存する(具体的な保存内容は C7 で補正)。
4. E2E は 4 シャードから始め、実測して調整する。HTML レポートと Trace は、失敗時(と flaky があったとき)に成果物として保存する。保存期間は 14 日。
5. キャッシュは setup-uv・setup-node の標準キャッシュと、Playwright のブラウザのキャッシュを使う。全ジョブに `timeout-minutes` を設定する。PR の古い実行はキャンセルする。
6. 権限は `permissions: contents: read` を基本にする。サードパーティの Action はコミット SHA で固定する。トリガーは `pull_request` を使い、`pull_request_target` は使わない。
7. main への push も変更箇所からテストを選ぶ。比較基準は `github.event.before` で、取得できなければ全件を実行する。
8. 定期実行の失敗は GitHub 標準の通知で受け取る。60 日間更新がないと定期実行は自動で無効になるので、再有効化の手順を README に書く。
9. 並列化の効果は、次の指標を記録して示す(Suggestion 2)。ローカルと Runner は CPU・Docker 環境が違うので、差のすべてを並列化の効果とはみなさず、目安として扱う。CI で直列実行する仕組みは追加しない。
   - ローカルでの過去の実行時間(E2E 約 18 分、api IT 約 9 分など): 開発効率の改善の確認
   - CI の全体実行時間(壁時計): PR 作成後の待ち時間の確認
   - CI の各ジョブの実行時間の合計: 並列化の効果の目安
   - E2E の各シャードの実行時間: シャード間の負荷の偏りの確認

### B. CI 導入後の運用(0001 から転記)
10. エージェントのローカル実行は、変更範囲に応じた部分実行を続ける。`e2e-testing.md` の「CI の導入前は」の節を「全件は CI(定期実行・手動実行、web を変更した PR)に任せる」に書き換える。`task-workflow.md` の完了チェックリストに「PR の CI(集約ジョブ)が成功していることを確認する」を加える。
11. Dependabot など依存関係の自動更新は扱わない。
12. main への直接 push を禁止したあとは、エージェントの作業もすべて PR 経由にする。開発ルールにその旨を書く。

### C. プラン作成時に追加した前提(コード調査で判明。今回新たに了承が必要)
1. **Ruleset とマージ条件**(レビュー Important 5 で改訂): Q1 の回答(必須チェック + main への直接 push 禁止)により、Ruleset の有効化はこのタスクの完了条件に含める。設定作業はユーザーが手動で行い(エージェントは設定しない)、手順は README に書く。設定されるまで `STATUS.md` で「ユーザー操作待ち」として管理し、設定されていない間はタスクを完了にしない。`0000`(ユーザー記載)は書き換えず、追加の完了条件は 8 章の #12〜#15 としてプラン側で持つ。
2. **表にないパスの扱い**(Important 3 で改訂): 依存関係の表にないパスは「影響範囲を限定できない」とみなし、全件を実行する。テストを実行しない側に入れるのは、明示的に列挙した次のパスだけとする: `docs/**`、`agent_tasks/**`、`.claude/**`、リポジトリ直下の `*.md`、`scripts/new-task.sh`、`scripts/archive_task.sh`。`.md` という拡張子だけでは除外しない(`tests/integration/{crawler,indexer}/samples/sample.md` のように、テスト対象のデータである `.md` があるため)。
3. **`apps/web/**/*.md` の扱い**: `apps/web` の `prettier --check .` は README などの `.md` も検査する(`.prettierignore` で除外していない)。そのため、`apps/web/**/*.md` を変えたときは web の品質検査ジョブ(単体テスト・品質検査・ビルド)だけを実行し、E2E と IT は実行しない。2 章の判定規則(ファイル単位の優先順位)で、通常の `apps/web/**` より先に判定する。同じ変更に `apps/web` のソースコードも含まれるときは、そのファイルの判定結果が和集合に加わるので、E2E・IT も実行される。
4. **`infra/opensearch/**` の扱い**: IT 3 種に加えて、api の単体テストも実行する。`apps/api/tests/contract/test_schema_contract.py:20` が `infra/opensearch/schema` を読んでいるため。
5. **変更検知と集約の実装**: 判定ロジックは標準ライブラリだけの Python スクリプトにし、`.github/scripts/` に置く(変更検知の `ci_changes.py`、集約の `ci_result.py`)。単体テストは `unittest` で書き、CI のジョブ `ci-scripts` で実行する。依存関係の表の正本はこのスクリプトにし、README には同じ表を載せる。`.github/` 配下に置くので、要件の「ワークフロー内で定義する」もこれで満たす。
6. **固定する版**: Runner は `ubuntu-24.04` に固定する。公式の `actions/*` もコミット SHA で固定し、コメントに版を書く。uv の版は setup-uv の `version` で、ローカルの版(`apps/crawler/README.md` の 0.13.7 など。P0 で確認)に揃える。Node は `apps/web/.nvmrc` に合わせる。
7. **IT の失敗時の診断情報**: 既存スクリプトは終了時に `down -v` を実行する。失敗したときは、その前に `compose ps -a` と各サービスのログの末尾 100 行を標準出力に出す。CI ではスクリプトの出力を `tee` でファイルにも保存し、`tests/integration/<x>/results/` と一緒に成果物にする。スクリプトは変更しない(ローカルの挙動を変えないため)。A3 の「compose のログ」はこれで代える。
8. **`playwright.config.ts` を変えるときの検証範囲**: CI のときだけ `retries: 2` と CI 用の reporter(blob など)を使うようにする。現行の E2E ルールでは、このファイルを変えたら全件をローカルで実行することになっている。今回は、ローカルでは `infrastructure/` と 1 機能を CI あり・なしの両方で実行するだけにし、全件の確認は機能ブランチの PR 上の CI(全件実行)に任せる。
9. **検証用の PR**: `pull_request` にはブランチの絞り込みを付けない。こうすると、機能ブランチを base にした検証用 PR でも CI が動き、`docs/` だけの変更や crawler だけの変更を、main へのマージ前に確かめられる。検証用 PR は draft で作り、題名に「[CI検証・マージしない]」と付け、確認が済んだらクローズしてブランチを削除する。
10. **マージと最後の記録**: 機能 PR のマージはユーザーが行う。マージ後の作業記録は、ドキュメントだけの PR として main に出す。この PR で、main 上でドキュメントだけの変更のときの品質ゲートも確かめる。

## 1. 目的とゴール

GitHub Actions で次を実現します。
- PR と main への push のたびに、変更箇所に応じたテストを自動で実行する。
- 定期実行と手動実行では全件を実行する。
- 集約ジョブ 1 つを品質ゲートにする。

完了条件は 0000 の 11 項目です。各項目をどこで検証するかは 8 章の対応表に書きます。

## 2. 確定事項

0001 の「確定した要件」と Q1〜Q3 の回答をそのまま引き継ぎます(集約ジョブ 1 つを必須チェックにする、コンポーネント単位の依存関係の表、CI のときだけ `retries: 2` にして flaky を表示する)。

### 依存関係の表(0001 の表に C2〜C4 を反映したもの)

判定はファイル単位で行う。各ファイルに、次の規則を**上から順に**当てはめ、最初に当たった規則だけを適用する(first-match)。変更された全ファイルの結果の和集合が、実行するものになる。

| 優先 | 変更ファイル | 実行するもの |
| --- | --- | --- |
| 1 | `.github/**` | すべて |
| 2 | `apps/web/**/*.md` | web の単体テスト・品質検査・ビルド(C3) |
| 3 | `apps/indexer/**` | indexer の単体テスト・品質検査、IT 3 種すべて |
| 3 | `apps/crawler/**` | crawler の単体テスト・品質検査、crawler IT、api IT |
| 3 | `apps/api/**` | api の単体テスト・品質検査、OpenAPI 生成型のチェック、api IT |
| 3 | `apps/web/**`(上の 2 を除く) | web の単体テスト・品質検査・ビルド、OpenAPI 生成型のチェック、E2E の全件(シャード分割)、api IT |
| 3 | `tests/integration/<x>/**`(`samples/*.md` などのデータを含む) | その IT |
| 3 | `deploy/compose/**`、`scripts/run-*-integration-test.sh`、`scripts/lib/**` | 該当する IT。共通の部分なら IT 3 種すべて |
| 3 | `infra/opensearch/**` | IT 3 種すべて、api の単体テスト・品質検査(C4) |
| 4 | `docs/**`、`agent_tasks/**`、`.claude/**`、リポジトリ直下の `*.md`、`scripts/new-task.sh`、`scripts/archive_task.sh` | テストは実行しない(集約ジョブだけが成功する) |
| 5 | 上のどれにも当たらないファイル | すべて(C2) |

そのほかの規則:
- 判定に失敗したとき(差分を取れない、`before` が全 0 など)は、すべてを実行する。
- `schedule`・`workflow_dispatch` は、変更検知をせず、すべてを実行する。
- リネームは `--no-renames` で、変更前と変更後の両方のパスとして数える。
- 規則 3 の `apps/<x>/**` には、そのコンポーネントの `README.md` なども含まれる(拡張子では除外しない)。安全側に倒すための仕様。

## 3. 影響範囲

追加:
- `.github/workflows/ci.yml`: ワークフロー本体
- `.github/scripts/ci_changes.py`、`.github/scripts/ci_result.py`: 変更検知と集約の判定
- `.github/scripts/test_ci_changes.py`、`.github/scripts/test_ci_result.py`: 上の 2 つの単体テスト

変更:
- `apps/web/playwright.config.ts:15-31`: CI のときだけ `retries: 2` と reporter を変える。trace は `retain-on-failure` のまま
- `README.md`: CI の章を追加する(運用方法、依存関係の表、Ruleset の手順、定期実行の失敗時・無効化時の対応、所要時間)
- `apps/web/README.md:39`、`:61`、`:76`、`:98`: 「CI(Issue #56。導入予定)」と「CI の導入前は」の記述を、導入後の内容にする
- `.claude/rules/e2e-testing.md:13-14`: B10
- `.claude/rules/task-workflow.md`: 完了チェックリストに CI の確認を追加し、PR 経由の運用(B12)を書く
- `CLAUDE.md`: 参照先と開発ルールに、CI と PR 必須の運用を追記する

変更しないもの: `scripts/run-*-integration-test.sh`、`scripts/lib/it-common.sh`、各アプリのテスト本体、`pyproject.toml`、ロックファイル。

## 4. ジョブ構成(設計)

| ジョブ | 実行条件(`changes` の出力) | 内容 | timeout |
| --- | --- | --- | --- |
| `changes` | 常に実行 | `fetch-depth: 0` で checkout し、`ci_changes.py` でフラグとマトリクス用の JSON を出力する。判定に失敗したら全件にする | 5 |
| `ci-scripts` | `ci_scripts`(`.github/**` または全件) | `python3 -m unittest discover -s .github/scripts` | 5 |
| `python` (matrix: indexer/crawler/api) | `python_components != '[]'` | `uv sync --locked`、`uv run ruff check`、`uv run ruff format --check`、`uv run pytest -rs`。crawler だけ `LORELEY_REQUIRE_LINUX_NAMES=1` を付ける | 15 |
| `web` | `web` | `npm ci`、`lint`、`format:check`、`build`(typecheck を含む)、`test` | 20 |
| `openapi` | `openapi` | setup-node と setup-uv のあと、`npm ci` と `npm run gen:api:check` | 15 |
| `e2e` (matrix: shard 1..4) | `e2e` | `npm ci`、ブラウザのキャッシュと `playwright install --with-deps chromium`(キャッシュがあるときは `install-deps`)、`npx playwright test --shard=i/4`。blob レポートを、テストの成否にかかわらず(`if: ${{ !cancelled() }}`)、シャードごとの名前(`blob-report-shard-<i>`)で成果物にする | 30 |
| `e2e-report` | `always() && e2e` | 全シャードの blob をダウンロードして結合し(`merge-reports`。HTML と JSON)、`stats.flaky` と失敗の件数を Step Summary と出力に書く。失敗か flaky があれば HTML(Trace を含む)を成果物にする。blob が `shard` の数(4)に満たないときは、取得できた分で結合・保存したうえで、このジョブを失敗にする(Important 4) | 10 |
| `it` (matrix: indexer/crawler/api) | `it_components != '[]'` | `sysctl`、setup-uv、`set -o pipefail; scripts/run-<x>-integration-test.sh 2>&1 \| tee it-<x>.log`。失敗したらログと `results/` を成果物にする | 45 |
| `ci-result` (必須チェック) | `if: always()`、上のすべてを `needs` に入れる | `ci_result.py` に `toJSON(needs)` と `changes` の出力を渡して判定する。`changes` が success でない、いずれかが failure・cancelled、必要なジョブが success 以外(skipped を含む)のどれかなら失敗にする。Step Summary に、各ジョブの結果、検知で不要と判断されたジョブ、flaky の件数を表示する | 5 |

その他の設定:
- matrix を使う `python`・`e2e`・`it` の 3 ジョブは、すべて `strategy.fail-fast: false` を指定する(Important 1)。既定の `true` だと、1 つが失敗したときに他のシャード・コンポーネントがキャンセルされ、全体の結果と blob レポートを取得できなくなるため。
- トリガー: `pull_request`(ブランチの絞り込みなし。C9)、`push: branches: [main]`、`schedule: cron '15 17 * * *'`(2:15 JST。毎時 0 分は定期実行が集中するのでずらす。Suggestion 3)、`workflow_dispatch`。トリガーには paths フィルタを付けない。付けると、ドキュメントだけの PR で必須チェックが報告されなくなるため。
- `concurrency`(Important 2 で改訂): `group: ci-${{ github.event_name == 'pull_request' && github.event.pull_request.number || github.run_id }}`、`cancel-in-progress: ${{ github.event_name == 'pull_request' }}`。同じ PR の古い実行だけをキャンセルし、main への push・定期実行・手動実行は `run_id` ごとの独立したグループにする。`github.ref` を共有すると、待機中の実行が新しい実行に置き換えられて、夜間の全件実行が失われることがあるため(`cancel-in-progress: false` でも起きる)。
- `permissions: contents: read` をワークフロー全体に設定する。
- 必須チェックにする名前は `ci-result` で固定する。名前を変えると Ruleset が壊れることを README に書く。`ci-result` には `continue-on-error` を指定しない。`changes` の出力が欠けている、または異常なときも、成功扱いにしない(Suggestion 4)。

## 5. 実装フェーズ

共通の注意:
- サブエージェントへの依頼文には次を入れる: `/bin/rm -f`・`/bin/cp -f` を使うこと(対話用のエイリアスを避けるため)、`agent_tasks` 配下を書かないこと、完了後に停止コマンドを `ps` で確かめること。
- 各フェーズの終わりに、メインエージェントが作業記録を書き、`STATUS.md` を更新する。

### P0 準備(担当: メインエージェント)
- 基準のコミット SHA を記録する(main の HEAD。現時点では `ca30f2c`)。ローカルで機能ブランチ(例: `feature/56-introduce-ci`)を作る。
- ローカルの uv・Node の版と、actionlint の実行手段を確かめる。actionlint は `docker run rhysd/actionlint:<版>` を推奨する。brew などで手元に入れる場合は、事前にユーザーに確認する。
- 依存: なし。検証: 作業記録に SHA と版を書く。

### P1 変更検知と集約のスクリプト(担当: code-implementer)
- `ci_changes.py`: 変更されたパスの一覧からフラグを決める純粋関数と、git・イベントの入力を扱う部分を分けて書く。イベントの種類、比較基準(PR は `base.sha...head.sha`、push は `before..sha`)、git の失敗、`before` が全 0、のそれぞれで全件に倒す。出力は `$GITHUB_OUTPUT` 形式にする。
- `ci_result.py`: `needs` の JSON と必要なジョブのフラグを受け取り、成否と Summary を出す。
- 単体テストで、2 章の表の全行、和集合、リネーム、判定の失敗、schedule・dispatch、集約の判定(success、failure、cancelled、必要なのに skipped、不要で skipped、`changes` の失敗)を網羅する。
- 変更検知の追加ケース(Important 3): `tests/integration/crawler/samples/sample.md` と `tests/integration/indexer/samples/sample.md` だけの変更で、該当する IT が実行されること。`apps/web/README.md` だけの変更で web の品質検査だけが実行され、E2E・IT は実行されないこと。`apps/web/README.md` と `apps/web/src/**` を同時に変更したとき、E2E・api IT も実行されること(ファイル単位の判定の和集合)。直下の `README.md` だけの変更でテストが実行されないこと。`apps/api/README.md` の変更では api のテストが実行されること。表にない新しいパス(例: `Dockerfile` を新設)で全件になること。
- 集約の異常系(Suggestion 4): 必須のジョブが `needs` の JSON に存在しない、`changes` の出力に必要なフラグがない、JSON が不正または想定外の値を含む、E2E が必要なのに `e2e-report` がスキップされた、のそれぞれで失敗になること。
- 検証: `python3 -m unittest discover -s .github/scripts` がすべて成功すること。

### P2 ワークフローの骨格と単体系のジョブ(担当: code-implementer。依存: P1)
- `ci.yml` に、トリガー、concurrency、permissions、`changes`、`ci-scripts`、`python`、`web`、`openapi`、`ci-result` を書く。Action は SHA で固定する。`python` の matrix には `fail-fast: false` を指定する。
- 検証: actionlint(shellcheck の統合を含む)で指摘がないこと。YAML の構文を確認すること。

### P3 E2E(担当: code-implementer。依存: P2)
- `playwright.config.ts` を変える: `retries: process.env.CI ? 2 : 0`、reporter を CI のときは `blob` と `list`、それ以外は今のまま。
- `e2e` と `e2e-report` のジョブを追加する。`e2e` の matrix には `fail-fast: false` を指定する。blob のアップロードは `if: ${{ !cancelled() }}` で、シャードごとの名前にする。`e2e-report` はシャードの欠損を検知して失敗にする(4 章)。
- 検証:
  - (a) ローカルで、`CI` なしで `npx playwright test tests/e2e/infrastructure/ tests/e2e/admin/smoke/` を実行し、今までと同じ挙動であること。
  - (b) `CI=1` を付けて `--shard=1/2` と `--shard=2/2` を順に実行し、blob が出力されること。blob reporter は書き込み前に出力先のフォルダを削除する(`playwright/lib/runner/index.js:3219` で確認)ので、シャードごとに `PLAYWRIGHT_BLOB_OUTPUT_DIR` を変えて出力先を分ける。そのうえで、`npx playwright merge-reports` で 2 つの blob から HTML と JSON が作れること。JSON から `stats.flaky` を読めること。シャードが 1 つ欠けたときの欠損の検知も、手元で確かめる。
  - (c) actionlint。
  - 全件の確認は P7 の PR 上の CI に任せる(C8)。
  - E2E は同時に 1 本だけ実行する。ポート 15173 が使用中なら止めずに報告する。

### P4 IT(担当: code-implementer。依存: P2)
- `it` ジョブ(matrix)を追加する: sysctl、setup-uv、tee、失敗時の成果物の保存。matrix には `fail-fast: false` を指定する。
- 検証: actionlint。Runner 上での動作確認は P7 で行う。ローカルでは IT を実行しない(スクリプトを変えないため)。

### P5 コードレビュー(担当: メインエージェントがレビュアーに依頼する。依存: P1〜P4)
- `code-reviewer` と `test-reviewer` に並列で依頼する。CI の権限という、アクセス制御に関わる変更なので、`code-reviewer` は省略できない。
  - 対象: `.github/workflows/ci.yml`、`.github/scripts/*`、`apps/web/playwright.config.ts`
  - 比較基準: P0 で記録した SHA
  - 文脈: `0000`、`0001`、このプラン
- `test-reviewer` が変異確認をしている間は、E2E と IT を実行しない。
- 指摘への対応は 6 章に従う。

### P6 文書とエージェント向けルールの更新(担当: document-writer。依存: P2〜P4 の設計の確定)
- `README.md` に CI の章を追加する。内容: トリガーと実行範囲、依存関係の表、ジョブの一覧、成果物の取り方、Ruleset の設定手順(必須チェックは `ci-result`、main への直接 push を禁止、PR 必須)、定期実行の失敗時の対応(通知の確認、`gh run view --log-failed`、再実行)、無効化されたときの再有効化(`gh workflow enable` か Actions 画面)、ロールバックの方法。所要時間の欄は、P8 で実測値を入れる。
- `apps/web/README.md`、`.claude/rules/e2e-testing.md`、`.claude/rules/task-workflow.md`、`CLAUDE.md` を B10・B12 に沿って更新する。
- レビュー: `document-reviewer`(対象はこのフェーズで変更したファイル、比較基準は P0 の SHA)。

### P7 実際の Runner での検証(担当: メインエージェント。依存: P5 と P6 の Critical・Important の解消)
**外部に見える操作です。ブランチの push、PR の作成、検証用 PR の作成とクローズは、それぞれ事前にユーザーの確認を取ります。**
1. 機能ブランチを push し、main への PR を作る。`.github/` を変えているので全件が実行される。確認すること:
   - すべてのジョブが成功し、`ci-result` も成功する。
   - pytest の件数と skip の内訳(`-rs`)が、ローカルの実績から減っていない。特に crawler で、Linux 専用のテストや権限のテストが skip されていない。
   - E2E の合計件数が `--list` の件数(約 729)と一致する。
   - 各ジョブの所要時間。
2. 機能ブランチを base にした検証用 PR(draft。C9)を 3 本作る。
   - (a) `docs/` だけを変える: `changes` と `ci-result` だけが成功し、ほかは skipped になる。
   - (b) `apps/crawler` にコメントを 1 行足すだけ: crawler の単体テスト、crawler IT、api IT だけが実行される。
   - (c) 失敗の注入。追加コミットで注入の内容を切り替え、次の 3 パターンを順に確かめる(Suggestion 1)。注入するファイル(`apps/web` の spec、`apps/crawler` のテスト)が、変更検知で E2E・crawler IT・api IT を実行する対象になるので、追加の操作は要らない。

     | パターン | 注入の内容 | 期待する `ci-result` | レポート・成果物 |
     | --- | --- | --- | --- |
     | c-1 flaky のみ | 1 回目は失敗して 2 回目で成功する E2E(`testInfo.retry === 0` で失敗させる)だけを入れる | 成功 | HTML レポートと Trace を保存。flaky の件数がレポートと Summary に出る |
     | c-2 失敗 | crawler の単体テスト 1 件、E2E の spec 1 件、crawler IT 1 件を失敗させる(別々のコミットでもよい) | 失敗 | E2E の HTML レポートと Trace、IT のログと `results/` をダウンロードできる |
     | c-3 全成功 | 注入をすべて戻す | 成功 | 失敗・flaky がなければ、HTML レポートは保存しない(blob は保存される) |

     c-2 では、あわせて `fail-fast: false` の効果を確かめる: 1 つのシャード・コンポーネントが失敗しても、ほかが最後まで実行され、blob が 4 つ揃う。また、シャード欠損の検知を確かめるため、必要なら 1 回だけシャードを意図的に失敗させて(アップロード前に終了)`e2e-report` が失敗することを見る。
3. 結果を見て、シャード数や timeout を調整する。調整したら P5 の該当するレビュアーに差分を再レビューしてもらう。検証用 PR はクローズし、ブランチを削除する。

### P8 所要時間のまとめ(担当: メインエージェント。依存: P7)
- `gh run view --json jobs` などで、A9 の 4 つの指標(ローカルの過去の実績、CI の全体の壁時計の時間、各ジョブ時間の合計、E2E の各シャードの時間)を取り、表にして作業記録に残す。ローカルと Runner の環境差があるので、「並列化だけの効果」とは書かず、目安として解釈する。README の所要時間の欄も更新する(文書の差分なので、document-reviewer に再レビューを依頼する)。

### P9 マージ(担当: ユーザー)
- 機能 PR の CI が成功していることと、P5・P6 のレビューが済んでいることを確かめたうえで、ユーザーがマージする。エージェントはマージしない。

### P10 マージ後の検証(担当: メインエージェント。ユーザーの操作を含む)
- 手動実行: ユーザーの確認を取ってから `gh workflow run ci.yml --ref main` を実行し、全件が実行されて成功することと、所要時間を記録する(P8 の補足にする)。
- 定期実行: 次の 2:00 JST 以降に `gh run list --event schedule` で、全件の実行を確かめる。GitHub の都合で遅れることがある。確認が翌日以降になる場合は、`STATUS.md` に記録して後から確かめる。
- Ruleset(Important 5): ユーザーが README の手順で設定する。設定するまで、`STATUS.md` で「ユーザー操作待ち」として管理し、タスクは完了にしない。メインエージェントは、設定後に読み取りだけの操作(`gh api repos/{owner}/{repo}/rulesets` など)で次を確かめ、結果を作業記録に残す。
  - Ruleset が有効(`enforcement: active`)になっている。
  - `ci-result` が必須ステータスチェックになっている。可能なら、チェックの提供元を GitHub Actions に限定する設定(`integration_id`)も入れる(ユーザーの設定時に README の手順で案内する)。
  - main への変更が PR 経由に限られている(直接 push の禁止、PR 必須)。
  - CI が失敗している PR をマージできない。確かめ方: Ruleset の設定後に、main を base にした draft の検証用 PR を、ユーザーの確認を取ってから 1 本作り、失敗を注入して `ci-result` を失敗させる。マージボタンが無効であることを、`gh pr view --json mergeStateStatus,mergeable` などで確認する(マージはしない)。確認後に PR をクローズし、ブランチを削除する。
  - エージェントは Ruleset の設定そのものは行わない。ユーザーが直接 push の禁止を試す必要はない(設定の確認で足りる)。
- ドキュメントだけの PR: P10 とタスクレビューの作業記録を、main への PR として出す(ユーザーの確認を取ってから)。`ci-result` だけが成功することと、Ruleset を設定したあとならマージできることを確かめる(C10)。

## 6. レビューフェーズ

| 成果物 | レビュアー | 対象 | 比較基準 | 渡す文脈 |
| --- | --- | --- | --- | --- |
| ワークフロー、判定のスクリプトとテスト、`playwright.config.ts` | `code-reviewer` と `test-reviewer`(並列) | `.github/**`、`apps/web/playwright.config.ts` | P0 の SHA | `0000`、`0001`、このプラン |
| README、ルール類 | `document-reviewer` | P6 で変更したファイル | P0 の SHA | 同上 |
| Web UI | `web-ui-reviewer` は省略 | ― | ― | 画面・コンポーネント・スタイルを変えないため。`playwright.config.ts` はテストの設定で、アプリの見た目・挙動に影響しない |

指摘への対応:
- Critical・Important: 修正して、同じレビュアーに再レビューを依頼する。「指摘なし」か、Critical・Important がすべて解消するまで、レビューフェーズを完了にしない。
- Suggestion・Nitpick: 対応するかを判断し、理由と一緒に作業記録に残す。
- P7 以降の修正も、差分を同じ方法で再レビューする。

## 7. タスクレビューフェーズ

フェーズが複数あり、CI の権限と品質ゲートに関わる変更なので、タスクレビューを実施します。
- 実施するタイミング: P10 のうち定期実行の確認以外が済み、すべての作業記録ができたあと(最後のドキュメントだけの PR を出す前)。
- 担当: `task-reviewer`。渡す文脈はタスク名(`agent_tasks/20261204_introduce_ci/` 配下すべて)。
- 確認すること: 要件定義、プラン、作業記録と実際の変更の突き合わせ。コードとテストの個別のレビューは、P5・P6 と重複させない。
- 指摘への対応:
  - Critical・Important: 該当する工程に戻して修正し、もう一度 `task-reviewer` にレビューしてもらう。修正は PR で出す。
  - Suggestion・Nitpick: 対応するかを判断し、作業記録に残す。
  - 「指摘なし」か、Critical・Important がすべて解消するまで、タスクを完了にしない。

## 8. 完了条件と検証の対応表

| # | 完了条件 | フェーズ | 検証の方法 |
| --- | --- | --- | --- |
| 1 | PR の作成・更新時に CI が自動で実行される | P7-1 | 機能 PR の作成と追加の push で、`pull_request` イベントの実行が起きることを確かめる |
| 2 | 既存のテスト・品質検査が CI 上で実行できる | P7-1 | 全ジョブが成功すること。テストの件数と skip の内訳がローカルの実績から減っていないこと。E2E の件数が `--list` と一致すること |
| 3 | テストが失敗したときに原因を調査できる | P7-2(c-1、c-2) | E2E の HTML レポートと Trace、IT のログと `results/` を成果物からダウンロードして開ける。ジョブのログに失敗箇所が出る。1 つのシャードが失敗しても、ほかのシャードが最後まで実行される(`fail-fast: false`) |
| 4 | 並列化で実行時間が短くなったことを確認できる | P8 | 全件実行の壁時計の時間と、ローカルで直列に実行した実績を比べた表 |
| 5 | CI の運用方法が文書化されている | P6 | README の CI の章。document-reviewer で指摘なし |
| 6 | 変更箇所と依存関係に応じて、テストを選んで実行できる | P1、P7-2(a)(b) | 単体テストで表の全行を確かめる。crawler だけの PR で、予定どおりのジョブだけが実行される |
| 7 | ドキュメントだけの変更でも品質ゲートが正常に機能する | P7-2(a)、P10 | 機能ブランチを base にした `docs/` だけの PR と、マージ後の main へのドキュメントだけの PR で、`ci-result` が成功し、ほかは skipped になる |
| 8 | 必要なテストが失敗したら品質ゲートも失敗する | P1、P7-2(c-2) | `ci_result.py` の単体テストで、failure、cancelled、必要なのに skipped の場合を確かめる。失敗を注入した PR で `ci-result` が失敗する |
| 9 | 定期実行・手動実行で全テストを実行できる | P1、P10 | 単体テストで、schedule と dispatch のときに全件になることを確かめる。`gh workflow run` の実行と、初回の定期実行を確認する |
| 10 | AI エージェント向けの開発ルールが更新されている | P6 | `e2e-testing.md`、`task-workflow.md`、`CLAUDE.md` の差分。document-reviewer |
| 11 | CI による全件実行の所要時間が計測されている | P7-1、P8、P10 | 機能 PR と手動実行の、ジョブごとの時間と全体の時間を作業記録と README に残す |
| 12 | (追加)Ruleset が有効になっている | P10 | ユーザーが設定。`gh api` で `enforcement: active` を確認して記録 |
| 13 | (追加)`ci-result` が必須ステータスチェックに設定されている | P10 | `gh api` で必須チェックの一覧を確認して記録 |
| 14 | (追加)main への変更が PR 経由に限定されている | P10 | `gh api` で、直接 push の禁止と PR 必須の設定を確認して記録 |
| 15 | (追加)PR の CI が失敗した場合にマージできない | P10 | main を base にした検証用 PR(失敗を注入)で、マージ不可の状態を確認する。マージはしない |

12〜15 は、プランのレビュー(Important 5)で追加した受け入れ条件。`0000`(ユーザー記載)は書き換えず、プラン側で管理する。設定作業はユーザーが行い、設定されるまでは `STATUS.md` で「ユーザー操作待ち」とする。

## 9. テスト方針

- 判定のロジックは、`unittest` で表の全行と境界の場合を確かめる。CI 上でも `ci-scripts` ジョブで実行する。
- ワークフローは、actionlint の静的検査と、実際の Runner での確認(P7、P10)で確かめる。`act` は使わない前提にする。
- `playwright.config.ts` の変更は、ローカルでの部分実行(CI あり・なし)と、PR 上の全件実行で確かめる。
- テストの網羅性が下がっていないことは、件数と skip の内訳をローカルの実績と比べて確かめる。

## 10. リスクと対策

| リスク | 対策 |
| --- | --- |
| IT が Runner 上で動かない(`vm.max_map_count`、ディスク、ビルドの時間、web のビルドで npm に接続できない) | sysctl を事前に実行する。timeout は 45 分。失敗したらログを成果物で調べる。必要ならディスクの解放ステップを追加することを P7 で判断する。スクリプトは変えない |
| E2E が flaky、または CI で冷えた dev サーバーが遅い | `retries: 2` と flaky の表示。timeout 60 秒と globalSetup の暖機は今のまま使う。シャード数は実測で調整する。flaky の修正は別 Issue にする |
| 変更検知を誤る(必要なテストを飛ばす) | 表にないパスと判定の失敗は全件に倒す。単体テストで網羅する。毎晩の全件実行で取りこぼしを拾う。表を変えるときは README と一緒に更新する |
| 夜間の定期実行が concurrency でキャンセルされる | concurrency のグループを、PR 以外は `run_id` ごとにする(4 章)。P10 で初回の定期実行を確認する |
| matrix の 1 つが失敗して、ほかのシャードがキャンセルされる | `fail-fast: false`(4 章)。P7-2(c-2) で確かめる |
| 必須チェックが報告されず、PR がマージできなくなる | トリガーに paths フィルタを付けない。`ci-result` は `if: always()` で、名前を固定する |
| 検証用 PR やブランチが外部に見える(リポジトリは PUBLIC) | push と PR の作成・クローズは、そのつどユーザーの確認を取る。draft にし、題名で明示し、確認が済んだらクローズしてブランチを削除する。秘密情報は使わない |
| 権限が大きすぎる、Action を改ざんされる | `contents: read` だけにする。`pull_request_target` は使わない。すべての Action を SHA で固定する |
| 60 日で定期実行が止まる | README に再有効化の手順を書く |
| ロールバックが必要になる | 機能 PR を revert する PR を出す。緊急時は `gh workflow disable ci.yml` を使い、Ruleset の必須チェックはユーザーが外す。手順は README に書く |

## 11. 未解決事項

- 0 章の前提 A・B・C のユーザーの了承(C1 は改訂済み。2〜4 も改訂)
- Ruleset のユーザー設定(完了条件 #12〜#15。設定されるまでタスクは完了にしない)
- 定期実行の初回の確認は、マージの翌日以降になることがある。確認できるまで `STATUS.md` に残す
- シャード数、timeout、ディスクの解放が必要かは、P7 の実測で決める

## 判断理由(プランの要点)

- 変更検知と集約を自前の Python スクリプトにしたのは、要件の判定を単体テストで網羅して、完了条件 6・8 の根拠にするためです。要件は「表にないパスと判定の失敗は全件に倒す」と「必要なジョブが skipped なら失敗にする」で、paths-filter 系の Action では表しにくい判定です。
- 調査で、確定済みの表とずれる点が 2 つ見つかったので、前提 C3・C4 にしました。
  - `apps/web` の prettier が `.md` も検査するので、`*.md` だけの変更でテストを省くと、整形のエラーを見逃します。
  - api の単体テストが `infra/opensearch/schema` を読んでいます。
- workflow_dispatch と schedule は、ワークフローが main に入るまで確かめられません。そのため、マージ前の検証は機能ブランチを base にした PR で行い(C9)、マージ後の検証は P10 に分けました。タスクレビューは、P10 の確認が済んでから実施します。
- IT のスクリプトは変えず、出力を `tee` で保存して診断情報にしました(C7)。ローカルの実行方法を保ち、スクリプトの安全策(ロック、事前確認、後始末)にも触れないためです。

## 未対応事項

- 前提 A・B・C の承認
- Ruleset の設定(ユーザーの手動操作。完了条件 #12〜#15)
- 定期実行の初回の確認(マージの翌日以降)

## 次のアクション

1. ユーザーに、0 章の前提 A・B・C(特に C2・C3・C4・C8・C9)の了承と、プランの承認を求める。
2. 承認されたら P0 から始める。push、PR の作成、検証用 PR の作成とクローズ、手動実行は、そのつどユーザーに確認する。

## 改訂履歴

### 2026-12-04 プランレビューの反映

レビュー(Important 5 件、Suggestion 4 件)を確認し、すべて妥当と判断して反映した。確認した事実: `tests/integration/{crawler,indexer}/samples/sample.md` が実在する。Playwright の blob reporter は書き込み前に出力フォルダを削除する(`playwright/lib/runner/index.js:3219`)。

| 指摘 | 対応 |
| --- | --- |
| Important 1: matrix の `fail-fast: false` | 4 章、P2・P3・P4、リスクに追記 |
| Important 2: concurrency で定期実行が失われる | 4 章の concurrency を `run_id` 方式に変更 |
| Important 3: Markdown の除外規則の矛盾 | 2 章を first-match の優先順位に作り直し、拡張子だけの除外を削除。C2・C3 を改訂。P1 のテストを追加 |
| Important 4: E2E のレポートの保存・結合 | 4 章(`!cancelled()`、シャードごとの名前、欠損の検知)、P3(出力先を分ける) |
| Important 5: Ruleset を完了条件から外さない | C1 を改訂。8 章に #12〜#15 を追加。P10 に確認手順を追加 |
| Suggestion 1: flaky のみのケース | P7-2(c) を c-1・c-2・c-3 に分割 |
| Suggestion 2: 並列化と環境差の区別 | A9、P8 を 4 指標に変更 |
| Suggestion 3: cron を 2:15 に | 4 章。0000 は「2:00(JST)に実行など」なので範囲内 |
| Suggestion 4: `ci_result.py` の異常系 | P1 に異常系のテストを追加。4 章に `continue-on-error` なしを明記 |
