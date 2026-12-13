# ユーザー判断と対応: 600〜667px のキャラクターの大きさ(2026-12-13)

## 決定(ユーザー。2026-12-13)

幅 600〜667px の未入力では、**キャラクターを 176px から 120px にする**(UI v0.2 4.4 の「ロゴの右端と 40px 以上空く」を満たすため)。検索欄の位置は変えない。

## 対応(メインエージェントが直接実施)

- `apps/web/src/search/components/SearchShell.vue`: `min-width: 600px` かつ `max-width: 667px` で、キャラクターの `--q-mascot-h` だけを 120px にする(ヘッダーの上の余白は 136px のまま)
- `apps/web/tests/e2e/search/layout.spec.ts`: 600・667・668px で、高さ、ロゴとの間が 40px 以上、検索欄との重なりを確かめる(+3 件)
- フェーズ 9 で UI 仕様 v0.2 に追記する

## 検証

`typecheck`・`lint`・`format:check` 成功、`vitest run src/search` 641 件成功、E2E `search/` 68 件成功。

## 次にやること

web-ui-reviewer の再確認 → test-reviewer
