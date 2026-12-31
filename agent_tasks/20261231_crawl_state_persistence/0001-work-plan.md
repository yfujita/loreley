# 作業プラン: クロール状態の永続化と Web・File System の途中再開(Issue #179)

- ブランチ: `feature/179-crawl-state-persistence`、比較基準: `4c58ed5`(main)
- 承認: ユーザー指示(2026-12-31)により不要。決定事項と残るリスクは PR 本文で伝える

## 1. 目的とゴール

- Crawler のメモリが、発見 URL 数・列挙文書数に比例して増えないようにする
- Crawler が落ちても、Admin View の再開指定で、保存済みの進捗から完了できるようにする
- 完了条件: 9 章の受け入れ基準をすべて満たし、レビューの Critical / Important がなく、PR の `ci-result` が成功していること(マージはユーザー)

## 2. 調べて分かったこと(方式の根拠)

| 事実 | 根拠 |
| --- | --- |
| 件数に比例してメモリに残るのは 3 か所。Web の `_frontier`・`_discovered`・`_processed`・`_skipped_by_final_url`、共通の `_raw_digests_by_document_id`、集計の `_counted_document_ids` とスキップ・サイズ超過の ID | `connectors/web/enumeration.py:154-158`、`documents/enumeration.py:72`、`crawl/tally.py:26-29` |
| Indexer は `last_seen_at >= crawl_started_at` の文書を数え、件数照合に使う。一致しなければ削除しない | `apps/indexer/.../deletion/judge.py:67-74` |
| 期限削除の対象は `last_seen_at < 現在 - TTL` だけで決まり、「今回見た文書」を除外しない | `judge.py:80-84`、`targets.py:29` |
| 新しい `crawl_id` の開始通知を受けると、終了通知の届いていない旧結果は `superseded` になる。受理済みの削除は止まらない | `lifecycle/start.py:61-106` |
| `last-seen` は文書ごとに `not_found` を返すが、Crawler は使っていない | `documents/last_seen.py:95`、`crawl/indexer_calls.py:157-164` |
| 索引は `opensearch-init` だけが作る。Crawler の書き込み先と Repository の数は機械検査で固定されている | `infra/opensearch/init-indices.sh`、`apps/crawler/tests/architecture/test_write_rules.py` |
| FS の名前は孤立サロゲートを含みうるので、そのままでは JSON として保存できない | `documents/identifiers.py`、`connectors/filesystem/connector.py:130-134` |

**重要な帰結**: 元の `crawl_started_at` を引き継いで再開すると、中断が TTL より長いとき、中断前に見た文書が期限切れとして削除される。そのため D3 の方式を採る。

## 3. 決定事項と理由

### 再開の方式

| # | 決定 | 理由 |
| --- | --- | --- |
| D1 | 終了したジョブは `running` に戻さない。**新しいジョブ**が論理クロール実行 ID(`run_id`)を引き継ぎ、再開元の `job_id` を記録する | 履歴・ロック・起動時の回復を変えずに済み、試行を追跡できる |
| D2 | Indexer の `crawl_id` は従来どおり `job_id`。**Indexer のコードと API は変えない** | 既存の `superseded` と件数照合がそのまま使える |
| D3 | 再開時は `crawl_started_at` を新しいジョブの開始時刻にし、処理済みの文書すべてに `last-seen` を送り直す。`not_found` の文書は未処理に戻して再取得する | TTL を超える中断でも誤削除しない。索引との照合も兼ねる |
| D4 | 再開時、列挙中にスキップした対象と、取得・登録でスキップした文書は未処理に戻す。連続スキップ数は 0 から数える | 中断の原因(サイト停止など)で飛ばした対象を取りこぼさない |
| D5 | 終了通知の 202 を受けたら実行を「完了」にし、再開対象から外す。202 と完了記録の間で落ちたら、D3 の手順で送り直す | 二度目の判定も期限切れの文書だけが対象で、誤削除にならない |

