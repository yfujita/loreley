# 実装と検証

## 変更ファイル

- `apps/web/src/shared/ui/AppLogo.vue`
- `apps/web/src/search/components/SearchShell.vue`・`SearchShell.test.ts`
- `apps/web/tests/e2e/search/results.spec.ts`
- `docs/v0.x/ui-design/search-view-v0.4.md`(新規)

## 経過

リンクでないときの内側の `span` を `display: contents` にしたところ、ロゴの親要素の位置を測る `search/layout.spec.ts` が 7 件失敗した。箱を持つ flex にして解消した。

## 検証結果

- `npm run typecheck`・`npm run lint`・`npm run format:check`: 成功
- `npx vitest run src/search src/shared src/chat src/account`: 92 ファイル・1319 件成功
- `npx playwright test tests/e2e/search/`: 127 件成功
- `npx playwright test tests/e2e/chat/chat.spec.ts tests/e2e/chat/layout.spec.ts tests/e2e/account/`: 54 件成功
- 全件の E2E は PR の CI に任せる。
