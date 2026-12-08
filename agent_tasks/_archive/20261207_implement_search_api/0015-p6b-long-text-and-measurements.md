# 0015 P6b 5 MiB 級の機能テスト・実測・digest の長さの実測

日付: 2026-12-07
プラン: 0002 P6 + 0003 R1・R2 + 0004 S1・S2・S3。実装・実行: code-implementer(実 Docker)。メインは diff・ruff・後始末を確認し、結果を `docs/v0.x/test-results/search-api-integration.md` に記録した(詳細な数値はそちらが正本)。

## 実施内容

- `tests/integration/api/test_85_search_long_text.py`(新規。SIT-100〜102 の 13 テスト。`LORELEY_IT_SEARCH_HEAVY=1` のときだけ動く)と `test_86_search_measurements.py`(新規。SIT-110〜115 の 6 テスト。`LORELEY_IT_SEARCH_MEASURE=1` のときだけ動く)。
- `support.py`: 429 の再試行つき書き込み、`rejection_counters`、`ApiLogReader`・`ReadFailureCounts`(`status_429`・`timeout`・`other`)、`RejectionObserver`、`assert_unavailable_is_429`、`ContainerStatsSampler`、長文生成。README: 環境変数・SIT 表・「429 由来の 503 の区別」。アプリ・Admin・設計書は変更していない。
- 結果: `docs/v0.x/test-results/search-api-integration.md` を新規作成し、`admin-api-integration.md` に追記 1 件。

## 結果の要点

- 全件(HEAVY あり): **70 passed / 6 skipped(test_86 = MEASURE 未設定で意図どおり)/ 0 failed**、606 秒。通常 57 passed・0 skipped。MEASURE は別起動で 6 passed。**必須の機能テストの skipped は 0**(S3 を満たす)。
- S1(429 由来の 503): 最終全件実行で 1 件。api ログの最終失敗 `status=429` の行数と、OpenSearch の `breakers.*.tripped` の増加で裏付けた。**429 の原因は親サーキットブレーカー(ヒープ 512m の 95% 超)で、スレッドプールの拒否ではない**(`thread_pool.search.rejected` は全テストで 0)。再試行で吸収された 429 と最終失敗は別に数えた。機能テストは `status=429` だけ許容、読み取りタイムアウトは失敗。実測は `kind=timeout` を別記録して許容。ログ項目の追加は不要だった(S1 の「ユーザーに確認」の条件に該当しない)。
- S2(最悪ケース): 5 MiB × 20 件(本文は区切りのある日本語)・キーワードなし・ハイライトあり・`limit=100` で、単独 p50 約 1.6 秒、4 同時 3.7 秒、8 同時 6.6 秒(503 が 3 件・timeout)、16 同時は全件 503(timeout)で `/healthz` は全件 200。100 件の実測は不可(Docker 約 4 GB)で、推定(約 7.9 秒・約 59 KB)と分けて記録。
- Search 同時実行 4・8・16 と Admin・`/healthz`: 小さい文書では全件 200・429 なし(Search p50 57〜191 ms)。5 MiB 級の連続読み取りでは Admin の一覧も 429 由来の 503 になり、Search と Admin は同じ OpenSearch に依存して分離されない。
- Search は読み取りタイムアウトも 429 も同じ 503 `unavailable`(`retryable=true`)で返し、クライアントからは区別できない(ログの `kind` で区別)。

## 重要な発見: `digest` の長さに上限がない(設計の前提との食い違い)

- 句読点・語区切りのない同質の連続(漢字のみ・ひらがなのみ・カタカナ・空白なし ASCII)では、断片は**本文全体**になる(1k〜5 MiB の全サイズ・全当たり位置。256 行の実測)。5 MiB で約 520 万文字・約 15.7 MB(3 ヒット)。区切りのない漢字 5 MiB × 4 件の単独で応答約 20 MiB。
- 設計書(S 6.4 R-1・SC 5.4・SAPI-P-3(確定))は「約 1,500 文字(実測 1,506〜1,507)・API 側で切らない」。原因は、unified ハイライタが `fragment_size` 以降で最初の境界(句読点・空白・文字種の変更)まで伸び、境界がなければ本文の終わりまで伸ぶこと(OpenSearch 直接の切り分け)。1,506 を出した実測のコーパスは確認していない。API は OpenSearch の `highlight.content` をそのまま返しており、**API の不具合ではない**(256 行すべて一致)。
- 抑制設定の候補: `fragment_size` 等の調整は純粋な連続に効かない。確実なのは `type=plain` + `max_analyzer_offset` だけだが、当たり位置を保てない(上限超の当たりは先頭または highlight なしにフォールバック)。API 側で切る実装が現実的な候補(未実装)。
- 契約(SAPI-P-3 は「確定(ゲート3)」)に関わる判断のため、**ユーザーに確認する**。実装済みの Search API・テストは現行の契約(切らない)どおりで、通常テスト SIT-87 の assertion は実機の挙動(部分文字列・長さ 1,000 以上)に合わせてある。

## 検証(メイン)

IT の `ruff check`・`ruff format --check` は通る(15 files)。変更は `tests/integration/api/` の README・support・新規 2 ファイルと docs/test-results のみ(`apps/`・Admin に差分なし)。後始末: `docker ps -a` は無関係な停止中 `opensearch-opensearch-1` だけ、`data/`・排他ロックなし。全件の再実行(メイン)は、digest の判断の結果次第でコードが変わりうるため、その後に行う。

## 未対応事項・次にやること

1. ユーザーに digest の扱いを確認する(STATUS.md の「ユーザー判断待ち」)。
2. 判断に応じて: 設計書の改訂(R-1 の数値・SAPI-P-3)、API 側の対策の実装(ある場合は code-reviewer・test-reviewer のレビュー付き)。
3. P7(`apps/api/README.md`・確認事項の整理)→ R-C → TR → P8(PR・CI)。
4. 確認していない事項: ヒープが大きい環境、CI・Linux、100 件の 5 MiB 級、`total_opened` の揺れの原因(test-results 9 章)。
