# 0015 UI 仕様書・モックの最終版(VR-12〜14 の反映)

- 作成日: 2026-12-10
- 担当: `web-ui-designer`(同じエージェントを再開)。報告をメインが検証して記録。根拠は 0014。

## 変えたファイル

- `docs/v0.x/ui-design/search-view-v0.2.md`: 状態を「確定(ユーザーレビュー完了)」に。改訂の要点 11(VR-12〜14)を新設。区分表・13 章・14 章から「案」をなくした(SVD-P-42(VR-14)・SVD-P-43(VR-13)を新設)。12.13「Search 専用の値を DS に載せるか」を新設(A: 本書 10 章にとどめる、を採用)。14 章を「決定の記録と申し送り(最終版)」に改めた。11.3 に 11(キャラクターを消す境の幅を実装時に 320px で確かめる)を足した。
- `docs/v0.x/ui-design/mockups/search-view-v0.2.html`: `#state-compare-idle`・`#state-compare-rule`・`#state-compare-column` と、その一覧・CSS を消した。注記の「案」「推奨」を VR の表記に改めた。`#state-switch`・`#state-widths` は確定した形の見本として残した。
- 削除: `docs/v0.x/ui-design/mockups/assets/search-view/mascot-rider.jpg`(画像は 5 点)。

## 指示の外の変更(デザイナーの判断)

- 幅を決め打ちした見本の枠(375・768・800px)が狭い画面でページ全体を横に広げていたので、枠の中で横に動く形にした(`.frames>div{max-width:100%;overflow-x:auto}` など)。375・768・1280px で `scrollWidth` が画面幅と同じになった。モックの見本の枠だけの変更で、仕様の見た目は変わらない。妥当と判断する。

## メインの検証

- 仕様書・モックに `state-compare` の参照はない。`mascot-rider.jpg` の文字列は「消した」という経緯の記述だけ。
- 仕様書の「| 案 |」は選択肢を並べた表の列名で、区分ではない。
- 画像は 5 点。`git status` は新規ファイルのみ。残プロセスなし。
- デザイナーの確認: 画像 5 点の読み込み、コンソールエラー 0 件(サーバーの favicon の 404 を除く)、ページ内リンクの行き先。スクリーンショットは `.playwright-cli/final-{状態}-{1280,768,375}.png`。

## 次にやること

- P4: `document-reviewer` と `web-ui-reviewer` を並行で依頼する。
