# 作業プラン: クロール対象の URL・ファイルパスをログに出す(Issue #157)

状態: ユーザーの承認待ち。パスは `apps/crawler/src/loreley_crawler/` から。

## 1. ゴール(受け入れ基準)
- INFO ログだけで「どのジョブが、どの段階で、何を処理しているか」を追える。
- Web は実際に送る要求ごと、FS は走査するディレクトリ・読むファイルごとに、処理の開始前に INFO が 1 行出る。
- 取得のスキップ・原本サイズ超過・列挙の失敗が、確定時に WARN で 1 回だけ出る。
- クエリ値、認証情報、生の制御文字、生の例外メッセージ、FS ルートの絶対パスが追加ログに出ない(テストで確認)。
- 列挙・取得の結果、リトライ、削除、ジョブ記録は変わらない。
- 設計書・README・テストを更新し、`ci-result` が成功する。

## 2. 前提
- 0001 の A1〜A4 に従う。
- 登録段階は対象外(`document_rejected`、Indexer が検出したサイズ超過)。
- 識別子衝突・件数超過は既存の `crawl ended: ... outcome=failed(理由)` のまま。
- 抑制設定は足さない。`LOG_FORMAT` は変えない。移行・後方互換は考慮しない。
- 標準ライブラリで実装でき、外部仕様に依存しないので調査フェーズは置かない。

## 3. 設計
### D1. job_id・source_id・段階
- `common/log_context.py` を新設(`contextvars`)。`log_context(**fields)` は with で項目を重ね、抜けると戻す。`ContextLogger`(`LoggerAdapter` 派生)は文脈があればメッセージ先頭に `[job_id=… source_id=… stage=…] ` を付ける。値の `%` で壊れないよう引数で渡す。
- 設定: `crawl/executor.py` の `__call__`・`run_until_finish_notice`(`job_id`・`source_id` は `loggable_id` を通す。`finally` の `run.close()` まで含む)、`crawl/run.py` の `_open_enumeration`・`_read_chunk` の `next()`(`stage=enumerate`)、`crawl/fetch_stage.py` の `fetch` 全体(`stage=fetch`)。
- 使用: `connectors/web`・`connectors/filesystem` の各ロガー、`crawl/fetch_stage.py`、`crawl/start.py`。
- Connector は `common` だけに依存し R5 を守れる。クロールは 1 スレッドなので R9 に反しない。`create` の引数で渡す案は不採用(IF 変更が要り、段階を渡せない)。

### D2. Web の INFO
- `connectors/web/transport.py:310` の `pacer.wait` 直後。実要求 1 回に 1 行(リトライ再送・リダイレクト各段・robots.txt も)。
- 既存の「リトライする」ログは残す(失敗理由と待ち時間)。キャッシュヒットと robots 拒否は出ない。

### D3. FS の INFO
- 走査: `filesystem/enumeration.py:95` `_read_directory` の `scandir` 前。読み取り: `filesystem/fetch.py:74` の `open` 前(ルート外検査の後)。
- 相対パスを `format_display_text`(`message_path_max_chars`)に通す。ルートは `.`。
- 終了時件数ログの `source_id` は D1 と重複するので本文から外し、不要になる受け渡し(`_Walker`・ストリーム・`FileSystemConnector`)を消す。

### D4. WARN
| 事象 | 場所 | 内容 |
| --- | --- | --- |
| 取得のスキップ | `crawl/fetch_stage.py:68` `_handle_failure`(リトライ尽きた後、記録前) | 分類・試行回数・対象・説明 |
| 原本サイズ超過(Crawler 検出) | 同上 | スキップと別の文言 |
| 列挙の失敗 | 各 Connector のストリーム `next()` で最初の失敗時 | 「列挙の失敗」と分かる文言。再送出では出さない |
| ソースを開けない(FS ルート確認など) | `crawl/start.py:131` の except | 分類のみ。`config_invalid` は除く |
| 列挙中のその他 4xx | 既存のまま(`web/enumeration.py:268`) | 識別子が付くだけ |

- 説明は `ConnectorError.message`(固定文・HTTP ステータス・errno 名・表示形のみ)。crawl 側でも `format_display_text`(512 文字)。
- FS ルートの失敗は説明に絶対パスが入るので `path=.` と分類のみ(詳細は従来どおり `failure_detail`)。
- 想定外の例外は型名と errno 名のみ。`ConnectorInterrupted` と閉じる処理では出さない。
- 列挙中の 404・410、robots、noindex、範囲外は WARN にしない。

### D5. 対象の表示形
- `connectors/interface/models.py` の `DocumentRef` に `display_name: str | None = None` を追加。Web は `to_display_url(url)`、FS は整形済み相対パス。`documents/enumeration.py` の `_check_shape` で型検査。`None` なら `target=-`。
- 理由: Web の `external_id` はクエリ値を含みログに出せない。サイズ超過(`size_hint`)と想定外例外の説明には対象がない。
- 同じ表示になる対象は WARN の `document_id` で区別する(INFO には付けない)。

