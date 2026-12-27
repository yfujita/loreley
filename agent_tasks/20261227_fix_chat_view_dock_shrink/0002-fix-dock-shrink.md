# 入力欄が縮んだときのスクロール位置のずれを修正(Issue #164)

## 実施内容

- 原因: 入力欄が縮んでから `--q-dock-h` が反映されるまでの 1 フレーム、最後の項目の `min-height` は古い値のままで、文書が 24px 短くなり、ブラウザがスクロール位置を切り詰めていた。
- 修正: 固定する帯を外枠 `.chat-shell__dock-slot` で包み、固定と高さ(`var(--q-dock-h, auto)`)を外枠に持たせた。帯と `min-height` の合計が、同じレイアウトで変わる。
- E2E: `scroll.spec.ts` に 2 件追加(1280×720・375×667)。修正前は両方失敗(28px → 4px)、修正後は成功。

## 変更ファイル

- `apps/web/src/chat/components/ChatShell.vue`
- `apps/web/src/chat/composables/useExchangeScroll.ts`(コメント)
- `apps/web/tests/e2e/chat/scroll.spec.ts`

## 検証

prettier・eslint・build(型検査を含む)・単体テスト 4481 件・Chat の E2E 33 件が成功。Admin・Search の E2E は変更がないので CI に任せる。

## レビュー

code-reviewer: 可。指摘 2 件を反映した(低い画面では外枠を上端そろえにする、コメントの追記)。低い画面の 1 フレームの動きは実測していない。
test-reviewer・web-ui-reviewer・task-reviewer はプランどおり省略。

## 次にやること

PR を作成し、CI を確認する。
