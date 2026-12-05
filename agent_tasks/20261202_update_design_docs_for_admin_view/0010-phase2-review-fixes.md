# 0010 フェーズ 2 のレビューと指摘対応

作成: 2026-12-05 / 工程: レビュー(フェーズ 2)。0009 の成果物(コミット e523761)を `document-reviewer` 2 人(sources・jobs / documents・dashboard・opensearch とモック)でレビューし、指摘を designer が修正し、差分を 1 回再レビューした。修正後のコミットで保存する。

## 1. 1 回目のレビュー(Critical 0)

- sources・jobs: Important 6・Suggestion 10・Nitpick 2。
- documents・dashboard・opensearch・モック: Important 9・Suggestion 6・Nitpick 5。

主な Important と対応(原文で確かめて直した。直さなかった指摘はない):

| 文書 | 内容 | 対応 |
| --- | --- | --- |
| jobs | HO-30 (1) の登録結果カード(件数・`partial` の null は「—」、`phase` が null・未知ならタグを出さない、`registration` が null の 2 通りの文言)が未収載 | 2.8 を新設(実装で確定) |
| sources・jobs・documents | 行外の追記が冒頭と改訂の記録に漏れていた | 件数と列挙を実数に直した(後述) |
| sources | 2.4 の `exclusive`/`required` が API 設計と違う(どちらもなし=`required`、`field` は `ttl_days` 固定) | 直した |
| jobs | 2.3 の「EP-05 は ID だけで受け付ける」は HO-70 後の事実と違う | 当時(0017)と現在(HO-70)に分けた |
| jobs | 2.6 の「約束の削除」は v0.1 に存在しない記述の削除と書いていた(実際は 0016 の 4 章 10 の実装時の文言を 0017 が削除) | 直した |
| jobs | 1.6 の窓の上限が実機未確認と書いていなかった | 「実機未確認。実データは 27 件までの複数ページ動作のみ。超過は単体テストのみ」に |
| documents | B-57(`page` の補正)・B-52 の notfound を「ユーザーの PR レビュー指摘」とした根拠が弱い(0027 は外部レビュー、0028 は再レビュー。0031 の個別確認の一覧にもない) | 帰属を絞り、notfound は「実装で確定(0018 の 3 章 2・0013 の 4 章)」に |
| documents | B-15 はユーザー決定(0022 の 1 章)なのに「確定(出典)は該当なし」 | 8.2 のキャッシュ破棄を「確定」に |
| documents | 8.4 のエラー条件が広すぎる | 3 つ(`tab` 不一致・判別キー欠落・`title` の欠落/型違い)に。他は「—」 |
| documents | 8.3「実データで 10,000 件に届いていない」は記録にない(0030 D-1 は J1 の EP-09) | 削除。X1(EP-11)は「記録なし」 |
| dashboard | v0.1 の承認済み #25 の 2 点(最後に確認できた状態・日時の併記、「確認結果が古くなっています」)を実装が出さないのに「承認済みは変えない」と書いていた | 食い違いとして明記。「ユーザー確認が必要」(4 章) |
| dashboard | 冒頭「追記はない」は誤り(4.1 の読み上げ) | 追記 1 つに |
| opensearch | 3.3 の未知の役割・状態の条件が `classifyShard` より広い | 実装に合わせた |
| opensearch・dashboard | 出典の章番号の誤り(0007 の 4 章→5 章)、追記数 2→3 | 直した |