### 文言の例(言語は各モジュールの既存に合わせる)
```text
INFO ...connectors.web [job_id=J source_id=S stage=enumerate] 要求を送る: https://example.com/docs/index.html
INFO ...connectors.web [job_id=J source_id=S stage=fetch] 要求を送る: https://example.com/a.pdf?…
INFO ...connectors.filesystem.enumeration [job_id=J source_id=S stage=enumerate] scanning a directory: path=.
INFO ...connectors.filesystem.fetch [job_id=J source_id=S stage=fetch] reading a file: path=documents/manual.pdf
WARNING ...crawl.fetch_stage [...] skipped a document: document_id=D reason=fetch_transient attempts=3 target=https://example.com/old.html detail=文書を取得できない(HTTP 503): https://example.com/old.html
WARNING ...crawl.fetch_stage [...] document not registered because it is oversized: document_id=D target=big.pdf
WARNING ...connectors.web [...] 列挙に失敗した: reason=enumeration_incomplete detail=アクセスする権限がない(HTTP 403): https://example.com/x
WARNING ...connectors.filesystem.enumeration [...] enumeration failed: path=. reason=source_unreachable
WARNING ...crawl.start [job_id=J source_id=S] could not open the source: reason=source_not_found
```

## 4. 影響範囲
- 新規: `common/log_context.py`
- 変更: `crawl/{executor,run,fetch_stage,start}.py`、`connectors/interface/models.py`、`documents/enumeration.py`、`connectors/web/{transport,enumeration,retry,pacing}.py`、`connectors/filesystem/{connector,enumeration,fetch}.py`
- 設計書(追補形式の新版): `connector-file-system-v0.5.md`(4.4・9.4・10章)、`connector-web-v0.7.md`(12.5・13章)、`connector-interface-v0.6.md`(3.2)、`crawler-module-structure-v0.10.md`(4.5・4.7・4.10・4.11・R11)
- `apps/crawler/README.md`(ログの節)

## 5. フェーズ(1 ブランチ・1 PR、順番に)
1. 設計書: ブランチを切り開始 SHA を記録。system-designer が起草(新 ID は `-P-` の続き番号、出典は本プラン承認)。document-reviewer がレビュー。プランにない判断が出たらユーザーに確認。
2. 実装とテスト(code-implementer): (1) common・crawl (2) Web (3) FS (4) README(最後の行が処理中の対象、stage の意味、キャッシュヒットは出ない、WARN の種類、ログ量は要求・ファイル・ディレクトリ数に比例し `LOG_LEVEL=WARNING` で減らせる、パス内トークンは伏せられない、crawl started の後に走査の行がなければ FS ルート確認中)
3. 検証: `apps/crawler` で `uv run ruff check`・`uv run ruff format --check`・`uv run pytest -rs`。メインも再実行。
4. レビュー: code-reviewer と test-reviewer(並列)。基準はフェーズ2開始 SHA。重点は秘密情報・行の偽造・WARN の回数・挙動不変。web-ui-reviewer は画面変更がないので省略。
5. 結合テスト: `scripts/run-crawler-integration-test.sh`(変異確認と同時に回さない)。`--keep` で実ログを確認し片付ける。
6. タスクレビュー: task-reviewer。
7. PR(Issue #157 参照)と `ci-result` の確認。マージはユーザー。

指摘対応: Critical/Important は修正して再レビュー。Suggestion/Nitpick は判断して記録。

## 6. テスト方針
| 観点 | 確認 |
| --- | --- |
| 文脈 | 入れ子・例外時の復元、文脈なしは無変更、値の `%`、2 スレッドで混ざらない |
| 開始前の出力 | 名前解決・接続、`scandir`・`open` の呼び出し時点で行が出ている |
| Web の回数 | 通常・リトライ・リダイレクト・robots.txt で要求数=行数。キャッシュヒット・robots 拒否は 0 |
| FS のパス | ルートは `.`、他は相対パス。除外対象は出ない |
| 取得の WARN | スキップ 4 分類とサイズ超過で各 1 回。リトライ成功は 0 回。連続スキップ上限の回も出る。`size_hint` 超過・想定外例外でも対象が出る |
| 列挙の WARN | 失敗で 1 回、`next()` 再呼び出しで増えない。中断・404・robots・noindex・範囲外は 0 |
| 漏洩 | クエリ値・ユーザー情報・本文・例外メッセージ・ルート絶対パスが出ない。改行入りファイル名で行が増えない |
| 回帰 | 既存の結果・ジョブ記録テストが期待値変更なしで通る |

直す既存テスト: `tests/connectors/filesystem/test_enumeration.py:619-657`(途中ログ・ファイル名なしの前提)、`tests/connectors/web/test_enumeration.py:770`(`display_name`)、`tests/crawl/test_logging.py`(取得失敗シナリオと `external_id` クエリ値のセンチネル)

## 7. リスク
ログ量増(HTML 以外の Web 文書は 2 行)は README に明記。文脈の戻し忘れは with 文限定と復元テストで防ぐ。ロールバックは PR の revert のみ。

## 8. ユーザーの判断が要る点(推奨)
1. `DocumentRef.display_name` を足す(推奨: 足す)
2. 列挙前にソースを開けない失敗も WARN(推奨: する)
3. A1〜A4、特に生の例外メッセージを出さないことを以前の方針より優先する(推奨: 優先する)