### 再開できる条件

| # | 決定 | 理由 |
| --- | --- | --- |
| D6 | 保存する実行は **1 ソースにつき 1 つ**。新規クロールを始めると、古い状態は無効にして消す | 混入を構造で防ぎ、保持量に上限ができる |
| D7 | 次のハッシュが一致するときだけ再開する: Connector 種別、`connector_config` 全体、`force_delete`、`rewrite_mode`、`max_raw_bytes`、状態形式の版(URL 正規化の版を含む) | 設定値そのもの(秘密の参照名を含みうる)を保存せずに比べられる |
| D8 | 一致しない・期限切れ・状態なしのときは、拒否せず**新規クロール**にし、理由をジョブに記録して画面に出す | 新規は常に安全で、`resume_if_available` の名前とも合う |
| D9 | TTL・割合・最小件数は、再開時点の設定を使う | 新しい開始通知で送るので矛盾しない |
| D10 | 再開できる期間は最終更新から 7 日(環境変数で変更可) | 古すぎる状態の再利用を避ける |
| D11 | 異常終了・停止・Indexer や Store の障害・列挙の失敗・連続スキップ・**明示的なキャンセル**は再開可。再試行しても直らない `external_id_collision`・`enumeration_too_large`・`document_id_mismatch` は不可 | 再開は管理者が毎回選ぶので、キャンセル後も意図に反しない |
| D12 | 定期クロールは再開せず新規で始める(中断状態は D6 で消える)。再開できるのは手動起動だけ | Issue の範囲どおり |

### 状態管理

| # | 決定 | 理由 |
| --- | --- | --- |
| D13 | 抽象 `CrawlStateStore` を新モジュール `crawl_state` に、実装 `OpenSearchCrawlStateStore` を `infrastructure/opensearch` に置き、`main.py` で注入する | OpenSearch の詳細を外に出さない。依存ルールの許可表に追加する |
| D14 | 索引は `loreley-crawl-state` の 1 つ。`opensearch-init` が作り、`dynamic: strict`。自動作成の対象から外す | 「索引は init が作る」方針を守り、誤ったマッピングでの自動作成を防ぐ |
| D15 | 記録は「実行(1 ソース 1 件)」「探索対象」「文書」の 3 種。対象の ID は `run_id`・種別・識別子のハッシュ。Connector 固有の値は ASCII の JSON 文字列として不透明に持つ | 重複登録を ID で防ぎ、孤立サロゲートも失わず戻せる |
| D16 | 書き込み順は「子の対象・文書の作成 → 全件の成功を確認 → 親の処理確定 → 進捗」。部分失敗があれば親を確定しない | どこで落ちても対象を失わず、最悪でも再処理で済む |
| D17 | 未処理の取り出しは、refresh の後に登録順で一定件数ずつ。完了判定は、refresh 後の件数で未処理 0 を確認してから行う | 反映遅延で完了と誤判定しない |
| D18 | 文書は「未処理として保存 → ストアから取り出して処理」の 1 経路にする。通常時と再開時で同じ | 再開専用の分岐を減らす |
| D19 | 集計(登録・スキップ・サイズ超過)はストアの記録から求める。メモリに置く既知 URL のキャッシュは上限つき | 件数に比例する保持をなくし、共通ナビのリンクによる無駄な書き込みを減らす |
| D20 | 消すのは、新規開始時・完了後・ソース削除時・Crawler 起動時。少量ずつ、所有権を確認しながら消す。完了後の削除に失敗しても、クロールの成功は変えない | 残りは次の機会に消える |

### Connector・画面

