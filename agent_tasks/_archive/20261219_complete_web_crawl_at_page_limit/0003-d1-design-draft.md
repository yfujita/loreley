# 0003 D1: 設計書の起草

- 日付: 2026-12-19
- 担当: system-designer(メインエージェントが報告を要約して保存)

## 作成した文書(すべて新しい版の追補。未コミット)

`docs/v0.x/system-design/` の下。

- `crawler/connector/connector-web-v0.6.md`(本体。判断の根拠の正本は 6.8)
- `crawler/connector/connector-interface-v0.5.md`
- `crawler/crawler-architecture-v0.8.md`
- `crawler/crawler-design-decisions-v0.7.md`
- `crawler/crawler-module-structure-v0.9.md`
- `ui-admin/ui-admin-functions-v0.6.md`
- `ui-admin/frontend/ui-admin-frontend-architecture-v0.9.md`

interface と architecture はこれまで全文を書き直す版の上げ方だったが、今回は追補の形にした。
`admin-api-v0.7.md` と `ui-admin-frontend-module-structure-v0.11.md` は変えていない。

## 設計の案(U2 で確認する。いずれも未承認)

| # | ID | 推奨 | 別案 |
|---|---|---|---|
| 1 | CW-P-80(frontier の上限) | 生きている frontier を `残りの予算 × (1 + max_redirects)` までにする。1 件捨てたら、以後はリンクを加えない。予算内の URL を落とさない。メモリは最悪で約 `(1+2m)×max_pages` 件(m=5 で 11 倍)、典型は約 7 倍 | 上限を残りの予算にする(小さいが、転送で処理済みになる穴で落としうる) / 上限なし |
| 2 | CW-P-81(robots の事前判定) | リンクを frontier に入れる前に判定する。予算の外にしか現れないオリジンの robots.txt が取れないと失敗しうる | 取り出し時の判定のままにし、未取得のオリジンのリンクは上限なしで持つ |
| 3 | CW-P-79・CI-P-22(契約) | interface 3.3 の 2 に例外 2a を足し、`Completed.truncated_at_page_limit: int \| None` を足す | 新しい終端の型 / 項目を 2 つに分ける |
| 4 | CW-P-82(判定) | web 6.8.4 の場合分け。予算を使い切った後は要求も robots.txt の取得もしない。起点が `max_pages` を超える場合は先頭から `max_pages` 件だけ要求する | 予算の後も robots.txt を取得して確かめる |
| 5 | CW-P-83・CA-P-81(記録) | `warnings` に `{"code":"page_limit_reached","max_pages":N}`。Admin API は変えない | ジョブ記録に専用の項目 |
| 6 | CW-P-84(既存の処理) | 記録の整理、0 件の警告、前回の完了クロールは、通常の成功と同じ | 打ち切った回は記録を整理しない |

Indexer の変更は不要という判断(web 6.8.6)。

## 実装への指示の要点

web v0.6 の 6.8.3(手順)と 13 章(テスト)が正本。上限あり・なしで要求した URL の並びが一致する比較テストは必須。CIT-75 は 13.4 の 14a〜14d に置き換える。

## 次にやること

- D2(UI 仕様: J2 の警告の文言と `max_pages` の説明文)→ DR → U2
