# 0013 レビュー R-B(P4a・P4b・P5)

日付: 2026-12-07
プラン: 0002 5.1 R-B。比較基準: R-A 完了コミット `c18da23` から `8abcecf`(P4a `4a05276`・P4b `ccf9746`・P5 `8abcecf`)。
順序: code-reviewer → test-reviewer(変異確認。他の作業と並行せず)→ 軽微な指摘をまとめて対応 → 検証。Critical・Important はなかったので再レビューはしていない。

## code-reviewer: 要修正なし(Critical・Important なし。Suggestion 2・Nitpick 2)

- 確認済みで問題なし: R-S1 と runner 経由の読み取り(R9)、失敗の写像(400 を含め 503 `unavailable`・`retryable=true`・部分結果なし。message は S の例と完全一致する固定文)、SEP-03 の直列・最初の `Failed` で打ち切り・0 件で後続を呼ばない・`record_id` 昇順、ログ(固定文 + `%s` のみ、`extra`/`exc_info` なし、`SearchCriteria` 等の repr は渡していない)、400 の列挙と並び(実際に叩いて確認)、重複パラメータは最後の値、整数は生文字列を自前検査、SEP-02 の `document_id` 検査(大文字は 400)、応答モデルと S 2.6 の一致、OpenAPI(422 除去・integer・operationId・冪等・失敗後の再試行)、main(runner は 1 つ・クライアントを足さない・`build_app` は外部に接続しない・本物の Reader の索引名・エイリアスの結線)、Admin への影響なし(`admin/`・`server/`・`common/http/` の差分が空)。
- **[Suggestion・記録のみ] 観測B(パスの `%0A` が 404)は `%2F` でも起きる**: Starlette がルーティング前に `%2F` を `/` に復号するため `{document_id}` に一致せず、404 `not_found`(S 4.5 の表の 400 とは字面がずれる)。0011 の判断(Admin と同じ挙動・影響が小さい・契約変更は不要)に同意。次に S を改訂するときに「パスの区切りになる値(`/`・改行)は 404 `not_found`」の注を足すことを検討する。今回の設計書改訂は不要。**最終報告でユーザーに伝える**。観測A(生の UTF-8 バイトが Latin-1 として復号される)は ASGI サーバー側の問題で、Search の契約の問題ではない。
- **[Suggestion・見送り] ERROR ログの保存値由来の `_id`・`source_id` をエスケープしていない**(`unreadable_log.py`・`source_list.py`)。書き手は Indexer と Crawler だけで `source_id` の形式も検証されており、現実の危険は小さい(推測)。設計(SC 11.2)が出す項目の範囲内。R-S1 により services から `common.http` のエスケープ関数は import できない。**将来対応**(`%r` で出す、または `common` の HTTP 非依存の場所に小さなエスケープ関数を置く)。
- [Nitpick・採用] `schemas/sources.py` の docstring が存在しないテストファイルを参照 → 直した。
- [Nitpick・採用] `log_unreadable_document` の `outcome` を `Literal["excluded", "rejected"]` に。

## test-reviewer: 要修正なし(Critical・Important なし。Suggestion 3・Nitpick 6)

変異確認は 70 件(うち 2 件は old と new が同一の無効な変異)。有効な 68 件のうち生き残りは 1 件(S-1)だけ。作業ツリーは元に戻っていることをメインが `git status`(空)・`ps`(止まった cp/rm/mv なし)で確認した。

