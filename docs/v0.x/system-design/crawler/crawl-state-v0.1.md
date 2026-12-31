# クロール状態の永続化と途中再開 設計書 v0.1

- 版: v0.1
- 更新日: 2026-12-31
- 前版: なし(新規)
- 位置づけ: Crawler が、クロールの途中の状態を保存し、後のジョブで途中から再開する仕組みの**正本**。ストアの操作と契約、状態遷移、書き込み順、再開の条件と手順、停止位置ごとの動作、掃除を定める。
- 出典: タスク `20261231_crawl_state_persistence`(GitHub Issue #179)の要件定義 `agent_tasks/20261231_crawl_state_persistence/0000-requirements-definition.md`(以下「0000」)、作業プラン `0001-work-plan.md`(以下「プラン」)の D1〜D24、OpenSearch の調査 `research/opensearch-crawl-state-store.md`(以下「調査」)。
- ほかの正本との分担:

| 内容 | 正本 |
| --- | --- |
| 索引のマッピング、記録の ID | `../opensearch/schema/loreley-crawl-state-v0.1.md`(以下「スキーマ」) |
| Connector の型と列挙の契約 | `connector/connector-interface-v0.9.md`(以下 interface v0.9) |
| Web・FS の探索の規則 | `connector/connector-web-v0.10.md`、`connector/connector-file-system-v0.8.md` |
| ジョブ記録の項目 `resume_if_available`・`resume`、処理フローの手順番号 | `crawler-architecture-v0.10.md`(以下 architecture v0.10) |
| ファイルの配置、依存ルール | `crawler-module-structure-v0.12.md` |
| 起動 API | `crawler-api-v0.8.md`、`../api/admin/admin-api-v0.9.md` |

本書で使う区分: 「確定」は 0000(ユーザーが起票した Issue の本文)の要件。「採用した案」は、プランの決定と、本書で決めた細部で、ユーザーの包括指示(承認は不要)に基づいて採用したもの。**個別の内容をユーザーが確認したものではない**。「未決」は、性能の計測(プランの P11)で決めるとしたもの(計測の結果は 12.3)。コードの事実は main `4c58ed5` の時点。

ID: CS-K(確定)、CS-P(採用した案)、CS-U(未決)。一覧は 12章。

---

## 1. 目的と全体像

- Crawler のメモリを、発見した URL・列挙した文書の数に比例させない(確定。CS-K-1)。
- プロセスが落ちても、管理者の指定で、保存した進捗から続きを実行できる(確定。CS-K-2)。
- 状態の保存先を差し替えられる(確定。CS-K-3)。

用語:

| 用語 | 意味 |
| --- | --- |
| 実行(run) | 1 回の論理的なクロール。中断と再開をまたいで続く。`run_id` で識別する |
| 試行 | 実行を進めたジョブ 1 つ。最初の試行が 1 |
| 探索対象(target) | Connector が調べる単位。Web は URL、FS はディレクトリ。文書とは限らない |
| 文書 | 列挙で見つかった文書。取得・登録の状態を持つ |
| 確定 | 探索対象・文書の状態を「未処理」以外にすること |

構成:

```
CrawlRun(crawl) ── CrawlStateStore(crawl_state。抽象) ◁── OpenSearchCrawlStateStore(infrastructure)
   │                                                        MemoryCrawlStateStore(テスト)
   └─ EnumerationSession(connectors.interface。抽象) ◁── Web / FS
```

- Connector は 1 つの対象を調べて結果を返すだけで、ストアを知らない(確定。CS-K-4)。取り出し・保存・確定・再開は `crawl` が行い、両 Connector で共通。
- 終了したジョブは `running` に戻さない。新しいジョブが `run_id` を引き継ぐ(採用した案。CS-P-1)。履歴・ロック・起動時の回復を変えずに済む。
- `run_id` は、実行を始めたジョブの `job_id` と同じ値。Indexer に渡す `crawl_id` は、これまでどおり今のジョブの `job_id`(Indexer は変えない)。

---

## 2. 状態

### 2.1 記録の種類

| 種類 | 件数 | 主な項目(全項目はスキーマの 3章) |
| --- | --- | --- |
| 実行 | 1 ソースに 1 件 | `run_id`、最後のジョブ、試行回数、再開の可否、互換性の判定に使う値、ジョブが数えた列挙数、日時 |
| 探索対象 | 実行 × 発見した対象 | キー、登録順の連番 `seq`、状態 |
| 文書 | 実行 × 列挙した文書 | `document_id`、規則適用前の `external_id`、`locator`、連番 `seq`、状態、登録結果 |

- 1 ソースに保存する実行は 1 つ(採用した案。CS-P-2)。新しい実行を始めると、実行の記録を置き換える。古い実行の対象・文書は、`run_id` が違うので混ざらず、掃除(8章)で消える。
- 探索対象の状態と文書の状態は独立している。ディレクトリや noindex のページは、文書を作らずに確定できる(確定。CS-K-5)。

### 2.2 実行の状態

| 状態 | 意味 |
| --- | --- |
| 記録がない | 中断した実行はない |
| `active` | 実行中、または中断した。再開できる |
| `unresumable` | 再開できない。理由 `unresumable_reason` を持つ |

| 遷移 | 条件 |
| --- | --- |
| (なし・`active`・`unresumable`)→ `active`(新しい `run_id`) | 新規クロールの開始通知が成功した後 |
| `active` → `active`(同じ `run_id`、試行 +1) | 再開の開始通知が成功した後 |
| `active` → 記録の削除 | 終了通知 `enumeration_completed` の 202 を受けた |
| `active` → `unresumable` | 2.2.1 の失敗、または期限切れ(掃除のとき) |
| 任意 → 記録の削除 | ソース削除 |

「完了」という状態は持たず、記録を消すことで表す(採用した案。CS-P-3)。再開の対象から外れることが、記録の有無だけで決まる。どの実行だったかは、ジョブ記録の `resume.run_id` に残る。

#### 2.2.1 再開できない終わり方(採用した案。CS-P-4)

| `unresumable_reason` | いつ |
| --- | --- |
| `external_id_collision` | 識別子の衝突 |
| `enumeration_too_large` | 文書数の上限の超過 |
| `document_id_mismatch` | Indexer の `document_id` との不一致 |
| `state_count_mismatch` | 6.4 の件数の確認の失敗。保存した状態が欠けている疑いがあるので、使い回さない(Indexer の削除結果の理由 `count_mismatch` とは別のもの) |
| `expired` | 最終更新から再開できる期間を過ぎた |

- これ以外の終わり方(異常終了、停止、Indexer・Store の障害、列挙の失敗、連続スキップの上限、取り消し、メンテナンス、ロックの喪失・解放)は `active` のままで、再開できる。
- 取り消したジョブも再開できる。再開は管理者が毎回選ぶので、取り消しの意図に反しない。
- `unresumable` にする書き込みに失敗しても、ジョブの結果は変えない(WARN だけ)。その実行を再開しても、削除には進まない。
  - `external_id_collision`・`enumeration_too_large`・`document_id_mismatch`: 再開したジョブが、同じ理由でもう一度失敗する(上限の超過は 4.1 の準備でも調べる)。
  - `state_count_mismatch`: **同じ失敗にはならない**。再開すると、欠けた記録どうしを比べて一致してしまうため。代わりに、先に保存しておいた列挙数(6.4)と比べて、再開しない(5.2 の順 8)。

### 2.3 探索対象の状態

| 状態 | 意味 |
| --- | --- |
| `pending` | 未処理 |
| `done` | 調べ終えた(文書がない、robots の拒否、404 などの正常な除外を含む) |
| `skipped` | 調べた結果、スキップ(`EnumerationSkip`)が 1 件以上あった |

付随する項目:

| 項目 | 意味 |
| --- | --- |
| `visited` | 応答を見て処理済みにした。Web が、転送先を処理済みとみなすかの判定に使う。FS は常に偽 |
| `failure` | 応答を見てスキップと決めた理由。Connector だけが解釈する文字列。なければ null |
| `counted` | 処理量の上限(Web の `max_pages`)に数えた |
| `secret_url_excluded_count` | この対象を調べて、新しく数えた「認証値を含むため除いた URL」の件数 |
| `is_retry` | 再開で `skipped` から戻し、まだ確定していない(再試行の印。5.6) |

```
pending ──調べた(スキップなし)──▶ done
   │  ▲
   │  └──再開時に戻す───────── skipped
   └──調べた(スキップあり)─────▲
```

- FS のディレクトリは、エントリを 1 件でも判定できなければ `skipped` にする。再開時に、そのディレクトリを丸ごと調べ直す。見つかった子のうち、確定済みのものは調べ直さない(4.2)。
- 1 つの対象を調べて複数のキーが確定することがある(Web の転送の途中と最終の URL)。**対象がスキップなら、この探索で確定する、または置き換えるキーをすべて `skipped`** にする。再開時に同じ条件で調べ直すため。前から `visited` が真のキーは変えない。
- リンクで見つかっておらず、転送先としてだけ現れた URL も、スキップなら再開時に `pending` に戻す。転送元を先に調べる(`seq` が小さい)ので、転送が前と同じなら、その結果で確定し、二重には調べない。転送が変わったときは、単独で 1 回調べる。消さずに残すのは、後で見つかったリンクが、記録があることを理由に登録を省かれているかもしれないため。
- 確定済みのキーは、原則として変えない。例外は、応答を見ずに確定した対象(`visited` が偽。接続の失敗によるスキップ、robots の拒否)が、別の対象の転送先として応答を返したとき。その応答の結果で置き換える(現在の `_processed` の動作と同じ)。

### 2.4 文書の状態

| 状態 | 意味 | 再開時 |
| --- | --- | --- |
| `pending` | 取得・登録を終えていない | そのまま処理する |
| `registered` | Indexer が `status: ok` を返した。`change`・`extract_failed` を持つ | `last-seen` を送り直す。`not_found` なら `pending` に戻す |
| `oversize` | 原本サイズ超過 | `last-seen` を送り直す。状態は変えない |
| `skipped` | 取得か登録でスキップした | `pending` に戻す |
| `invalid` | 識別子エラー。`document_id` がない | そのまま。件数と例だけに使う |

- 再開で `skipped` から戻した文書は、次に結果を書く(`settle_documents`)まで `is_retry` が真(5.6)。`last-seen` の `not_found` で戻した文書には、印を付けない。

- `oversize` にも `last-seen` を送る理由: 以前の版が検索インデックスにある文書は、Indexer が「見つかった文書」に数える。送らないと件数の照合が合わず、削除が止まる。`not_found` は、索引にない正常な場合なので戻さない。

---

## 3. ストアのインターフェース(`crawl_state`)

### 3.1 型

`crawl_state/models.py`。すべて frozen dataclass か StrEnum。

```python
STATE_FORMAT_VERSION = 1          # 上げる条件は、この下の箇条

class TakeOrder(StrEnum):         # connectors.interface の ExplorationOrder から crawl が写す
    OLDEST_FIRST; NEWEST_FIRST
class RunStatus(StrEnum):         ACTIVE; UNRESUMABLE
class TargetStatus(StrEnum):      PENDING; DONE; SKIPPED
class DocumentStatus(StrEnum):    PENDING; REGISTERED; OVERSIZE; SKIPPED; INVALID
class RegisteredChange(StrEnum):  CREATED; UPDATED; UNCHANGED

class RunRef:        source_id: str; run_id: str
class Compatibility: # 再開してよいかを比べる値(5.2)
    format_version: int; connector_type: str; connector_config_digest: str
    force_delete: bool; rewrite_mode: bool; max_raw_bytes: int
class RunState:
    ref: RunRef; job_id: str; attempt: int; status: RunStatus; unresumable_reason: str | None
    compatibility: Compatibility; started_at: datetime; updated_at: datetime
    expected_enumerated_count: int   # ジョブが数えた列挙数(6.4)。新規は 0
class StoredRun:     state: RunState; version: object        # version はストアだけが解釈する
class MalformedRun:  version: object                         # 記録はあるが、形式を読めない

class NewTarget:         key: str; seq: int
class TargetSettlement:  # seq は、記録がなくて作るときだけ使う
    key: str; seq: int; status: TargetStatus   # DONE か SKIPPED
    visited: bool; failure: str | None; counted: bool; secret_url_excluded_count: int
class KnownTarget:       status: TargetStatus; visited: bool; failure: str | None
class PendingTarget:     key: str; is_retry: bool

class NewDocument:       document_id: str; external_id: str; locator: str
                         size_hint: int | None; display_name: str | None; seq: int
class InvalidDocument:   external_id: str; display_external_id: str; error_message: str; seq: int
class PendingDocument:   # NewDocument と同じ項目と、is_retry: bool
class DocumentOutcome:   document_id: str; status: DocumentStatus    # INVALID 以外
                         change: RegisteredChange | None; extract_failed: bool
class AddedDocuments:    added_count: int; collided: NewDocument | None

class RunTotals:
    pending_targets: int; counted_targets: int; secret_url_excluded_count: int
    pending_documents: int; created: int; updated: int; unchanged: int; extract_failed: int
    skipped: int; oversize: int; invalid: int; max_seq: int       # 記録がなければ 0
    # enumerated(導出)= pending_documents + created + updated + unchanged + skipped + oversize
```

- `key`・`external_id`・`locator` は、FS の孤立サロゲートを含みうる `str`。ストアは、書いた値と同じ `str` を返す。
- `STATE_FORMAT_VERSION` は、次のどれかを変えたら上げる。どれも `connector_config` に現れないので、上げ忘れると、違う規則で作った状態を黙って再開する。
  - 状態の形式(項目、`failure` の中身)
  - Web の URL の正規化
  - `external_id` の規則、`document_id` の算出
  - 範囲の規則(Web の範囲の判定、既定で除く拡張子。FS の既定の拡張子、隠しファイル・リンクの判定)

### 3.2 操作

`crawl_state/store.py` の `CrawlStateStore`(抽象クラス)。

| 操作 | 内容 |
| --- | --- |
| `load_run(source_id) -> StoredRun \| MalformedRun \| None` | 実行の記録を ID で読む |
| `list_runs() -> list[StoredRun]` | 全ソースの実行の記録(掃除用)。形式を読めないものは含めない |
| `save_run(state, *, expected) -> StoredRun` | `expected`(`StoredRun`・`MalformedRun`・None)が None なら作成、あればその版のときだけ置き換える |
| `remove_run(run) -> None` | その版のときだけ消す。すでになければ成功 |
| `add_targets(ref, targets) -> dict[str, PendingTarget]` | `pending` で作る。同じキーがあれば**何もしない**(状態を問わない)。渡したキーのうち、**呼び出しの後に `pending` であるもの**を、キーで引ける形で返す(今回作ったものと、前からあって未処理のもの。後者は再試行の印も返す) |
| `find_target(ref, key) -> KnownTarget \| None` | キーで読む |
| `settle_targets(ref, settlements)` | `pending` なら確定する。記録がなければ、確定した状態で作る。確定済みで `visited` が偽の記録は、`visited` が真の確定でだけ置き換える(`counted` は論理和、`secret_url_excluded_count` は合計)。それ以外の確定済みは変えない |
| `take_pending_targets(ref, *, limit, order) -> list[PendingTarget]` | `pending` を `seq` の順(古い順か新しい順)に、最大 `limit` 件 |
| `add_documents(ref, documents) -> AddedDocuments` | `pending` で作る。同じ `document_id` があれば、`external_id` が同じなら重複として無視、違えば `collided` に入れる |
| `add_invalid_documents(ref, documents)` | `invalid` で作る。同じ `external_id` があれば何もしない |
| `settle_documents(ref, outcomes)` | 状態と登録結果を書く。`status=PENDING` は未処理に戻す。**記録がない `document_id` があれば、作らずに `DocumentRecordMissingError`**(`StoreUnexpectedResponseError` の派生。記録の欠落を隠さないため)。この例外で失敗した実行は `unresumable`(`state_count_mismatch`)にする |
| `take_pending_documents(ref, *, limit) -> list[PendingDocument]` | `pending` を `seq` の古い順に |
| `find_document_statuses(ref, document_ids) -> dict[str, DocumentStatus]` | ID で読む。ないものは入れない |
| `iterate_document_ids(ref, status) -> Iterator[list[str]]` | その状態の `document_id` を、`seq` の古い順にページで返す |
| `list_invalid_documents(ref, *, limit) -> list[InvalidDocument]` | 古い順に最大 `limit` 件(警告の例) |
| `return_skipped_to_pending(ref, *, limit) -> int` | `skipped` の対象と文書を、合わせて最大 `limit` 件 `pending` に戻し、付随する項目を初期値に戻して、再試行の印を付ける。印は、確定(`settle_*`)するまで保たれる。戻した件数を返す |
| `summarize(ref) -> RunTotals` | 件数 |
| `delete_unreferenced_items(*, limit) -> int` | `active` な実行のものでない対象・文書を、最大 `limit` 件消す |
| `delete_source(source_id, *, limit) -> int` | **先に実行の記録を消し**(なければ何もしない)、次にそのソースの対象・文書を最大 `limit` 件消す。消した対象・文書の件数を返す。途中で落ちても、欠けた `active` な実行が残らない |

`limit` を持つ書き込みは、呼び出し側が 0 になるまで繰り返す。1 回ごとに取り消し・所有権を確認できる。

### 3.3 契約(両方の実装が満たす。採用した案。CS-P-5)

1. **永続性**: 書き込みの操作が正常に戻ったら、渡した全件が、プロセスが落ちても残る。1 件でも確かめられなければ例外を送出する。その場合も、一部は書かれていることがある。
2. **冪等性**: どの書き込みも、例外の後や、プロセスの再起動の後に、同じ引数でもう一度呼んでよい。結果は 1 回呼んだときと同じになる。`add_documents` の `added_count` も、`seq` で自分が作ったものを見分けて同じ値を返す。
3. **前の書き込みが見える**: 読み取り(件数を含む)は、それより前に正常に戻った書き込みをすべて反映する。**前のプロセス(別のインスタンス)の書き込みを含む**。反映できないときは、古い結果を返さずに例外を送出する。
4. **上書きしない**: `add_*` は既存の記録を変えない。確定した対象は、`return_skipped_to_pending` 以外では `pending` に戻らない。
5. **欠けた結果を返さない**: 読み取りの一部が失敗したら、残りを返さずに例外を送出する。「ない」と「読めない」を区別する。
6. **例外**: 一時的な異常は `StoreUnavailableError`、直らない異常は `StoreUnexpectedResponseError`(`common/errors.py`)。内部では再試行しない。呼び出し側が `Retrier`(既存の 3 回)で操作を丸ごと再試行する。
7. **呼び出し元**: Job Runner のスレッドだけが、直列に呼ぶ。

`remove_run`・`save_run` で版が合わないときは、読み直して、自分が書こうとした内容になっていれば成功、そうでなければ `StoreUnavailableError("conflict")`。

### 3.4 OpenSearch 実装(`OpenSearchCrawlStateStore`)

インターフェースの外には出さない(確定。CS-K-3)。根拠は調査の論点 1〜4。

| 契約 | 実現 |
| --- | --- |
| 永続性 | Bulk の後、`items[]` を全件調べる(HTTP 200 でも部分失敗がある)。`create` の 409 は「すでにある」。429・5xx が 1 件でもあれば `StoreUnavailableError("bulk_incomplete")`、それ以外のエラーは `StoreUnexpectedResponseError` |
| 上書きしない | `create`、または `if_seq_no`・`if_primary_term` つきの `index` だけを使う。`update`・`delete_by_query` は使わない(既存の書き込みルールのまま) |
| 確定(`settle_*`) | `_mget` で今の内容と版を読む → `create` か版つき `index` を Bulk で送る → 409 の項目だけ読み直す。3 回で解消しなければ `StoreUnavailableError("conflict")`。望む状態になっている項目は書かない |
| `add_targets` の戻り値 | 作れた項目は `pending`。409 の項目だけ `_mget` で状態を読む。読めなければ例外 |
| `add_documents` の重複・衝突 | 409 の項目だけ `_mget` で読み、`external_id` を比べる。`seq` が渡した値と同じなら、応答を失った自分の書き込みなので `added_count` に数える |
| 前の書き込みが見える | ID での読み取りは realtime の `_mget`・`GET`。検索・集計(`list_runs` を含む)は、「未 refresh」の印があれば、先に refresh する。印は、**インスタンスを作ったときに付いていて**(前のプロセスの書き込みがありうる)、書き込みと削除の**要求を送る前**に付ける。例外で終わっても消さない(一部は書かれている)。refresh が成功したときだけ消す |
| refresh の成功 | `failed == 0` かつ `successful == total`。満たさなければ `StoreUnavailableError("refresh_incomplete")`。既存の `client_calls.refresh_index`(`failed` だけを見る)は、ほかの処理に影響するので変えず、状態ストア用の確認を別に置く |
| 欠けない読み取り | 検索は `allow_partial_search_results=false`、件数は `track_total_hits: true`。`timed_out`・`_shards.failed` も確認する(既存の `ensure_search_complete`)。`_mget` の項目の `error` は不在とみなさない |
| ページの走査 | `iterate_document_ids` は PIT と `search_after`。並びは `seq`、`document_id`。呼び出し側がページの処理(`last-seen` の送り直し)をする間に PIT が期限切れになったら、返し終えた位置から開き直す。1 件も返せないまま期限切れになったら例外 |
| 削除 | 検索で最大 `limit` 件の ID を得て Bulk delete。404 は成功 |

- 索引の `refresh_interval` は `-1`。必要なときだけ refresh する。
- クライアントは既存の接続設定(`max_retries=0`)を使う。
- `delete_unreferenced_items` は、refresh → `run_id` の集計 → 実行の記録の一覧、の順に読む。`active` な実行の `run_id` を除いた対象・文書を消す。実行の記録は、その対象・文書より先に書く(5.4)ので、作ったばかりの実行を「参照されていない」と誤らない。

---

## 4. 列挙と文書処理のループ(`crawl/exploration.py`)

新規でも再開でも、同じ処理を通る(採用した案。CS-P-6)。

### 4.1 流れ

```
(新規なら、この前に save_run(5.4)。再開の R0〜R3 は下の準備の中)
準備: session = connector.open_enumeration(resumed=…)   # 未処理の対象がなくても必ず呼ぶ
      (再開なら、ここで 5.5 の R1〜R3)
      起点を add_targets(毎回。登録済みなら何も起きない)
      totals = summarize() → 連番・各件数の初期値。列挙数が上限を超えていれば enumeration_too_large で失敗
繰り返す:
  1. 手元の列が空なら、保存待ちを書き出し(4.3)、take_pending_targets で補う
     補っても空なら、探索は終わり
  2. counted が上限に達していれば、打ち切り(truncated)で探索は終わり
  3. 対象を 1 つ取り、session.explore(key) の結果を保存待ちに加える
  4. 保存待ちが条件に達したら書き出す
  5. 未処理の文書が 1 チャンク(chunk_size。既定 500)以上あれば、書き出してから文書処理(4.4)を行う
探索が終わったら: 書き出す → 未処理の文書がなくなるまで文書処理
```

- 起点を毎回登録する理由: 実行の記録を作った直後に落ちると、対象が 0 件のまま残る。そのまま再開すると「0 件で完了」になってしまう。
- 起点の `seq` は、いつも 1 から設定の順に付ける。ほかの記録の `seq` は、`max_seq`(起点の分を含む)の次から続ける。
- `open_enumeration` は、文書処理と `last-seen` の送り直しより前に呼ぶ。FS は、この中でマウント外れを確かめる(FS v0.8 の 3.3)。ここでの `ConnectorError` は、`explore` の起点の失敗と同じく `enumeration_failed` にする。
- 未処理の文書の件数は、準備のときの値に、`added_count` を足し、処理した件数を引いて数える(判定のたびにストアへ問い合わせない)。
- 上限の判定は、未処理の対象があるときだけ行う。ちょうど上限の件数で尽きたときは、打ち切りにしない(現在の動作のまま)。
- 探索が完了したかどうかは保存しない。未処理の対象の有無と `counted` の件数から、毎回求める。進捗の値と実際の記録がずれない。
- 1 つの対象の中では、文書処理を挟まない。対象が大きくても(1 ディレクトリに 10 万ファイルなど)、見つけた文書は 4.3 の条件で書き出すので、メモリに溜まらない。

### 4.2 手元の列と順序

`EnumerationSession.order`(interface v0.9)に従う。

| 順序 | Connector | 列の補い方 |
| --- | --- | --- |
| 古い順(幅優先) | Web | 列が空のとき、`seq` の小さい順に `target_page_size` 件(既定 100)を読む。見つけた子は列に入れない |
| 新しい順(深さ優先) | FS | 列が空のとき、`seq` の大きい順に読む。子を見つけた対象を調べ終えるごとに、`add_targets` だけを先に行い、**返ってきた(`pending` の)キーだけ**を、次に取り出す側へ入れる(`seq` の大きいものを先に取り出す)。列が 1,000 件を超えたら、古い方から捨てる(保存済みなので、後で読み直せる) |

- 返ってきたキーだけを入れる理由: 再開で親のディレクトリを調べ直すと、確定済みの子も見つかる。それを列に入れると、配下をすべて走査し直してしまう。
- 1 つの対象を調べている途中の書き出し(4.3 の 500 件)で `add_targets` を呼んだときも、返ってきたキーを同じように列に入れる。
- すでに列にあるキーと、確定待ちのキーは、列に入れない。
- `add_targets` を先に行うのは、次にその子を調べるため。サブディレクトリのないディレクトリでは、この書き込みは起きない。対象の確定は、これまでどおり 4.3 の条件でまとめる。

- FS を深さ優先のままにする理由: 幅優先にすると、連続スキップの件数の意味が変わる。読めるディレクトリの下に読めないディレクトリが 1 つずつある共有では、深さ優先なら間に正常な読み取りが挟まるが、幅優先では 20 件続いて失敗になる(採用した案。CS-P-7)。
- 別の対象の転送先として確定したキーは、列からも外す。
- FS は、キーから走査を始めるので、途中がディレクトリへのリンクになっている対象は、開く前に実パスを確認する(`follow_symlinks=false` では `fetch_not_found`)。親を走査した時点の判定に頼れないため。

### 4.3 保存待ちの書き出し(採用した案。CS-P-8)

**順序は固定**: 子の対象・文書・識別子エラーの作成 → 全件の成功 → 調べた対象の確定 → 件数の更新。途中で例外が出たら、対象を確定しない。

書き出す条件(どれか):

- 確定待ちの対象が 20 件
- 作成待ちの対象と文書が、合わせて 500 件。1 つの対象を調べている途中でも、作成だけを先に書く
- 最初の確定待ちから 5 秒(対象と対象の間で判定)
- 文書処理の前、列を補う前、探索の終わり

- 1 回の書き出しに同じキーの確定が 2 回入るときは、送る前に、`settle_targets` の置き換えの規則(3.2)で 1 件にまとめる。
- 「件数の更新」は、実行の記録の `updated_at` と `expected_enumerated_count`(ジョブが数えた今の列挙数)を書くこと。前回から 60 秒以上たっていれば行う。文書の結果を書き出した後(4.4)にも、同じ条件で行う。
- 落ちたときに調べ直す対象は、この条件の分まで。Web では、対象サイトへの要求が最大 20 件ほど増える。
- 子の作成は、書いたことを確かめたキーのキャッシュ(SHA-256 の先頭 16 バイト。最大 50,000 件、古いものから捨てる)にあれば省く(4.2 の列にも入れない。書いたときに入れたか、確定済みと分かっているため)。共通のナビゲーションのリンクを、ページごとに書かないため。外れても、`add_targets` が無視するだけで結果は変わらない。
- 文書を `add_documents` した後、`added_count` を列挙数に足す。列挙数が `max_enumerated_documents` を超えたら `enumeration_too_large` で失敗する。`collided` があれば `external_id_collision`。同じ書き出しの中での重複・衝突は、送る前に同じ規則で判定する。
- `EnumerationSkip` の集計・WARN・連続の上限の判定(architecture v0.9 の 4.5・6.3)は、`explore` から受け取った時点で行う。上限に達したら、保存待ちを書き出してから失敗させる(6.3)。

**ストアの問い合わせ(Web の転送先の判定)**: Connector に渡す `find_visited(key)` は、保存待ち → ストア(`find_target`)の順に探す。Connector の中でストアの例外や取り消しが起きると、想定外の例外として変換されてしまうので、次のようにする。

1. `find_visited` は、例外を覚えておき、代わりに `ConnectorInterrupted` を送出する(どの層も変換せずに通すことが契約になっている例外)。
2. `explore` から `ConnectorInterrupted` が出たら、覚えた例外があればそれを送出し直す。なければ、これまでどおり取り消し・所有権の喪失として扱う。

### 4.4 文書処理

1. `take_pending_documents(limit=chunk_size)`。0 件なら終わり。
2. `external_id` に規則を適用し直して最終形を作る(純関数。結果は保存しない)。
3. `last-seen` → 取得 → バッチ登録(順序と規則は現在のまま。architecture 4.6)。
4. 結果を保存待ちにし、100 件・5 秒・チャンクの終わりのどれかで `settle_documents`。

取り出した文書の結果が保存されないまま、同じ文書をもう一度取り出したら、不具合として `RuntimeError` にする(終わらないループを防ぐ)。

- スキップ記録・原本サイズ超過記録(`loreley-jobs`)は、状態より先に書く(現在の書き込みの直後に状態を書く)。
- 登録の応答を受けてから状態を書くまでに落ちると、再開後に同じ文書を登録し直す。Indexer の登録は冪等で、結果は `unchanged` になりうる。**再開したジョブの `created_count`・`updated_count` は、その分だけ少なく出ることがある**(列挙数・登録数・削除の判断には影響しない)。

### 4.5 メモリに残るもの

| もの | 上限 |
| --- | --- |
| 手元の列、保存待ち、キャッシュ | 固定(4.2・4.3) |
| 集計 | 件数だけ。ID の集合は持たない |
| 列挙中のスキップの集計 | 分類ごとの件数と、例 20 件(現在のまま) |
| FS の 1 ディレクトリのエントリの一覧 | 1 ディレクトリの件数に比例する(現在のまま。途中で失敗した一覧を捨てる規則のため) |
| 終了通知の ID 一覧 | スキップとサイズ超過の件数に比例する(1 回の通知で送るため。現在のまま) |

---

## 5. 再開

### 5.1 指定

- 手動起動の `resume_if_available=true` のときだけ、再開を試みる(確定。CS-K-6)。定期起動とソース削除は常に偽(採用した案。CS-P-9)。
- 省略・偽なら、必ず新規。中断した実行があれば、新規の開始で置き換わる。

### 5.2 判定(`crawl/resume.py`。採用した案。CS-P-10)

実行開始(architecture v0.10 の手順 8。設定を 1 度だけ読み、Connector を作った後)に行う。受付では判定しない。設定とロックの扱いを、これまでの 1 か所に保つため。

上から順に見て、最初に当たったものを採る。どれにも当たらなければ再開する。**再開できないときは拒否せず、新規にして理由を残す**。

| 順 | 条件 | `new_run_reason` |
| --- | --- | --- |
| 1 | 指定がない | null |
| 2 | 実行の記録がない。または、記録の `job_id` のジョブが `succeeded`・`partially_succeeded`(完了したのに、6.2 の E6 で記録を消せなかった) | `no_saved_state` |
| 3 | 記録を読めない、`format_version` か `max_raw_bytes` が違う | `crawler_changed` |
| 4 | `unresumable` で、理由が `expired`。または、最終更新から再開できる期間を過ぎた | `expired` |
| 5 | `unresumable`(その他) | `previous_run_not_resumable` |
| 6 | `connector_type` か `connector_config_digest` が違う | `source_config_changed` |
| 7 | `force_delete` か `rewrite_mode` が違う | `options_changed` |
| 8 | `summarize` の `enumerated` が、記録の `expected_enumerated_count` より少ない(文書の記録が欠けている) | `previous_run_not_resumable` |

- 順 2 のジョブの状態は、`jobs` の公開窓口から読む(module-structure v0.12 の 4.4)。ジョブの記録がなければ、完了していないとみなす。読めなければ、ほかの Store の障害と同じく失敗させる。
- 順 8 は、ほかの条件をすべて通ったときだけ調べる(refresh と集計が要る)。多いのは正常(最後の更新の後に足した分)。

- `connector_config_digest`: `connector_config` を、キーを並べ替え、空白を省いた ASCII の JSON にした SHA-256(16 進)。設定の値そのもの(秘密の参照名を含みうる)は保存しない。ログにも出さない。
- 起点・範囲・包含・除外・リンクの追跡・`max_pages`・robots の設定は、すべて `connector_config` に含まれるので、変えると新規になる。
- 期限・割合・最小件数(TTL など)は比べない。再開時点の値を、新しい開始通知で送る。
- 再開できる期間: `CRAWL_RESUME_MAX_AGE_SECONDS`(既定 604,800 = 7 日)。最終更新は、実行の開始・再開のとき、書き出しに成功したとき(60 秒に 1 回まで。4.3)、件数の確認の前(6.2)に更新する。

### 5.3 手順

1. 判定し、結果をジョブ記録の `resume` に書く。
2. **開始通知**を送る。`crawl_started_at` は、再開でも今のジョブの開始時刻(採用した案。CS-P-11)。
3. 新規なら 5.4、再開なら 5.5。
4. 4章のループ。

- 開始通知を先に送る理由: Indexer が止まっていて始められなかった新規クロールが、中断した実行を消さないため。
- 元の `crawl_started_at` を引き継がない理由: 期限削除の対象は「`last_seen_at` が現在 − TTL より古い文書」だけで決まる。中断が TTL より長いと、中断前に見た文書が期限切れとして消える。

### 5.4 新規の開始

`save_run`(新しい `run_id`、試行 1)。成功してから起点を登録する。

### 5.5 再開の開始

| 順 | 内容 |
| --- | --- |
| R0 | `open_enumeration(resumed=True)`。この中で、データソースに届くことを確かめる(FS は root の確認、Web は起点の要求。5.6)。失敗したら、状態を何も変えずにジョブを失敗させる。もう一度再開できる |
| R1 | `save_run`(今の `job_id`、試行 +1、最終更新、`expected_enumerated_count` = 判定の順 8 で数えた列挙数) |
| R2 | `return_skipped_to_pending` を 0 件になるまで繰り返す。中断の原因(サイトの停止など)で飛ばした対象を取りこぼさないため。戻したものには再試行の印が付く(5.6) |
| R3 | `registered` と `oversize` の文書すべてに `last-seen` を送り直す。`registered` が `not_found` なら `pending` に戻す |
| R4 | 起点の登録と `summarize`(4.1 の準備)。引き継いだ件数をジョブ記録に書く。**数え直した列挙数が R1 で書いた値と違えば**、6.4 の失敗と同じ扱い(`internal_error`、`state_count_mismatch`)にする(R1〜R4 の間に文書は増えないので、一致するのが正しい) |

- 連続スキップの件数(列挙・取得・登録)は 0 から数える。再試行の失敗は数えない(5.6)。
- R3 は `last-seen` の上限(500 件)ごとに送り、間で取り消し・所有権を確認する。10,000 件ごとに INFO で件数を出す。
- どこで落ちても、次の再開が R0 からやり直す。各手順は冪等。

### 5.6 再試行と、データソースの確認(採用した案。CS-P-16)

再開で処理し直す、前にスキップした対象・文書(再試行)は、成功した分が処理済みになって抜けているので、失敗だけが続いて並ぶ。通常どおり数えると、失敗し続ける項目が上限(20 件)以上あるソースは、再開のたびに失敗し、完了できない。そこで、次のようにする。

- 再試行の失敗は、連続スキップ数(列挙・取得・登録)に**数えない**。増やしも 0 に戻しもしない。
- 成功は、通常どおり 0 に戻す。
- 印(`is_retry`)は状態に保存するので、再開したジョブをさらに止めても保たれる。確定(結果を書く)で消える。
- `not_found` で戻した登録済みの文書は、前に失敗していないので、通常どおり数える。
- 列挙の側は、`explore(target, is_retry=True)` で Connector に伝える(interface v0.9 の 3章)。その中の `EnumerationSkip` は `is_retry` が真で、Connector の連続の件数は増えない。

数えないことで、再開の後にデータソース全体が止まっても、連続の上限では止まらなくなる。止まったまま完了すると、列挙できなかった先の文書は、終了通知の除外にも `last-seen` にも入らず、期限削除の対象になる。そこで、`EnumerationSession.ensure_source_available()`(FS は root を読めて空でないこと、Web は起点の要求が通常の列挙と同じ判定を通ること)を、次の時点で呼ぶ。失敗は `enumeration_failed` で、終了通知は送らず、実行は `active` のまま(もう一度再開できる)。

| 時点 | 対象のジョブ |
| --- | --- |
| R0(準備) | 再開 |
| 再試行の失敗(列挙・取得・登録を合わせて数える)が、取得・登録の成功を挟まず `consecutive_skip_limit` 件になるたび | 再開(再試行があるのは再開だけ) |
| 列挙と文書処理を終えた後、終了の手順(6.2)の前。列挙のスキップか文書のスキップが 1 件でもあるとき | 再開 |

- **残る限界**: 起点は応答するのに、一部の配下だけが止まっている場合は、この確認では分からない。再試行が失敗のまま完了しうる。スキップした文書は終了通知の除外に入るので消えないが、スキップしたページ・ディレクトリの先の、まだ見つけていない文書は守られない(Indexer の割合・最小件数のしきい値だけが止める)。再試行は数えないので、新規クロールなら連続の上限で失敗する規模の部分的な停止でも、再開では完了しうる。疑わしいときは、新規で起動する。
- 上の続きで、連続の上限で失敗した実行も、直近のスキップを書き出している(6.3)ので、再開のたびに上限の件数ほど先へ進み、最後は完了しうる。
- 確認の再試行には、列挙の再試行の総数(FS・Web の上限)の残りを使わない。列挙で使い切った後でも、一時的な失敗 1 回で再開が失敗しないようにする。
- 確認の要求は、Web では起点の数だけ対象サイトに増える。

---

## 6. 終了

### 6.1 完了の判定(確定。CS-K-7。方法は採用した案。CS-P-12)

書き出しの後の `summarize()` で、次を確かめてから終了に進む。件数は refresh の後の値なので、反映の遅れで完了と誤らない。

- `pending_documents == 0`
- `pending_targets == 0`、または上限で打ち切った

再開したジョブでスキップがあれば、この前にデータソースの確認(5.6)を通す。

**成り立たなければ、終了通知 `enumeration_completed` を送らず、`internal_error` で失敗させる**。ループには戻らない。4.1 の終わりの条件を満たした後なので、ここで成り立たないのは不具合だけ。実行は `active` のままで、再開すれば未処理の分から続く。

### 6.2 手順

| 順 | 内容 |
| --- | --- |
| E1 | 警告の組み立て。`page_limit_reached` は打ち切りの有無、`secret_urls_excluded` は `summarize` の合計、`invalid_external_id` は件数と `list_invalid_documents(limit=20)` から作る |
| E2 | 登録結果を `summarize` の値で確定する(`partial=false`) |
| E3 | **`save_run` で `expected_enumerated_count` を書く**(60 秒の間隔によらず、必ず。記録済みの値より小さくは書かない)。失敗したら、終了通知へ進まずにジョブを失敗させる。その後に件数の確認(6.4) |
| E4 | スキップ記録・原本サイズ超過記録の整理。対象の ID をページごとに `find_document_statuses` で調べ、今回も同じ種類の結果だったものだけ残す |
| E5 | 終了通知の ID 一覧を `iterate_document_ids` で読み(`seq` の順、すなわち列挙した順)、通知の内容を固定して送る(手順は現在のまま) |
| E6 | **202 を受けたら `remove_run`**。その後にポーリング |

- E6 に失敗しても、ジョブの結果を変えない(WARN)。残った記録は、5.2 の順 2 で再開の対象から外れ、次の新規の開始か、期限切れで片づく。E6 の前に落ちた場合はジョブが失敗になるので再開でき、7章のとおり安全。
- 認証値を除いた URL の件数は、再開すると重複を除けないことがあり、多めに出うる。観測のための値なので許容する。

### 6.3 失敗・取り消し

現在の処理に、2.2.1 の `unresumable` の書き込みだけを足す。保存待ちは、次の場合を除いて書き出さない(再開時に調べ直す)。

**例外: 連続スキップ数の上限で失敗するとき**(`skip_limit_exceeded`、列挙のスキップによる `enumeration_failed`)は、送出の前に保存待ちを書き出す。書き出さないと、直近のスキップが残らないので、再開が同じものを再試行でなく初めての失敗として数え直し、同じ場所で失敗し続ける。

- 文書処理: 上限に達した文書の結果を保存待ちに加えて、`settle_documents` する。
- 列挙: 調べている途中の対象も `SKIPPED` として確定待ちに加え、作成 → 確定の順(4.3)で書き出す。再開では再試行として調べ直し、保存済みの子と文書は無視される。
- 書き出しに失敗しても、失敗の理由は変えない(WARN)。

失敗・取り消しで終えるときは、可能なら今の列挙数を `expected_enumerated_count` に書く(書けなくても、結果は変えない)。欠落を検出できない期間を狭めるためである。どの書き込みでも、記録済みの値より小さくは書かない(実行の中で文書は増えるだけで、再開の準備の途中で終えるジョブはまだ数えていないため)。

### 6.4 件数の確認(採用した案。CS-P-13)

次のうち 1 つでも成り立たなければ、終了通知 `enumeration_completed` を送らず `internal_error` で失敗させ、`unresumable`(`state_count_mismatch`)にする。

- ストアの `enumerated` が、ジョブが数えた列挙数(準備のときの値 + `added_count` の合計)と同じ
- 登録・スキップ・サイズ超過の合計が、それぞれジョブが数えた値と同じ

ストアの中だけで数えると、合計は常に一致してしまう。別に数えた値と比べて、記録の欠落を見つける。

**ジョブをまたぐ欠落**: 再開したジョブは、数え始めの値をストアから取るので、前のジョブとの間に欠けた分を、上の比較では見つけられない。欠けた文書には `last-seen` も送られず、Indexer の照合も合うので、期限の後に誤って削除される。そこで、ジョブが数えた列挙数 `expected_enumerated_count` を実行の記録に残し(4.3・6.2 の E3)、再開の判定で比べる(5.2 の順 8)。E3 で比較の**前**に書くのは、不一致を見つけた直後に落ちたり、`unresumable` の書き込みに失敗したりしても、再開を止めるため。

**見つけられないもの(限界)**:

- 最後の更新から停止までの間(最大 60 秒程度)に足した文書の、中断中の欠落。
- 探索対象の記録の欠落(文書の数だけを比べるため)。

どちらも、受け付けられた書き込みが後から一部だけ失われる、索引の破損のときだけ起きる。索引をまとめて古い時点に戻した場合は、実行の記録も一緒に戻る。破損が疑われるときは、再開せず新規で起動する(README に書く)。

---

## 7. 停止位置ごとの再開(クロール対象に変更がない場合)

| 停止した位置 | 残っている状態 | 再開後 |
| --- | --- | --- |
| 判定の後、開始通知の前 | 前の実行がそのまま | 前の実行を再開できる |
| 開始通知の後、新規の `save_run` の前 | 同上 | 同上。Indexer では、落ちたジョブの結果は終了通知がないまま `superseded` になる |
| 新規の `save_run` の後、起点の登録の前 | 実行だけ。対象は 0 件 | 起点を登録して始める。0 件で完了しない |
| リンク抽出・ディレクトリ走査の途中 | 対象は `pending`。子の一部が保存済みのことがある | 対象を調べ直す。保存済みの子は無視され、残りが加わる |
| 子の保存の後、対象の確定の前 | 同上(子は全件) | 同上 |
| 対象の確定の後 | 子は `pending` | 続きから |
| 文書の保存の後、取得の前(引き渡し) | 文書は `pending` | 取得から |
| 取得中、登録の送信中 | 同上 | 取得からやり直す |
| 登録の応答の後、状態の書き込みの前 | 同上(索引には登録済み) | 登録し直す。文書の ID が同じなので重複しない |
| 記録の欠落による件数の不一致を見つけた後、`unresumable` を書く前 | `active`。列挙数は `expected_enumerated_count` より少ない | 再開せず新規になる(`previous_run_not_resumable`) |
| 全件の処理の後、終了通知の前 | 未処理 0 件 | `last-seen` を送り直して、終了通知を送る |
| 終了通知の送信中(202 を受けていない) | 同上 | 同上。前の通知が届いていれば、前のジョブの削除と今回の削除が直列に実行される |
| 202 の後、`remove_run` の前 | 同上 | 同上 |
| `remove_run` の後、ポーリング中 | 実行なし | 新規になる(`no_saved_state`)。クロールは完了していて、失うものはない |
| 再開の手順 R0〜R4 の途中 | 戻す処理・`last-seen` が途中まで | R0 からやり直す |
| 再試行の処理の途中 | 未確定の再試行は、印の付いた `pending` | 印の付いたまま処理する |
| 掃除の途中 | 参照されない対象・文書 | 次の掃除で消える |

削除が誤って起きない理由(導出。Indexer のコードは変えない):

- 列挙完了の終了通知を送るのは、6.1 と 6.4 を通ったときだけ。前のジョブとの間に記録が欠けていれば、再開しない(5.2 の順 8。限界は 6.4)。
- 再開したジョブは、処理済みの文書すべてに新しい `last_seen_at` を付けてから終了通知を送る。R3 の途中で落ちたジョブは終了通知を送らないので、削除は始まらない。
- 同じ実行で 2 回目の削除の判断が行われても、対象は期限切れの文書だけで、今回見た文書は入らない。Indexer は、削除の直前にも期限を確かめる。
- 件数が合わなければ、Indexer は `count_mismatch` で何も消さない。

**上限(`max_pages`)と順序**: 数え方と上限の値は、中断しても同じ。ただし、再開の後に見つけた子(途中で止まったページの残りの子、調べ直したページの子)は、保存済みの対象の後ろに並ぶ。そのため、Web の調べる順は、中断しなかったときと入れ替わることがある。**上限で打ち切るクロールでは、対象になる URL の集合も変わりうる**。上限に達しなければ、集合は同じ。

### 7.1 中断中に対象が変わった場合の保証(採用した案。CS-P-14)

再開したクロールは、1 つの時点の写しではない。次を保証の範囲とする。

| 変更 | 結果 | 次の新規クロールで |
| --- | --- | --- |
| 追加(調べていない対象の中) | 取り込む | — |
| 追加(調べ終えた対象の中) | 取り込まない | 取り込む |
| 更新(登録済みの文書) | 古い内容のまま | 更新する |
| 更新(未処理の文書) | 新しい内容で登録する | — |
| 削除(登録済みの文書) | 検索に残る。`last_seen_at` も新しくなるので、消えるのは次のクロールの後、TTL が過ぎてから | 列挙されず、期限の後に消える |
| 削除(未処理の文書・対象) | スキップになる。連続の上限(20 件)に達すると失敗する。もう一度再開すると、スキップした分は再試行になり数えないので、先へ進む(5.6) | — |
| 移動・改名 | 移動元は「削除」、移動先は「追加」と同じ | 正しくなる |
| 文字の正規化だけが違う名前への改名(NFD → NFC など) | そのディレクトリを調べ直すと、`document_id` が同じで元の `external_id` が違うので、`external_id_collision` で失敗し、再開できなくなる。何も削除しない。新規で起動する | 正しくなる |
| ディレクトリがリンクに差し替わった | root の外は読まない。スキップになる(FS v0.8 の 4.7) | リンクの規則に従う |
| 再マウント(同じ内容) | 影響しない。デバイス番号・inode を保存しない | — |
| `root` の先が別の内容の共有に替わった | **検知しない**(空でなければ)。前の共有の登録済みの文書は残り、未処理の分は「削除(未処理)」と同じ。新しい共有の文書は、調べていないディレクトリと同じパスにあるものだけ取り込む。共有を替えたときは新規で起動する | 正しくなる(前の共有の文書は期限の後に消える) |
| マウントが外れている | root を読めない、または空なら、列挙の失敗。何も削除しない(FS v0.8 の 3.3) | — |
| robots.txt の変更 | 再開後に調べる URL と取得する文書には、新しい内容を使う。登録済みの文書は残る | すべてに新しい内容を使う |
| 転送先・noindex の変更 | 再開後に調べる URL だけに効く | すべてに効く |

どの場合も保証すること(限界は FS v0.8 の 4.7 と、本書の 6.4): 範囲外・root の外を読まない。中断前に見つけた文書を「見つからなかった」と扱って消さない。

---

## 8. 掃除(採用した案。CS-P-15)

`crawl/state_cleanup.py` の `CrawlStateCleaner`。Job Runner のスレッドで、**ジョブを実行していないとき**に動く。

- **いつ**: Crawler の起動後、最初のジョブの前。その後は、ジョブが終わってロックを解放した後。前回やり残した分があれば、次の走査のとき。
- **何を**:
  1. 最終更新から再開できる期間を過ぎた `active` な実行を、`unresumable`(`expired`)にする。
  2. `delete_unreferenced_items` を、0 件になるまで繰り返す。完了した実行、置き換えた古い実行、再開できない実行の対象・文書が、これで消える。
- **1 回の長さ**: 最大 10 秒。1 ページ(既定 1,000 件)ごとに、時間と停止の要求を確かめる。残りは次の機会に回し、待っているジョブを先に実行する。
- **失敗**: WARN を出して次の機会に回す。ジョブの結果は変えない。
- **所有権の確認が要らない理由**: 消すのは `active` でない実行の対象・文書だけで、どのジョブも使わない。実行の記録を書くのも、掃除をするのも、同じスレッドだけ。

保持量: 1 ソースにつき、`active` な実行 1 つ分と、掃除を待つ分。`unresumable` の実行の記録(1 件)は、理由を示すために残す。

**ソース削除**: 順 3(スキップ記録などの削除)の後に、`delete_source` を 0 が返るまで繰り返す(実行の記録が先に消える)。所有権を 1 回ごとに確かめる。失敗したらジョブを `failed` にし、再実行で続きから消す(既存の規則)。

**メンテナンス中**: 再開も起動の 1 つなので、既存の規則で拒否・失敗になる。中断した実行の状態は消えない(掃除はメンテナンス中も動くが、消すのは `active` でない実行の分だけ)。

---

## 9. セキュリティとログ

- 索引は OpenSearch(`backend` ネットワーク)にだけあり、Search API・MCP・Chat は読まない。Admin API も読まない(画面に出す情報は、すべてジョブ記録にある)。
- 認証値を含む URL は、これまでどおり探索対象にしないので、保存されない。URL の一般のクエリの値と、FS の相対パスは保存する。FS の `root` の絶対パスは保存しない。
- 例外・ログに、キー・`external_id`・`locator`・設定のダイジェストを出さない。対象を示すときは、既存の表示形(`display_name`)を使う。

ログ(INFO):

| 時点 | 内容 |
| --- | --- |
| 判定の後 | `crawl mode: mode=resumed run_id=R resumed_from=J attempt=2`、または `mode=new run_id=J reason=<理由か ->` |
| R3 の間 | 送った件数(10,000 件ごと) |
| R4 の後 | 引き継いだ件数(登録済み・未処理の文書・未探索の対象) |
| 掃除で 1 件以上消したとき | 消した件数、残りの有無 |

---

## 10. 設定

環境変数(接頭辞 `LORELEY_CRAWLER_`)。

| 名前 | 既定 | 内容 |
| --- | --- | --- |
| `CRAWL_STATE_INDEX_NAME` | `loreley-crawl-state` | 索引名。`opensearch-init` と同じ値にする。ほかの 2 つの索引名と違うことを起動時に確かめる |
| `CRAWL_RESUME_MAX_AGE_SECONDS` | 604,800 | 再開できる期間。1 以上 |
| `CRAWL_STATE_TARGET_PAGE_SIZE` | 100 | 未処理の対象を 1 回に読む件数。1〜1,000 |
| `CRAWL_STATE_SETTLE_TARGETS` | 20 | 書き出す条件: 確定待ちの対象の件数。1 以上 |
| `CRAWL_STATE_SETTLE_DOCUMENTS` | 100 | 書き出す条件: 結果待ちの文書の件数。1 以上 |
| `CRAWL_STATE_WRITE_BATCH_SIZE` | 500 | 1 回にまとめて書く件数。1〜1,000 |

- 数値の既定は、性能の計測(プランの P11)の結果、この表の値で確定した(12.3)。どの値でも、結果の正しさは変わらない。
- 5 秒・60 秒・10 秒・手元の列 1,000 件・キャッシュ 50,000 件は、コードの定数にする。削除の 1 ページは既存の `BULK_DELETE_BATCH_SIZE` を使う。

---

## 11. テスト

| 対象 | 確かめること |
| --- | --- |
| 契約(両実装に同じテスト) | 3.2 の全操作と、3.3 の 1〜5。孤立サロゲートを含むキーの往復。`add_*` が確定済みを `pending` に戻さない。重複と衝突。同じ引数での 2 回目の呼び出し。`add_targets` の戻り値に、確定済みのキーが入らない。記録のない文書の `settle_documents` が例外になり、記録を作らない。**別のインスタンスで開き直しても、前の書き込みが見える**。`delete_source` を途中で止めたとき、実行の記録が残らない |
| OpenSearch 実装 | Bulk の部分失敗(429・400)、応答の喪失の後の再送、版の競合、refresh が `failed=0`・`successful<total` のとき、`_mget` の項目エラー、`timed_out`、索引がない。例外で終わった Bulk の後の検索が、先に refresh する |
| 停止の総当たり | ストアと Indexer への呼び出しの k 回目で止め、再開した結果が、止めなかった結果と同じになる(すべての k)。Web・FS の両方。スキップ・サイズ超過・転送・識別子エラーを含める。再開中の再停止も行う。`created`・`updated` の内訳は比べない(4.4)。`max_pages` に達しないデータで行う(7章)。スキップは、再開の後も同じ結果になるものを使う |
| 状態ストアの障害 | クロール全体で、操作ごとに、一時的な失敗は結果が変わらず、続く失敗は `store_unavailable` で終了通知の `enumeration_completed` を送らず、次のジョブで完了する(`remove_run` の失敗はジョブの結果を変えない) |
| 再開の判定 | 5.2 の表の全行と、順序。`remove_run` に失敗した成功済みの実行が、再開されない |
| 再試行 | 上限以上の失敗し続ける文書(取得の失敗・登録の拒否)・ディレクトリ・ページがあっても、再開して完了する(停止の総当たりにも含める)。再開中の再停止で印が保たれる。連続の上限で失敗した後の再開が、同じ場所で失敗せずに進む(書き出しの条件は既定のまま、時計は固定。文書・ディレクトリ・1 つのディレクトリの中のエントリ)。`not_found` で戻した文書は数える。成功で 0 に戻る。再開の時点・再試行の途中・残りが少ないときのデータソース全体の停止で、終了通知を送らず `enumeration_failed` になる |
| 記録の欠落 | 文書の記録を 1 件消してから終わらせると、6.4 で失敗し、終了通知を送らない。**その直後(`unresumable` を書く前)に止めても、`unresumable` の書き込みを失敗させても、再開の指定で新規になる**。E3 の `save_run` が失敗したら、終了通知を送らない。中断中に 1 件消しても、再開しない。R3 の間に 1 件消すと、R4 で失敗する。足した直後の文書を消してから `settle_documents` を呼ぶと、`state_count_mismatch` になる |
| 完了の判定 | 未処理が残る状態で 6.1 に来たら、`internal_error` になり、終了通知を送らず、`active` のまま |
| 削除の安全 | TTL を超える中断の後の再開で、処理済みの文書が残る。R3 の途中で止めても、削除が起きない |
| ループ | 起点の登録前の停止で 0 件の完了にならない。`max_pages` に達するデータで、中断の有無によらず、数えた件数が上限と同じで、打ち切りになる(URL の集合は比べない)。FS が深さ優先のまま。FS で `root` がスキップの状態から再開しても、確定済みのサブディレクトリを走査し直さない。未処理の対象がなくても `open_enumeration` を呼ぶ。`find_visited` の中のストアの例外が `store_unavailable` になる |
| 掃除 | 完了・置き換え・期限切れ・ソース削除。`active` な実行を消さない。時間切れの続き。失敗してもジョブの結果が変わらない |
| メモリ | 発見数を増やしても、手元の列・保存待ち・キャッシュが上限を超えない |

性能の計測の条件はプランの 7 章。

---

## 12. 判断の一覧

### 12.1 確定(出典: 0000)

| ID | 内容 |
| --- | --- |
| CS-K-1 | 発見数・列挙数に比例するメモリをなくす。永続化の都合による件数の上限で捨てない |
| CS-K-2 | 停止の後、保存した進捗から再開できる。厳密な 1 回だけの処理は求めず、冪等な再試行で欠落・重複を防ぐ |
| CS-K-3 | 状態の保存先を抽象化し、OpenSearch の詳細を実装の外に出さない。初期の実装は OpenSearch |
| CS-K-4 | 探索のロジックは Connector、状態管理・再開は共通の処理が担当する |
| CS-K-5 | 探索の状態と、取得・登録の状態を区別する。文書にならない対象も確定できる |
| CS-K-6 | 再開は手動起動の指定で行う。指定なし・再開できる状態なしは新規。互換性のない状態で黙って再開しない |
| CS-K-7 | 未反映・未確定の対象が残る状態で、完了と判定しない。安全に確定できなければ失敗させる |

### 12.2 採用した案

| ID | 内容 | 本書 | 代わりの案 |
| --- | --- | --- | --- |
| CS-P-1 | 新しいジョブが `run_id` を引き継ぐ。`crawl_id` は `job_id` のまま | 1章 | 終了したジョブを `running` に戻す。履歴・回復・取り消しの規則が崩れる |
| CS-P-2 | 1 ソースに 1 実行 | 2.1 | 複数を保存して選ばせる。要件になく、保持量が増える |
| CS-P-3 | 完了は、実行の記録の削除で表す | 2.2 | `completed` の状態を持つ。掃除と判定の分岐が増える |
| CS-P-4 | 再開できない終わり方は 5 つ | 2.2.1 | 件数の不一致も再開可にする。欠けた状態を使い続ける |
| CS-P-5 | ストアの契約 7 項目 | 3.3 | 版や refresh を呼び出し側に見せる。CS-K-3 に反する |
| CS-P-6 | 新規と再開で、保存 → 取り出し → 処理の同じ経路を通る | 4章 | 新規はメモリから直接処理する。再開だけの分岐とテストが増える |
| CS-P-7 | FS は深さ優先を保つ | 4.2 | 両方を登録順にする。連続スキップの失敗が増える |
| CS-P-8 | 子の作成 → 全件の成功 → 親の確定。条件を満たすまでまとめる | 4.3 | 1 件ごとに確定する。書き込みが増える |
| CS-P-9 | 定期起動は再開しない。中断した実行は、定期起動の新規で置き換わる | 5.1 | 自動で再開する。0000 の対象外 |
| CS-P-10 | 判定は実行開始時に行い、再開できなければ新規にして理由を残す | 5.2 | 起動を拒否する。管理者がもう一度操作することになる |
| CS-P-11 | 再開の `crawl_started_at` は新しい時刻にし、処理済みの文書すべてに `last-seen` を送り直す | 5.3・5.5 | 元の時刻を引き継ぐ。TTL より長い中断で誤削除になる |
| CS-P-12 | 完了はストアの件数で判定する | 6.1 | 進捗の値を別に保存する。実際の記録とずれうる |
| CS-P-13 | ストアの件数を、ジョブが別に数えた値と比べる。その値を実行の記録にも残し、再開の判定で比べる | 6.4・5.2 | ジョブの中だけで比べる。ジョブをまたぐ欠落に気づかず、誤削除になりうる |
| CS-P-14 | 中断中の変更に対する保証の範囲 | 7.1 | 再開時に全件を照合する。新規クロールと同じ負荷になる |
| CS-P-15 | 掃除はジョブの合間に、少しずつ行う | 8章 | 開始時・完了時にジョブの中で消す。開始が遅れ、完了の後もロックが残る |
| CS-P-16 | 再開で処理し直すスキップは連続の件数に数えず、代わりにデータソースに届くことを確かめる | 5.6 | 数える。失敗し続ける項目が上限以上あるソースは、再開が完了しない。一時的な失敗だけ数える案も、直らない 500・時間切れで同じになる |

### 12.3 未決

未決はない。

| ID | 内容 | 結果 |
| --- | --- | --- |
| CS-U-1 | 10章の件数の既定値、削除の速さ | 計測の結果、既定値は変えない。まとめ書きを増やすと所要時間は約 15 % 短くなるが、停止したときに取り直す件数が増えるため。refresh と削除の方式は比較していない(`../../test-results/crawler-performance.md`) |
