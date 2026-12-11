# 0019 P4 の指摘への対応: 機能設計 v0.2・フロントエンド設計 v0.2・プロダクト設計 v0.22

- 作成日: 2026-12-10
- 担当: `system-designer`(SF・SFE)、`document-writer`(PD)。報告をメインが確認して記録。対応した指摘は 0016。

## SF・SFE(`system-designer`)

- 変えたファイル: `docs/v0.x/system-design/ui-search/ui-search-functions-v0.2.md`、`docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.2.md`(Edit だけ)。
- M1: 0014(VR-12〜14)を反映し、「UI 側でまだ案」をすべて確定に改めた(状態の欄、3.8 の画像 5 点・E1・rider なし、4.3 の列 720px・検索欄 640px、8 章の h1・ラベルを隠す・フォーカス時の下線なし、11 章の区切り・E1、4.4 の DS 不変)。E2 の条件文と「ロゴを h1 に変えたら」の段を消した。残りは 0 件(報告)。
- **M2: SFE 4.4 を「Search の地とタイトルの青」に改め、SFE-P-35(案)と RF-20 を足した**。
  - 置き場: `search/app/App.vue` のスコープなしの `<style>`(または `search/app/searchRoot.css`)に `:root { --q-title: #1A0DAB; }`。結果のタイトル・新しいタブのアイコン・プレビューの見出しは `color: var(--q-title)`。地は `.v-application` の背景を `rgb(var(--v-theme-surface))`。Search のビルドだけに含まれ、Admin に効かない。Vuetify のテーマの色・DS のトークンにしない(SFE-P-8・32 の「共有のテーマを 1 組に保つ」と整合)。
  - `:root` に置く理由: `VDialog`・`VMenu` は `document.body` 直下に Teleport される(R4 5b)ので、`SearchShell` に定義するとプレビューの見出しに届かない。シェルの中だけの寸法(`--q-column` など)は `SearchShell` のまま。
  - 採らなかった案: Search のテーマに色を足す(SFE-P-8・32 に反する)、`SearchShell` に定義(Teleport の先に届かない)、部品ごとに直書き(値が散る)。
  - 9.2 の E2E に、タイトルとプレビューの見出しが `--q-title` の色になること(Teleport の先に届くこと)の確認を足した。
- 軽微 1: SF の PD の行・I-169(解消)・申送案-g((1)〜(7) すべて反映済み)。軽微 2: SF-U-9 (b) を 12 行目に。軽微 4: 幅の切り替えは CSS のメディアクエリだけ(`useDisplay` を使わない)を SFE-P-36(導出)として理由つきで書き、4.1 に注記。軽微 5: キャラクターは SEP-03 が成功して 0 件のときだけ出さない(読み込み中・失敗は出す)。軽微 8: 12.3 に `StateBlock.vue` とテストを注記。軽微 9: SF-K-3 に「(判定は 3.4.2)」。軽微 10: 読み上げを「(別タブで開く)」に統一(SF 3.5.1 も)。Nitpick 3 件。

## PD(`document-writer`)

- `docs/v0.x/product-design/product-design-v0.22.md` の 4.6(259 行)・1.5(133 行)・改訂履歴の v0.22(90 行)で、リンクにする条件の判定の正本を機能設計 3.4.2、タイトルの見た目の正本を UI 仕様書と明記した(軽微 9)。メインが grep で 3 か所を確認。

## UI への連絡

- RF-20(UI 10 章・11.3 の 7・14 章の実装方法の記述を「SFE v0.2 4.4 を正とする」に揃える)と VR-15 を、指摘対応中の `web-ui-designer` に追加で伝えた。

## 判断・未解決

- **SFE-P-35 は system-designer の案(ユーザー未確認)**。実装の置き場の技術的な細部で、見た目は変わらない。ユーザーに一言確認する(完了の報告で)。
- SFE-P-36 は確定した UI 7 章と SFE 4.3 からの導出。

## 次にやること

- `web-ui-designer` の対応を待ち、直した差分を `document-reviewer` で再確認、モックを 1024・768・320px で再確認する。