| # | 決定 | 理由 |
| --- | --- | --- |
| D21 | Connector は「1 対象を調べ、見つけた対象・文書・スキップを順に返す」役割にする。取り出し・保存・確定は共通処理が行う | 探索と状態管理の責務を分ける。待ち行列の仕様を FS に押し付けない |
| D22 | FS は途中のディレクトリを最初から走査し直す。走査と取得の前に、対象が root の中にあるかを実パスで確かめる。祖先の `st_dev`・`st_ino` は保存せず計算し直す | 中断中のリンク差し替えや再マウントで、root の外を読まない |
| D23 | チェックボックスの文言は Issue の案、初期値はオフ。補足に「設定や起動オプションが前回と違うときは、最初から始めます」と出す | D7・D8 を画面で伝える |
| D24 | ジョブの「再実行」ダイアログには再開指定を足さず、最初から始まることと再開の方法を 1 文で案内する | 再実行で中断状態が消えることに気づけるようにする |
| D25 | PR は 1 本。フェーズごとにコミットを分ける | 途中のマージができず、Connector のインターフェース変更は両 Connector を同時に変える必要がある |

前提: リリース前なので移行・後方互換のデータ対応はしない。既存の開発環境でも `opensearch-init` が新しい索引を作る。API は省略時 `false`。

## 4. 影響範囲

- **Crawler**(`apps/crawler/src/loreley_crawler/`)
  - 新規: `crawl_state/`、`infrastructure/opensearch/` の状態ストア
  - 変更: `connectors/interface`・`connectors/web`・`connectors/filesystem`、`documents/enumeration.py`、`crawl/`(`run`・`executor`・`start`・`tally`・`indexer_calls` ほか)、`jobs/`(`admission`・`records/job_record`)、`source_delete/executor.py`、`api/`、`config.py`、`main.py`
  - テスト: `tests/architecture/`(依存と書き込みのルール)、ストアの契約テスト、`tests/fakes/`
- **Admin API**(`apps/api`): 起動の本文、`requested`、Crawler クライアント、ジョブ詳細
- **Web**(`apps/web`): `dialogs/crawl-start`・`dialogs/job-rerun`、`features/jobs`、生成物(`openapi/`・`api/generated/`)、fixtures・E2E
- **基盤**: `infra/opensearch/`(スキーマ・init)、`deploy/compose/compose.yaml`、`scripts/`、`tests/integration/crawler`・`api`
- **Indexer**: 変更なし。必要になったら P3 の見直しゲートで扱う
- **設計書**(新しい版を作り、旧版は変えない)
  - 新規: `crawler/crawl-state-v0.1.md`、`opensearch/schema/loreley-crawl-state-v0.1.md`
  - 改訂: crawler の architecture・api・module-structure・design-decisions、connector の interface・web・file-system、`admin-api`、`ui-admin-functions`、UI 仕様の `sources`・`jobs`、`system-design`(必要なら `product-design` とフロントエンド設計)

## 5. フェーズ

### P0 準備(メイン)
- 本プランを保存し、`STATUS.md` を更新する

### P1 調査(`web-researcher`)
- 目的: ストアの書き込み・削除方式を、使用中の OpenSearch のバージョン(`infra/opensearch/Dockerfile`)で裏づける
- 論点:
  - Bulk の `create` の競合と部分失敗の返り方、応答が失われた後の再送
  - ID 指定の取得が refresh なしで最新を返すか
  - `delete_by_query` の分割実行と負荷。索引ごと削除する方式との比較
  - `refresh_interval` を止めて明示的に refresh する運用の注意点
- 出力先: `research/opensearch-crawl-state-store.md`
- 完了条件: 各論点に出典つきの結論があること。結果は P2・P4 で使う
- **ゲート**: D14・D16・D17・D20 が成り立つかをメインが確認し、崩れるものだけ見直す

### P2 設計(`system-designer`、画面は `web-ui-designer`)
- 4 章の設計書を起草する。`crawl-state-v0.1` に必ず含めるもの:
  - ストアの操作と契約(永続性・冪等性・整合性)、状態遷移、書き込み順
  - 停止位置ごとの再開動作の表(リンク抽出中、走査中、引き渡し、取得、登録、終了通知の前後、再開処理中)
  - 中断中の変更(追加・削除・更新・移動・再マウント・robots の変更)に対する保証範囲
  - ジョブ記録に足す項目(再開指定、新規か再開か、理由、再開元、引き継いだ件数)
