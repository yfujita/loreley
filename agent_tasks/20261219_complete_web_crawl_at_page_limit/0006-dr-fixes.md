# 0006 DR の指摘の反映

- 日付: 2026-12-19
- 担当: system-designer、document-writer、メインエージェント

## 実施したこと(すべて未コミット)

- system-designer: C1、I1〜I3、S1〜S3 を設計書に反映した。
  - I1 の単純な規則は検証して成り立ったので、推奨案を差し替えた。`len(discovered) >= max_pages×(1+max_redirects)` か `requested == max_pages` で、新しいリンクを捨てて `dropped` の印を立てる。`queued`・`live` の管理と不変条件の経路はなくなった。
  - 上限なし(案 C)は、U2 の選択肢として残した。
- document-writer: プロダクト設計 `product-design-v0.24.md` を作った(I4。1.4、2 章、4.1、4.6、8.2、9.1)。関連文書の参照は `connector-web-v0.4.md` のまま。
- メインエージェント: N1。`sources-v0.6.md` の「上限に達すると」を「上限を超える分があると」に直した。

## U2 で確認する案(更新版。0003 の表を置き換える)

1. メモリの扱い(CW-P-80・81): A(推奨。保持を打ち切り、リンクの robots は frontier に入れる前に判定する) / C(上限なし)
2. A の代償: 予算の外のオリジンの robots.txt が取れないと失敗しうる(完了条件との関係)
3. 契約の例外 2a と `Completed.truncated_at_page_limit`(CW-P-79・CI-P-22)
4. 判定の場合分け(CW-P-82)
5. 警告 `page_limit_reached`・`max_pages`(CW-P-83・CA-P-81)
6. 既存の処理は通常の成功と同じ(CW-P-84)

## 次にやること

- DR の再レビュー → U2
