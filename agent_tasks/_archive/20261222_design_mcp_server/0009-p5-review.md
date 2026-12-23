# P5: 改訂分のレビュー

担当: document-reviewer → system-designer(システム設計側)とメイン(PD・CLAUDE.md)が修正 → 再確認。**Critical / Important の残りは 0 件**。

- I-1(確定と承認待ちの食い違い): PD 9.1 の行を分け、SD 12.3 の Origin の行を確認済みへ移した。
- I-2(Indexer の publish の記述): SD 6.3・7.3 に現行 compose の事実を明記。
- Suggestion: SD 11.3 C-11(11 章の該当行として改訂)、PD 8.2 の Origin の文言、公開を広げる手順の参照、HO-102 の対象追加、search-api v0.4 の読み替え、持ち越し一覧の参照を反映。
- メインが PD 9.1 の確認済みの項目に「Origin 検証は MVP に含め、認証は実装しない」を足した。

## 最終承認で確認する事項

1. 「案」のままの MCP-P-2・7・8・11・22(一部)・27〜32・41・42
2. PD 1.4・8.2 の対象クライアントを Claude Code にした変更(受け入れ基準の変更)
3. PD 8.2 の Origin の基準を「許可した Origin を付けた要求は拒否しない」の意味に直した変更
4. 設計書一式の最終承認