- 画面は既存の部品とトークンの範囲で決める
- 完了条件: D1〜D24 がすべて設計書に反映されていること

### P3 設計レビュー(`document-reviewer`)
- 重点: 誤削除の経路、完了の誤判定、root 外へのアクセス、既存設計との矛盾、過剰な抽象化
- `system-designer` が指摘を反映して確定する。方式が変わったら該当部分を再レビューする
- **ゲート**: ユーザーには確認せず、変わった決定はメインが作業記録と PR 本文に残す。データの不可逆な破壊や認可の弱体化につながる案は採らない

### P4 性能ハーネスと変更前の計測(`code-implementer`、計測はメイン)
- 本体を変える前に、7 章のハーネスを作り、`4c58ed5` の数値を取る
- 変更後のコードでも動くよう、`main.assemble` を入口にする
- 完了条件: 7 章の「変更前」の値がそろっていること

### P5 共通基盤(`code-implementer`)
- `crawl_state`、テスト用のメモリ実装、OpenSearch 実装、索引定義・init・compose・設定、依存と書き込みのルール
- 同じ契約テストを両実装に通す。OpenSearch 固有のテスト: Bulk の部分失敗、応答の喪失、refresh 前の読み取り、版の競合、欠けた検索結果
- 完了条件: 検証コマンド A が成功

### P6 共通処理と両 Connector の移行(`code-implementer`)
順に進め、3 つがそろってからコミットする(途中では全体のテストが通らないため)。
1. インターフェース、共通の列挙ループ、文書の受け入れ、集計、偽 Connector
2. Web: 幅優先、`max_pages`、転送先の処理済み判定、スキップ理由の引き継ぎ
3. FS: 走査、実パスの確認、祖先の再計算

- 完了条件: 検証コマンド A が成功し、既存の列挙テストの期待値(順序・件数・スキップ)を変えていないこと。変えたものは理由を記録する

### P7 再開とライフサイクル(`code-implementer`)
- 再開の判定、`last-seen` の送り直し、未処理への戻し、完了・破棄の記録、掃除、ソース削除への組み込み、Crawler API の `resume_if_available`、ジョブ記録とログ
- **停止の総当たりテスト**: ストアと Indexer への操作の k 回目で強制終了させ、再開した結果が、中断なしの結果と一致することを全 k で確かめる。Web・FS の両方で、正常な文書・スキップ・サイズ超過・転送を含む小さなデータを使う。再開中の再停止も含める
- 個別のテスト: TTL を超えた中断、設定の変更、期限切れ、キャンセル後の再開、ロック競合、メンテナンス、`max_pages` 到達、中断中のファイル削除とリンク差し替え
- 完了条件: 検証コマンド A が成功

### P8 中間レビュー(`code-reviewer`・`test-reviewer`。並列)
- 対象: P5〜P7 の差分。削除とアクセス範囲に関わるので省略しない
- API・UI を載せる前に、中核の欠陥を直す

### P9 Admin API と Admin View(`code-implementer`)
- API: 起動の本文、`requested`、ジョブ詳細の再開情報
- Web: チェックボックス、再実行の案内文、ジョブ詳細の表示(新規か再開か、理由、再開元へのリンク、引き継いだ件数)、`npm run gen:api`
- 完了条件: 検証コマンド B・C が成功

### P10 結合テストと文書(`code-implementer`、README は `document-writer`)
- Crawler の結合テストに、Web・FS それぞれの「クロール中に `SIGKILL` → 起動 → 再開 → 完了」を追加する。確認するのは、文書の欠落・重複・誤削除がないこと、状態が掃除されること、検索結果に混ざらないこと
- 対象のコンテナは `loreley-it` プロジェクトに固定する
- README(crawler・api・web・compose・結合テスト)を更新する
- 完了条件: 検証コマンド D が成功

