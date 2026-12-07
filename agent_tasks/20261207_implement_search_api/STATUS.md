# タスク状態

## 基本情報

- 状態: in_progress
- 現在工程: PR #97 のレビュー対応。digest の最大長(案S・N=300)をユーザーが決定(0022)。設計書 v0.2 を起草済み → document-reviewer → 細目の「案」の確認 → 実装
- 最終更新: 2026-12-07
- 最新作業記録: 0022-digest-limit-decision-and-design-v0.2.md

## 有効な作業プラン

**現在有効な作業プランは 0002-work-plan.md + 0003-work-plan-revision-1.md**(0003 が 0002 の該当箇所に優先)。加えて 0004 の補足(S1〜S4)を適用する。プランを更新する作業記録を残したら、この記載も更新する。

## 現在の状況

ユーザーが 0002・0003 を承認した(2026-12-07)。5 MiB 級の機能テストは CI に載せない。補足 S1〜S4 は 0004 に記録済み。P0 は完了(0005。ブランチ `feature/20261207-implement-search-api`、開始 SHA `ef99555695920ae5368027078da944ba8c7a343b`、ベースライン 3941 passed、SAPI-U-13 は Crawler のコネクタが NFC を保証・Indexer は正規化しない)。P1 も完了(0006。`openapi_enabled` の共通区画化、`search` 区分 16、3946 passed)。P2 も完了(0007。`documents_reader`・`parse_scored_search`、4020 passed)。P3 も完了(0008。search の base・criteria・query・derivation、アーキテクチャ・契約テスト更新、4628 passed)。R-A レビューも完了(0009。code-reviewer 指摘なし、test-reviewer の Important 解消。4652 passed)。P4a も完了(0010。services・dependencies・Admin との一致テスト、4731 passed)。P4b も完了(0011。schemas・routers・app・openapi_export、5051 passed)。P5 も完了(0012。main への組み込み、5088 passed、admin の OpenAPI 出力は開始 SHA とバイト一致)。R-B レビューも完了(0013。両レビュアー要修正なし、採用した軽微な指摘は対応済み、5089 passed)。P6a も完了(0014。結合テスト 57 passed・0 skipped、合成文書の安全条件は fail-closed)。**digest の長さが本文長に比例しうる件(設計書の約 1,500 文字と食い違い)が見つかり、P6b で実測してユーザーに判断を仰ぐ**。P6b も完了(0015。HEAVY ありの全件 70 passed・必須の skipped 0、MEASURE 6 passed。結果は `docs/v0.x/test-results/search-api-integration.md`)。**digest の断片は区切りのない連続で本文全体になり上限がない**ことを実測で確認(設計書の約 1,500 文字は不成立。API の不具合ではない)。**ユーザーの判断: 現行の契約のまま実装を完了し、設計書の改訂は別タスク**(0016)。P7 も完了(`apps/api/README.md` 更新、実装時確認事項の整理)。R-C の code-reviewer(修正後可・Important 3)の指摘は 0017 のとおり対応済み(結合テスト 86 passed・19 skipped=HEAVY/MEASURE のみ)。test-reviewer の指摘も 0018 のとおり対応済み。タスクレビュー(軽微な修正で完了可)・R-C の限定再レビュー(可)の指摘も 0019 のとおり対応済み。**メインの最終再実行: apps/api 5089 passed、結合テスト全件(HEAVY あり)155 passed・6 skipped(MEASURE のみ)・0 failed**。

## 次のアクション

1. ユーザーが PR #97(https://github.com/yfujita/loreley/pull/97)をレビューしてマージする(エージェントはマージしない)
2. 最終報告(下の「最終報告で伝えること」)は報告済み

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
- digest: 区切りのない連続で断片が本文全体になる(上限なし)。ユーザー判断で契約は変えず、設計書の改訂は別タスク(0016・test-results 6・8 章)
- 読み取りタイムアウトと 429 が同じ 503 `unavailable`(クライアントから区別不可。ログの `kind`・`status` で区別)

## ユーザー判断待ち

- 設計書 v0.2 の「案」の細目(0022)のうち、最大長を契約の上限とするか・省略記号と切り詰め項目なし・OpenAPI に `maxLength` を出さない、の確認(document-reviewer の後)

## 別タスクの候補(申し送り)

- GitHub Issue: #98(同時実行数・リソース制限の再評価)、#99(Nginx のアクセスログに検索語。HO-93)

- 設計書の改訂: S 6.4 R-1・SC 5.4・SC 13.6 の「digest 約 1,500 文字」と SAPI-P-3、対策の設計(API 側で切る等)、読み取りタイムアウトと 429 が同じ 503 である旨の注、S 4.5 の注(パスの区切りになる値は 404)、`s_examples.json` を S の改訂時に更新する
- Indexer での `title` の NFC 化またはコネクタ規約への明記、ERROR ログの保存値のエスケープ(`_id`・`source_id`)、Admin の `root_path_in_servers` 固定テストの穴
- 結合テスト: 429 裏付け集計の `operation=` 絞り込み、`ComposeControl` の許可リストの単体テスト、13.5(ログの機密)・13.7 の一部の結合での確認
