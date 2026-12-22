# P4: 承認内容の反映と既存設計書の改訂

## 変更したファイル

- 新規 3 本(v0.1): 承認された判断の区分を「確定」に更新
- `system-design-v0.11.md`、`api/api-base-design-v0.10.md`、`api/search/search-api-v0.4.md`(差分版)(system-designer)
- `product-design-v0.25.md`(document-writer)。依頼外の同じ前提の修正: 1.4・8.2 の対象クライアントを Claude Code に(受け入れ基準の変更)、2 章・8.2・9.2 #14
- `CLAUDE.md`(メイン)

## 最終承認で確認する事項

1. G1 の 15 項目に含まれず「案」のままの判断: MCP-P-2・7・8・11・22(一部)・27〜32・41・42
2. PD 8.2 の対象クライアントを Claude Code にした変更
3. PD 8.2 の Origin の基準「許可した呼び出し元から利用できる」は、CORS を返さない設計(MA 5.1)ではブラウザのページから直接使えない
4. PD 9.1 の承認待ちの表に「MCP の Origin 検証」の行が残る
5. SD 11.3 C-11 が 5.4・12.2 #16 と食い違う(改訂範囲外。1 行の追加改訂を推奨)
6. SD 6.3・7.3 の Indexer 非公開の記述と compose の食い違い(以前から。持ち越し)

## 次にやること

P5(document-reviewer)。
