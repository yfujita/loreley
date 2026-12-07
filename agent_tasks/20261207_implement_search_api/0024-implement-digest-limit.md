# 0024 digest の最大長(案S・300 コードポイント)の実装・レビュー・実機確認

日付: 2026-12-07
前提: 0022(ユーザー回答 SG3-29〜31)・0023(設計書 v0.2 のレビューと SG3-32〜34)。

## 実施内容

1. **設計書 v0.2 の限定再レビュー**(document-reviewer。9672d7e): 前回の Important 3・Suggestion 8・Nitpick 7 はすべて解消、新しい指摘は Suggestion 3・Nitpick 3。採用: S-1(「U+E000・U+E001 を含まない」の断言を「その要求の目印を含まない(本文にあるものは残る)」に直した。SC 13.3・SD' 7.6)。見送り(実装に影響しない): S-2(`limit=100` 全件の外挿は JSON 本文だけの見積り)、S-3(S 8.7 の導入文の区分表記)、Nitpick 3 件(h=297 の境界、(c') の枝番、SD' 4.2 のプレースホルダ)。
2. **実装**(code-implementer。9a8c52f): 設計書 SD' 3.3・7.6 のとおり。`search/` 配下の 9 ファイル + 新規 `services/highlight_marks.py`、`apps/api/README.md`、単体・契約テスト、結合テスト(SIT-86・87・100・101・115、README)。名前は `cut_fragment`・`new_marks`・`MAX_DIGEST_FRAGMENT_LENGTH`。偽物の Reader は台本だけ(SAM-U-7)。設計書の「案」からの逸脱なし。
3. **レビュー**(別エージェント): code-reviewer は**マージ可**(Critical・Important なし。Nitpick 2)。test-reviewer は Critical・Important なし、変異確認 56 件のうち未検出 5 件(4 件は等価変異、1 件(M50: 終了目印を `marks.end[:1]` で探す)は Suggestion)、Suggestion 4・Nitpick 4。
4. **レビュー対応**(メイン。5784c42): (a) OpenAPI の `digest` の説明文に「当たりがなければ本文の先頭から」を足した(code-reviewer Nitpick 1)、(b) `test_openapi.py` の `maxLength` 検査を `digest` の中だけにした(Suggestion 2)、(c) SIT-87 のキーワードなしの assertion を「接頭辞」にした(Suggestion 1。断片が 300 に届かない種類でも誤警報にならない)、(d) 期待値を数値で固定したテストと、当たりの中に本文の U+E001 がある場合のテスト(M50 を検出する)を足した(Suggestion 3・4)。見送り: code-reviewer Nitpick 2(`replace` 2 回と「すべて除去」の差。乱数が本文と一致する約 2^-64 の場合のみ。受け入れ済み)、test-reviewer Nitpick(名前・引数名の固定など)。
5. **検証(メイン)**: `apps/api` は 5165 passed 見込み(単体の再実行は下)。結合テスト全件(HEAVY あり): **155 passed・6 skipped(MEASURE のみ)・0 failed**(593.98 秒)。HEAVY と MEASURE の両方: **161 passed・skipped 0・failed 0**(1502.37 秒)。いずれも `run-api-integration-test.sh` 経由(`loreley-it` のみ。終了後に `down -v` 済み)。
6. **test-results 更新**: `docs/v0.x/test-results/search-api-integration.md`(状態・参照版・3 章の実行結果・4 章の追記・6 章の注意・8 章の解消済み・切り出し後の実測・9 章の未検証)。

## 実機で確認できたこと(SAA-U-13)

- SIT-87 の 8 種(漢字・ひらがな・カタカナ・ASCII・16 進・数字・全角英数・4 バイトの漢字)× 4 条件(キーワードなし・先頭・中央・末尾)で、`digest` の断片はすべて 300 コードポイント、本文の部分文字列、UTF-8 に変換でき、キーワードありでは当たりの語が入る。本文に U+E000・U+E001 を含む文書(SIT-86)でも、要求の目印だけが除かれる。本番の形の目印(U+E000・U+E001 + 16 桁の 16 進)で動く。
- 切り出し後(SIT-115)の応答: 区切りのない漢字 5 MiB × 4 件・キーワードなし・`limit=100` で 4,868 B(切り出し前は約 20 MiB)。SIT-114 の 5 MiB × 20 件でも約 11.7 KB。
- OpenSearch の処理・転送量は減らない(設計どおり)。4 同時では 429 由来の 503 が出る(7/51 件。機能テストが許容する形で裏付け済み)。

## 未対応事項・申し送り

- 未検証: `limit=100` の全件が 5 MiB 級のときの api メモリ(外挿。Issue #98)。キーワードありで目印が付かない断片(約 0.5%)は SIT-87 の範囲では発生せず未再現。ヒープが大きい環境・別ホストの OpenSearch。
- 設計書 v0.2 に残る軽微な未反映: 上の S-2・S-3・Nitpick(実装に影響しない)。A(api-base-design-v0.9)・README・結合テストの docstring の Search 設計書の参照は v0.1 のまま(SD' I-163。次の A の改訂で v0.2 にする)。
- 別タスク: Issue #98(同時実行数・リソース制限の再評価)、#99(Nginx のアクセスログの検索語。HO-93)。
- 次: PR #97 に push → CI(`ci-result`)の確認 → PR 本文の更新 → 最終報告。

## 追記(push 後)

- 40e49a9 を PR #97 に push。CI は `ci-result`・`it (api)`(8 分 47 秒)・`python (api)`・`openapi` がすべて pass(run 47795884503)。コード・テストを CI のために変えていないので、R6 の再レビューは不要。PR 本文を更新した(digest の最大長・SAPI-P-3 を覆したこと・Issue #98・#99・設計書 v0.2)。
