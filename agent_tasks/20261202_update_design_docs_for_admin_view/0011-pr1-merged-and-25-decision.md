# 0011 PR-1 のマージと、dashboard #25 の判断・PR-2 の開始

作成: 2026-12-05 / 工程: 実施(PR-2 の開始)

## 1. PR-1 のマージ

PR #81(フェーズ 0〜2。`ci-result` 成功)をユーザーがマージした(main は `3dd677c`)。main を pull し、PR-2 用のブランチ `docs/issue-39-update-design-docs-system-e-f` を main から作成した。

## 2. ユーザー決定(2026-12-05)

| 論点 | 決定 | 反映先 |
| --- | --- | --- |
| dashboard の承認済み #25 の 2 点(判定不能に「最後に確認できた状態・日時」を併記、理由「結果が古い=確認結果が古くなっています」)を実装が出していない件(0010 の 4 章) | **(a) #25 のこの 2 点を取り下げ、実装に合わせる**。Admin API・実装は直さない(別 Issue は起こさない) | `docs/v0.x/ui-design/admin/dashboard-v0.2.md`(同一 v0.2 内の更新: 「ユーザー確認が必要」の記述を決定に改めた。区分は確定(ユーザー決定。出典: PR #81 のマージ時の回答))。dashboard のモック `admin-dashboard-v0.1.html` の `#d1-undetermined`(「最後に確認できた状態: …」がある)は、dashboard v0.2 の見送りのとおり次の画面改訂で追従する |

dashboard v0.2 の更新は新版を起こさない小さな更新(取り下げの決定の反映だけ)で、v0.1 が同一版内の更新を認めていた運用に合わせた。旧版 v0.1 は変えていない。

PR-2 に含める: dashboard v0.2 の上の更新、本記録、STATUS(PR-2 の本文で説明する)。

## 3. PR-2 の進め方(0002 の 4 章フェーズ 3。変更なし)

`document-writer` で E v0.6 を先に、F v0.7 をあとに直列で作る(F が E の節を参照するため)。機能設計 v0.4(AF-16 の `rerun_of`)は小さいのでメインエージェントが作る。検証は `diff -u 旧版 新版` と、古い語句の grep。レビューは `document-reviewer`(Important 後は再レビュー)。入力: 0005 の C1-01〜12・C2-01〜06・IN-n の E・F 側・HO26・HO70 (2)・HO71・X-H3-E・X-H3-F・DEC-4、0030 C-1・C-2、0031〜0033、フェーズ 1・2 の新版(DS v0.2・admin-view v0.3・画面仕様。関連文書の版の更新)。

追加で知っていること(フェーズ 2 の作業で見つけた): E 6.7 の `truncated` の「1,000 件」は暫定値で、実装は応答の `indices.length`(`OpenSearchPage.vue:226-230`)。E 4.5 の `featureFlag` は DS 5.3 の外部リンク定義表(`id`・`label`・`source`)と合わせる(HO-26)。

## 4. 次のアクション

E v0.6 の作成を `document-writer` に依頼する。
