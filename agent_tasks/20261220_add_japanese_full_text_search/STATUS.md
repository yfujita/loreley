# タスク状態

## 基本情報

- 状態: done
- 現在工程: 完了(PR #132 マージ済み)
- 最終更新: 2026-12-21
- 最新作業記録: 0028-merge-and-close.md

## 現在の状況

G2 は承認済み(0021。G2-1〜G2-8 すべて推奨のとおり)。フェーズ 4〜9 は完了(0022〜0027)。PR #132(コミット 8f5da50。`agent_tasks/` は含めない)は CI(`ci-result`)が成功し、ユーザーがマージした(マージコミット 8c9f05d。Issue #130 はクローズ)。task-reviewer は Critical なし。ブランチ `feature/japanese-full-text-search`。

## 次のアクション

1. 完了の記録の PR(本 PR)のマージ(ユーザー)
2. 下の「ユーザー判断待ち」の回答に応じた別作業(設計書の 256・HO-74・U-n、Issue #130 の本文)

## 未解決事項

- 設計書に「256」が残る(`ui-search-functions-v0.1`、`ui-search-frontend-v0.1`、`ui-design/search-view-v0.1` とモック、`search-api-module-structure-v0.2`)。最新版(`ui-search-*-v0.2`)に読み替えの注記があるかは未確認
- HO-74 の状態の正本(`api-base-design-v0.9.md` 9.2.16)は「別タスク」のまま
- 設計書の U-n(Schema v0.12 の U-9・U-10、SC の SAA-U-16・U-17、S の SAPI-U-13・U-19)は、解決済みの分の状態が未更新
- GitHub Issue #130 の本文は `q` 256 のまま(0000 は 100)
- 見送り: `SearchStage` の型を `Literal` にする(任意)、SIT-122 の順位の厳密な検査(S-2)、`match_none` の単独テスト、結合テスト `samples/README.md` の `ruff format` の既存差分(CI の対象外)
- 既知の制限: `ﷺ`×100 は 503(Issue #131)。2-gram だけの当たりが `digest` に入らないことがある(G2-5・G2-7 で承認済み)

## ユーザー判断待ち

0027 の「ユーザーに確認する点」1〜3(設計書の 256・HO-74・U-n を完了記録の PR で直すか、別タスクにするか。Issue #130 の本文を直すか)
