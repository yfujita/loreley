# 0006 フェーズ 1: DS v0.2・admin-view v0.3

作成: 2026-12-05 / 工程: 実施(フェーズ 1)。入力: 0001〜0005、0030 C・0031〜0033。担当: `web-ui-designer`(1 回)。

## 1. 成果物(新規 3 ファイル。旧版は未変更)

- `docs/v0.x/ui-design/design-system-v0.2.md`(差分版・220 行)
- `docs/v0.x/ui-design/admin-view-v0.3.md`(差分版・158 行。読む順は v0.1 → v0.2 → v0.3)
- `docs/v0.x/ui-design/mockups/design-system-v0.2.html`(v0.1 のコピーに、題名・版・`#extlink` の注記と見本(デスクトップ 232px で 2 行、ドロワー 272px で 1 行)だけを足した。diff 37 行)

## 2. 対応表の行の結果

- 反映: C3-DS-01〜11、IN-01〜03、DEC-1・DEC-2・DEC-4、HO26(DS 5.3)、HO33、C3-AV-01・02、HO66 (1)、HO31、HO70-3a・HO70-4、HO67 の (1)(4)。
- 一部反映: C3-DS-08(`VTabs` と J1 の最小幅 916px は 0030 に記録がなく「未確認」と明記)、C3-AV-03(admin-view 4.1 は 0030 の指摘が特定できず、DLG 表を実装と照合して変更なし)。
- フェーズ 2 へ: HO67 の (2)(3)(DLG-4・DLG-5)、HO66 (2)(jobs 1.5)、IN-04(jobs の図)、jobs 2.10 の J2 の実行直前の再確認、S2 の `⋮` の寸法を `sources-v0.2.md` と合わせる。
- 見送り(モック): DS・admin-view の DEC-1 以外はモックに反映しない(理由は各新版の改訂記録に項目ごとに記載)。

## 3. 0030・対応表と実装の食い違い(実装を正とした。designer の報告)

a. 「4.15 の native `disabled`」は表のフッター(4.3)の話。O1 の `ShardPager` は `aria-disabled`+ハンドラのガードで、4.15 の「要実機確認」は解消。b. 「⋮ は menu/menuitem・36×36」は S2 の `PageActions` だけ。S1 の行の `⋮` は 32×32 で、メニューは既定の `list`/`listitem`。c. 6.3 の 720px・4 カードは S3・S4(複数カード)だけ。1 カード型は 640px。d. S2 の `⋮` も 36×36 に補正済み。e. 7.9 の「削除を再実行は最大幅約 100px で折り返す」はコードに指定がなく未確認。f. 7.9 の「アイコンのみ」は `useDisplay().width < 1010` の近似で、対象は「クロール起動」だけ。g. `ExternalLinks.vue` のコメントは `featureFlag` を評価すると書くがコードは評価しない。h. ドロワー幅は 272px(DS 5.1 の 232px は常時表示)。

## 4. 範囲外の追記(designer の判断。要レビュー)

実装の事実に合わせるための追記で、対応表の行にない: DS 14 章の `@mdi/js`・density の項を「確認済み」に更新、admin-view 7.7 に `lock_state` 全種の表と「通信失敗・結果不明」の表を追加(v0.1 の「通信失敗・その他は再試行を残す」が、結果不明では再試行を出さない実装と矛盾していたため)。これらが「新しいデザイン判断は足さない」に反しないか、`document-reviewer` で確認する。

## 5. メインエージェントの検証

`git status`: 新規 3 ファイルだけ(旧版・他の docs・`apps/` は未変更)。実装との照合: 409 の文面(`dialogs/source-delete/refusal.ts:40-47`)、リース期限の文言(`lib/leaseExpiry.ts:24-29`)、色 `#9cc9ee`・`#66727e`(`shared/theme/global.css:14-15`。`shared/` は `apps/web/src/shared/`)、density(`shared/theme/defaults.ts`)が文書と一致。モックは designer が 375px・1280px で撮影・目視(`scrollWidth` が幅と一致、横スクロールなし)。ブラウザ・HTTP サーバーは終了済み(designer が `ps` で確認)。

## 6. 未確認・次のアクション

- 未確認(designer が明記): `VTabs` と J1 の最小幅、「削除を再実行」の折り返し、7.7 の `just_acquired`・`unknown` の経路(実機未確認。0030 の FARC-U-24)、7.8 の根拠(A v0.5 の HO-66 を引用。結合テストは再確認していない)。
- `document-reviewer` でフェーズ 1 をレビュー(2 章の行と 4 章の追記、決定の区分、旧版未変更、文言と実装の一致)→ 指摘対応 → フェーズ 2。
