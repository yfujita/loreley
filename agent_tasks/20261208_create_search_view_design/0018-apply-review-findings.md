# 0018 P6 レビュー指摘への対応と再レビュー

## 実施した作業

- P5(0016)の指摘を担当ごとに修正し、指摘したレビュアーで再レビューした。承認済みの判断に関わるものはゲート 4(0017。VG4-1・VG4-2)で承認を得てから反映した。
- 静的サーバー(127.0.0.1:8765)は R-UI の再レビュー後に停止し、ps と接続で停止を確認した。

## 担当と変更したファイル

| 担当 | ファイル | 主な対応 |
|---|---|---|
| system-designer | SF `docs/v0.x/system-design/ui-search/ui-search-functions-v0.1.md`、SFE `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md` | R-S-1(`refetch()` は検索の対象のときだけ。長すぎるキーワードでは URL を変えない)、R-S-2(SF の P2・P3 委任に決定先を添付)、R-S-4(案・推奨の表記を確定に)、R-S-5・6(関連文書の版、HO 番号の対応)、R-S-8(非 JSON の 4xx は再試行なし)、`mdiMagnify`(VG4-1)、Nitpick |
| document-writer | E v0.7・F v0.9・A v0.9 | R-X の 11 件(A 9.2.17 の正本の分担と HO-96 の抜け、HO-101 に SFE-U-9・10、E・F から HO-96・97 への参照、DS v0.3 の追加など) |
| web-ui-designer | UI `docs/v0.x/ui-design/search-view-v0.1.md`、モック、DS v0.3 | R-UI の I-1・I-2(VG4-2)、S-1〜S-3、N-1〜N-5・N-7、R-S-3(`mdiMagnify`)・7・9・15、DS v0.3 11 章の決定先 |
| メイン | F v0.9(版記述と改訂履歴に 3.1・DS v0.3)、UI 5.4(SEP-03 の失敗に「形の違う応答・空の本文」) | R-X 再レビューの Nitpick、R-S 再レビューの N-3 |

## 再レビューの結果

- R-X: 前回の 11 件すべて解消。新規は Nitpick 1(上の表のとおりメインで対応)。
- R-UI: 「可」。I-1(`aria-disabled` でフォーカスが残ることを実測)・I-2(約 250 文字の ID が 320px で折り返す)ほか全件解消。外部通信・横スクロール・コントラストの問題なし。
- R-S: 前回の指摘はほぼ解消。新規の Suggestion 2・Nitpick 3 は、SF・SFE を system-designer が、UI 5.4 をメインが直した(差分で確認。SF に決定先のない P2・P3 委任は残っていない(凡例・位置づけの説明を除く))。

## 対応しなかったもの(理由)

- R-UI N-6(回転の印のアニメーション): 静的モックのため。仕様 11.2 とモックに「実装では回し、reduced-motion で止める」と注記した。
- R-UI 再レビューの Nitpick(`text-wrap: balance` で日本語の見出しが語の途中で改行される。`word-break: auto-phrase` の提案): レビュアーも任意としており、見た目の微調整は実装時の調整とする(Search View の実装タスクで UI 7 章の見出しの折り返しを調整する)。
- R-X 再レビューの E 改訂履歴の未来形: 当時の記録として読めるため(レビュアーも修正不要とした)。

## 範囲の確認

- 基準 SHA から `apps`・`deploy`・`.github`・`docs/v0.x/product-design`・`docs/v0.x/system-design/api/search` の差分は 0 件。

## 次にやること

- P7: task-reviewer でタスク全体をレビューする。
- P8: コミット・push・PR 作成、`ci-result` の確認、Issue #99 への追記はユーザーに確認してから。
