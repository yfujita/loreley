# Crawler モジュール構成設計書 v0.12(v0.8〜v0.11 への追補: クロール状態の永続化と途中再開)

- 版: v0.12
- 更新日: 2026-12-31
- 前版: `crawler-module-structure-v0.11.md`(変更しない)。v0.8〜v0.10 も変更しない
- 本書の形: **追補**(v0.11 と同じ形)。モジュール構成は **v0.8〜v0.11 と本書の 5 つを組で読む**。食い違うところは、新しい版を優先する。本書にない節は、それを持つ最も新しい版のまま。見出しの番号は v0.8 の節番号を指す。
- 出典: タスク `20261231_crawl_state_persistence`(GitHub Issue #179)の要件定義 0000 と、作業プラン 0001 の D13・D21。動作の正本は `crawl-state-v0.1.md`(以下 crawl-state)、`crawler-architecture-v0.10.md`、`connector/connector-interface-v0.9.md`。
- v0.12 の改訂の要点:
  - モジュール `crawl_state`(ストアの抽象と型)を足し、実装を `infrastructure/opensearch` に置く。
  - `crawl` に、探索のループ・再開・掃除を足す。
  - 依存ルール R2・R3・R7 と、その機械検査を改める。
- 変更した節: 3章、4.4、4.5、4.6、4.7、4.8、4.10、5章(R2・R3・R7)、7.3。

本書で使う区分: 「確定」は 0000 の要件、「採用した案」は、プランの決定と本書で決めた細部で、ユーザーの包括指示(承認は不要)に基づくもの。個別の内容をユーザーが確認したものではない。コードの事実は main `4c58ed5` の時点。

---

## 3章 への追記(ファイルの一覧)

| 場所 | 新規・変更 | 内容 |
| --- | --- | --- |
| `crawl_state/models.py` | 新規 | 型と `STATE_FORMAT_VERSION`(crawl-state の 3.1) |
| `crawl_state/store.py` | 新規 | 抽象クラス `CrawlStateStore`(同 3.2・3.3) |
| `infrastructure/opensearch/crawl_state_store.py` | 新規 | `OpenSearchCrawlStateStore`(同 3.4) |
| `infrastructure/opensearch/bulk_write.py` | 新規 | Bulk の `create`・版つき `index` の送信と、項目ごとの結果の判定。状態ストアだけが使う |
| `crawl/exploration.py` | 新規 | 探索のループ、手元の列、保存待ち、`find_visited`(同 4章) |
| `crawl/resume.py` | 新規 | 再開の判定(純関数)と、新規・再開の開始(同 5章) |
| `crawl/state_cleanup.py` | 新規 | `CrawlStateCleaner`(同 8章) |
| `crawl/run_record.py` | 新規 | `RunRecord`(1 つのジョブが進める実行の記録の読み書き)と、状態ストアの操作を丸ごと再試行する `call_store`(同 4.3・5.4・5.5・6章) |
| `infrastructure/opensearch/crawl_state_records.py` | 新規 | 記録の ID と、`crawl_state` の型との相互の変換。I/O を持たない(スキーマの 3章・4章) |
| `tests/fakes/crawl_state_store.py` | 新規 | `MemoryCrawlStateStore`。同じ契約テストを通す |

---

## 4.4 `jobs` への追記

- `admission.py`・`records/job_record.py`: 受付が `resume_if_available` をジョブ記録に書く。`accept_manual_crawl` にキーワード専用の引数を足す。
- `context.py`: `resume` を書くのは、既存の `update` でよい。
- `records_facade.py` の `JobHistory` に、`has_succeeded(job_id, *, retrier) -> bool` を足す。ジョブ記録を ID で読み、`succeeded`・`partially_succeeded` なら真、記録がなければ偽(crawl-state の 5.2 の順 2)。
- `runner.py`: `between_jobs: Callable[[Callable[[], bool]], bool]`(停止の要求を調べる関数を受け取り、残りがあれば真を返す)を受け取る。最初の走査の前と、ジョブのロックを解放した後に呼ぶ。真を返したら、次の走査の前にもう一度呼ぶ。例外は WARN にして走査を続ける。`jobs` は中身を知らない(`main.py` が `CrawlStateCleaner` を渡す)。
- `records/purge.py`・`records_facade.py`: `should_delete(document_id)` を、`select_deletable(document_ids) -> Collection[str]` に変える。走査の 1 ページごとに呼ぶ。1 件ずつの判定だと、件数分の読み取りになるため。

## 4.5 `crawl` への追記

| ファイル | 変更 |
| --- | --- |
| `start.py` | `Compatibility` を作って `PreparedCrawl` に入れる。`connector_config` は、ダイジェストを作るだけで外に出さない(R11) |
| `run.py` | 列挙の読み取り(`_open_enumeration`・`_read_chunk`)を `exploration.py` に移す。開始・再開・完了の段階を足す |
| `executor.py` | 段階の順(architecture v0.10 の 4.5)。失敗の理由から `unresumable` にするかを決める |
| `tally.py` | ID の集合をなくし、件数だけにする。`RunTotals` から初期値を作れるようにする |
| `batch_registration.py`・`fetch_stage.py`・`outcomes.py` | 文書の結果を `exploration.py` の保存待ちに渡す。再送の結果を数え直さないための集合は、1 バッチの中だけで持つ |
| `indexer_calls.py` | `report_last_seen` が `not_found` の ID を返す |
| `finish_notice.py` | 変えない。ID の一覧は、呼び出し側がストアから読んで渡す |
| `dependencies.py`・`settings.py` | `CrawlStateStore` と、crawl-state の 10章の設定を足す |
| `skip_counter.py` | 再開でやり直した分の失敗を、連続に数えずに別に数える。上限の件数になるたびに、データソースの確認が要ると示す(crawl-state の 5.6) |
| `failure.py` | `CrawlFailure` に `unresumable_reason`(実行の記録に残す、再開できない理由。同 2.2.1)を足す |

## 4.6 `source_delete` への追記

`dependencies.py` に `CrawlStateStore` を足し、順 3 の後に消す(crawl-state の 8章)。

## 4.7 `documents` への追記

- `DocumentEnumeration`(ストリームの包み)をなくす。残すのは、状態を持たない 2 つの関数: `DocumentRef` に識別子の規則を適用して `EnumeratedDocument` か `InvalidExternalId` にする `admit_document`、Connector が返した値の形を検査する `check_exploration_item`。
- 重複・衝突・文書数の上限の判定は `crawl/exploration.py` に移る。`EnumerationTooLargeError`(と `documents/errors.py`)はなくし、上限の超過は `crawl/exploration.py` が `CrawlFailure`(`enumeration_too_large`。`unresumable_reason` つき)を送出する。
- `documents` は `crawl_state` に依存しない。型の変換は `crawl` が行う。

## 4.8 `infrastructure/opensearch` への追記

- `OpenSearchCrawlStateStore` は、クライアントと索引名を受け取る。`Repository` は変えない。
- refresh の確認は、状態ストア用に別に置く(`client_calls.refresh_index` は変えない)。

## 4.10 `connectors` への追記

- `interface/`: `connector.py`・`models.py`・`__init__.py` を interface v0.9 の 3.2 に合わせる。
- `web/enumeration.py`・`filesystem/enumeration.py`: ストリームをセッションに置き換える。`web/classify.py` の `PageFailure` に、`failure` の文字列との相互の変換を足す。`filesystem/paths.py` に実パスの確認を置き、列挙と取得の両方から使う。`filesystem/fs_ops.py` の `FsOps` に `realpath_strict` を足す(FS v0.8 の 4.7)。

`main.py`: `OpenSearchCrawlStateStore` を作り、`CrawlDependencies`・`SourceDeleteDependencies`・`CrawlStateCleaner` に渡す。保存先を選ぶのは、この 1 か所だけ(確定。CS-K-3)。

---

## 5章 の改め(依存ルール。採用した案。CM-P-48)

許可表(`tests/architecture/dependency_rules.py` の `ALLOWED`)の変更:

| モジュール | 足す依存先 | 理由 |
| --- | --- | --- |
| `crawl_state`(新規) | なし(`common` だけ) | 抽象と型だけの葉 |
| `crawl`、`source_delete` | `crawl_state` | R3 の「アプリケーション機能どうしの依存」に 2 本足す |
| `infrastructure.opensearch` | `crawl_state` | **R2 の例外**。抽象を実装するため。`crawl_state` は何にも依存しないので、循環しない |
| `main` | `crawl_state` | 組み立て |

- `crawl` は、これまでどおり `infrastructure.opensearch` に依存しない。`connectors`・`documents`・`api` は `crawl_state` に依存しない。
- `config` は、`crawl` の設定型を通して値を渡すので変えない。
- ほかの部品(`Repository`)の抽象が `infrastructure` の中にあるのと、置き場が違う。状態ストアの抽象は `crawl` の言葉(実行・対象・文書)で書かれていて、保存の技術の側に置くと依存の向きが逆になるため。

**R7(書き込み)**の改め。`tests/architecture/test_write_rules.py`:

- 書いてよい索引に `loreley-crawl-state` を足す。書いてよい場所は `crawl_state_store.py`(`bulk_write.py` を通す)だけ。
- Bulk を呼んでよい場所に `bulk_write.py` を足す。`bulk_write.py` の操作は、`create` と、版の条件がある `index` だけ。削除は既存の `bulk_delete.py` を使う。
- `update`・`delete_by_query` の禁止、`main.py` が作る `Repository` の数(3 つ)は変えない。

---

## 7.3 への追記

| ID | 区分 | 内容 | 本書 |
| --- | --- | --- | --- |
| CM-P-48 | 採用した案(プラン D13) | 抽象を `crawl_state` に、実装を `infrastructure/opensearch` に置く。`infrastructure.opensearch` → `crawl_state` を許す。代わりの案: 抽象も `infrastructure` に置く。`crawl` が OpenSearch のモジュールに依存することになる | 3章、5章 |
| CM-P-49 | 採用した案 | 掃除を、Job Runner が受け取る関数として渡す。代わりの案: 専用のスレッドを足す。ストアへの呼び出しが並行し、「書き手は 1 スレッド」の前提が崩れる | 4.4 |
| CM-P-50 | 採用した案 | スキップ記録の整理の判定を、ページごとにまとめる | 4.4 |

## README に書く内容(`apps/crawler/README.md`)

- 途中再開の使い方と、新規になる条件(crawl-state の 5.2)。
- 中断中に取得元が変わったときの保証の範囲(同 7.1)。
- 定期起動・再実行で、中断した状態が消えること。
- 環境変数(同 10章)と、索引 `loreley-crawl-state` を `opensearch-init` が作ること。
- 次のときは、再開せず新規で起動すること: 中断中にソースが大きく変わり、再開では取り込めない(再開で調べ直すスキップは連続の上限に数えないので、失敗し続ける項目があっても再開は完了する)。ファイル共有を別のものに替えた。索引 `loreley-crawl-state` の破損が疑われる(同 6.4)。
