# 0016 digest の扱いの決定・P7 README 更新・実装時確認事項の整理

日付: 2026-12-07
プラン: 0002 P7(メインが直接実施)

## ユーザーの判断(0015 の digest の件)

質問: 実測で `digest` が区切りのない連続で本文全体になることが分かった(設計書は約 1,500 文字・SAPI-P-3 は「API 側で切らない」と確定)。この実装タスクでどう扱うか。
**回答: 「現行の契約のまま実装を完了し、設計書の改訂を別タスクにする」**(推奨案を選択。AskUserQuestion の回答。ユーザー本人の回答)。
→ 契約・コード・テストは変えない。設計書(S 6.4 R-1・SC 5.4・SC 13.6・SAPI-P-3 の数値)の改訂と、対策(API 側で切る・上限を設ける等)の設計は別タスク。実測と抑制設定の候補は `docs/v0.x/test-results/search-api-integration.md` の 6・8 章に記録済み。`apps/api/README.md` の Search の節に注意を書いた。

## P7: `apps/api/README.md` の更新

冒頭(Search API 提供・MCP は未実装・`search/` の参照先)、1 章(提供するもの・Search の性格・構成に `search`)、2 章(Search も認証なし・同じ公開範囲)、3 章(Admin API・Search API の 2 小節。3 EP の表・エラー・429 再試行・digest の注意・5 MiB 級での 503)、5 章(`OPENAPI_ENABLED` を「共通」の区画へ。`SEARCH_INDEX_NAME` の説明)、6 章(両方の `openapi.json`・`python -m loreley_api.search.openapi_export`。Search の出力はコミットしない)、7 章(`admin`・`search` の相互 import なし、`search` の純粋関数・読み取り専用、結合テストの案内)。検証: `tests/search/test_app.py`・`test_openapi.py`・`tests/server` 195 passed。

## 実装時に確認する事項の整理(0002 の 10 章)

| ID | 結果 | 根拠 |
| --- | --- | --- |
| SAM-U-1 | 解決: 同じパラメータで `type` と `range` は両方出ない(`type` があれば `range` の検査をしない)。並びは S 2.4 のとおり(パス → `unknown_field` → パラメータごと → またがる検査) | 0008・0011。`tests/search/base`・`criteria`・`routers/test_request_input.py` |
| SAM-U-3 | 解決: SEP-03 の応答キーは S 5.2 の項目だけ(`schedule_cron`・TTL は出ない)。`source_id` は `StoredRecord.record_id` から取れる | 0010・0011。`tests/search/derivation`・`routers`・`contract/test_search_admin_consistency.py` |
| SAM-U-5 | 解決: 通常シナリオ(SIT-80〜95)は CI で動く。5 MiB 級の機能テスト(`LORELEY_IT_SEARCH_HEAVY=1`)・実測(`LORELEY_IT_SEARCH_MEASURE=1`)は既定で skip し、CI とスクリプトは渡さない。結果の記録先は `docs/v0.x/test-results/search-api-integration.md` | 0004・0014・0015。結合テスト README |
| SAA-U-1 / SAPI-U-5(再インデックス中の挙動) | **未検証**: 再インデックス中(エイリアスが複数の実体を指す間)を作る手段・本タスクの範囲がない。Schema 6 章の切り替えは原子的で通常は起きない | — |
| SAA-U-3 / SAPI-U-13(`title` の NFC) | 解決: Crawler の filesystem コネクタが NFC にして渡し、Indexer は正規化しない。実機で NFD のファイル名の `title`・`path`・`external_id` はすべて NFC で索引され、NFC・NFD の `q` とも当たった。将来のコネクタが NFC にしない場合は NFC の `q` が当たらない場合がある(別タスクの候補: Indexer での NFC 化・コネクタ規約) | 0005・0014 |
| SAA-U-4・5・10・HO-83(負荷・プール) | 実測した(`test_86`)。Search の同時実行 4・8・16 と Admin・`/healthz` の応答、最悪ケース、`total_opened` の増分を記録。**未観測**: urllib3「Connection pool is full」の実発生数(ロガーが ERROR 固定)、`total_opened` の揺れの原因 | 0015・test-results 5・9 章 |
| SAA-U-6(結合文字・絵文字と `max_clause_count`) | 解決: NFC 後 256 コードポイントの 4 種(異なる CJK・絵文字・CJK + U+3099・空白区切りの語)とも 200 | 0014 |
| SAA-U-7(`includes` と highlight) | 解決: 併用でき、断片は `excludes` のときと同一 | 0014 |
| SAA-U-8 / SAPI-U-6(長い URL) | 一部解決: 13,424 文字は 200、未知のパラメータ名 8・20 KiB は JSON の 400、60 KiB は 400 だが JSON でない(uvicorn)。境界は 20〜60 KiB の間(未測定) | 0014 |
| SAA-U-9 / SAPI-U-12 (a)(不正な UTF-8 のパーセント符号化) | 解決: Starlette が U+FFFD に置換し、応答に値は出ない。単体テストで固定 | 0011 |
| HO-90(AM の R2・R3 の `search` の記述) | 確認済み: R2(機能パッケージは互いに import しない)と R3(`server` は機能パッケージを import せず、`main` が組み立て、`FEATURE_PACKAGES` に足す)は実装と一致(`FEATURE_PACKAGES = {health, admin, search}`、許可表・テスト更新済み)。AM の改訂は不要 | `tests/architecture/dependency_rules.py`、0008・0012 |
| SAPI-U-11・U-14(5 MiB 級の検索・キーワードなしの所要時間・429) | 解決(値を記録): 本文が区切りのある日本語なら単独で 5 MiB × 20 件の最悪ケースが p50 約 1.6 秒。429 の原因は親サーキットブレーカー | 0015・test-results |
| 新規: `digest` の長さに上限がない | **未解決(別タスク)**。ユーザーの判断で契約は変えない | 本書・test-results 8 章 |
| 新規: 読み取りタイムアウトと 429 が同じ 503 | 設計書への注の追加を別タスクで検討 | test-results 7・8 章 |

## 変更したファイル

`apps/api/README.md`(のみ。コード・テスト・設計書は変更なし)。

## 未対応事項・次にやること

1. メインが `apps/api` の共通検証と結合テスト全件(HEAVY あり)を再実行する(コードは P6b で変わっていないが、最終確認として 1 回)。
2. R-C(code-reviewer → test-reviewer。P6a〜P7 の差分 `ad3cc39..HEAD`)。
3. タスクレビュー → P8(PR・CI)。
4. 最終報告に、観測 A・B(`%2F` を含む)、`url`・`path` の空文字の挙動変更、SAPI-U-13 の NFC の事実、digest の件(別タスク)を含める。
