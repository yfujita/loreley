// X1 の表のレイアウト(documents 10 章・DS 4.3)。S1 と同じく、列の省略は viewport 基準で決める
// (カード幅ではない。X1 は 840〜1280px で表内スクロールがないことを確認済み。DS 4.3)。
//
// - full(1145px 以上): サイドバー常時。表は全列+補足行
// - compact(840〜1144px): サイドバー常時。列を省き、補足行へ移す
// - stacked(840px 未満): 行をカード状に積み、ラベル付きで全項目を表示する(補足行は出さない)
export type DocumentsLayout = 'full' | 'compact' | 'stacked'

/** Vuetify の `useDisplay` の値(`mobile` は 840px 未満。`lgAndUp` は 1145px 以上)から決める。 */
export function documentsLayoutOf(display: { mobile: boolean; lgAndUp: boolean }): DocumentsLayout {
  if (display.mobile) return 'stacked'
  return display.lgAndUp ? 'full' : 'compact'
}
