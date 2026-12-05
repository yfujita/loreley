# 0007 フェーズ 1 のレビュー指摘と対応

作成: 2026-12-05 / 工程: レビュー対応。対象: DS v0.2・admin-view v0.3・`design-system-v0.2.html`(コミット `cc9b10c`)。レビュアー: `document-reviewer`(1 回目)。修正は作成した `web-ui-designer` に依頼した(指摘 1〜13)。

## 1. 指摘と対応

Critical なし。Important 3、Suggestion 約 10、Nitpick 4。実装との照合(409 の文面、リース期限の文言、⋮ の寸法とロール、ドロワー幅、フォーム幅、色、density、cron の TZ、`lock_state` の文面)は一致した。

| 区分 | 指摘 | 確かめた事実 | 対応 |
| --- | --- | --- | --- |
| Important | DS 2.1「直書きの色は 2 色だけ」は誤り | `#fff` の直書きが 3 か所(`admin/shell/SideNav.vue:46`、`components/form-parts/SettingSwitch.vue:107`、`components/auto-refresh-switch/AutoRefreshSwitch.vue:66`)。メインエージェントも grep で確認(レビューは 2 か所だけ挙げていた) | grep の結果に合わせて書き直した |
| Important | admin-view 7.8 の根拠(S1 は 202 直後に「削除中」にならない)が断定的。確認日 2026-11-26 は S2 の `held_delete` にだけ付く | `queries/invalidation.ts:17-19` は「ならないことがある」 | 「ならないことがある」に弱め、根拠を A v0.5 HO-66 (1) の記述とコメントの引用(結合テスト未再実行)に。区分を 2 行に分けた |
| Important | 範囲外の追記(7.7 の `lock_state` 全種の表・通信失敗/結果不明の表、DS 14 章)が改訂の要点・改訂記録に出ない | — | 冒頭と改訂記録に追記。区分は「実装で確定」(結果不明は 0030 の B-34。ユーザー決定とは書かない)。DS 14 章の `@mdi/js` の出典は「実装タスク `20261127_implement_admin_view` の 0001 Q3」と明示 |
| Suggestion・Nitpick | cron の TZ 文言(画面ごとに違う)・SD §7.5 の版・DS の冒頭と改訂記録の不一致・5.1 の実測の出典・admin-view 冒頭の「重ならない」・S1 の ⋮ の見た目(text。モックは outlined)・7.7 の表の範囲(DLG-1)・実機未確認の範囲・DS 5.3 の E・F との差・実行待ちの期限・ダイアログの表現・並べ替えのセレクト | 実装を読んで確認 | すべて対応(指摘 4〜11・13) |
| 確認事項 | admin-view v0.2 の 10.4 の持ち越し(DS 4.14 に「件数の数字ボックスは省略できる」) | `components/count-tabs/CountTabs.vue:4,52-62` は `item.count !== undefined` のときだけ描く。O1 の `opensearchTabs.ts` の 2 タブは `count` なし | 実装が省略しているので DS 4.14 に 1 節を足した(区分=実装で確定。出典=admin-view v0.2 の 10.4)。メインエージェントの判断(ユーザー確認は不要と判断) |
| 確認事項 | HO-26 の「DS を直す側で解消」の出典 | プラン 0002 の 4 章フェーズ 1(「5.3 は HO-26」)。ユーザー承認 2026-12-05 | 出典を「プラン(0002。ユーザー承認 2026-12-05)」と書いた |

## 2. メインエージェントの検証

`git status`: 変更は DS v0.2 と admin-view v0.3 の 2 ファイルだけ(モック・旧版・他の docs は未変更)。表の列数の不一致 0(バッククォート内の `|` を除いて確認)。`CountTabs.vue` の件数の扱いと `#fff` の 3 か所を自分で確認。

## 3. 未解決・引き継ぎ

- 7.7 の `lock_held` の表の実機確認の有無は、0011・0013・0020・0021・0025・0026 の範囲でしか言えない(他の作業記録に実機確認があれば注を直す)。
- DS 5.3 の「E 4.5」への言及は、E の本文を確認していない(F v0.6 は確認済み)。フェーズ 3 で E・F をまとめて直すときに確認する。
- admin-view 7.9 の「削除を再実行」の折り返しの実機確認、`VTabs`・J1 の最小幅(未確認のまま)。
- Important の修正のため、`document-reviewer` に差分の再レビューを依頼する(プラン 8 章)。
