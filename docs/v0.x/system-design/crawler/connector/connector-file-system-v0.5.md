# ファイルシステムコネクタ設計書 v0.5(v0.4 への追補: 処理対象のログ)

- 版: v0.5
- 更新日: 2026-12-27
- 前版: `connector-file-system-v0.4.md`(変更しない)
- 本書の形: **追補**(`connector-interface-v0.5.md` と同じ形)。FS Connector の設計は **v0.4 と本書を組で読む**。食い違うところは本書を正とする。本書にない節は v0.4 のまま。見出しの番号は v0.4 の節番号を指す(v0.4 の節番号は変わらないので、他文書とコードのコメントの「FS n.m」の参照はそのまま使える)。
- 出典: タスク `20261227_log_crawl_targets`(GitHub Issue #157)の要件定義 `agent_tasks/20261227_log_crawl_targets/0000-requirements-definition.md`(以下「0000」)と、ユーザーが承認した作業プラン `0002-work-plan.md`(以下「プラン」)の D3・D4・D5。
- v0.5 の改訂の要点:
  - 走査するディレクトリと読み取るファイルの相対パスを、処理の開始前に INFO で出す。v0.4 の 9.4 の「件数だけを INFO で出す。ファイル名は出さない」「エラー時だけ該当の相対パスを出す」を改める。
  - 列挙の失敗を、確定時に 1 回だけ WARN で出す。ルートの絶対パスはログに出さない。
  - `DocumentRef.display_name`(interface v0.6 の 3.2)に、整形した相対パスを入れる。
- **列挙・取得の結果、エラー分類、説明文(`failure_detail`)は変えない**。
- 変更した節: 4.4(ログの注記)、4.5(`display_name`)、7.3(ログの注記)、9.4(置き換え)、10章(#29〜#33)、11.3(CFS-P-33〜35)。

本書で使う区分: 「承認済みの案」は、2026-12-27 のプランの承認で承認されたもの(CFS-P-33・34)。CFS-P-35 は本書で補った細部で、2026-12-27 にユーザーが承認した。ほかは v0.4 の凡例のとおり。コードの行番号は main `e6ec6de` の時点。

---

## 4.4 への注記(ログ)

v0.4 の 4.4 の「ログ(9.4)にも出る」は、本書の 9.4 の列挙の失敗の WARN を指す。`root` 以外の失敗は、説明文(errno 名と相対パス)をログに出す。7.1 の errno で分類できた `root` の失敗は、説明文に絶対パスが入るので、ログには分類だけを出す(承認済みの案。CFS-P-34)。

## 4.5 への追記(`DocumentRef`)

`DocumentRef` の `display_name`(interface v0.6 の 3.2)に、`format_display_text(相対パス, max_chars=message_path_max_chars)` の値を入れる(承認済みの案。CFS-P-34)。`external_id` と `locator` は v0.4 のまま、OS の名前を加工しない。

## 7.3 への注記(ログ)

v0.4 の 7.3 の「ログ(9.4)にも出る」は、`root` 以外の列挙の失敗と取得の失敗に限る。`root` の失敗の説明文(`root` の絶対パスを含む)は、`failure_detail` にだけ載る(承認済みの案。CFS-P-34)。説明文そのものは変えない。

---

## 9.4 ログ(v0.4 の 9.4 を置き換える)

ロガーは、列挙が `loreley_crawler.connectors.filesystem.enumeration`、取得が `loreley_crawler.connectors.filesystem.fetch`。行の先頭の `[job_id=… source_id=… stage=…]` は `common` の `ContextLogger` が付ける(module-structure v0.10 の 4.11)。文言は英語(既存に合わせる)。

| 水準 | 時点 | 文言(識別子の部分を除く) | 回数 |
| --- | --- | --- | --- |
| INFO | ディレクトリの `scandir` を呼ぶ直前(`enumeration.py:95` の `_read_directory`) | `scanning a directory: path=<パス>` | 走査するディレクトリごとに 1 回。`root` は `path=.` |
| INFO | ファイルの `open` を呼ぶ直前(`fetch.py:75`。`locator` の検査の後) | `reading a file: path=<パス>` | 取得の試行ごとに 1 回(`crawl` のリトライで読み直すときも出る) |
| INFO | 列挙が `Completed` になったとき | v0.4 の件数のログ。`source_id=` は本文から外す(先頭の識別子と重複するため)。件数の項目は変えない | 1 回 |
| WARNING | 列挙が失敗したとき(`FileSystemEnumerationStream.next()` が最初に例外を受けたとき) | `enumeration failed: path=<パス> reason=<分類名>`。下の条件のときは末尾に ` detail=<説明文>` | 1 回。失敗後の `next()` の再送出(4.5)では出さない |

- **パス**: `root` からの相対パスを `format_display_text`(上限は `message_path_max_chars`)に通す。`root` 自身は `.`。`root` の絶対パスは出さない。
- **走査の行が出ないもの**: 開かないディレクトリ(除外パターン・隠し・たどらないリンク)と、対象外のファイル。無視した数は、終了時の件数で分かる。
- **列挙の失敗の行**(出すことと `root` の扱いは承認済みの案。CFS-P-34。細部も承認済み。CFS-P-35):
  - `path` は、失敗したときに走査していたディレクトリ。最初のディレクトリを読む前(`follow_symlinks=true` の `root` の `stat`)の失敗は `.`。
  - `reason` と `detail` は次のとおり。`detail` を付けるのは `enumeration_incomplete` と `connector_internal_error` のとき。

    | 失敗 | `reason` | `detail` |
    | --- | --- | --- |
    | `root` の読み取り(`stat`・`scandir`)の `OSError` のうち、v0.4 の 7.1 の `root` の行にある errno | `source_not_found` / `source_access_denied` / `source_unreachable` | 付けない(説明文が `root` の絶対パスを含む) |
    | `root` の読み取りの `OSError` のうち、7.1 にない errno(`EMFILE` など) | `connector_internal_error` | `connectors.interface` の `to_connector_error` が作る説明文(型名と errno 名だけ) |
    | `root` 以外のディレクトリの読み取りと、エントリの判定の `OSError`(errno を問わない。`EMFILE` も含む。4.4) | `enumeration_incomplete` | `ConnectorError.message`(errno 名と相対パスだけを含む。`connectors/filesystem/errors.py` の `enumeration_incomplete`)。エントリの判定の失敗では、`detail` のパスが `path` のディレクトリの中のエントリになる |
    | `OSError` 以外の例外(不具合など。発生箇所を問わない) | `connector_internal_error` | `to_connector_error` が作る説明文(型名だけ) |

  - どの場合も、例外のメッセージ・traceback は出さない。
  - `Exception` の派生だけを対象にする(`KeyboardInterrupt` などでは出さない)。`close()` の後の `next()`(契約外の呼び出し)でも出さない。
- **出さないもの**: ファイルの内容、認証情報、例外のメッセージ、`root` の絶対パス。ファイル名・ディレクトリ名に書かれた秘密(トークンなど)は見分けられず、そのまま出る(README に書く)。
- 取得の失敗・原本サイズ超過の WARN は、FS では出さず `crawl` が出す(リトライが尽きたかを知るのは `crawl` だけのため。module-structure v0.10 の 4.5)。`create` のルート確認の失敗も `crawl` が出す(同)。
- **不要になる受け渡し**: 件数のログから `source_id` を外すので、`FileSystemConnector`・`FileSystemEnumerationStream`・`_Walker` の `source_id` を消す。`ConnectorType.create` の引数 `source_id` は interface の契約なので残し、FS は使わない(Web と同じ)。
- **ログの量**(推測。実測していない): 1 回のクロールの行数は、おおよそ「走査したディレクトリ数 + 読み取ったファイル数」。1 行を 200〜400 バイトと見て、10 万ファイルで 20〜40 MB。抑制の設定は足さない(承認済みの案。プラン 2 章)。減らすには `LOG_LEVEL=WARNING` にする(`crawl ended` も出なくなる。注意と README の記載は module-structure v0.10 の 4.5)。

例:

```text
INFO loreley_crawler.connectors.filesystem.enumeration [job_id=J source_id=S stage=enumerate] scanning a directory: path=.
INFO loreley_crawler.connectors.filesystem.fetch [job_id=J source_id=S stage=fetch] reading a file: path=documents/manual.pdf
WARNING loreley_crawler.connectors.filesystem.enumeration [job_id=J source_id=S stage=enumerate] enumeration failed: path=docs/private reason=enumeration_incomplete detail=ディレクトリを読み取れない: EACCES: `docs/private`
WARNING loreley_crawler.connectors.filesystem.enumeration [job_id=J source_id=S stage=enumerate] enumeration failed: path=. reason=source_unreachable
```

---

## 10章 への追記(テスト観点)

| # | 観点 | 期待 |
| --- | --- | --- |
| 29 | 開始前の出力(CFS-P-33) | 偽の `FsOps` で、`scandir`・`open` が呼ばれた時点に、その対象の INFO がすでに出ている(応答しない共有でも対象が分かる) |
| 30 | 出る対象(CFS-P-33) | 走査の行の数が、件数のログの `directories` と一致する。`root` は `path=.`、ほかは相対パス。除外したディレクトリ・対象外のファイルの名前は出ない。取得は 1 回の `fetch` につき 1 行。`locator` の検査で拒否したときは 0 行 |
| 31 | 列挙の失敗(CFS-P-34・35) | サブディレクトリの失敗は、相対パス・`enumeration_incomplete`・errno 名つきで WARN が 1 回。サブディレクトリの `EMFILE` など、7.1 にない errno も `enumeration_incomplete`。`root` の失敗は、7.1 の errno なら `path=.` と分類だけ、7.1 にない errno なら `path=.`・`connector_internal_error`・型名と errno 名。`OSError` 以外の例外は `connector_internal_error` と型名だけ。`next()` を呼び直しても増えない。`Completed`・途中の `close()` では 0 回。失敗した列挙で件数のログは出ない(v0.4 のまま) |
| 32 | 漏洩しないこと(CFS-P-33・34) | どのログにも `root` の絶対パス、例外のメッセージ、ファイルの内容が出ない。改行・制御文字・孤立サロゲートを含む名前でも、1 対象が 1 行のまま。長いパスは `message_path_max_chars` で切れる |
| 33 | `display_name`(CFS-P-34) | 整形した相対パスになる。`external_id`・`locator` は変わらない |

直す既存のテスト(`apps/crawler/tests/connectors/filesystem/test_enumeration.py:619-657`): 件数のログの内容の確認は残し、「終了するまで何も出ない」「ファイル名が出ない」の前提は、「件数の行には名前が出ない」と「除外したものの名前はどの行にも出ない」に改める。「失敗した列挙で何も出ない」は、「件数の行が出ない」に改める。

---

## 11.3 への追記

| ID | 区分 | 内容 | 本書 |
| --- | --- | --- | --- |
| CFS-P-33 | 承認済みの案(プラン D3) | 走査するディレクトリと読み取るファイルの相対パスを、`scandir`・`open` の前に INFO で出す(`root` は `.`)。件数のログから `source_id` を外し、不要になる受け渡しを消す。v0.4 の 9.4 の「エラー時だけ相対パスを出す」を置き換える | 9.4 |
| CFS-P-34 | 承認済みの案(プラン D4・D5) | 列挙の失敗を、最初の失敗のときに 1 回だけ WARN で出す。7.1 の errno で分類できた `root` の失敗は `path=.` と分類だけにし、絶対パスをログに出さない。`display_name` に整形した相対パスを入れる | 4.4、4.5、7.3、9.4 |
| CFS-P-35 | 承認済みの案(本書で補った細部。2026-12-27 にユーザーが承認) | 列挙の失敗の行の `path` は、走査していたディレクトリ。`detail` は `enumeration_incomplete` と `connector_internal_error`(`root` の 7.1 にない errno と、`OSError` 以外の例外。型名と errno 名だけ)のときに付ける。代わりの案: `path` を失敗したエントリにする(`ConnectorError` から取り出せず、項目か例外の型を足す必要がある) | 9.4 |