- **[S-1・採用]** `root_path_in_servers=False` を削除する変異が全テストを通過した。→ `TestClient(create_app(...), root_path="/proxy")` で公開される `servers` が `[{"url": "/api/search/v1"}]` のままであるテストを追加。変異で落ちることを確認し、元に戻した。(Admin の同じ穴は、Admin のコード・テストを変えない方針のため手を付けない。申し送りに残す。)
- **[S-2・見送り]** `s_examples.json` と S の JSON 例の一致は自動では保てない(`docs/` は CI で何も実行しない規則のため、0011 判断5 で承知の上)。現時点では 15 ブロックの一致をレビュアーが機械抽出で確認済み。S を改訂するときに `s_examples.json` も更新する(`test_spec_examples.py` の docstring にある)。
- **[S-3・採用]** 想定外の例外の 500 応答の検査が `code` と値の不在だけだった → 応答本文全体を `{"error": {"code": "internal_error", "message": "an internal error occurred", "retryable": false}}` と完全一致で検査(3 つの EP のテスト。期待値は実装の定数を import せず独立したリテラル)。
- [N-1・採用] Starlette の挙動を固定したテスト(Latin-1・U+FFFD・孤立サロゲート)の docstring に「落ちたときは契約の変更ではなく観測の更新で足りる」を追記。
- [N-2・見送り] `test_dependencies.py` の構造固定(SD' 4.2 の固定。フィールドを足すとき直す前提)。
- [N-3・見送り] private 名の import(`_adjust_openapi`・`_Unconnected`・`main` の spy)。複製した調整を固定する目的上やむを得ない。
- [N-4・採用] `search-200` の `check_response=False` を True に(q・source_ids のセンチネルが応答にエコーされない検査)。`fetch-200` は本文・`document_id` が正当に応答に出るので False のまま、理由をコメントに残した。
- [N-5・採用] 上記 code-reviewer の Nitpick と同じ。
- **[N-6・訂正]** **0012 の「`search` 区分の飽和テストは約 5〜6 秒」は不正確**。飽和テストの実測は約 0.1 秒(`--durations` の call 0.09 秒)。`tests/server/test_blocking_isolation.py` ファイル全体の約 6 秒は、既存の Crawler 遅延テスト(3.05 秒・1.58 秒)を含む。0012 は書き換えず、ここで訂正する。
- 飽和テストの評価: 待ちはイベント駆動(16 件の到達を待つ。`fail_after(10 秒)`)で固定 sleep なし、`num_entered == SEARCH_LIMIT`(上限を超えて実行されない)も検証、デッドロックは有界(`release.wait(timeout=10)` とフィクスチャの `release.set()`)。単独 12 回・CPU 負荷下 5 回すべて成功。区分変更の変異は落ちる。
- 良い点: 期待値が S の表・JSON 例から独立、変異のほぼすべてが即座に落ちる、Admin との一致テストのデータ(ミリ秒・`+09:00`・`source_delete`・未知のジョブ status・`extract_failed`)の弁別力、機密センチネルが 200/400/404/503/500 と DEBUG ログ・アクセスログ・ERROR ログを横断。

## 変更したファイル(R-B の指摘対応。apps/api)

- src: `search/schemas/sources.py`(docstring)、`search/services/unreadable_log.py`(`Literal`)
- tests: `tests/search/test_app.py`、`tests/search/routers/{test_search_documents,test_fetch_document,test_list_search_sources,test_secret_output,test_request_input}.py`

## 検証(メインが再実行)

| 検証 | 結果 |
| --- | --- |
| `uv run pytest -q` | 5089 passed(P5 の 5088 + 1。skipped・failed なし) |
| `uv run ruff check` | All checks passed |
| `uv run ruff format --check` | 346 files already formatted |
| `uv lock --check` | 差分なし |
| `git diff <開始SHA> -- admin/` | 空 |

R-B は完了(code-reviewer: 要修正なし、test-reviewer: 要修正なし。採用した指摘は対応済み)。

## 未対応事項(将来対応・申し送り)

- ERROR ログの保存値(`_id`・`source_id`)のエスケープ(将来対応)。
- Admin の OpenAPI の `servers` の `root_path_in_servers` を固定するテストの穴(Admin の変更になるので今回は対象外)。
- S 4.5 の注(パスの区切りになる値は 404 `not_found`)は、次の設計書改訂時に検討。
- 次: P6(結合テストと実測)。事前に、ポート 9200・8000・8001・8080・8090 の占有と、他のコンテナを確認する。
