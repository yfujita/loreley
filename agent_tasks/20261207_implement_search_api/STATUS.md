# タスク状態

## 基本情報

- 状態: in_progress
- 現在工程: R-C 完了。タスクレビュー(TR)へ
- 最終更新: 2026-12-07
- 最新作業記録: 0018-review-c-test-fixes-and-final-run.md

## 有効な作業プラン

**現在有効な作業プランは 0002-work-plan.md + 0003-work-plan-revision-1.md**(0003 が 0002 の該当箇所に優先)。加えて 0004 の補足(S1〜S4)を適用する。プランを更新する作業記録を残したら、この記載も更新する。

## 現在の状況

ユーザーが 0002・0003 を承認した(2026-12-07)。5 MiB 級の機能テストは CI に載せない。補足 S1〜S4 は 0004 に記録済み。P0 は完了(0005。ブランチ `feature/20261207-implement-search-api`、開始 SHA `ef99555695920ae5368027078da944ba8c7a343b`、ベースライン 3941 passed、SAPI-U-13 は Crawler のコネクタが NFC を保証・Indexer は正規化しない)。P1 も完了(0006。`openapi_enabled` の共通区画化、`search` 区分 16、3946 passed)。P2 も完了(0007。`documents_reader`・`parse_scored_search`、4020 passed)。P3 も完了(0008。search の base・criteria・query・derivation、アーキテクチャ・契約テスト更新、4628 passed)。R-A レビューも完了(0009。code-reviewer 指摘なし、test-reviewer の Important 解消。4652 passed)。P4a も完了(0010。services・dependencies・Admin との一致テスト、4731 passed)。P4b も完了(0011。schemas・routers・app・openapi_export、5051 passed)。P5 も完了(0012。main への組み込み、5088 passed、admin の OpenAPI 出力は開始 SHA とバイト一致)。R-B レビューも完了(0013。両レビュアー要修正なし、採用した軽微な指摘は対応済み、5089 passed)。P6a も完了(0014。結合テスト 57 passed・0 skipped、合成文書の安全条件は fail-closed)。**digest の長さが本文長に比例しうる件(設計書の約 1,500 文字と食い違い)が見つかり、P6b で実測してユーザーに判断を仰ぐ**。P6b も完了(0015。HEAVY ありの全件 70 passed・必須の skipped 0、MEASURE 6 passed。結果は `docs/v0.x/test-results/search-api-integration.md`)。**digest の断片は区切りのない連続で本文全体になり上限がない**ことを実測で確認(設計書の約 1,500 文字は不成立。API の不具合ではない)。**ユーザーの判断: 現行の契約のまま実装を完了し、設計書の改訂は別タスク**(0016)。P7 も完了(`apps/api/README.md` 更新、実装時確認事項の整理)。R-C の code-reviewer(修正後可・Important 3)の指摘は 0017 のとおり対応済み(結合テスト 86 passed・19 skipped=HEAVY/MEASURE のみ)。test-reviewer の指摘も 0018 のとおり対応済み。**メインの最終再実行: apps/api 5089 passed、結合テスト全件(HEAVY あり)148 passed・6 skipped(MEASURE のみ)・0 failed**。

## 次のアクション

1. タスクレビュー(task-reviewer)→ 指摘対応
2. P8: push・PR 作成・`ci-result` 成功まで確認(Linux の CI で合成文書の安全条件が通るかを初回で確認。失敗したら R6 の再レビュー)

## 未解決事項

- 実装時に確認する事項(0002 の10章)は作業記録に残す
- S1: 429 由来の 503 を既存ログで区別できるか(P6 で確認。できなければ、ログ項目の追加が機密規則に収まるかをユーザーに確認)
- S1 の見込み(0007): 最終失敗の `status=429` は既存ログに出る。再試行途中の 429 はアプリログに出ない(P6 で OpenSearch 側の手段と併用して確認)
- 観測(0011・0013): パスの %2F・%0A も 404 not_found。 生の UTF-8 バイトは Latin-1 として文字化け、パスの %0A は 404 not_found(Admin と同じ)。契約変更なし。最終報告でユーザーに伝える
- S3: 必須の機能テストの skipped は 0 でなければ完了としない

## ユーザー判断待ち

- なし(digest の件はユーザーが「契約は変えず、設計書の改訂は別タスク」と判断済み。0016)

## 別タスクの候補(申し送り)

- 設計書の改訂: S 6.4 R-1・SC 5.4・SC 13.6 の「digest 約 1,500 文字」と SAPI-P-3、対策の設計(API 側で切る等)、読み取りタイムアウトと 429 が同じ 503 である旨の注
- Indexer での `title` の NFC 化またはコネクタ規約への明記、ERROR ログの保存値のエスケープ、Admin の `root_path_in_servers` 固定テストの穴