Suggestion・Nitpick(B-41・B-59 の区分の書き分け、U4 の出典の完全名、ポーリング停止条件、DLG-5 の書き方、#38 の理由を 0028 の原文どおりに、モックの `x1-empty-actions` 削除ほか)もすべて対応した。

## 2. 再レビュー(修正差分。Critical 0)

前回の Important 15 件は、解消 13・部分 2(行外の追記の数、dashboard の #25 の書き方)。新たに Important 2・Suggestion 6・Nitpick 6 が出て、すべて修正した。

- jobs 2.4「起動時の指定」の「導出。ゲート C 承認済み」の注記(v0.1 の本文・モックにある)を実装が画面に出さないこと。同種を探し、jobs 2.6 の「ロック状態」カードのモックの注記(実装 `LockCard.vue` は出さない)も見つかった。jobs の行外の追記は 15 件になった(確認: `JobSummaryCard.vue:3`・`OptionTags.vue:2`・`LockCard.vue:3` はいずれも `//` のコメントのみ)。注記が画面の文字列かレビュー用の表記かは、v0.1・モックから断定できないので、そう書いた。
- documents の冒頭の追記数 6 と記録の 5 行の食い違い。9 章の「古いデータ表示にも更新を出す」を行外と判断(対応表 C3-DOC-01・IN-05 の範囲外。v0.1 のワイヤーフレームには「更新」があるが、本文の記述に空白がある。コードのみ `DocumentsPage.vue:171-196`)し、独立した行にして 6 件に。
- dashboard 3.3 の書き方を、v0.1 の 3.3 の条件つきの記述(「取得できないときは省略する」「理由コードは Admin API 設計で決まる」)を踏まえたものに。「承認の取り下げの記録なし」は「0030・0007 の範囲では見つからない」と範囲を明示。
- documents 8.2 のキャッシュ破棄を、`sources.detail`・`sources.edit` の inactive なクエリも含む記述に(`invalidation.ts:68-76`。S4 の編集用は `gcTime: 0` で通常は該当しない: `queries/sources.ts:73`)。
- ほか: DLG-5 に 0032 の決定 2 を当てた書き方(DLG-5 を名指ししていない)、sources 1.4 の cron ヘルプの区分(Q5 は S1・S2 の併記だけ)、jobs 2.8 の A の提案(「読み取れません」)との文言の違い、#38 の「修正全体への承認と解釈(個別回答ではない)」。

## 3. メインエージェントの検証(修正後)

`git status`: 変更は上の 6 ファイルだけ(旧版・`apps/`・他の docs は未変更)。5 文書の表の列数の不一致 0。実装との照合: `classifyShard`(`clusterValues.ts:52-65`)、`discardSourceQueries`(`invalidation.ts:68-76`)、`gcTime: 0`(`sources.ts:73`)、`executeLabelFor`(`dialogs/operationFailure.ts:109`)、`RegistrationCard.vue`・`DocumentsPage.vue:171-196` の挙動、モックの `x1-empty-actions` が 0 件。0016 の 7 章は `status=null` のときの J2 の件数「—」の記述で、jobs 2.8 の `phase`・`partial` の null の根拠は A v0.5 の HO-30 (1) と実装(2.8 の出典にそう書いてある)。起動したプロセスは残っていない。2 回目の修正(sources・jobs / documents・dashboard)は、自分で照合した項目以外は、designer の報告を原文で再確認していない。

## 4. ユーザー確認が必要な事項(未判断)

dashboard の承認済み #25(ゲート C)の 2 点を、実装は出していない。承認の取り下げは 0030・0007 の範囲では見つからない。

- 承認済み: 判定不能のタイルに「最後に確認できた状態・日時」を併記する。理由の文言に「結果が古い=確認結果が古くなっています」。
- 実装: どちらも出さない(Admin API の `ComponentStatus` に最終成功時刻も「古い」の理由コードもない。v0.1 の 3.3 は「取得できないときは省略」と条件つき)。
- 選択肢: (a) #25 を実装に合わせて取り下げ、dashboard v0.2 の記述を正式な決定にする / (b) Admin API・実装を #25 に合わせる(別 Issue)。
- dashboard v0.2 は実装どおりに書き、承認済みとは書いていない。PR-1 の本文で確認する。

## 5. 未対応事項・次のアクション

- 2 回目の修正の最終確認(`document-reviewer`、修正箇所の限定。本記録のコミット後)。
- PR-1 の作成(push、PR 本文に上の 4 章の確認依頼を書く。`ci-result` の確認。マージはユーザー)。
- PR-2(フェーズ 3)以降は 0009 の 8 章・STATUS のとおり。
