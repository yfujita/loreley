# Admin API 結合テスト(compose + 実 OpenSearch + 実 Indexer + 実 Crawler + 実 api)の結果

| 項目 | 内容 |
| --- | --- |
| 状態 | **実施済み**(2026-11-25。23 件。P4 完了時点でクリーンな状態から 2 回連続で全件成功。P5 の修正後も 2 回連続で全件成功。レビュー指摘への対応後も 2 回連続で全件成功(P4 の 2 回を除く 4.6 の 10 回で成功 8 回)。実行中のホストのスリープ(推定)で 1 回失敗、待ちの不足で 1 回失敗した(いずれも原因と対処を 4.6 に記載)。未検証事項は 7 章、申し送り項目別の判定は 4.4)。**2026-12-03 に EP-15(AIT-70〜78)を追加し、39 件で 2 回とも全件成功。2026-12-04 に test-reviewer の指摘を反映し(AIT-79 の追加、AIT-90〜92 への EP-15 の組み込みなど)、全 40 件で成功(457.33 秒。11 章)**。**2026-12-04 に削除ジョブの再実行の検証(AIT-61 の追加、AIT-91 の変更)を反映し、全 41 件で成功(467.40 秒。12 章)**。**11 章の「既存分 26 件」に含まれる、データソースの説明(`description`)の 2 件(2026-12-02。#11)の記録は 13 章(追記が後になった)** |
| 作成日 | 2026-11-25 |
| 参照する設計書 | `docs/v0.x/system-design/api/admin/admin-api-v0.1.md`(EP-01〜14、2.5〜2.9、10 章)、`admin-api-architecture-v0.1.md`(AAA-P-6、AAA-U-1〜3・7・10)、`docs/v0.x/system-design/api/api-base-design-v0.1.md`(8 章 compose、9.2 の HO-34・35・40・41・43・44・45)、`docs/v0.x/system-design/crawler/crawler-architecture-v0.4.md`(3.3、5.1、7.5〜7.8、8.1)、`crawler-api-v0.4.md`、`docs/v0.x/system-design/indexer/indexer-architecture-v0.10.md`(9.2・9.3・9.7)。**略号**(テストの docstring や設計書の表記): A=`api-base-design-v0.1.md`、B=`admin-api-v0.1.md`(「B 8.1」は B の 8.1 章)、C=`admin-api-architecture-v0.1.md`、D=`admin-api-module-structure-v0.1.md`、E・F=`docs/v0.x/system-design/ui-admin/frontend/` の `ui-admin-frontend-architecture-v0.1.md`・`ui-admin-frontend-module-structure-v0.1.md`(A は `system-design/api/`、B〜D は `system-design/api/admin/` にある)。4.4 の「0021 B 章」は、作業記録 0021 の B 章(申し送り)で、設計書 B とは別 |
| 関連 | `tests/integration/api/README.md`(実行・シナリオ一覧)、`deploy/compose/README.md`(起動・公開範囲の注意)、`docs/v0.x/test-results/crawler-integration.md`・`indexer-integration.md`(同種の記録)、`agent_tasks/20261125_create_it_for_admin_api/`(作業の経緯。0004〜0008 が各フェーズの一次記録)、`agent_tasks/20261123_implement_admin_api/0021-task-review-and-handoff.md` の B 章(申し送り元)・`0018`(手動スモーク)、`agent_tasks/20261202_validate_delete_rerun_in_admin_api/`(12 章の作業の経緯。0007・0009 が一次記録) |

## 1. 目的

Admin API(`apps/api`)を compose で起動し、実 OpenSearch・実 Indexer・実 Crawler(別コンテナ。mock にしない)に対して HTTP で呼び、単体テストでは確認できなかった挙動を実機で確認する。具体的には、実 Crawler への中継、実 OpenSearch へのクエリの意味、実行中ジョブがロックを持つ間の状態、実コンテナの停止と復旧。あわせて、`agent_tasks/20261123_implement_admin_api/0021` の B 章(結合テストへの申し送り)を、確認済み・一部確認・未検証に仕分ける(4.4)。シナリオの内容と実行方法は `tests/integration/api/README.md` を正とし、ここには複製しない。

## 2. 記録のルール

- 実際に実行・確認した結果だけを書く。推測や期待値を結果として書かない。推測は「推測」と書く。
- 未検証の項目は「未検証」(テストを作っていない、または実機で見ていない)、記録がなく確認できない項目は「未確認」と書く。
- **設計が値を定めている箇所**の実機の値は設計と照合する。**設計が値を定めていない(複数の値を許す)箇所**の実測値は、食い違いではなく観測値として区別して書く(5 章)。
- 再実行は、上書きせず新しい行・節として追記する。
- 設計書の内容は複製せず、参照だけにする。結果が設計書の変更を要する場合は、9 章に書き、反映はユーザーが判断する。

## 3. 環境と実行条件

| 項目 | 内容 |
| --- | --- |
| 実施日・実施者 | 2026-11-25。Claude Code(実装は `code-implementer`、静的検査・残骸の確認はメインエージェント)。ユーザーの指示のもとで実施 |
| ブランチ・コミット | `feature/create-it-for-admin-api`。ブランチ作成時の基準は `55dce2f`。P1〜P5 の各フェーズとレビュー対応はコミット済み(P4 は `abceb9c`、P5 は `d3250ee`。レビュー対応は後続のコミット)。本書・README は P5 で作成し、レビュー指摘への対応で更新した |
| ホスト | macOS(x86_64。`uv --version` の出力が `x86_64-apple-darwin`)。compose v2.3.3(0008)、uv 0.13.8。CPython は 3.13.4(pytest の実行ログの `platform` 行。`tests/integration/api/results/` に残る全ログで同じ(確認時の本数は 17 本。ログは実行回数分あり、再実行で増える))。Docker のバージョン・Docker VM のメモリは、本タスクでは**記録していない**(既存の IT の記録は Docker 20.10.13・VM 約 3.84GiB。同じホストと推測するが未確認) |
| pytest | `uv.lock` で固定: pytest 9.2.0、httpx 0.28.1(15 パッケージ)。`requires-python` は `>=3.12,<3.14` |
| OpenSearch | `opensearchproject/opensearch:3.9.0`(compose の既定。`deploy/compose/.env` は存在せず、スクリプトはバージョンを設定しないので既定のままと考えられる。実行時のタグは確認していない)。単一ノード |
| 実行方法 | `scripts/run-api-integration-test.sh`(`-p loreley-it`。`up -d --build opensearch opensearch-init indexer crawler api` + 自前ポーリング → pytest(`-v -rP`) → `down -v --remove-orphans` と `tests/integration/api/data` の削除) |
| compose の構成 | `deploy/compose/compose.yaml` に `api` を追加(P1。HO-34・35・43・44)。ホストへの publish は `127.0.0.1:8080` のみ。`depends_on` は `opensearch`(healthy)と `opensearch-init`(正常終了)のみ。共通変数(索引名 4・cron のタイムゾーン・猶予)を Crawler・Indexer・api に同じ変数から渡す。検索エイリアスには実体名を渡さない |
| テスト用の設定 | `tests/integration/api/compose.test.yaml`: Crawler のポーリング間隔 **10 秒**(Crawler IT は 2 秒)・ポーリング上限 120 秒・Job Runner の走査間隔 1 秒、Indexer の削除ワーカーの走査間隔 **5 秒**(既定 2 秒)、原本の上限 64 KiB(Indexer・Crawler・Crawler の検査値の 3 か所で同値)、Crawler を `127.0.0.1:8001` に publish(診断用。テストは Crawler API を直接呼ばない)、api に `fixtures/web/index.html` だけのディレクトリを `/app/web` に mount(EP-13 の `web` を `normal` にするため)、`crawler`・`api` の healthcheck の間隔 3 秒(`crawler` の `start_period` は 180 秒) |
| スクリプトが固定する値 | ホスト側ポート 9200・8000・8001・8080、索引名 4 つ(既定値)、`LORELEY_CRON_TIMEZONE=Asia/Tokyo`(既定 UTC と違う値にして、共通変数が届くことを AIT-01 で確認する)、`LORELEY_IT_ALLOW_COMPOSE_CONTROL=1` |
| 起動所要時間・メモリ | 起動の所要時間の内訳とメモリ使用量は**測定していない**(所要時間は 6 章) |

## 4. 結果

### 4.1 実行回ごとの結果

記録のあるフェーズ末とレビュー対応後の実行(P5 の 1〜6 回目は 4.6)。いずれも `--keep` なしで、`down -v` 済みのクリーンな状態から実行した。

| フェーズ | 実行 | 結果 | 所要時間(pytest / スクリプト全体) |
| --- | --- | --- | --- |
| P2(0005) | AIT-01 のみ(`-k test_01`) | 5 passed、終了コード 0 | 初回ビルド込みで約 4〜5 分(スクリプト全体) |
| P3a(0006) | 全件(12 テスト) | 12 passed、終了コード 0 | pytest 56 秒 |
| P3b(0007) | 全件(20 テスト)を 2 回連続 | どちらも 20 passed、終了コード 0 | pytest 171.5 秒・172.4 秒 / スクリプト全体 248 秒 |
| **P4(0008)** | **全件(23 テスト)を 2 回連続** | **どちらも 23 passed、終了コード 0**。不安定なテストなし | pytest 344.8 秒・342.8 秒 / スクリプト全体 6 分 58 秒 |
| レビュー対応後(4.6 の 7・8 回目) | 全件(23 テスト)を 2 回連続(`caffeinate -i` 付き) | どちらも 23 passed | pytest 380.75 秒・375.41 秒 / スクリプト全体 482 秒・466 秒(出所は作業記録 0011) |
| 再レビュー対応後(4.6 の 9・10 回目) | 全件(23 テスト)を 2 回連続(`caffeinate -i` 付き) | どちらも 23 passed | pytest 442.12 秒・441.50 秒 / スクリプト全体 541.64 秒・532.19 秒(出所は作業記録 0012) |

- 途中の `--keep` 反復で、P3a に 1 件失敗した(EP-03 直後の EP-01 でソースが見えない。検索で読む EP の反映遅れ。原因はテスト側の待ち不足で、上限つきの待ちを足して解消。アサートの値は変えていない)。アプリの不具合ではない
- どの実行も、終了後に `loreley-it` のコンテナ・ボリューム・ネットワーク・`tests/integration/api/data` が残っておらず、ポートが空き、`docker ps -a` に他プロジェクトのコンテナ(`opensearch-opensearch-1`。停止中)以外が増えていないことを、メインエージェントが確認した(0005〜0008)
- 2 回連続の実行は、毎回 `down -v` 済みのクリーンなスタックで実行しているため、実行間の干渉がないことの根拠にはならない。1 回の実行の中のテスト間の干渉は、`source_id` をテストごとに一意にし、各テストの前後でジョブのアイドルを待つことで避けている

### 4.2 起動確認(AIT-01。実機の値)

| 項目 | 結果 |
| --- | --- |
| 起動 | `opensearch`・`indexer`・`crawler`・`api` が healthy、`opensearch-init` が Exited(0)。`/healthz` が 200 |
| EP-13 | 8 件が固定順(crawler・indexer・opensearch・api・web・opensearch-dashboards・embedding・llm)。crawler・indexer・opensearch・api・web が `normal`、他 3 つが `not_configured`(`reason` はすべて null)。`web` はテスト用の mount が効いている |
| EP-14 | `cron_timezone=Asia/Tokyo`、`dashboards_url=null`(共通変数 `LORELEY_CRON_TIMEZONE` が api に届いている) |
| EP-12 | `loreley-documents-000001`・`loreley-deletions`・`loreley-jobs`・`loreley-sources` を含む。他の索引が共有されても壊れないよう、4 索引の部分集合として確認 |
| OpenAPI | `/api/admin/v1/openapi.json` は 404(`OPENAPI_ENABLED` は既定の無効) |

### 4.3 シナリオ別の結果(23 テスト)

すべて passed。備考の実測値は P4 の実行。AIT-20・30・40・60・91 の一部のアサートはレビュー対応で追加し、4.6 の 7・8 回目で passed。「備考」は実機の観測値。**設計との食い違いはなかった**(5 章)。

| ID | シナリオ | 結果 | 備考(実測値) |
| --- | --- | --- | --- |
| AIT-01 | 起動疎通(5 テスト) | passed | 4.2 のとおり |
| AIT-10 | 登録・更新・一覧・詳細 | passed | EP-03 は `ttl_days=2`・`ratio_threshold_percent=12.5` を `ttl=172800`・`ratio_threshold=0.125` で `loreley-sources` に保存。更新後(3600 秒・20%)は `ttl_days=null`。同内容の再送は 200、内容違いは 409 `source_already_exists` |
| AIT-11 | 実 Connector の違反(2 パラメータ + 更新の 1 件) | passed | 相対 `root`: field=`connector_config.root`・detail「`/` で始まる絶対パスでない」。未知項目: field=`connector_config`・detail「未知の項目がある」(設計 2.5 の分解どおり)。保存されない |
| AIT-12 | 未登録ソース | passed | EP-04・05・06 は 404 `source_config_not_found`、EP-02・11 は 404、EP-08 は 200 `released=false` |
| AIT-20 | クロールの起動から完了まで | passed | 実行中の窓で EP-02 `held_crawl`、EP-09 の実行中ジョブ、EP-06 再送と EP-05 は 409 `lock_held`、EP-08 は 409 `lock_in_use`。EP-10 とロックは即時に見え、EP-02 の `last_crawl` と EP-09 は `running` が見えるまで数百ミリ秒かかることがある。`crawl_started_at` から削除判定の開始まで 0.4〜1.1 秒(終了通知の受理で削除ワーカーが起床するため、走査間隔 5 秒を待たない)。窓は見逃さなかった。**追加(7・8 回目で確認)**: 409 を受けた再送の `force_delete=true` は走行中のジョブに適用されない(終了後の EP-10 で `force_delete`・`rewrite_mode` とも `false`) |
| AIT-21 | `force_delete`・`rewrite_mode` の中継 | passed | ttl 15 秒・割合しきい値 10%・`min_delete_count=0`、md 4 件のうち 2 件を削除。クロール B: `skipped_by_ratio`(`T=2`・`D=4`・`forced=false`・`reason=null`)、ジョブ `succeeded`・確認 `confirmed`、検索インデックスは 4 件のまま。クロール C(`force_delete=true`・`rewrite_mode=true`): `deleted`・`forced=true`・`deleted_count=2`・`rewrite_mode=true`。`loreley-deletions` の削除結果にも `forced`・`rewrite_mode` が複写される。テストは約 55 秒 |
| AIT-30 | EP-01 の全行照合(AAA-U-1) | passed | 2 回・1 回・0 回クロールした 3 ソースと、それまでの全ソースの全行で、`last_crawl`・`last_completed_at`・`document_count` 等が OpenSearch 直読みの独立計算と一致。2 回クロールしたソースの `last_crawl` は 2 回目(`top_hits` が最新を選ぶ)。`source_id` 昇順。test_30 の 3 テストで約 35 秒(P3b の実行時。レビュー対応後はフィクスチャの補いのクロールで増えた)。**追加(4.6 の 9・10 回目で確認)**: terms の `size`(既定 10)を超える規模を検出できるよう、`loreley-jobs` に `crawl` のジョブ記録と文書を持つ登録済みソースが 11 件以上になるまで、md 1 件のソースを実際にクロールして補う。独立計算側で `last_crawl` を持つ行、api の応答で `last_crawl` が null でない行、`document_count > 0` の行が、いずれも 10 を超えることをアサートする。9・10 回目の実測は `rows=15`(15 行のうち、ジョブと文書を持つソースは独立計算 11・api 応答 11) |
| AIT-31 | EP-09・10 の絞り込み・並べ替え | passed | `sort=queued_at`/`-queued_at` の順序が逆転、`status` 絞り込み、範囲外の `page=2` は `items=[]`、`window_limit=10000`、古いジョブは `latest_for_source=false` |
| AIT-32 | EP-12 の `cat.*` | passed | `indices`・`shards`・`nodes`・`cluster` が `_cat/*`・`_cluster/health` の直読みと一致(`indices` の並びも独立実装と照合)。単一ノード |
| AIT-40 | 確認が必要な文書(EP-11) | passed | 31 ファイル(md 3・壊れた PDF 26・70,000 バイト 2)で `enumerated_count=31`・`created_count=29`・`oversize_count=2`・`error_count=26`・`skipped_count=0`、ジョブ `succeeded`。索引にあるのは 29 件で、上限超過 2 件は索引になく `loreley-jobs` の記録のみ。`tab_counts={skipped:0, extract_failed:26, oversize:2, summary_pending:0}`。`extract_failed` は 25 件 + 1 件で重複なし、`title` はファイル名。同一クロールの文書は `last_seen_at` が全件同一なので、同順位の `document_id` 昇順規則が効く状態で確認。test_40 の 2 テストで約 23 秒。**追加(7・8 回目で確認)**: `extract_failed`・`oversize` の各行の `external_id` を独立実装でハッシュした値が `document_id` と一致する |
| AIT-41 | `skipped` の `existence` | passed | 直接書いたスキップ記録 2 件が `existing`(実在文書)・`new`(存在しない ID)。`tab_counts.skipped=2`。既定の `-last_skipped_at` と `sort=last_skipped_at` の反転も確認。**Crawler が書いた記録との照合ではない**(AAPI-U-7 は未検証) |
| AIT-50 | 取消 | passed | `send_started_at` の観測から取消の受付(202)まで約 0.03 秒、取消後 `cancelled` まで約 1.1 秒。警告は `[{"code":"polling_aborted","confirmation":"unconfirmed"}]`、`deletion.confirmation=unconfirmed`、`registration` は `partial=false`・`phase=final`。打ち切った時点の `deletion.summary` は `status=running`・`observed_at` あり・`deleted_count` 等は null。窓は約 10 秒で、実行した 2 回とも見逃さなかった。test_50 の 2 テストで約 25 秒 |
| AIT-51 | 孤児ロックの解放 | passed | 孤児ロックの `lock.job` は `status=succeeded`・`job_type=crawl`・`trigger=manual` と `lease_expires_at`。EP-06 の 409 `details.existing_job` も同内容で `lock_state=orphan`。EP-08 は `released=true`・`failed_job_id=null`、再送は `released=false`。解放しても終端ジョブの `status` は変わらない。解放後の EP-06 は 202 → `succeeded`。孤児ロックは OpenSearch へ直接書いた(ロック文書の形式は、実 Crawler が実行中に書いたロック文書を直読みして合わせた) |
| AIT-60 | ソース削除 | passed | 実行待ちの間、削除対象 S の設定 `status` は `active` のまま(`deleting` は実行開始から。crawler-architecture 8.1 の順 0 と一致)。EP-02 `held_delete`、EP-06 は 409 `lock_held`(`existing_job.job_type=source_delete`)、EP-07 は 409 `job_not_cancellable`、EP-08 は 409 `lock_in_use`(計画の表にない確認を追加)。完了後 EP-10 `succeeded`、EP-02・11 は 404、EP-01 から消え、文書・記録なし、別ソース Z は残る。EP-08 は `released=false`(削除ジョブがロックを自分で消す)。S のジョブ記録は削除後も EP-10 で読める。約 33 秒。**追加(7・8 回目で確認)**: S の過去のクロールのジョブが削除後も EP-10 で 200 で読め、クロールと削除のジョブ記録が `loreley-jobs` に残る |
| AIT-90 | Crawler 停止 | passed | EP-13 の `crawler` が `abnormal`・`reason=name_not_resolved`(他は `normal`)。EP-03〜08 は 503 `crawler_unreachable`(`retryable=true`)。副作用なし(新規ソースは 404 のまま、既存ソースは `active` で文書 1 件、ロックなし)。EP-01・02・09・10・11・12・14 は 200。復旧後 EP-13 が `normal`、EP-06 が 202 → `succeeded`。約 35 秒 |
| AIT-91 | Indexer 停止 | passed | EP-13 の `indexer` が `abnormal`・`name_not_resolved`、読み取りの EP は 200。**クロール**: 受付 202 のあと `failed`・`failure_reason=indexer_unavailable`・`failure_detail="Indexer が応答しない(connection_error)"`、`rerunnable=true`・`rerun_blocked_reason=null`・`latest_for_source=true`、ロックは解放。**ソース削除**: `failed`・`indexer_unavailable`・`failure_detail="Indexer が応答しない(discard_deletions。connection_error)"`(順 1 の discard で失敗)。失敗後は EP-01・02 が `status=deleting`・`delete_job`、EP-04・06 は 409 `source_deleting`、同内容の EP-03 は 409 `source_already_exists`(`details={"status":"deleting"}`)、EP-11 は 200、文書 2 件は残る。**復旧後**: EP-05・EP-06 の再実行とも `succeeded`。削除したソースは EP-02・11 が 404、EP-01 から消え、文書・設定は 0。古い失敗ジョブは `latest_for_source=false`・`rerunnable=false`・`rerun_blocked_reason=superseded`。約 49 秒。**追加(7・8 回目で確認)**: クロール・ソース削除の失敗ジョブで `failure_reason=indexer_unavailable` と `failure_detail` に「Indexer が応答しない」を含むことを断定 |
| AIT-92 | OpenSearch 停止 | passed | EP-01・02・09・10・11・12 は 503 `unavailable`(`retryable=true`)。EP-13 は `opensearch=abnormal`(`name_not_resolved`)、`api`・`web` が `normal`、`crawler`・`indexer` も `normal`/`reason=null`(それぞれの `/healthz` が OpenSearch に依存しないため)。EP-14 と `/healthz` は 200。EP-06 は 503 `crawler_unavailable`(`retryable=true`。`crawler_unreachable` ではない)。復旧後、4 サービス(opensearch・indexer・crawler・api)が healthy、EP-01 200・EP-13 全 `normal`・クロール `succeeded`・文書 2 件。約 85 秒 |

障害系の途中失敗時の後始末(0008): AIT-92 の停止区間の中に一時的な `assert False` を入れて実行 → 1 failed のあと `finally` で 4 サービスが `running healthy` に戻り、EP-13 も全 `normal`(約 70 秒)。確認後にテストを元に戻した(退避コピーとの `diff` 一致)。許可リスト外(`stop api`・`stop opensearch-init`・`down crawler`・`stopped("api")`)は、docker を呼ぶ前に `ValueError` になることも確認した(0005・0008)。

### 4.4 0021 B 章(結合テストへの申し送り)の判定

申し送り元: `agent_tasks/20261123_implement_admin_api/0021-task-review-and-handoff.md` の B 章。**確認済み**=この IT で実機で見た、**一部確認**=一部だけ見た(見ていない部分を併記)、**未検証**=この IT では見ていない、**対象外**=仕様上または担当タスク外。

| B の項目 | 判定 | 根拠・備考 |
| --- | --- | --- |
| AAA-U-1 クエリの意味(並べ替えの順序・`terms` の `size`・`top_hits`) | **一部確認** | AIT-30(複数ソース・複数ジョブ。2 回クロールのソースで `top_hits` が最新を選ぶ。全行を独立計算と照合)、AIT-31(`sort` の順序逆転)、AIT-32(`cat.*`・`cluster.health`)。AIT-30 は、レビュー対応で、`loreley-jobs` に `crawl` のジョブ記録と文書を持つ登録済みソースが 11 件以上(`terms` 集計の既定 `size` 10 を超える)になるよう、足りない分を実際にクロールして補い、ジョブを持つ行・文書を持つ行がそれぞれ 10 を超えて返ることをアサートする形にした(9・10 回目で成功。実測は 11 件)。api は `terms` の `size` に取得対象のソース数を渡している(コードによる。`apps/api/src/loreley_api/infrastructure/opensearch/queries.py` の 111 行目・223 行目)ので、`size` が既定(10)に退行すれば 11 件目が欠けて AIT-30 が落ちるはずだが、**`size` を 10 に固定して落ちることの実機確認はしていない**(`apps/` を変更しない方針のため。判定を「確認済み」でなく「一部確認」にしているのはこのため。並べ替えの順序・`top_hits`・`terms` の結果の値の確認は済んでいる)。最初に足した「クロールしない登録だけのソース」(7・8 回目)は、`terms` 集計のバケットを作らないので `size` の検出力がなく、置き換えた。数百件以上の規模は未検証(7 章) |
| AAA-U-2 `mget`・`msearch` の実応答の形、`ids` クエリ、スレッド間共有 | **一部確認** | `ids` クエリは AIT-41(`existing`・`new`)で確認。`mget`・`msearch` は、これらを使う EP が実 OpenSearch に対して正しい値を返したことでの間接的な確認で、応答の形を見る専用のアサートはない。スレッド間共有の専用の確認はない(未検証) |
| AAA-U-3 `refresh_interval`・`max_result_window` | **一部確認** | 検索で読む EP の反映遅れは、**少なくとも 1 回の取りこぼし**(EP-03 直後の EP-01 でソースが見えない。P3a)を観測した。約 1 秒は設計の既定値(設計 AAA-P-6 が推測と明記)で、**最大遅延は未測定**、`refresh_interval` の設定値も読んでいない。`window_limit=10000` の応答と、範囲外ページ(`page=2`)が `items=[]` になることは確認。10,000 件を超える実データは未検証 |
| AAA-U-7 同時実行上限(16・4・8)の実測 | **未検証** | IT では並行リクエストの負荷をかけていない |
| AAA-U-10 期限後に残るスレッドの数と時間 | **未検証** | EP-13 の確認の期限後のスレッドは測っていない。AIT-90〜92 は、停止中の EP-13 の応答の値を確認しただけ |
| EP-07 実行中ジョブの取消 | **一部確認** | AIT-50: 実行待ちは 200 `cancelled`、実行中(終了通知の送信後)は 202 → `cancelled`・`cancel_after_finish_notice=true`・警告 `polling_aborted`。終端のジョブの再取消は 409 `job_already_finished`。AIT-60: 削除ジョブの取消は 409 `job_not_cancellable`。**終了通知の送信前の実行中取消**(`cancel_after_finish_notice=false`、登録途中は `partial=true`)は未検証(7 章) |
| EP-08 実ロックの解放 | **一部確認** | AIT-51: 孤児ロックの解放(`released=true`・`failed_job_id=null`)・再送 `released=false`・解放後のクロール成功は確認。ただし**解放したのは OpenSearch へ直接書いた孤児ロック**で、実行中ジョブのロックの解放(`failed_job_id` が非 null になる経路)は未検証(`lease_expired` と同じ。7 章) |
| EP-06 の `lock_held`・EP-08 の `lock_in_use`(409) | **確認済み** | AIT-20(実行中)・AIT-60(実行待ちの削除ジョブ)。EP-06 は `lock_held`(AIT-51 では `lock_state=orphan`)、EP-08 は `lock_in_use`。申し送りの「EP-06 の `lock_in_use`」は、この IT では EP-08 の `lock_in_use` として確認した(EP-06 が `lock_in_use` を返す経路は、計画・テストにない) |
| 実行中の `lock_state` | **一部確認** | `none`・`held_crawl`(AIT-20・50)・`held_delete`(AIT-60)・`orphan`(AIT-51)を実機で確認。`stalled=true`・`lease_expired` などは未検証(記録があるのは上記の値だけ。`lock_state` の全分岐は単体テストの範囲) |
| `force_delete=true`(EP-06) | **確認済み** | AIT-21: 割合ルールで止まった削除が `force_delete=true` で実行される(`forced=true`・`deleted_count=2`)。`rewrite_mode=true` も中継された |
| `force_delete=true`(EP-05) | **仕様上確認の対象外** | EP-05 は本文を取らず、`force_delete` は `null`(admin-api B 3.5)。強制削除は EP-06 で確認した。EP-05 はソース削除そのもの(AIT-60・91)で確認 |
| EP-12 の `relocating` の `node` 表記、複数ノード・複数シャードの `cat.*` | **一部確認** | 単一ノード・4 索引の `cat.*` の列を直読みと照合(AIT-32)。複数ノード・`relocating` は未検証 |
| AAPI-U-7 `skipped` 行の `existence`(`ids` の `_id` と `document_id` の一致) | **一部確認** | AIT-41: `existence` の `existing`・`new` の判定は確認。ただしスキップ記録は**直接書き込み**で、**実 Crawler が書いた記録**は 0 件のまま(取得の権限エラーを macOS の bind mount で確実に作れないため)。AIT-40 は、期待する `document_id` を独立実装(`compute_document_id`)で計算して EP-11 の項目と照合するが、これは `extract_failed` と `oversize` の項目であり、スキップ記録の `document_id` と検索インデックスの `_id` の一致の確認ではない |
| ページングの窓 10,000 の実データ | **未検証**(`window_limit=10000` の値のみ確認) | 10,000 件の文書・ジョブを作っていない |
| OpenSearch の部分失敗(一部シャード障害) | **未検証** | AIT-92 は OpenSearch 全体の停止(503 `unavailable`)のみ |
| `ClientDisconnect` の実機 | **未検証** | 単体テストのみ |
| BAPI-U-2 の残り(入れ子のマウント、`FastAPI(root_path=…)`) | **未検証** | compose で起動した実 api の `/api/admin/v1` 配下で全 EP が動作し、`/api/admin/v1/openapi.json` が 404 であることは確認したが、入れ子のマウント・`root_path` は試していない |
| AAM-U-7 の後半(E の型生成の手順との整合) | **対象外** | フロントエンドのタスク(FARC)の事項 |

### 4.5 実行スクリプト・後始末の確認

| 項目 | 結果 |
| --- | --- |
| 成功経路 | 4.1 のとおり。終了後にコンテナ・ボリューム・ネットワーク・`data/` が残らない |
| 事前確認の中止(P2) | `data/` に空でないファイルを置くと、何も消さず終了コード 1、コンテナ・ボリュームは作られない(確認後にファイルを削除) |
| 障害系の途中失敗 | 4.3 の末尾のとおり。`finally` で復旧し、後始末まで終わる |
| 他プロジェクトへの影響 | P4 の前後で `docker ps -a` の出力が一致(他プロジェクトの `opensearch-opensearch-1`(停止中)のみ。操作していない) |
| compose v2.3.3 の `stop`/`start`(P4 冒頭) | `stop crawler`/`indexer`/`opensearch` は対象の 1 つだけが止まり、他は Up のまま・コンテナ ID も不変。OpenSearch 停止中も crawler・indexer は healthy のまま。`start opensearch` から 4 サービスが healthy になるまで約 56 秒 |
| 静的検査 | `ruff check`・`ruff format --check`(11 files)・`uv lock --check`・`pytest --collect-only`(23 件)・`bash -n`: OK(レビュー対応後の最終版で再実行して確認した)。**`shellcheck` は未インストールのため未実施** |

実機で動かしていない経路: 事前確認のうち、`loreley-it` の残りのコンテナ・ボリュームを検出して中止する経路、ポート使用中の中止(`describe_port_owner`)、`compose down` 失敗時の分岐、シグナル(INT・TERM)、`--keep`、待機の上限超過(終了コード 10)。

### 4.6 最終確認(P5)

2026-11-25 に、P4 完了後(1〜6 回目)、レビュー対応後(7・8 回目)、再レビュー対応後(9・10 回目)のコードに対して次を実施した(api IT はいずれも `--keep` なしで、`down -v` 済みのクリーンな状態から。スクリプトの事前確認は、`loreley-it` の残りを検出すると中止するので、各実行は残りがない状態で始まっている)。所要時間は、`tests/integration/api/results/` のログ末尾の値(`.gitignore` 済みで、手元にだけある)。

**api IT の全件実行(23 件)の履歴**

| 実行 | 結果 | 備考 |
| --- | --- | --- |
| 1 回目(P5) | 23 passed(334.0 秒) | |
| 2 回目(P5) | 22 passed・1 failed(AIT-60)。pytest 318.78 秒 | `lock_lost`(`lease_expired`)。実行中にホストがスリープしたと**推定**(記録なし。下記) |
| 3 回目(`caffeinate -i` 付き) | 23 passed(339.7 秒) | |
| 4 回目(`caffeinate -i` 付き) | 22 passed・1 failed(AIT-20)。pytest 337.33 秒 | テストの待ち不足(下記)。修正した |
| 5 回目(修正後・`caffeinate -i` 付き) | 23 passed(354.1 秒) | |
| 6 回目(修正後・`caffeinate -i` 付き) | 23 passed(357.8 秒) | |
| 7 回目(レビュー対応後・`caffeinate -i` 付き) | 23 passed(pytest 380.75 秒、スクリプト全体 482 秒) | レビュー指摘への対応後(下記) |
| 8 回目(同上) | 23 passed(pytest 375.41 秒、スクリプト全体 466 秒) | |
| 9 回目(再レビュー対応後・`caffeinate -i` 付き) | 23 passed(pytest 442.12 秒、スクリプト全体 541.64 秒) | AIT-30 の size 検出力の修正後(下記) |
| 10 回目(同上) | 23 passed(pytest 441.50 秒、スクリプト全体 532.19 秒) | |

AIT-20 の修正後のコードで、クリーンな状態から 2 回連続で全 23 件が成功した(5・6 回目)。1・3 回目も修正前のコードで成功している。

**レビュー対応(7・8 回目)**: code-reviewer・test-reviewer・document-reviewer の指摘への対応でテストを強めた(AIT-20: 409 再送のオプションが走行中ジョブに適用されないことをジョブ側で確認、窓の確認順の入れ替え、終了直後の `latest_for_source`・`rerunnable` の待ち / AIT-30: 登録ソース 12 件以上(クロールしないソースで補う形。のちに置き換えた。下記) / AIT-40: `external_id` と `document_id` の対応 / AIT-60: 削除後も過去のクロールのジョブが EP-10 で読めることと、ジョブ記録が残ること / AIT-91: `failure_reason=indexer_unavailable` の断定と、EP-10・11 などの読み取りの追加 / 反映遅れの待ちの追加)。対応後のコードで、クリーンな状態から 2 回連続で全 23 件が成功した(7・8 回目。スリープによる失敗は出ていない)。あわせて Crawler IT スクリプトを変更した(新しい共通変数 2 つの固定)ので Crawler IT を 1 回再実行し、14 passed(38.9 秒、スクリプト全体 137 秒)だった。終了後、`loreley-it` のコンテナ・ボリューム・ネットワークと `data/` は残っておらず、他プロジェクトのコンテナ(`opensearch-opensearch-1`。停止中)は変わっていない(実装担当とメインエージェントの両方が確認)。

**再レビュー対応(9・10 回目)**: test-reviewer の再レビューで、7・8 回目の AIT-30(クロールしない登録だけのソースを足して登録ソース総数を 12 件以上にする形)は、そのソースが `terms` 集計のバケットを作らないため、`size` が 10 に退行しても通ってしまう(検出力がない)と指摘された。**指摘のとおり**で、AIT-30 を、ジョブ記録と文書を持つソースが 11 件以上になるまで実際にクロールして補う形に置き換えた(補うソースは md 1 件。クロール 1 回約 11 秒。`OpenSearchProbe` に読み取り専用の `source_ids_with_crawl_jobs()` を追加した。書き込み口は増やしていない)。あわせて AIT-91 の `latest_for_source`・`rerunnable`・`rerun_blocked_reason` の待ち、`failure_detail` が `None` でないことの確認を追加した。対応後のコードで、クリーンな状態から 2 回連続で全 23 件が成功した(9・10 回目)。AIT-30 の実測は、両回とも `rows=15`、`last_crawl` を持つ行は独立計算 11・api 応答 11、`document_count > 0` の行も 11。11 は下限(`terms` の既定 `size` 10 + 1)ちょうどなので、`size` が 10 に退行すれば 1 件欠けて落ちる。終了後、`loreley-it` のコンテナ・ボリューム・ネットワークと `data/` は残っておらず、他プロジェクトのコンテナは変わっていない(実装担当とメインエージェントの両方が確認)。pytest の時間が 7・8 回目より約 65 秒長いのは、フィクスチャの補いのクロールが増えたためと推測しているが、test_30 だけの時間は測っていない。

- **2 回目の失敗(AIT-60)は、実行中のホストのスリープによると推定している(スリープの記録はない)**。AIT-60 の別ソースのクロールが `failure_reason=lock_lost`・`failure_detail=ロックの所有権を失った(lease_expired)` で失敗した(失敗メッセージはログに残っている)。推定の根拠は、pytest の経過が 318.78 秒なのに、実行全体の壁時計が約 1 時間 42 分で、Crawler のコンテナのログが約 1 時間 38 分途切れていたこと(いずれも実行時の観察。作業記録 0009 に書いてあるのは Crawler のログの途切れだけ)。Crawler のログの実物は後始末(`down -v`)で消えており、再確認できない。ログファイル名の時刻(この実行は 14:56:00 開始、次の実行は 16:40:48 開始)は、約 1 時間 42 分と矛盾しない。この間にホスト(とコンテナ)が止まり、ロックのリースが切れたと考えられる。ほかの原因(Docker VM の停止など)を切り分けた記録はない。同じ実行の他の 22 件は成功した。以降は `caffeinate -i` を付けて実行した(3〜8 回目の 6 回で `lock_lost` は出ていない)。**IT の実行中はホストをスリープさせないこと**(README に記載)
- **4 回目の失敗(AIT-20)は、テストの待ち不足と判断した**。ログの失敗メッセージは「`last_completed_at` がジョブの `finished_at` と一致しない(値は `None`)」。EP-02 の `last_crawl` は `succeeded` になっていたが、`last_completed_at` がまだ `null` だった(0009)。最終クロール・最終完了時刻・文書数は別々に検索で読まれるため、設計 AAA-P-6 の反映遅れで、どれか 1 つが遅れたと判断した(別の原因の切り分けはしていない。約 1 秒は設計の推測で、最大遅延は未測定)。アプリの不具合ではない。待ちの条件に `last_completed_at`(ジョブの `finished_at` との一致)と文書数を加えた(`test_20_crawl.py`。EP-02 と EP-01 の両方)。アサートの期待値は変えていない。**確認する値は、読む EP ごとに待ち条件に含める**方針で、この失敗は、その条件の不足だった

**`apps/api` の単体テスト・ruff(退行確認)**: `uv run pytest -q` が 3423 passed、`ruff check` が All checks passed(0009)。`apps/` は本タスクで変更していない。所要時間は記録がない

**既存 IT の再実行(`compose.yaml` を変更したため)**: `scripts/run-crawler-integration-test.sh` が 14 passed(35.13 秒)、`scripts/run-indexer-integration-test.sh` が 40 passed(16.60 秒)。出所: `tests/integration/crawler/results/pytest-20261125-144535.log`・`tests/integration/indexer/results/pytest-20261125-144729.log`(passed 件数と所要時間はログの値)

**他プロジェクトへの影響**: P5 の `docker ps -a` による前後確認は、記録がないため書かない(P2〜P4 の確認は 4.1 と 0005〜0008)

## 5. 評価・発見事項

1. **設計との食い違いはなかった**。P2〜P4 のすべてのシナリオで、実機の応答は設計(admin-api-v0.1、crawler-architecture-v0.4 など)と一致した。テストを実機に合わせて曲げた箇所はない。`apps/`(api・crawler・indexer)は変更していない(アプリの不具合は見つからなかった)。
2. **設計が値を定めていない(複数の値を許す)箇所の観測値**。食い違いではなく、実測値として記録する。
   - EP-13 の `reason`: 停止した crawler・indexer・opensearch はすべて `abnormal`・`name_not_resolved`。api がコンテナ内から動くため、停止したコンテナの名前を引けない。設計が許すもう一方の `connection_refused` は出なかった(計画段階で、ホスト上の手動スモーク(0018)とは値が違う可能性を想定していた)
   - EP-06 の OpenSearch 停止中の 503: `crawler_unavailable`(`crawler_unreachable` ではない)
   - OpenSearch 停止中の EP-13: `crawler`・`indexer` は `normal`(`/healthz` が OpenSearch に依存しないため)
   - `skipped_by_ratio` のとき `deletion.summary.deleted_count` は `null`(0 ではない。`deleted` で 0 件のときは 0)。設計 9.3 は値を定めていない
   - 実 Crawler が検出した原本サイズ超過の記録(`detected_by=crawler`)の `size` は `null`。EP-11 も `size: null`(設計 3.3.4「分かる場合だけ」と整合)。`size_hint` が付く場面は未確認
   - 取消の打ち切り時点の `deletion.summary` は `status=running`・`observed_at` あり・`deleted_count` 等は `null`
3. **検索で読む EP は、反映が遅れることがある**(EP-01・09・11、EP-02 の最終クロール・最終完了時刻(`last_completed_at`)・文書数)。設計 AAA-P-6 は最大約 1 秒と推測しているが、**この IT で見たのは、少なくとも 1 回の取りこぼし**(P3a。EP-03 直後の EP-01 でソースが見えない)と、P5 の AIT-20 の失敗(4.6。EP-02 の `last_completed_at` が `null` のまま)で、**最大遅延は測っておらず、`refresh_interval` の設定値も読んでいない**。ID 指定で読む EP-10 のジョブ本体とロックは即時。Admin API は `refresh` を呼ばない設計なので、利用側は次の取得で追いつく。**待ちの方針**: 確認する値は、読む EP ごとに待ち条件に含める。AIT-20 の不安定さ(4.6)は、この条件の不足(`last_completed_at` と文書数を待ち条件に入れていなかった)だった。レビュー後は、EP-10 の `latest_for_source`・`rerunnable` や EP-02 の `delete_job` など、同種の箇所も待ち条件に含めた(テストのコメントでは、これらも検索の結果から導く値とされている)
4. **窓の実測**: Crawler のポーリング間隔 10 秒・Indexer の走査間隔 5 秒の設定で、ロックを持つ窓は約 10 秒。AIT-20・50・60 は窓を見逃さなかった(各 2 回の実行)。`crawl_started_at` から削除判定の開始まで 0.4〜1.1 秒
5. **Indexer 不達時の Crawler の失敗は速い**(リトライ 3 回・バックオフ 1・2 秒)。クロール・ソース削除とも数秒で `failed`(`indexer_unavailable`)になり、ポーリング上限 120 秒には達しなかった。停止中に始めたクロールは `failed`・`rerunnable=true` で、復旧後の再実行で完了する
6. **`start crawler`・`start indexer` は、依存の使い捨て `opensearch-init` を同じコンテナで再実行する**(compose v2.3.3。冪等で害なし)
7. **AIT-21 の条件を計画から変更した**: 計画は ttl 1 秒だったが、ttl 1 秒では更新した文書も判定までに期限切れになり、強制削除の削除件数が 4 になって成立しない。ttl 15 秒・割合しきい値 10%・`min_delete_count=0`(T=2、D=4、T÷D=50% > 10%)に変更した(indexer-architecture 9.2・9.3・9.7)。期限切れは実時間で作る(直接書き込みはしない)
8. **AIT-91 のソース削除は、実行待ちではなく失敗後の状態で `deleting` 系を確認した**(安定して確認できるため)。AIT-60 に、計画の表にない EP-08 の 409 `lock_in_use` の確認を追加した
9. `./run-api-integration-test.sh --help` をスクリプトのディレクトリ内から実行すると `usage()` が失敗する(既存の Crawler 用スクリプトと同じ。リポジトリのルートからは動く。通常の利用に影響がないので修正していない)

## 6. 所要時間

| 項目 | 値 |
| --- | --- |
| 全 23 件(初回ビルドなし) | pytest 334〜442 秒(P4 とその後の成功 10 回: 344.8・342.8・334.0・339.7・354.1・357.8・380.8・375.4・442.1・441.5 秒。7〜10 回目はレビュー対応で確認(AIT-30 の補いのクロールを含む)を増やした後の値)。失敗した 2 回は 318.78 秒(2 回目。スリープと推定される失敗で、壁時計とは大きく食い違う。4.6)と 337.33 秒(4 回目)。スクリプト全体は、P4 で 6 分 58 秒(起動・待機・後始末を含む。pytest との差は約 73〜75 秒。内訳は測っていない)。7・8 回目のスクリプト全体は 482 秒・466 秒、9・10 回目は 541.64 秒・532.19 秒(約 9 分。出所は作業記録 0011・0012)。P5 の 1〜6 回目のスクリプト全体の時間は記録がない |
| 初回(ビルドあり) | AIT-01 のみで、スクリプト全体約 4〜5 分(P2。イメージのビルドを含む) |
| 20 件(障害系なし) | pytest 約 172 秒 |
| 主なテスト | AIT-21 約 55 秒、test_30 約 35 秒(3 テスト)、test_40 約 23 秒(2 テスト)、test_50 約 25 秒(2 テスト)、AIT-60 約 33 秒、AIT-90 約 35 秒、AIT-91 約 49 秒、AIT-92 約 85 秒 |

計画段階の見込み(10〜20 分)より短かった。クロール 1 回は約 10〜12 秒(Crawler のポーリング間隔 10 秒による)。

## 7. 未検証事項

**項目別の判定は 4.4**。ここは、この IT が確認していないものの一覧。

- **EP-09 の複数ページ**: 26 件以上のジョブが必要で作っていない。ページングの実応答は EP-11(AIT-40。`extract_failed` の 25 件 + 1 件)で確認したのみ
- **AAPI-U-7**: 実 Crawler が書いたスキップ記録の `existence`(AIT-41 は直接書き込み)
- **`summary_pending`**: 空の確認のみ(`tab_counts.summary_pending=0`。LLM 要約の実装後。AAPI-U-8)
- **`size_hint`**: 原本サイズ超過記録に `size_hint` が付く経路(実 Crawler の検出では `size` が `null`)
- **AAA-U-7**(同時実行上限の実測)・**AAA-U-10**(期限後に残るスレッド)
- **10,000 件の窓**(`window_limit=10000` の応答値と範囲外ページのみ)、**一部シャード障害**(部分失敗)、**複数ノードの `cat.*`・`relocating`**
- **`ClientDisconnect`**、**入れ子のマウント・`root_path`**(BAPI-U-2)
- **`stalled=true`・`lease_expired`**: 実行中ジョブの期限切れロックと、その解放(`failed_job_id` が非 null)
- **EP-05 の `force_delete`**: 仕様上 `null` で本文を取らない。強制削除は EP-06 で確認した(4.4)
- **EP-07 の、終了通知の送信前の実行中取消**(`cancel_after_finish_notice=false`。登録途中は `partial=true`): AIT-50 は、実行待ちの取消と、終了通知の送信後の実行中の取消だけ
- **ソース削除でのスキップ記録の削除**(crawler-architecture 8.1): AIT-60 の対象ソースにはスキップ記録がない(実 Crawler にスキップを起こさせられない。AIT-41 と同じ理由)。文書・原本サイズ超過記録・削除記録・設定の削除と、ジョブ記録が残ることは確認した
- **`--keep` でスタックを残したままの pytest の繰り返し**: テストが作るソースは削除されず積み上がり、`support.py` の `OpenSearchProbe` のソース全件読み(上限 100 件)に達すると失敗しうる。繰り返すときは、100 件に達する前にスタックを作り直す(README に記載。この上限に達した実行はない。推測)
- `terms` の `size` が既定(10)を大きく超える規模(AIT-30 の下限は 11 件ちょうどなので、`size` が 10 以外の固定値(20・50 など)に退行した場合も検出できない。数百件以上。api 側の取得上限 `MAX_SOURCES`=10,000 付近。`apps/api/src/loreley_api/infrastructure/opensearch/ports.py:26`。`size` に取得対象のソース数を渡す箇所は `apps/api/src/loreley_api/infrastructure/opensearch/queries.py:111`・`:223`)、`mget`・`msearch` の応答の形の専用の確認、スレッド間共有(AAA-U-2)、`max_result_window` の設定値そのもの(AAA-U-3)
- 起動直後に Crawler が回復中(最大約 3 分。HO-45)の間の api の見え方(IT は全サービスが healthy になるのを待ってから始める)。`web` の成果物を mount しないときの EP-13(`deploy/compose/README.md` の「`web` が `abnormal` に見える」注記は、コードの読解による。実機は未確認のまま)
- `OPENAPI_ENABLED=true` のときの動作、認証・CSRF(スコープ外)
- 受付途中の猶予(`LORELEY_ADMITTING_LOCK_GRACE_SECONDS`)の Crawler と api での実効の一致(HO-44。`docker compose config` で同じ変数から渡ることは確認済み。ずれたときの表示と操作の食い違いは IT で確認していない)
- `shellcheck`(未導入)、Linux ホスト・他の OS・OpenSearch 3.9.0 以外のバージョン、Docker のバージョン・メモリ使用量の測定
- CI への組み込み(スコープ外)

### 不確実点(テストが依存している前提)

- **窓に依存**する(Crawler のポーリング間隔 10 秒・Indexer の走査間隔 5 秒)。極端に遅い・速い環境では AIT-20・50・60 が失敗しうる(失敗メッセージで原因は分かる)
- **OpenSearch への直接書き込み**(AIT-41・51)が Crawler の記録の形式に依存する。形式が変わるとテストが壊れて検出できる
- 検索の反映遅れ(約 1 秒は設計の推測で、最大遅延は未測定)を、上限 10 秒のポーリングで吸収している
- ホストと Docker VM の時計: AIT-21 は api の `Date` ヘッダを基準にしてずれを避けているが、AIT-51 の孤児ロックの `acquired_at`(2 時間前)は余裕が大きい

## 8. 再実行の手順

詳細は `tests/integration/api/README.md`。最小のコマンド(リポジトリのルートで。uv と Docker が必要):

```sh
scripts/run-api-integration-test.sh                 # 起動 → pytest → 後始末まで一括(約 9 分。レビュー対応前は約 7 分)
scripts/run-api-integration-test.sh --keep -k test_30   # 反復用。終了後もスタックと data/ を残す
```

- Crawler・Indexer の結合テストと同じプロジェクト名(`loreley-it`)・ポートを使うため、**同時には実行できない**。使用中のポートや前回の残りがあると、何も消さず中止する
- 結果は `tests/integration/api/results/pytest-YYYYMMDD-HHMMSS.log`(`.gitignore` 済み)にも残る。障害系の実測値は `[observed]` で出力される
- 再実行の結果は、上書きせず、この文書に新しい行・節として追記する

## 9. 申し送り

- **設計書の追従改訂(別タスク。ユーザー判断)**: `api-base-design-v0.1.md` 9.2 の次の項目の状態を更新する。本タスクでは設計書を変更していない。
  - HO-34(compose への `api` の追加)・HO-35(環境変数・索引名の配線。検索エイリアスに実体名を渡さない): `deploy/compose/compose.yaml` に実装し、実機で起動・動作を確認した(AIT-01 ほか)
  - HO-43(cron のタイムゾーンの共通変数): 実装し、AIT-01 の EP-14 `cron_timezone=Asia/Tokyo` で Crawler と同じ変数から api に届くことを確認した(Crawler の側の実効は、`docker compose config` での展開の確認)
  - HO-44(受付途中の猶予の共通変数): 実装し、`docker compose config` で Crawler・api に同じ変数から渡ることを確認した(ずれたときの食い違いは未検証。7 章)
  - HO-40・41(認証なし・ブラウザ経由の書き込みへの保護なしの注意書き): `deploy/compose/README.md` に追記した(P1)。IT での確認の対象ではない。HO-40 の文言(「`:ro` のマウントだけ」)を、`deploy/compose/README.md` の記述(Crawler の `:ro` の mount と、コンテナ内で読める範囲。FileSystem Connector の `root` はコンテナ内の任意の絶対パスを受け付ける。コードからの推測で実行は未確認)に合わせて直す
  - HO-45(起動直後の見え方): `deploy/compose/README.md` に、設計書の記述(実機未確認)と実機確認したことを分けて記載済み(P1 とレビュー対応)。**実機で確認したのは、Crawler・Indexer の停止中も読み取りの EP が OpenSearch だけで応答すること**(AIT-90・91)。**起動直後の見え方(回復中の接続拒否など)は未検証**(IT は全サービスの healthy を待ってから始める。7 章)
- **据え置き**: `apps/api/Dockerfile` の冒頭近くの古いコメント(「現時点の `api` は基盤だけで、Web UI の配信(`/app/web`)は含めない。」)。HO-36(Web の成果物)で Dockerfile に触るときに直す(0021 C)。本タスクでは Dockerfile に触れていない
- **スクリプトの重複**: Indexer・Crawler・api の 3 つの実行スクリプトが重複している(共通化は未対応。Crawler の IT の記録の負債と同じ)

## 10. 実行スクリプトの安全性の統一と排他ロック(再実行の記録。2026-11-26)

タスク `20261125_harden_it_run_scripts` で、Crawler・Indexer・api の実行スクリプト 3 本を、api の実行スクリプトと同じ安全性の方針に揃え、共通の排他ロックで同時実行を拒否するようにした。そのうえで api の結合テストを再実行した。1〜9 章の結果は、履歴としてそのまま残す。

変更した資材(いずれも**未コミット**。基準コミットは `96a9b52`):

- `scripts/lib/it-common.sh`(新規): 3 本の実行スクリプトの共通処理(排他ロック・事前確認・起動と待機・後始末)。9 章で未対応としていた「スクリプトの重複」を解消した
- `scripts/run-api-integration-test.sh`: 共通ファイルへ移行。事前確認と後始末の方針は変えず、排他ロックを追加し、ロックの解除に失敗したときも終了コード 11 にした
- `scripts/run-crawler-integration-test.sh`・`scripts/run-indexer-integration-test.sh`: 同じく共通ファイルへ移行し、api と同じ方針に揃えた([crawler-integration.md](crawler-integration.md) の 9 章、[indexer-integration.md](indexer-integration.md) の 10 章)

| 項目 | 内容 |
| --- | --- |
| 実施日・実施者 | 2026-11-26。Claude Code(メインエージェント)。ユーザー指示のもとで実施 |
| 実施した時点のコード | 基準コミット `96a9b52` の作業ツリー(上の変更は未コミット) |
| ホスト・実行方法 | macOS。`caffeinate -i` を付け、`scripts/run-api-integration-test.sh` を実行した。環境(実行後に同じホストで確認): macOS 15.8.3(x86_64)・Docker 20.10.13・compose v2.3.3・uv 0.13.8 |

### 10.1 全件実行の結果

**23 passed in 423.90s (0:07:03)**、終了コード 0(スクリプト全体で 512 秒)。実行後にコンテナ・ボリューム・`data/`・ロックなし。`skipped`・`deselected`・`xfailed`・`warnings` の行なし。障害系(AIT-90〜92)も skip されずに通った(`LORELEY_IT_ALLOW_COMPOSE_CONTROL=1` が、共通化後のスクリプトから渡っている)。ログ: `tests/integration/api/results/pytest-20261126-042255.log`。他プロジェクトのコンテナ・ボリューム(`opensearch-opensearch-1` など)は、各実行の前後で変化がなかった。

### 10.2 この IT に関わる検証

4.5 で「実機で動かしていない経路」としていたものは、api の実スタックでは確認していない。次の表のとおり、偽の `docker`、または Crawler・Indexer の実スタックで確認した。

| 検証 | 結果 |
| --- | --- |
| 同時実行の拒否 | 1 本目に Crawler の全件を実行中、2 本目として api を起動し、終了コード **1** で保持者(Crawler の PID・スクリプト名)を表示した(Indexer・Crawler の後発も同じ)。2 本目の前後で、コンテナ ID・ボリューム・`StartedAt` は不変で、`docker events` に破壊的な操作(destroy・die・kill・stop・remove)はなかった。先発が Indexer の場合に後発の api が中止する場合も、先発のロックは残った |
| 事前確認の中止(スタックは作らない) | 偽の `docker` で、`docker ps -a` の失敗・`docker volume ls` の失敗は、どちらも終了コード 1 で何も作られず、ロックも残らない。空でない `data/`(`canary.txt`)と `chmod 000` の `data/` は終了コード 1 で、`data/` は残る。ポート 9200・8000・8001・8080 をそれぞれ占有すると、いずれも終了コード 1 で、占有している相手(`lsof` の結果)を表示し、`compose up` は呼ばれない |
| 残ったコンテナ・ボリュームの検出 | 共通の関数を、Indexer の実スタックで確認した(上の [indexer-integration.md](indexer-integration.md) 10.2)。api のスクリプトで、残ったコンテナ・ボリュームを実スタックで再現する検証は行っていない |
| 後始末の失敗(終了コード 11) | 偽の `docker` を使った旧(`96a9b52`)・新の比較で、`down` の失敗は旧・新とも 11(api は旧スクリプトから 11 だった)。実スタックでの `down` の失敗は、Crawler・Indexer で確認した。api の実スタックでは行っていない |
| シグナル | TERM: 偽の `docker`(`docker info` を待たせる)で起動した api に送り、終了コード 143、ロックなし。実スタックでの TERM は、Indexer で確認した(終了コード 143、`down -v` 後に残骸なし)。INT は Indexer を先発にして確認した(終了コード 130、ロックなし)。api の実スタックでの INT・TERM は行っていない |
| `--keep` | 偽の `docker` を使った旧・新の比較(`--keep` のケース)で、終了コードが旧・新で一致した。実スタックでの `--keep` は、Crawler・Indexer で確認した。api の実スタックでは行っていない |
| 残ったロック | `kill -9` で残したロックは自動では解除されず、次の実行(Crawler)が終了コード 1 で保持者の PID・開始時刻・スクリプト名と手動解除の手順を表示し、何も消さなかった。手動で解除した後は実行できた |
| `--help`・引数エラー | `--help` は終了コード 0 でロックを作らない。`LORELEY_IT_WAIT_TIMEOUT_SECS=abc` は終了コード 1 でロックを作らない |
| 旧スクリプト(`96a9b52`)との比較 | 偽の `docker` を使い、通常・`--keep`・`down` の失敗・uv の失敗・`-k foo -x` で、旧・新の終了コードと docker・uv の呼び出しを比べた。api は、終了コード・docker の呼び出し・pytest の引数(`-v -rP -k foo -x`)がすべて一致した |

### 10.3 静的検査と未実施

- `bash -n`(`/bin/bash` 3.2.57 でも): 4 ファイル(`scripts/lib/it-common.sh` と実行スクリプト 3 本)すべて OK
- **`shellcheck` は未実施**(ホストに無い。4.5 のとおり)
- ロックの解除に失敗したときに終了コード 11 になる経路は、`scripts/lib/it-common.sh` を `source` した関数レベルの確認(ロックの親ディレクトリを書き込み不可にして解除を失敗させた)だけで、スクリプトを通した実機の再現はしていない
- 待機の上限超過(終了コード 10)の実機での再確認は、今回の記録に含まれない(4.5 のまま未再現)
- 既知のリスク: ロックの `mkdir` が成功してから `lock_acquired` を立てるまでの間にシグナルを受けると、ロックが残る(残った場合は手動で解除する)

## 11. EP-15(OpenSearch へのリクエスト送信)の追加(AIT-70〜79 と、AIT-90〜92 への組み込み。2026-12-03〜04)

タスク `20261202_add_opensearch_request_tab` で、Admin API に EP-15 `POST /opensearch/request` を追加した(設計: `admin-api-v0.3.md` 7.2、`admin-api-architecture-v0.3.md` 3.8)。EP-01〜14 の結果(1〜10 章)は変えず、追記する。シナリオの一覧は `tests/integration/api/README.md`。

| 項目 | 内容 |
| --- | --- |
| 実施日・実施者 | 2026-12-03 と 2026-12-04。Claude Code。2026-12-03 の 1 回目(464.72 秒)は `code-implementer` の実行、2 回目(455.71 秒)はメインエージェントの再実行。**2026-12-04 の 3 回目(457.33 秒)は、結合テストの test-reviewer の指摘を反映した後の、メインエージェントの再実行**。ユーザーの指示のもとで実施 |
| 実施した時点のコード | 基準コミット `6d39d7a` の作業ツリー(EP-15 の実装とテストは未コミット。`tests/integration/api/test_70_opensearch_request.py` は新規、`support.py`・`README.md`・`test_90_component_failures.py` は変更)。2026-12-03 の 2 回は AIT-79・AIT-90〜92 の EP-15 の組み込みの前で、2026-12-04 の実行は後 |
| OpenSearch | compose の既定 `opensearchproject/opensearch:3.9.0`(`DISABLE_SECURITY_PLUGIN: "true"`。認証・TLS なし。実行時のタグは確認していない) |
| 実行方法 | `scripts/run-api-integration-test.sh`(全シナリオ。`--keep` なし。メインエージェントの報告) |

### 11.1 全件実行の結果

**最新(2026-12-04): 40 passed in 457.33s(7 分 37 秒)、終了コード 0**(メインエージェントの再実行。ログの最終行を確認した)。ログは `tests/integration/api/results/pytest-20261204-045124.log`。実行後、コンテナ 0・ボリューム 0・ロックと `data/` なし(メインエージェントの報告)。`test_70_opensearch_request.py` の 14 テスト(AIT-70〜79。AIT-76 はパラメータ 5 件)を含み、残り 26 テストは既存分(1〜10 章。AIT-90〜92 は EP-15 を足して変更)。

その前の 2026-12-03 には、**39 passed** を 2 回確認した(ログから読み取った。AIT-79 と AIT-90〜92 の EP-15 の組み込みの前)。`pytest-20261203-220542.log`(464.72 秒)と `pytest-20261203-221559.log`(455.71 秒)。どちらも `test_70_opensearch_request.py` の 13 テスト(AIT-70〜78)を含んでいた。

### 11.2 シナリオ別の結果(EP-15 の 14 テストと、EP-15 を足した AIT-90〜92。いずれも passed)

2026-12-04 の結果。2026-12-03 からの変更点(結合テストの test-reviewer の指摘の反映)は、各行の「追記」に書いた。

| ID | 結果(テストが検査していること) |
| --- | --- |
| AIT-70 | `GET /`・`GET /_cluster/health` が `status=200`・`application/json`・`truncated=false`。`/` は `version.distribution=opensearch` |
| AIT-71 | `HEAD` は、存在する索引が `status=200`、存在しない索引が `status=404` で、どちらも `body=""`。HEAD の後の GET も成功する |
| AIT-72 | `GET /_cat/indices?v` は `text/plain`・JSON でない・見出し行あり・`loreley-jobs` を含む。存在しないパスは `status=404`、不正な検索本文は `status=400`(`parsing_exception`)で、どちらも EP-15 は 200 |
| AIT-73 | 本文つきの `GET /loreley-sources/_search` の `aggregations`・`hits.total` が、OpenSearch を直接読んだ結果と一致する。追記: テスト内の順序を、直接読んで期待値を作ってから EP-15 で送る順に入れ替えた |
| AIT-74 | NDJSON(2 検索)を `Content-Type: application/json` で `GET /_msearch` に送ると `status=200`・`responses` が 2 件(どちらも 200)。末尾の改行を除くと `status=400`(理由に newline を含む)。**AAPI-U-13 の実機確認**。追記: `error.reason` を `[observed]` で出力する(観測: `The msearch request must be terminated by a newline [\n]`) |
| AIT-75 | `POST`・`PUT`・`DELETE`・小文字 `get` は 400 `invalid_request`(`method`・`unsupported`)。POST・PUT の対象の索引は作られず、`loreley-sources` は残る(OpenSearch に届かない)。追記: docstring に前提を注記した(POST の未到達の検出は OpenSearch の `auto_create_index` が有効であることに依存する。DELETE は実在の `loreley-sources` に向けるため、拒否が回帰して届くと以降のテストが連鎖して落ちうる) |
| AIT-76(5 件) | `//evil.example/…`・`@evil.example/…`・改行・DEL を含むパスは 400(`path`・`format`)、HEAD に本文は 400(`body`・`exclusive`) |
| AIT-77 | `GET /_analyze`(`keyword`・フィルタ 4 つ・`explain=true`・30 万文字)の応答で `truncated=true`、`body` がちょうど 1,048,576 バイト、JSON として読めない。追記: 切り詰めた本文の先頭が `{"detail":` である |
| AIT-78 | `GET /_flush`・`GET /_refresh`・`GET /loreley-jobs/_refresh`・`GET /loreley-jobs/_search?scroll=1m` が `status=200`。`_flush`・`_refresh` は `_shards.failed=0`、scroll は `_scroll_id` を返す。flush の累計回数が増える。`/_nodes`・`/_cluster/settings`・`/_snapshot` が `status=200` で JSON として読める。**AAPI-U-14 の実機確認**。追記: flush の累計の増分が `/_flush` 応答の `_shards.successful` 以上であること、`/_cluster/settings` が `persistent`・`transient` を持つことを検査する。観測(`[observed]`): 累計は前 0・後 6、`_shards` は total 6・successful 6・failed 0 |
| AIT-79(追記) | `GET /_analyze`(`standard` トークナイザ)に日本語の `日本語の検索` を、エスケープしない JSON の本文で送ると `status=200`。`tokens[].token` を連結すると元の文字列に一致し、ASCII でないトークンを含む(UTF-8 の往復) |
| AIT-90(追記) | Crawler 停止中も EP-15 は 200 で、本文の `status` も 200(EP-15 は Crawler に依存しない) |
| AIT-91(追記) | Indexer 停止中も EP-15 は 200 で、本文の `status` も 200 |
| AIT-92(追記) | OpenSearch 停止中の EP-15 は 503 `unavailable`・`retryable=true`。送ったパス(一意な索引名の `/{一意}/_search`)を使った場合も、エラーの `message` は固定文 `the data store is unavailable` で、パスを含まない。復旧後に EP-15(`GET /`)が 200・本文の `status` も 200 に戻る |

### 11.3 テストが検査していない実機の観測(フェーズ 6 の報告。出典: 作業記録 0014 の 2 章)

次はメインエージェントの報告による。テストの中で検査しているものではなく、本書の作成者は再現していない。

- `GET /_flush` の応答の `_shards.total` は 6。`GET /{索引}/_search?scroll=1m` のスクロールのコンテキストは、確認時に `open_contexts=1` で、期限 1 分で消える。AIT-78 のテストはこのコンテキストを閉じない(EP-15 は DELETE を送れない。期限を待つ)。
- 標準の読み取りの API の応答の大きさは、このスタックでは最大でも約 86 KB(1 MiB を超える応答は、`GET /_analyze` で作った約 1.5 MB だけ)。
- 任意の GET で読めた範囲: `/_nodes`・`/_nodes/stats`・`/_cluster/state`・`/_cluster/stats`・`/_cluster/settings`・`/_snapshot`・`/_snapshot/_all`・`/_mapping`・`/_stats`・`/_settings`・`/_tasks`・`/_remote/info`・`/_cat/*` など。
- `GET /_msearch`・`GET /{索引}/_msearch` の NDJSON は受け付けられ、末尾の改行が必須。`GET /_bulk` は OpenSearch が 405 を返し、EP-15 の `status=405` になる。

### 11.4 未検証・留意

- **EP-15 の 503(OpenSearch 停止中)は、2026-12-04 から AIT-92 で確認している**(`retryable=true`、固定文の `message`、復旧後に 200 へ戻る)。それ以前の版の本書は「入れていない(要件外として見送り)」と書いていたが、test-reviewer の指摘で組み込んだ。通信の失敗 → 503 の細かい分岐(タイムアウト・読み取り中の切断など)は、引き続き単体テスト(偽のサーバー・偽の中継)で確認していて、結合テストでは OpenSearch の停止(名前解決の失敗)だけを見ている。Crawler・Indexer に EP-15 が依存しないことは AIT-90・AIT-91 で確認している。
- 認証・TLS を有効にした OpenSearch での EP-15 は、結合テストでは確認していない(スタックはセキュリティ無効・http。TLS は単体テストの自己署名証明書だけ)。権限を絞ったユーザーでの 403 も未確認(A の BAPI-U-7)。
- AIT-74・AIT-78・AIT-79 の結果は OpenSearch 3.9.0 の観測で、版を上げたときに変わりうる(回帰の検知を兼ねる)。
- **見送ったもの**(結合テストの test-reviewer の指摘のうち。メインエージェントの判断): AIT-75 の DELETE を使い捨て索引に向ける構造変更、リクエスト本文が 1 MiB を超える場合の結合テスト、`web`(nginx)経由の EP-15、AIT-71 の接続再利用の確認の強化。AIT-93(web 停止)には EP-15 を含めない。
- AIT-78 は、データは変えないが `_flush`・`_refresh` の実行とスクロールのコンテキスト(1 分で消える)の副作用を起こす。開発用のスタックに向けて実行しない(`tests/integration/api/README.md` の「データの分離」)。
- 2026-12-03 の 2 回の実行の間に、コードの変更があったかは確認していない(ログの日時だけが根拠)。2026-12-04 の実行は、AIT-79・AIT-90〜92 の追加を含む作業ツリーでの 1 回で、同じ内容での連続成功の確認はしていない。

### 11.5 設計書への反映

この結果は、B 7.2・11.4(AAPI-U-13・14 を確認済み)、C 3.8・12.4(AAA-U-12・13)、A の BAPI-U-7・U-8、UI 仕様 `ui-design/admin/opensearch-v0.2.md` 9 章に反映した(2026-12-03。フェーズ 7)。2026-12-04 の追加分(AIT-92 の EP-15 の 503 など)は、B の AAPI-P-46 と C の AAA-P-47 に反映した。認証・TLS 有効環境と、権限を絞った環境の 403 は、設計書でも未確認のままである。

## 12. 削除ジョブの再実行の検証(EP-05 の `rerun_of`。AIT-61 の追加と AIT-91 の変更。2026-12-04)

タスク `20261202_validate_delete_rerun_in_admin_api` で、Issue #38(失敗した古い削除ジョブの再実行で、再登録された同じ `source_id` のデータソースを削除できてしまう)の対策として、Admin API が EP-05 `POST /sources/{source_id}/delete-jobs` の任意クエリ `rerun_of`(削除ジョブ ID)を検証するようにした(設計: `admin-api-v0.4.md` 3.5、`api-base-design-v0.3.md` HO-70)。1〜11 章の結果は変えず、追記する。**4.3 の AIT-91 の記述は、`rerun_of` なしで再実行していた旧挙動のまま**で、書き換えない。変更点は 12.2 に記録する。シナリオの一覧は `tests/integration/api/README.md`。

| 項目 | 内容 |
| --- | --- |
| 実施日・実施者 | 2026-12-04。Claude Code(メインエージェント)。ユーザーの指示のもとで実施 |
| 実行方法 | `scripts/run-api-integration-test.sh`。実行前にポート 9200・8000・8001 が空いていることを確認した。実行後、コンテナ・ポートの残りはなかった |
| 実行回数 | 次の 12.1 の 2 回のみ。連続成功の回数は主張しない |

### 12.1 全件実行の結果

| 実行 | 結果 |
| --- | --- |
| (a) `-k "test_60 or test_90"` | **6 passed**(237.87 秒) |
| (b) 全体 | **41 passed**(467.40 秒。collected 41) |

41 件は、11 章の 40 件に AIT-61 の 1 件を足した数で、`tests/integration/api/README.md` のテスト数も 40 から 41 に更新した。

### 12.2 シナリオ別の結果(いずれも passed)

| ID | 結果(テストが検査していること) |
| --- | --- |
| AIT-61(新規。`test_60_source_deletion.py`) | md 1 件をクロールし、EP-05 で削除して完了(`succeeded`・ロック解放)を待つ。EP-02 が 404 になる。同じ `source_id` を再登録する(201)。古い削除ジョブの ID を `rerun_of` に付けて EP-05 を呼ぶと **409 `delete_rerun_not_allowed`**(`retryable=false`、`details` なし)。そのあと、EP-02 が `status=active`・`lock.state=none`、`loreley-sources` の設定が `active` のまま、ロック文書なし、`source_delete` のジョブ記録が最初の 1 件のまま(Crawler に送られていない) |
| AIT-91(変更。`test_90_component_failures.py`) | 復旧後の削除の再実行を、`rerun_of` 付きに変えた。まず誤った ID(最初のクロールのジョブ ID)で EP-05 を呼ぶと 409 `delete_rerun_not_allowed`。`deleting` のまま、ロックなし、`source_delete` のジョブ記録は失敗した 1 件のまま。そのあと失敗した削除ジョブの ID を `rerun_of` に付けて再実行すると 202 で、完了まで確認した。クロールの再実行(EP-06)の確認は従来どおり |

追加した support: `AdminApi.start_source_delete(source_id, rerun_of=None)`(`tests/integration/api/support.py`)。`None` なら従来どおりクエリを付けない。

### 12.3 結合テスト以外の実機の追加確認(AIT ではない。出典: 作業記録 0007・0009)

専用の compose スタック `loreley-ui-review`(web → 実 api → 実 Crawler。Indexer は停止)での確認。結合テストのスタック(`loreley-it`)とは別である。

- API(状態を変えない呼び出し): 誤った `rerun_of` は 409、空の `rerun_of` は 400 `invalid_request`(`rerun_of`・`format`)、未知のクエリは 400 `unknown_field`。いずれも状態は変わらなかった。
- Web UI(web-ui-reviewer が実ブラウザで確認): 競合の 409 の表示、S1・J2 の再実行が 202、J2 の precheck(別の削除ジョブがあるときは何も送らない)。

### 12.4 未検証・留意

- `rerun_of` 指定時の検証で読み取りに失敗した場合(OpenSearch 停止中の 503 `unavailable`)は、結合テストでも実機でも未確認。単体テストだけで確認している。
- AIT-61 は、再登録のあとにクロールまでは回さない。対象は「409 になり、再登録したソースが `active` のまま残る」ことまで。
- `deleting` のときに別の削除ジョブの ID を指定するケースの実機シナリオは、AIT-91 の誤った ID(クロールのジョブ ID)だけ。「再登録、再削除の失敗、古い削除ジョブの ID」という流れの実機シナリオはない。
- `tests/integration/api/README.md` 冒頭の確認状況(23 passed の記述)は、本タスクの前から古く、今回も更新していない。
- 実機の値で設計と食い違ったものはない。4.3 の旧 AIT-91 の記述との違いは、仕様変更(`rerun_of` の導入)による。

### 12.5 設計書への反映

反映済み(`admin-api-v0.4.md` 3.5・AAPI-P-48、`api-base-design-v0.3.md` HO-70)。この結果として、設計書の変更を要する発見はなかった。

## 13. データソースの説明(`description`)の追加(#11。2026-12-02。追記は 2026-12-06)

タスク `20261202_add_datasource_description`(GitHub Issue #11、PR #44。マージコミット `6d39d7a`、2026-12-03)で、データソース設定に任意の説明(`description`)を追加し、Admin API の結合テストを `test_10_sources.py` に足した。**この章は、当時の作業記録(0008・0011)の実行結果を、後から(2026-12-06。Issue #48)このファイルに写したもの**で、今回は再実行していない。1〜12 章の結果は変えず、追記する。

**時系列の注意**: #11 の実行(2026-12-02)は、EP-15 の追加(11 章。基準コミット `6d39d7a`。2026-12-03〜04)より**前**で、11.1 の「残り 26 テストは既存分(1〜10 章)」の 26 件に含まれる。つまり 11.1 の 26 件は、1〜10 章に記録した件数(23 件)ではなく、#11 を含む `6d39d7a` 時点の件数である。`pytest --collect-only` では、`6d39d7a` の親コミットで 24 件、`6d39d7a` で 26 件(#11 で **+2**)。親コミットの 24 件と 1〜10 章の記録(23 件)の差 1 件は、PR #26(2026-11-27。`web` コンテナの追加と EP-13 の `web` 判定の置き換え)が `test_90_component_failures.py` に足した AIT-93(`test_web_down_marks_only_the_web_component_abnormal_and_recovers`)で、1〜10 章(2026-11-25 時点)には記録がない(git の差分と `def test_` の数で確認した。API のログの末尾にも AIT-93 が出る)。

### 13.1 追加したテスト(`6d39d7a` の差分と `--collect-only` で確認)

| テスト | 内容(作業記録 0008) |
| --- | --- |
| `test_description_is_normalized_stored_and_read_back_by_ep02_to_ep04` | 説明の正規化(全角空白・改行の前後を除去、中の改行は保持)と、EP-03・EP-02・保存値の一致。空白だけ・空・省略・null は null。EP-01 に `description` は出ない |
| `test_description_over_the_limit_is_rejected_and_the_limit_counts_code_points` | 絵文字(U+1F600)で 1,001 文字は EP-03・EP-04 とも 400 `range`、1,000 文字は通る(上限をコードポイントで数える) |

### 13.2 全件実行の結果

| 実行 | 結果 | ログ |
| --- | --- | --- |
| `code-implementer` の実行(2026-12-02) | **26 passed in 456.44s(0:07:36)** | `tests/integration/api/results/pytest-20261202-142504.log` |
| メインエージェントの再実行(2026-12-02。作業記録 0008・0011 の記載) | **26 passed in 580.41s(0:09:40)**、終了コード 0。実行後に `loreley-it` のコンテナ・ボリュームは残っていない | `pytest-20261202-144042.log` |

ログは `.gitignore` の対象で、リポジトリには含まれない(手元にある)。環境の注意は、`crawler-integration.md` の 10.2 を参照(初回の起動の失敗が Crawler の IT と API の IT のどちらのものかは、作業記録に書かれていない)。

### 13.3 未検証・留意

- 孤立サロゲートを Admin API から実 Crawler まで通す結合テストは追加していない(作業記録 0009)
- この章の実行は 2026-12-02 の記録で、今の `main` での再実行ではない(Issue #48 のユーザー回答 Q3。2026-12-06)
- 出典: `agent_tasks/_archive/20261202_add_datasource_description/` の 0008・0011

---

(2026-12-07 追記)Search API の結合テスト(`tests/integration/api/test_80_search.py` 以降)を同じスタック・同じスクリプトに足した。既存の Admin のシナリオの期待値は変えていない。結果は `docs/v0.x/test-results/search-api-integration.md`。
