# Crawler モジュール構成設計書 v0.10(v0.8・v0.9 への追補: 処理対象のログ)

- 版: v0.10
- 更新日: 2026-12-27(v0.9 は 2026-12-19)
- 前版: `crawler-module-structure-v0.9.md`(変更しない。v0.8 への追補)。v0.8 も変更しない
- 本書の形: **追補**(v0.9 と同じ形)。モジュール構成は **v0.8・v0.9・本書の 3 つを組で読む**。食い違うところは、本書 → v0.9 → v0.8 の順に優先する。本書にない節は v0.9(v0.9 にもなければ v0.8)のまま。見出しの番号は v0.8 の節番号を指す。
- 位置づけ: Connector が出すログの仕様の正本は、`connector/connector-web-v0.7.md`(以下 Web v0.7)の 12.5 と `connector/connector-file-system-v0.5.md`(以下 FS v0.5)の 9.4。`DocumentRef.display_name` の正本は `connector/connector-interface-v0.6.md`(以下 interface v0.6)の 3.2。**行の先頭の識別子(4.11)と、`crawl` が出す WARN(4.5)は、本書を正本とする**(ほかに置き場となる文書がないため)。
- 出典: タスク `20261227_log_crawl_targets`(GitHub Issue #157)の要件定義 `agent_tasks/20261227_log_crawl_targets/0000-requirements-definition.md`(以下「0000」)と、ユーザーが承認した作業プラン `0002-work-plan.md`(以下「プラン」)の 2〜4 章・8 章。
- v0.10 の改訂の要点:
  - `common/log_context.py` を新設し、実行中のジョブの `job_id`・`source_id`・段階を、Connector にジョブを教えずにログへ付ける。
  - 取得のスキップ・原本サイズ超過・ソースを開けない失敗を、`crawl` が確定時に 1 回だけ WARN で出す。
  - R11 に、処理対象をログに出すときの規則を足す。
- **モジュールの分割と依存ルール(R1〜R10)は変えない**。機械検査の許可表も変えない(`common` は全モジュールから import してよいため)。`LOG_FORMAT` も変えない。
- 変更した節: 3章(`common/` のファイル)、4.5、4.7、4.10、4.11、6章(R11)、7.3(CM-P-43〜45)、7.7。

本書で使う区分: 「承認済みの案」は、2026-12-27 のプランの承認で承認されたもの(CM-P-43・44)。CM-P-45 は本書で補った細部で、2026-12-27 にユーザーが承認した。ほかは v0.8 の凡例のとおり。コードの行番号は main `e6ec6de` の時点。

---

## 3章 への追記(ファイルの一覧)

- v0.8 の 3章の表の `common/` に、`log_context.py`(ログの行に付ける識別子の文脈と、それを付けるロガー。4.11)を加える。

---

## 4.5 `crawl` への追記

### ログの文脈の設定(承認済みの案。CM-P-43)

`common` の `log_context`(4.11)を、次の範囲で使う。どれも `with` で囲み、抜けるときに必ず元に戻す。

| 範囲 | 設定する項目 |
| --- | --- |
| `crawl/executor.py` の `CrawlExecutor.__call__` と `run_until_finish_notice` の全体(`finally` の `run.close()` を含む) | `job_id`・`source_id`(どちらも `loggable_id` を通した値) |
| `crawl/run.py` の `_open_enumeration`(`connector.enumerate()`)と、`_read_chunk` の `enumeration.next()` の呼び出し | `stage=enumerate` |
| `crawl/fetch_stage.py` の `FetchStage.fetch` の全体(リトライの待ちと `_handle_failure` を含む) | `stage=fetch` |

- `stage` は `enumerate` と `fetch` の 2 つだけ。実行開始(`create` でのルート確認など)と `run.close()` の間のログには `stage` が付かない。
- 取得と登録は交互に進む(v0.8 の 4.5)ので、`stage` は 1 回のジョブの中で何度も切り替わる。
- `ContextLogger` を使うのは、`crawl` では `fetch_stage.py`・`start.py`・`executor.py`・`run.py`(`executor.py`・`run.py` に使うことは承認済みの案。CM-P-45)。
  - 次の 3 つの失敗ログは本文に `job_id` がなく、今はどのジョブのものか分からない(実装で確認した事実)。どれも上の `executor.py` の範囲の中で出るので、範囲を広げなくても `job_id`・`source_id` が付く: `executor.py:251`(想定外の例外。`_end_abnormally` から呼ばれる)、`run.py:304`(終了通知を送れない。`notify_outcome`)、`run.py:511`(閉じるのに失敗。`finally` の `run.close()` か、終了通知の前の `run.close()`)。
  - `executor.py` の既存のログ(`crawl started`・`crawl ended` など)は、本文の文言と `job_id` を変えない。先頭の識別子と `job_id` が重なるが、ジョブの全行を同じ形の識別子で探せることを優先する。
  - `finally` を範囲に含めるため、`with` は `try` … `finally` 全体の外側に置く。
- 別のスレッドで出るハートビートのログと、`jobs` の Job Runner のログは対象外(変えない)。

### WARN(承認済みの案。CM-P-44)

| 事象 | 場所と時点 | 文言(識別子の部分を除く) |
| --- | --- | --- |
| 取得のスキップ | `fetch_stage.py:68` の `_handle_failure`。リトライが尽きた(またはリトライしない)後、スキップ記録を書く前 | `skipped a document: document_id=<ID> reason=<分類名> attempts=<試行回数> target=<表示名> detail=<説明文>` |
| 原本サイズ超過(Crawler が検出したもの) | 同じ関数。原本サイズ超過記録を書く前 | `document not registered because it is oversized: document_id=<ID> target=<表示名>` |
| ソースを開けない(`validate_config`・`create` の失敗) | `start.py:131` の `except ConnectorError`(リトライが尽きた後) | `could not open the source: reason=<分類名>` |

- `target` は `DocumentRef.display_name`(interface v0.6)、`null` なら `-`。`detail` は `ConnectorError.message`。どちらも、出す前にもう一度 `format_display_text` を通す(上限 512 文字。`failure_detail` と同じ値。Connector の整形漏れで行を偽造されないため)。
- `document_id` は、同じ表示になる対象(クエリだけが違う URL、切り詰められた長い URL・パス)を区別するために付ける。INFO には付けない(Connector は `document_id` を知らない)。
- `target`・`detail` の値は空白を含みうるので、行の最後に置く。機械で項目に分解できる形は保証しない(導出)。
- 取得のスキップの対象は、`fetch_not_found`・`fetch_permission_denied`・`fetch_transient`・`connector_internal_error`。`fetch_not_found` も WARN にする(スキップ記録が残り、ジョブが `partially_succeeded` になるため)。リトライで成功した取得では出さない。連続スキップの上限に達する文書でも、`failed` にする前に出る。
- 原本サイズ超過はスキップではない(architecture v0.7 の 6.5)ので、文言を分ける。
- ソースを開けない失敗に説明文を出さないのは、FS の `root` の絶対パスを含むため(詳細はこれまでどおり `failure_detail`)。`config_invalid` では出さない(クロールの実行の失敗ではなく設定の誤りで、既存の `crawl ended: … outcome=failed(config_invalid)` で分かるため。INFO なので、`LOG_LEVEL=WARNING` では出ない。下の「水準を WARNING にしたとき」)。
- **WARN を出す側の分担**: 取得の失敗と `create` の失敗は、リトライが尽きたかを知る `crawl` が出す。列挙の失敗は、対象を知る Connector が出す(Web v0.7 の 12.5、FS v0.5 の 9.4)。同じ失敗を両方で出さない。
- **WARN を足さないもの**(導出。プラン 2 章・3 章の表にないもの):
  - 識別子の衝突(`external_id_collision`)、列挙した件数の超過(`enumeration_too_large`)、`connector.enumerate()` 自体の失敗、Connector の戻り値の形の違反(4.7)、取得が契約外の分類を返した場合。どれも INFO の `crawl ended: … outcome=failed(<理由>)` は出る。
  - 登録段階のスキップ(`document_rejected`)と、Indexer が検出した原本サイズ超過(対象外。1 件ではジョブは失敗にならず、スキップ記録・原本サイズ超過記録に残る。ただし登録段階のスキップも連続して上限に達すると `failed`(`skip_limit_exceeded`)になる)。
- **水準を WARNING にしたとき**: `crawl ended … outcome=failed(…)` は INFO なので、`LOG_LEVEL=WARNING` では出ない。水準は変えない。`config_invalid`・識別子の衝突・件数の超過のように、自分の WARN を持たない失敗は、ログに何も残らないので、ジョブ記録(`status`・`failure_reason`・`failure_detail`。Admin View)で確認する。README に書く(承認済みの案。CM-P-45)。
- 結果・記録・計数は変えない。ログを出す行を足すだけで、既存の処理の順は変えない。

例:

```text
WARNING loreley_crawler.crawl.fetch_stage [job_id=J source_id=S stage=fetch] skipped a document: document_id=D reason=fetch_transient attempts=3 target=https://example.com/old.html detail=文書を取得できない(HTTP 503): https://example.com/old.html
WARNING loreley_crawler.crawl.fetch_stage [job_id=J source_id=S stage=fetch] document not registered because it is oversized: document_id=D target=big.pdf
WARNING loreley_crawler.crawl.start [job_id=J source_id=S] could not open the source: reason=source_not_found
```

### テスト観点(プラン 6 章。Connector の分は Web v0.7 の 13.1、FS v0.5 の 10章)

| 対象 | 期待 |
| --- | --- |
| `log_context`・`ContextLogger`(4.11) | 入れ子と例外で元の項目に戻る。項目がなければメッセージは変わらない。値に `%` があっても崩れない。2 つのスレッドの項目が混ざらない。ログの記録の `pathname`・`funcName` が、`log_context.py` でなく呼び出し元になる |
| 文脈の範囲 | 列挙・取得のログに `job_id`・`source_id`・`stage` が付く。`run.close()` のときに出るログ(Web の「列挙を終えた(closed)」)にも `job_id`・`source_id` が付く。想定外の例外・終了通知を送れない・閉じるのに失敗、の 3 つの失敗ログに `job_id`・`source_id` が付く。ジョブの終了後に項目が残らない |
| 取得の WARN | スキップの 4 分類と原本サイズ超過(`size_hint` による判定を含む)で各 1 回、対象が出る。リトライで成功したときは 0 回。連続スキップの上限に達する文書でも出る。`display_name` が `None` なら `target=-` |
| ソースを開けない WARN | リトライが尽きた後に 1 回、分類だけ。`config_invalid` では 0 回。`root` の絶対パスが出ない |
| 漏洩と回帰 | `tests/crawl/test_logging.py` に取得の失敗と、`external_id` のクエリの値のセンチネルを足し、ログに出ないことを確かめる。ジョブ記録・スキップ記録・計数の既存のテストが、期待値の変更なしで通る |

### ログの読み方(README に書く内容)

`apps/crawler/README.md` の「ログ」に、次を書く(項目はプランで承認済み。4・5・7 の内容と 8 の後半は CM-P-45)。

1. **行の先頭の識別子**: `job_id`・`source_id` と、段階 `stage`(`enumerate` は列挙、`fetch` は取得)。同時に出るほかのログと区別するために使う。
2. **処理対象の INFO**: Web は実際に送る要求ごとに 1 行(リトライの再送、リダイレクトの各段、robots.txt を含む)。FS は走査するディレクトリと読み取るファイルごとに 1 行。どれも処理の開始前に出る。Web の取得で、列挙中に保持した内容を使う文書は、要求しないので行が出ない。
3. **WARN の種類**: 取得のスキップ、原本サイズ超過、列挙の失敗、ソースを開けない失敗、列挙中のその他の 4xx(Web。文書にしない)。
4. **止まっている対象の探し方**: 対象を持つ最後の INFO は、最後に処理を始めた対象を示す。その行の対象の通信・読み取りで止まっていれば、その行が最後の手がかりになる。ただし、これは**手がかりであって確定ではない**。次のときは、別の処理をしていても新しい行が出ない。
   - 待ち: 同じホストへの要求の間隔・`Crawl-delay`・`Retry-After`(Web)、リトライのバックオフ(取得のリトライは、待っていることを示す行が出ない)。
   - Indexer の応答待ち(開始通知・`last-seen`・バッチ登録・終了通知・ポーリング)と、OpenSearch の読み書き(ジョブ記録・スキップ記録など)。
   - FS の列挙の再開: 列挙と取得はチャンクごとに交互に進む。一覧を読み終えたディレクトリの残りのエントリの判定(種別の判定、リンク先の `stat`・`realpath`)では行が出ないので、最後の行は前のチャンクの取得のままになる。
   - FS の `root` の `stat`(`create` の確認と、`follow_symlinks=true` の列挙の始め)。
   - 保持した内容を使う取得と、取得した HTML の解析(Web)。
   - 最後の行が、対象を持たない INFO(「列挙を始める」、列挙の終了の件数など)のとき。
5. **`crawl started` の後に対象の行がないとき**: ソースの設定の読み取り、FS の `root` の確認(`create`)、`follow_symlinks=true` の列挙の始めの `root` の `stat`、開始通知の応答待ちなどのどれか。
6. **ログの量**: 要求・ファイル・ディレクトリの数に比例する。`LOG_LEVEL=WARNING` で処理対象の INFO を止められる。
7. **`LOG_LEVEL=WARNING` で見えなくなるもの**: `crawl started`・`crawl ended`(結果と失敗の理由)も出ない。`config_invalid`・識別子の衝突・件数の超過・Indexer 起因(`indexer_unavailable` など)などの失敗はログに残らないので、ジョブ記録で確認する。
8. **見分けられないもの**: URL のパス・ファイル名に書かれた秘密(トークンなど)は伏せられず、そのまま出る。クエリだけが違う URL と、200 文字(FS は `message_path_max_chars` の既定)で切れた長い URL・パスは、INFO では同じ表示になり区別できない(スキップ・原本サイズ超過の WARN は `document_id` で区別できる)。

---

## 4.7 `documents` への追記

- `DocumentRef` の `display_name`(interface v0.6 の 3.2。承認済みの案。CI-P-23): 列挙の包みの形の検査(`documents/enumeration.py` の `_check_shape`)で、`None` か `str` であることを確かめ、違反は `connector_internal_error`(source)にする。値は `EnumeratedDocument.ref` のまま `crawl` に渡る。`document_id`・重複除去・衝突検出には使わない。

## 4.10 `connectors` への追記

- `interface/`: `DocumentRef` に `display_name: str | None = None` を最後の項目として足す(位置引数の既存の呼び出しを壊さない)。
- `web/`: `transport.py` の要求の INFO と、`enumeration.py` の列挙の失敗の WARN(Web v0.7 の 12.5)。`enumeration.py`・`retry.py`・`pacing.py`・`transport.py` のロガーを `ContextLogger` にする(ロガー名は変えない)。
- `filesystem/`: `enumeration.py` の走査の INFO と列挙の失敗の WARN、`fetch.py` の読み取りの INFO(FS v0.5 の 9.4)。両方のロガーを `ContextLogger` にする。件数のログから `source_id` を外し、`connector.py`・`enumeration.py` の不要な受け渡しを消す。
- Connector は `common` のロガーを使うだけで、ジョブ・段階を知らない(R5・interface 1.4 のまま)。採らない案: `job_id`・段階を `create` の引数で渡す(契約の変更が要り、`create` の時点では段階を渡せない)。

## 4.11 `common` への追記

### `log_context.py`(新規。承認済みの案。CM-P-43)

実行中の処理を識別する項目を、呼び出しの引数を増やさずにログの行へ付ける。

- **`log_context(**fields: str)`**: コンテキストマネージャ。`contextvars` に、いまの項目へ `fields` を重ねた不変の値を設定し、抜けるとき(例外を含む)に元の値へ戻す。入れ子にでき、内側の同じ名前の項目は、内側の間だけ値を置き換える(位置は変えない)。値の整形(`loggable_id`)は呼び出し側が行う。
- **`ContextLogger`**: `logging.LoggerAdapter` の派生。既存の `logging.getLogger(名前)` を包む。項目があるときは、メッセージの先頭に `[job_id=… source_id=… stage=…] `(設定した順。空白で区切り、`]` の後に空白 1 つ)を付ける。項目がなければ、メッセージも引数も変えない。
- **値を書式として解釈しない**: 先頭の部分は、書式の文字列に埋め込まず、`%s` の引数として渡す(値に `%` があっても壊れない)。そのため、`ContextLogger` に渡すメッセージは、`%` 書式と位置引数の組にし、辞書の引数や、書式でない `%` を使わない(承認済みの案。CM-P-45)。水準で出力されない行では、先頭の部分を組み立てない。
- **`log()` を上書きする**(承認済みの案。CM-P-45): `LoggerAdapter.process()` はメッセージとキーワード引数しか返せず、位置引数を足せないので、`log()` を上書きして `%s` と先頭の部分を足す(`info()`・`warning()` などは `log()` を通る)。上書きすると、記録の呼び出し元(`pathname`・`lineno`・`funcName`)が `log_context.py` になるので、`stacklevel` を 1 つ増やして渡す(Python 3.12.11 で確認した事実: 増やさないと上書きしたファイルが、増やすと呼び出し元が記録される)。
- 整形後のメッセージの一部になるので、`SecretRedactionFilter`(既知の秘密値の伏字)が先頭の部分にも効く。
- **スレッド**: `contextvars` の値はスレッドごとに独立なので、v0.8 の 2.2 のスレッド間で共有する状態には当たらない。設定するのも、対象のログを出すのも、Job Runner のスレッドだけ(R9)。Web の補助スレッド(名前解決・期限のタイマー)には項目が引き継がれないが、これらはログを出さない(実装で確認した事実: `connectors/web/address_guard.py`・`deadline.py` にロガーがない)。

---

## 6章 への追記(R11)

R11 に、**v0.10** の規則として次を足す(承認済みの案。CM-P-44。0000 の制約)。

- (6) クロールの処理対象を INFO・WARN に出すときは、Web は URL の表示形(Web v0.4・v0.5 の 10.2)、FS は `root` からの相対パス(`root` 自身は `.`)を、`format_display_text` を通して出す。`external_id` をそのまま出さない。FS の `root` の絶対パスは出さない。
- (7) 失敗の理由は、分類名と、Connector が作る説明文(固定文・HTTP の状態コード・型名・errno 名・表示形だけを含むもの)で出す。例外のメッセージと traceback は出さない。
- (8) 同じ失敗の WARN は、確定した所で 1 回だけ出す。途中のリトライは WARN にしない。
- (7)(8) の適用範囲は、本書・Web v0.7・FS v0.5 で足す WARN(取得のスキップ、原本サイズ超過、ソースを開けない失敗、列挙の失敗)に限る。それ以外の失敗のログは、v0.8 の (2)(例外のクラス名・固定の理由名・発生箇所だけ)のまま。(7) は (2) の例外で、整形済みの説明文と対象を加えてよいとするもの。
- 限界: URL のパス・ファイル名に書かれた秘密は、名前から判別できないので伏せられない(README に書く)。

---

## 7.3 への追記

| ID | 区分 | 内容 | 本書 |
| --- | --- | --- | --- |
| CM-P-43 | 承認済みの案(プラン D1) | `common/log_context.py`(`log_context`・`ContextLogger`)を新設し、`job_id`・`source_id`・`stage` を行の先頭に付ける。設定は `crawl`、使用は `connectors/web`・`connectors/filesystem`・`crawl/fetch_stage.py`・`crawl/start.py`。本書で `crawl/executor.py`・`crawl/run.py` を使用に足した(この部分は CM-P-45。承認済みの案) | 3章、4.5、4.10、4.11 |
| CM-P-44 | 承認済みの案(プラン D4・8 章の 2・3) | 取得のスキップ・原本サイズ超過・ソースを開けない失敗の WARN を `crawl` が 1 回だけ出す。R11 に処理対象のログの規則を足す。例外のメッセージは出さない | 4.5、6章 |
| CM-P-45 | 承認済みの案(本書で補った細部。2026-12-27 にユーザーが承認) | (a) `executor.py`・`run.py` でも `ContextLogger` を使い、`job_id` のない 3 つの失敗ログに識別子を付ける(既存の本文は変えない)。(b) `ContextLogger` の作り(`log()` の上書きと `stacklevel`)と、渡すメッセージの書き方の制限。(c) README では、最後の INFO の対象を「手がかりであって確定ではない」とし、新しい行が出ない処理を併記する。(d) `crawl ended` の水準は INFO のまま変えず、`LOG_LEVEL=WARNING` で見えない失敗はジョブ記録で確認すると書く。代わりの案: 失敗の `crawl ended` を WARNING に上げる(既存のログの水準が変わる) | 4.5、4.11 |

## 7.7 への追記(この文書が決めないこと)

- ログの保存期間・ローテーション。追加するログの量は対象の数に比例する(FS v0.5 の 9.4)が、同梱の `deploy/compose/` の compose ファイルには、コンテナのログの大きさの上限(`logging` の設定)がない(実装で確認した事実)。設定するかは本タスクの範囲外で、必要なら別に決める(提案)。
