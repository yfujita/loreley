# 作業プラン(Issue #158)

planner の確定プランの要約。ユーザー承認は不要との指示により、推奨案を採用して進める。名称・文言は設計書で確定する。基準コミット: `3fedd4c`。

## 受け入れ基準
1. Web の個別 URL、FS の個別ファイル・サブディレクトリが失敗しても、後続の正常な対象が登録される。
2. 一時的な失敗は既存方針で再試行し、尽きたらスキップ。恒久的な失敗は再試行しない。
3. スキップがあっても列挙が終端に達すれば `succeeded`。件数・分類・例がジョブ記録と Admin View で分かる。
4. TTL・割合ガードは従来どおり。Indexer は変えない。
5. 起点障害・連続障害・契約違反・Indexer/ジョブ基盤の障害は `failed`、キャンセルは `cancelled`、所有権喪失は中断。いずれも何も削除しない。
6. robots・範囲・SSRF・認証情報除外を弱めない。
7. `enumerated_count == 登録 + スキップ + 原本サイズ超過`、last-seen、終了通知を壊さない。
8. 設計書・README が実装と一致し、`ci-result` が成功。

## 採用した判断
- D1 列挙の契約: `EnumerationStream.next()` に第3の型 `EnumerationSkip`(`reason`, `message`, `display_name`, `consecutive_count`)を追加。例外は従来どおり終端。個別対象を `EnumerationSkip` で申告すれば `Completed` にしてよい。`documents` は形を検査して素通しし、ID 集合・`enumerated_count` に入れない。
- D2 分類 `EnumerationSkipReason`: `access_denied`(401/403/407・ログイン転送 / EACCES・EPERM)、`unreachable`(接続失敗・タイムアウト・408/423/425/429/5xx / UNREACHABLE_ERRNOS)、`not_found`(FS の走査中消失のみ)、`redirect_refused`(範囲外転送・ループ・回数超過)、`robots_unavailable`、`connection_refused`(拒否アドレス・TLS)、`unparsable`(HTML 解析不可・サイズ超過・展開失敗)、`other`。
  - 正常な除外(数えない): 起点以外の 404/410、その他 2xx、対象外形式、noindex、robots 拒否、範囲外、認証値を持つ URL、その他 4xx(既存 WARN)/ FS の隠し・除外・壊れたリンク・ルート外。
  - ジョブ失敗: 起点の失敗(`start_urls` のどれか、FS の `root`)、想定外例外・契約違反、FS の EMFILE/ENFILE/ENOMEM。
- D3 Web: `classify._enumeration_error` は起点なら従来の `ConnectorError`、起点以外は内部例外。`_advance` はその内部例外だけを捕まえる。スキップしたページは文書にせずリンクもたどらない。robots.txt 取得不可の URL はページを要求せずスキップ。`max_pages` の数え方は不変。
- D4 FS: `_read_directory`・`_examine`・`_classify_symlink` の root 以外の失敗は yield する。途中まで読めたディレクトリは結果を捨てて1件のスキップ。サブディレクトリ失敗時は root を読み直し、失敗すれば `source_*`。UNREACHABLE_ERRNOS のみ再試行(3回・1秒・2倍・上限30秒・ジッタ0.2、1列挙の合計100回、環境変数は足さない、中断可能)。
- D5 連続上限: 既存 `CONSECUTIVE_SKIP_LIMIT`(既定20)を共用、取得・登録段階とは独立に計数。数えるのは Connector、判断は `crawl`。リセット: Web は判定できた応答(2xx・404・410)、FS はディレクトリを読めた/エントリを判定できた。到達で `failed`(`enumeration_failed`)、処理中チャンクは登録しない。再試行予算が尽きても失敗にせず、以後は再試行せずスキップ。総数上限は設けない。
- D6 件数・警告: `registration` と `SkipStage` は変えない。`warnings` に `{"code":"enumeration_errors_skipped","count","reasons":[{reason,count}],"examples":[{reason,target}](最大20)}` を1件。失敗・キャンセル時も残す。`target` は表示用に整形した値のみ。crawl が1件1行 WARN、Connector は重ねて出さない。
- D7 状態: 取得・登録・列挙のスキップだけなら `succeeded`(`crawl/executor.py`)。`partially_succeeded` は `invalid_id_count > 0` のみ。利用者に見える変化なので PR に明記する。
- D8 Admin API・OpenSearch マッピングは変えない(`warnings` は素通し)。Admin View は警告カタログに1件追加(件数・分類・例・「列挙できなかった既存文書は期限後に削除されうる」・確認先)。

## 影響範囲
- crawler: `connectors/interface/{connector,models}.py`, `documents/enumeration.py`, `crawl/{run,executor,warning_log}.py`, 新規 `crawl/enumeration_skips.py`, `connectors/web/{classify,enumeration}.py`, `connectors/filesystem/{enumeration,errors,connector}.py` と対応テスト
- web: `admin/features/jobs/catalogs/warningCatalog.ts(.test)`, `tests/e2e/admin/jobs/jobDetail.spec.ts`, `tests/real-backend/support/seedDocuments.ts`, `tests/real-backend/admin/jobDetail.spec.ts`(`succeeded`・「成功」完全一致)
- 結合: `tests/integration/crawler/`(`test_61_web_enumeration.py` の失敗期待を継続に変更、FS の追加、README)
- 設計書(新版): product-design v0.27, crawler-architecture v0.9, design-decisions v0.8, module-structure v0.11, connector-interface v0.7, connector-web v0.8, connector-file-system v0.6, admin-api v0.8(warnings 例), ui-design/admin/jobs v0.5。`system-design/ui-admin/` は該当記述があるときだけ
- `apps/crawler/README.md`

## フェーズ
1. 設計書(system-designer → web-ui-designer)、document-reviewer
2. 契約と crawl(偽 Connector のテスト込み)
3. Web Connector / 4. FS Connector(互いに独立)
5. Admin View と README
6. 結合テスト改訂。`scripts/run-crawler-integration-test.sh` と `scripts/run-admin-real-backend-test.sh` は順に実行(他のコンテナは止めない)
7. レビュー: code-reviewer + test-reviewer(並列)、web-ui-reviewer
8. PR(`Closes #158`、D7 を明記)、`ci-result` 確認
9. task-reviewer

調査フェーズは置かない(標準ライブラリと既存コードのみ)。web-ui-reviewer は画面が変わるため実施。

## テストの重点
継続/分類各行/再試行回数と予算切れ/19件継続・20件失敗・リセット・取得段階と独立/起点失敗/再試行待ち中のキャンセル・所有権喪失/件数照合/状態/契約違反/クエリ値・認証値・root 絶対パスの非漏洩。結合: 削除がガード内なら実行・超過なら `skipped_by_ratio`、連続20件で何も削除しない。

## リスク
広域障害を個別扱いして大量削除(起点=failed、連続上限、root 再確認、割合ガード)/「一部成功」が減り欠落に気づきにくい(警告表示)。ロールバックは revert。
