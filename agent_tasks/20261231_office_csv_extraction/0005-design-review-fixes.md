# 設計レビュー(D2)と修正

document-reviewer の指摘: Critical 3(xlsx で、巨大な 1 行・重複シート参照・共有文字列の多重参照により上限が効かない)、Important 4、Suggestion 4。system-designer が全て反映。

## 0002 からの方針変更

xlsx は openpyxl をやめ、lxml の target パーサーで木を作らず逐次に読む(理由は arch v0.14 4.5.1 の比較表: 数える処理と読む処理が 1 回で済み、検査の抜け道ができない)。本番依存の追加はなく `lxml>=6.2.1,<7` への更新のみ。openpyxl は dev 依存。

追加: connector-interface-v0.8(MIME 一覧の正本を Indexer 設計へ)。

次: 変更した節の再レビュー。
