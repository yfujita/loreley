# 0011 ゲート 2 の回答を UI デザインに反映

## 実施した作業

- web-ui-designer に 0010(VG2-1〜4)の反映を依頼した。見せ方・文言・寸法は変えず、決定の区分と表記だけを更新した。
- designer が grep で未承認の「案」が残っていないことを確認済み。

## 変更したファイル

- `docs/v0.x/ui-design/search-view-v0.1.md`: 冒頭の版の行・更新履歴、0.1 決定の区分(「確定(ゲート 2。ID は SVD-P-n のまま)」)、各節の見出し、13 章の区分列(30 行すべて確定(VG2-n))、14 章の解釈 2 点とコピー補助を解消に
- `docs/v0.x/ui-design/design-system-v0.3.md`: 改訂の要点・区分表・4.1・11 章を確定(VG2-4)に
- `docs/v0.x/ui-design/mockups/search-view-v0.1.html`: 冒頭の説明文を「ゲート 2 で確定」に

## 根拠の対応

- VG2-1: SVD-P-3・4 / VG2-2: SVD-P-5〜21・26 / VG2-3: SVD-P-22〜25 / VG2-4: SVD-P-1・2・27〜30(全体の一括承認を含む)

## 未対応事項

- P3 に渡す事項(再検索中に前の結果を残すか、SF-U-3、`shared/` の範囲、`statusMaps.ts`・`icons.ts` への追加)は P3 の依頼に含めた
- Vuetify 4.3.4 の a11y 挙動(UI 仕様 11.3)は P3 の報告を見て web-researcher に回すか判断する
- R-UI(web-ui-reviewer)には HTTP サーバーで渡す。`sv-1280-preview.png` は修正前の可能性あり

## 次にやること

- P3 の結果を受け取り、ゲート 3 へ
