# タスク状態

## 基本情報

- 状態: in_progress
- 現在工程: PR #97 のレビュー対応。digest の最大長(案S・N=300)をユーザーが決定(0022)。digest の最大長(案S・300)を設計書 v0.2 と実装に反映し、レビュー・実機の全件再実行まで完了(0024)。push して CI の確認待ち
- 最終更新: 2026-12-07
- 最新作業記録: 0024-implement-digest-limit.md

## 有効な作業プラン

**現在有効な作業プランは 0002-work-plan.md + 0003-work-plan-revision-1.md**(0003 が 0002 の該当箇所に優先)。加えて 0004 の補足(S1〜S4)を適用する。プランを更新する作業記録を残したら、この記載も更新する。

## 現在の状況

ユーザーが 0002・0003 を承認した(2026-12-07)。5 MiB 級の機能テストは CI に載せない。補足 S1〜S4 は 0004 に記録済み。P0 は完了(0005。ブランチ `feature/20261207-implement-search-api`、開始 SHA `ef99555695920ae5368027078da944ba8c7a343b`、ベースライン 3941 passed、SAPI-U-13 は Crawler のコネクタが NFC を保証・Indexer は正規化しない)。P1 も完了(0006。`openapi_enabled` の共通区画化、`search` 区分 16、3946 passed)。P2 も完了(0007。`documents_reader`・`parse_scored_search`、4020 passed)。P3 も完了(0008。search の base・criteria・query・derivation、アーキテクチャ・契約テスト更新、4628 passed)。R-A レビューも完了(0009。code-reviewer 指摘なし、test-reviewer の Important 解消。4652 passed)。P4a も完了(0010。services・dependencies・Admin との一致テスト、4731 passed)。P4b も完了(0011。schemas・routers・app・openapi_export、5051 passed)。P5 も完了(0012。main への組み込み、5088 passed、admin の OpenAPI 出力は開始 SHA とバイト一致)。R-B レビューも完了(0013。両レビュアー要修正なし、採用した軽微な指摘は対応済み、5089 passed)。P6a も完了(0014。結合テスト 57 passed・0 skipped、合成文書の安全条件は fail-closed)。**digest の長さが本文長に比例しうる件(設計書の約 1,500 文字と食い違い)が見つかり、P6b で実測してユーザーに判断を仰ぐ**。P6b も完了(0015。HEAVY ありの全件 70 passed・必須の skipped 0、MEASURE 6 passed。結果は `docs/v0.x/test-results/search-api-integration.md`)。**digest の断片は区切りのない連続で本文全体になり上限がない**ことを実測で確認(設計書の約 1,500 文字は不成立。API の不具合ではない)。**ユーザーの判断: 現行の契約のまま実装を完了し、設計書の改訂は別タスク**(0016)。P7 も完了(`apps/api/README.md` 更新、実装時確認事項の整理)。R-C の code-reviewer(修正後可・Important 3)の指摘は 0017 のとおり対応済み(結合テスト 86 passed・19 skipped=HEAVY/MEASURE のみ)。test-reviewer の指摘も 0018 のとおり対応済み。タスクレビュー(軽微な修正で完了可)・R-C の限定再レビュー(可)の指摘も 0019 のとおり対応済み。**メインの最終再実行: apps/api 5089 passed、結合テスト全件(HEAVY あり)155 passed・6 skipped(MEASURE のみ)・0 failed**。その後 PR #97 のレビューで digest の最大長(案S・300)を実装(0021〜0024)。**切り出し後の再実行: 結合テスト HEAVY あり 155 passed・MEASURE も有効で 161 passed・skipped 0・failed 0**。

## 次のアクション

1. PR #97 に push し、CI(`ci-result`)の成功を確認する。PR 本文を更新する(SAPI-P-3 を覆したこと・digest の最大長 300・Issue #98・#99)
2. 最終報告(下の「最終報告で伝えること」)
3. ユーザーが PR #97(https://github.com/yfujita/loreley/pull/97)をレビューしてマージする(エージェントはマージしない)

## 解決済み(記録)

- Linux の CI での合成文書の安全条件: **解決(0020)**。PR #97 の CI(`it (api)` 142 passed・19 skipped、`python (api)` 5089 passed、`ci-result` pass)で通った
- S1(429 由来の 503 を既存ログで区別できるか): **解決(0015・0017)**。最終失敗は api ログの `status=429`、再試行で吸収された分は OpenSearch の `breakers.*.tripped` で裏付け。ログ項目の追加は不要。429 の原因は親サーキットブレーカー
- S3: 必須の機能テストの skipped 0(0019: 155 passed・6 skipped=MEASURE のみ・0 failed)

## 未解決事項

- 実装時に確認する事項(0002 の10章)の結果は 0016 の表。**未検証**: SAA-U-1 / SAPI-U-5(再インデックス中の挙動)、SAA-U-8 の長い URL の境界(20〜60 KiB の間で未測定)

## 最終報告で伝えること

- 観測 A: 生(未エンコード)の UTF-8 バイトのクエリは Starlette が Latin-1 として復号する(Search の契約の問題ではない)
- 観測 B: `document_id` のパスの `%0A`・`%2F` は 400 ではなく 404 `not_found`(Admin と同じ。S 4.5 の表とずれる。次の S 改訂で注を検討)。不正なパーセント符号化は U+FFFD になり、応答に値は出ない
- 挙動変更: Indexer が空の `url`・`path`・`summary`・`description` を索引しうるが、S 2.6 に従い API は null で返す(0009)
- SAPI-U-13: `title` の NFC は Crawler の filesystem コネクタが保証(Indexer は正規化しない)。将来のコネクタが NFC にしないと NFC の `q` が当たらない場合がある
- digest: 区切りのない連続で断片が本文全体になる問題を、ユーザー判断で API 側で 1 断片 300 コードポイントに切る方式(案S)に変更し、同じ PR で設計書 v0.2・実装まで行った(0021〜0024)。300 は契約の上限・省略記号なし・切り詰め項目なし・OpenAPI に maxLength なし。細目(目印の形・窓の寄せ方など)は設計書の「案」(承認でまとめて承認)
- 読み取りタイムアウトと 429 が同じ 503 `unavailable`(クライアントから区別不可。ログの `kind`・`status` で区別)

## ユーザー判断待ち

- なし(digest の最大長の方式・N=300・契約の上限・省略記号なし・OpenAPI に maxLength を出さない、はユーザー回答済み。0022・0023)

## 別タスクの候補(申し送り)

- GitHub Issue: #98(同時実行数・リソース制限の再評価)、#99(Nginx のアクセスログに検索語。HO-93)

- 設計書の改訂: 読み取りタイムアウトと 429 が同じ 503 である旨の注、S 4.5 の注(パスの区切りになる値は 404)、A(api-base-design)の次の改訂で Search 設計書の参照を v0.2 にする(SD' I-163)
- Indexer での `title` の NFC 化またはコネクタ規約への明記、ERROR ログの保存値のエスケープ(`_id`・`source_id`)、Admin の `root_path_in_servers` 固定テストの穴
- 結合テスト: 429 裏付け集計の `operation=` 絞り込み、`ComposeControl` の許可リストの単体テスト、13.5(ログの機密)・13.7 の一部の結合での確認