### P11 変更後の計測(メイン、調整は `code-implementer`)
- 7 章の「変更後」を測り、バッチ件数・refresh・削除方式の既定値を決める
- 結果を `docs/v0.x/test-results/crawler-performance.md` に書き、#128 への回答も含める
- **ゲート**: メモリが発見数に比例して増え続ける、または所要時間が実用に耐えないときは、P5・P6 に戻る

### P12 最終レビュー(並列)

| 担当 | 対象 |
| --- | --- |
| `code-reviewer` | P8 以降の差分と、P8 の指摘の修正 |
| `test-reviewer` | 同上。9 章の対応表に抜けがないか |
| `web-ui-reviewer` | 起動ダイアログ、再実行ダイアログ、ジョブ詳細。メインが独立した環境を起動し、テスト用ソースのクロール起動だけを許可する |
| `document-reviewer` | README・性能評価・設計書と実装の一致 |

- 渡すもの: 変更ファイルの一覧、比較基準 `4c58ed5`(P8 後の分は P8 完了時の SHA も)、`0000`、本プラン、確定した設計書
- `test-reviewer` の変異確認中は、結合テスト・E2E・Docker ビルドを動かさない

### P13 PR 作成と CI(メイン)
- 作業記録と `STATUS.md` を更新し、PR を作る。`ci-result` の成功を確かめる
- PR 本文: 決定事項(3 章)、残るリスク(10 章)、性能の比較、検証結果

### P14 タスクレビュー(`task-reviewer`)
- 複数フェーズで、削除に関わる高リスクな変更のため実施する
- P13 までの作業記録がそろってから、`agent_tasks/20261231_crawl_state_persistence/` 全体と実際の差分を渡す
- 修正したら push し、CI を再確認して完了とする

### 指摘への対応(P3・P8・P12・P14 共通)
- Critical / Important: 修正し、同じレビュアーが再レビューする。解消するまでフェーズを完了にしない。P14 の指摘は該当フェーズに戻す
- Suggestion / Nitpick: 対応するかを判断し、作業記録に残す
- 再検証の範囲は、`task-workflow.md` の「検証と再検証」の表に従う

## 6. テスト方針と検証コマンド

| 記号 | 場所 | コマンド |
| --- | --- | --- |
| A | `apps/crawler` | `uv run pytest`、`uv run ruff check`、`uv run ruff format --check` |
| B | `apps/api` | 同上 |
| C | `apps/web` | `npm run gen:api:check`、`typecheck`、`lint`、`format:check`、`build`、`test`、`npx playwright test tests/e2e/admin/ tests/e2e/infrastructure/` |
| D | ルート | `scripts/run-crawler-integration-test.sh`、`scripts/run-api-integration-test.sh`(同時に実行しない) |

- E2E を `admin/` 全体にするのは、API の生成物と fixtures を変えるため(E2E ルールの表)
- CI に任せるもの: E2E 全件、Indexer・MCP・Chat の結合テスト、実バックエンドのスモーク
- ポート 9203 や E2E のポートが使用中なら、ほかのコンテナ・プロセスは止めずに報告する

## 7. 性能評価

- **構成**: Crawler を単独のプロセスで動かし、Indexer は偽物、OpenSearch は実物(専用の compose プロジェクト、ヒープは既定の 512 MB)。変更前は `4c58ed5` の git worktree で測る
- **条件**

| 対象 | 小 | 大 |
| --- | --- | --- |
| Web(ローカルの合成サイト) | 発見 1 万 URL | 発見 10 万 URL |
| FS(合成ツリー) | 1 万ファイル・1 千ディレクトリ | 10 万ファイル・1 万ディレクトリ |

