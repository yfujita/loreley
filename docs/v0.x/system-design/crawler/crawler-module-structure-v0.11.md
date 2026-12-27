# Crawler モジュール構成設計書 v0.11(v0.8〜v0.10 への追補: 列挙中の個別エラーのスキップ)

- 版: v0.11
- 更新日: 2026-12-27
- 前版: `crawler-module-structure-v0.10.md`(変更しない。v0.8・v0.9 への追補)。v0.8・v0.9 も変更しない
- 本書の形: **追補**(v0.10 と同じ形)。モジュール構成は **v0.8〜v0.10 と本書の 4 つを組で読む**。食い違うところは、新しい版を優先する。本書にない節は、それを持つ最も新しい版のまま。見出しの番号は v0.8 の節番号を指す。
- 位置づけ: 型 `EnumerationSkip` の正本は `connector/connector-interface-v0.7.md`(以下 interface v0.7)の 3.2。連続の上限・警告・状態の正本は `crawler-architecture-v0.9.md`(以下 architecture v0.9)。どの観測をスキップにするかの正本は `connector/connector-web-v0.8.md`(以下 Web v0.8)の 8.2 と `connector/connector-file-system-v0.6.md`(以下 FS v0.6)の 4.4・7.1。**スキップの WARN の文言と、README に書く内容は、本書を正本とする**。
- 出典: タスク `20261227_crawler_skip_errors`(GitHub Issue #158)の要件定義 `agent_tasks/20261227_crawler_skip_errors/0000-requirements-definition.md`(以下「0000」)と、作業プラン `0001-work-plan.md`(以下「プラン」)。
- v0.11 の改訂の要点:
  - `crawl/enumeration_skips.py` を新設し、列挙中のスキップの集計と、警告の内容の組み立てを置く。
  - 列挙中のスキップの WARN を、`crawl` が 1 件につき 1 行出す。
  - ジョブの状態の判定から、スキップの件数を外す。
- **モジュールの分割と依存ルール(R1〜R10)、機械検査の許可表は変えない**(`connectors.filesystem` は `common` の `retry` を使うが、`common` は全モジュールから import してよい)。
- 変更した節: 3章、4.5、4.7、4.10、6章(R11 の適用範囲)、7.3(CM-P-46・47)。

本書で使う区分: 「採用した案」は、プランの判断、または本書で補った細部で、ユーザーの包括指示(承認は不要。推奨案で進める)に基づいて採用したもの。**個別の内容をユーザーが確認したものではない**。ほかは v0.8 の凡例のとおり。コードの事実は main `3fedd4c` の時点。

---

## 3章 への追記(ファイルの一覧)

- `crawl/` に `enumeration_skips.py`(列挙中のスキップの集計)を加える。

---

## 4.5 `crawl` への追記

### 列挙中のスキップの集計(`crawl/enumeration_skips.py`。採用した案。CM-P-46)

クラス `EnumerationSkipLog` を置く。1 回のジョブで 1 つ、`CrawlRun` が持つ。

| 操作 | 内容 |
| --- | --- |
| `record(skip)` | 件数・分類ごとの件数を増やし、例が 20 件に満たなければ `reason` と `display_name` を加える |
| `to_warning_details()` | 警告の項目(`count`・`reasons`・`examples`。architecture v0.9 の 3.3.1)を JSON の型で返す。0 件なら `None` |

- 例の上限 20 は、このファイルの定数にする(環境変数は足さない)。例以外のスキップは件数だけを持つので、メモリはスキップの数に比例しない。
- 警告のコード `enumeration_errors_skipped` は、ほかのコードと同じく `crawl/warning_log.py` の定数にする。
- ログの出力と、上限との比較は持たない(`run.py` の責務)。

### 既存のファイルの変更(採用した案。CM-P-46)

| ファイル | 変更 |
| --- | --- |
| `crawl/run.py` | `_read_chunk` に `EnumerationSkip` の分岐を足す(集計 → WARN → 上限の判定。architecture v0.9 の 4.5)。上限に達したら `CrawlFailure(ENUMERATION_FAILED, …)`。`Completed` の分岐で、ほかの警告より先に警告を加える。`final_changes` でも加える(`WarningLog` は同じコードを 2 度加えないので、成功のときに重ならない。実装で確認した事実) |
| `crawl/executor.py` | `partially_succeeded` の判定を `invalid_id_count > 0` だけにする |

`skip_counter.py`(取得・登録の連続の計数)、`tally.py`、`outcomes.py` は変えない。

### WARN(採用した案。CM-P-47)

v0.10 の 4.5 の WARN の表に、次の行を加える。

| 事象 | 場所と時点 | 文言(識別子の部分を除く) |
| --- | --- | --- |
| 列挙中のスキップ | `run.py` の `_read_chunk`。上限の判定の前。`stage=enumerate` の文脈の中 | `skipped an enumeration target: reason=<分類> consecutive=<連続の件数> target=<表示名> detail=<説明文>` |

- `target` は `EnumerationSkip.display_name`、`detail` は `message`。どちらも、出す前にもう一度 `format_display_text`(上限 512 文字)を通す(v0.10 の取得のスキップと同じ)。
- 上限に達した最後の 1 件も、`failed` にする前に出る。
- **出す側の分担**(v0.10 の分担の改め): 列挙が終わる失敗は、これまでどおり Connector が出す。列挙中のスキップは `crawl` が出し、Connector は出さない。上限に達して打ち切ったことは、直前のスキップの WARN(`consecutive`)と、既存の `crawl ended: … outcome=failed(enumeration_failed)`(INFO)・`failure_detail` で分かるので、専用の WARN は足さない。

例:

```text
WARNING loreley_crawler.crawl.run [job_id=J source_id=S stage=enumerate] skipped an enumeration target: reason=access_denied consecutive=1 target=https://example.com/private/a detail=アクセスする権限がない(HTTP 403): https://example.com/private/a
WARNING loreley_crawler.crawl.run [job_id=J source_id=S stage=enumerate] skipped an enumeration target: reason=access_denied consecutive=2 target=docs/private detail=ディレクトリを読み取れない: EACCES: `docs/private`
```

### README に書く内容(`apps/crawler/README.md`。採用した案。CM-P-47)

| README の箇所 | 書く内容 |
| --- | --- |
| 「ログ」の「WARNING の種類」 | 「列挙中のスキップ(分類・連続の件数・対象・説明)」を足す。「列挙の失敗」は、起点の失敗などで列挙が終わったときだけと補う |
| 「マウントしたファイルの権限」 | 「ディレクトリが `0700` だと列挙が失敗し」を、「`root` が読めなければジョブが失敗し、配下のディレクトリが読めなければ、そのディレクトリをスキップする」に改める |
| 環境変数 `CONSECUTIVE_SKIP_LIMIT` | 列挙・取得・登録の 3 つの段階に同じ値を使い、別々に数えること。達したときの失敗理由(列挙は `enumeration_failed`、ほかは `skip_limit_exceeded`) |
| 11.2 の「失敗と削除」 | 起点の失敗と連続の上限はジョブの失敗で、何も削除しない。起点以外のページの失敗はスキップで、ジョブは `succeeded`、警告 `enumeration_errors_skipped` に残る。**スキップしたページと、そこからしかたどれないページは、以前に取り込んでいれば TTL の後に削除されうる**。恒久的に失敗するページを `exclude_prefixes` で除けば、件数を減らせる |
| 11.2 の `max_pages` の説明 | 「スキップなどがあれば `partially_succeeded`」を「識別子エラーがあれば `partially_succeeded`」に改める |
| 11.3 の `WEB_ENUMERATION_RETRY_BUDGET` | 使い切った後は再試行せずにスキップすること(失敗にはしない) |
| 11.3 の `WEB_MAX_PENDING_DNS_THREADS` | 上限に達すると、特定のホストの名前解決が遅いだけでも、列挙が失敗しうること(スキップにしない) |
| 11.6 の既知の制約 | 「`;` を含む URL への転送」「close_notify を送らないサーバ」「解析が打ち切られるページ」の「クロールが失敗する」を、起点以外ではそのページのスキップに改める |
| ジョブの状態を説明する箇所 | `partially_succeeded` は識別子エラーがあるときだけ。取得・登録・列挙のスキップだけなら `succeeded` |
| ファイルシステムの既知の制約(新規) | 読めないディレクトリが、間に読めるディレクトリ(先を読めたリンクを含む)を挟まずに 20 個続くと、ジョブは失敗する。`exclude_patterns` で除く。一時的なエラーの再試行(3 回、合計 100 回)の間は新しい行が出ない |

---

## 4.7 `documents` への追記(採用した案。CM-P-46)

- `documents/enumeration.py`: `EnumerationResult` に `EnumerationSkip` を足す。形の検査(interface v0.7 の 3.3 の 10)を `_check_shape` で行い、違反は `connector_internal_error`(source)にする。検査を通ったものは、そのまま `crawl` に返す(包みの型を作らない)。ID の集合・`enumerated_count`・`max_enumerated_documents` に入れない。

## 4.10 `connectors` への追記(採用した案。CM-P-46)

- `interface/`: `models.py` に `EnumerationSkip`・`EnumerationSkipReason` を置き、`__init__.py` から公開する。`connector.py` の `EnumerationStream.next()` の戻り値の型を改める。`errors.py` に、資源の不足の errno の集合 `RESOURCE_EXHAUSTED_ERRNOS`(`EMFILE`・`ENFILE`・`ENOMEM`)を置いて公開する(Web と FS が使い、互いに import できないため)。
- `web/`: `classify.py` は、起点以外の判定の失敗を、分類と説明文を持つ専用の例外(`web` の内部だけで使う)で送出する。`enumeration.py` の `_advance` が、その例外だけを捕まえて `EnumerationSkip` にし、スキップになった最終 URL を覚える(Web v0.8 の 6.1)。`retry.py` の `FailureKind` に `RESOURCE_EXHAUSTED` を足し、`transport.py`・`address_guard.py` が資源の不足をこの種別にする(Web v0.8 の 8.2)。
- `filesystem/`: `errors.py` に errno からスキップの分類への対応を置き、使わなくなる `enumeration_incomplete` を消す。`enumeration.py` に再試行・`root` の再確認・連続の件数を置く。`connector.py` は `interrupt` を列挙ストリームへ渡す(FS v0.6 の 9.1)。
- `connectors.web` と `connectors.filesystem` は、互いに import しない(R5 のまま)。FS の再試行は `common/retry.py` を使う。

---

## 6章 への追記(R11 の適用範囲)

v0.10 の R11 の (6)〜(8) を、列挙中のスキップの WARN にも適用する。(8)「同じ失敗の WARN は 1 回だけ」は、対象ごとに 1 回を指す。ジョブ記録の警告の `target` にも (6) を適用する(URL の表示形、`root` からの相対パス)。

## 7.3 への追記

| ID | 区分 | 内容 | 本書 |
| --- | --- | --- | --- |
| CM-P-46 | 採用した案(プラン D1・D6・D7) | 集計を `crawl/enumeration_skips.py` に分ける。`documents` は形を検査して素通しする。Connector の内部の例外は、各 Connector の外に出さない。代わりの案: 集計を `tally.py` に足す(`tally.py` は `document_id` ごとの登録結果を扱い、性質が違う) | 3章、4.5、4.7、4.10 |
| CM-P-47 | 採用した案(プラン D6 と、本書で補った細部) | 列挙中のスキップの WARN の文言(1 件 1 行)と、README に書く内容。代わりの案: 例の上限と同じ 20 件だけを出す。それ以外の対象が、どこにも残らない | 4.5 |