- Web は 1 ページのリンクを多くし、要求数を抑えて発見数を増やす。共通ナビのリンクも入れ、重複登録の負荷を見る
- **測る値**: Crawler のピーク RSS、所要時間、OpenSearch のヒープ・CPU・索引サイズ・書き込み件数、クロール中の検索の応答時間、状態の削除時間
- **比べる設定**: 取り出し件数、確定の間隔、refresh の方式、削除方式。大の条件で 2〜3 通りに絞る
- **判定**: 小から大へのピーク RSS の増加が、変更前より明確に小さく、発見数に比例しないこと。所要時間は増える見込みなので、増加率と実サイトの要求間隔に対する割合を示す
- **限界**: 1 台での合成データの結果で、実サイト・実ファイルサーバーの値ではない。報告書に明記する

## 8. タスク・PR の分割

分けない(D25)。インターフェース・両 Connector・削除の整合は一体で、途中の状態では再開を安全に公開できない。レビューの負担は、フェーズごとのコミットと P8 の中間レビューで抑える。

## 9. 受け入れ基準との対応

| 受け入れ基準 | 実装 | 確認 |
| --- | --- | --- |
| Web のメモリ改善を実測 | P5・P6 | P4・P11 |
| FS で文書 ID を全件保持しない、性能を評価 | P5・P6 | P4・P11 |
| 初回・再クロールで現行と同じ結果、件数上限で捨てない | P6 | 既存の列挙テスト、P10 |
| 強制停止後に Admin View から再開して完了 | P7・P9 | P10 の `SIGKILL` テスト、画面の E2E |
| 各停止位置で欠落・重複・誤削除なし、変更時の保証範囲 | P7 | 停止の総当たり、個別テスト、P10 |
| 指定なし・対象なしは新規クロール | P7・P9 | 単体、API の結合テスト |
| 設定の不整合・ロック競合で不正な再開なし | P7 | 単体 |
| 部分失敗・反映遅延で完了扱いしない | P5・P7 | ストアの障害テスト、件数の照合 |
| 状態の整理、履歴と検索への影響なし | P7 | 単体、P10 |
| 両 Connector が共通基盤を利用、責務の分離 | P5・P6 | 依存ルールのテスト、P8 |
| OpenSearch への直接依存なし、差し替え可能 | P5 | 依存ルール、両実装の契約テスト |
| 設計書・README・compose・テストの更新 | P2・P10 | P3・P12 |

## 10. リスクと対策

| リスク | 対策 | 残るもの(PR に書く) |
| --- | --- | --- |
| 再開時の誤削除 | D3、件数照合、停止の総当たり | 中断中に消えた文書は、次のクロールと TTL まで検索に残る |
| 速度の低下 | まとめ書き、上限つきキャッシュ、P11 のゲート | ローカルの合成条件では遅くなる見込み |
| OpenSearch の負荷で検索が遅くなる | 専用の索引、明示的な refresh、P11 で測定 | 単一ノードなので影響は 0 にならない |
| 再開の最初に全文書の `last-seen` を送る | まとめて送り、途中の取り消しに応じる | 文書が多いと、再開直後に進まないように見える。ログで件数を示す |
| 定期クロールや再実行で中断状態が消える | D12・D24 の案内 | 定期実行の前に手動で再開する必要がある |
| 停止直前の数件は再取得・再要求される | 冪等な登録 | 対象サイトへの要求が少し増える |
| 状態に URL・相対パスが入る | 認証値を含む URL は従来どおり除外。`backend` 内だけに置き、ログの制約を保つ | 管理者は OpenSearch の画面から参照できる |
| 差分が大きい | コミットの分割、中間レビュー | レビューの負担 |

ロールバック: PR を revert する。残った `loreley-crawl-state` は旧版では使われず、手動で消せる。

## 11. 未解決事項

- 取り出し件数・確定の間隔・refresh・削除方式の既定値は、P1 と P11 の結果で決める
- `product-design` の改訂が要るかは、P2 で判断する
