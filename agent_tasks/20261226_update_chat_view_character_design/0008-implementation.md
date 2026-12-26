# 実装とテスト(フェーズ 4)

## 実施した作業

`code-implementer` が `chat-view-v0.2.md` のとおりに実装した。設計書と実装が両立しない点はなかった。設計書の状態欄は「実装済み」に直した。

## 変更したファイル(`apps/web/`)

- `src/chat/lib/face.ts`(新規): 状態と顔の対応
- `src/chat/components/ExchangeItem.vue`: 話者の行、右寄せの質問
- `src/chat/components/BusyLine.vue`: 回転の印が潰れないようにした
- `src/chat/pages/ChatPage.vue`: 会話で使う顔の先読み
- `src/shared/ui/MascotImage.vue`: `face-chat-think` と `preloadMascots()` を追加
- `src/shared/assets/mascot/mascot-face-chat-think.jpg`(0006 で配置)
- テスト: `src/chat/pages/ChatPage.test.ts`、`src/shared/ui/MascotImage.test.ts`、`tests/e2e/chat/chat.spec.ts`、`tests/e2e/chat/layout.spec.ts`

## 判断

- `chat.spec.ts` の画像 0 件の確認は、対象を回答本文に絞るのではなく `img:not(.mascot-image)` にした(確定した設計書 v0.2 の方針。プラン 0002 の「回答本文に絞る」より広く確認できる)。
- `src/shared/` を変えたので、E2E は admin・infrastructure・search・chat を実行した。全件(`npm run test:e2e`)は PR の CI で確認する。

## 検証(`apps/web`)

| 内容 | 実行者 | 結果 |
| --- | --- | --- |
| `typecheck`・`lint`・`format:check`・`build`・`test` | 実装担当とメイン(再実行) | 成功。245 files / 4480 tests |
| `npx playwright test tests/e2e/chat/` | 実装担当とメイン(再実行) | 26 passed |
| `npx playwright test tests/e2e/admin/ tests/e2e/infrastructure/ tests/e2e/search/ tests/e2e/chat/` | 実装担当 | 879 passed(22.2 分) |

`gen:api:check` は API を変えないので省いた。実バックエンドのスモークは未実行。

## 未対応事項・次にやること

- `apps/web/README.md` の Chat の E2E の件数「18」は日付つきの目安で、実際は 26 件。
- 200% 拡大の実ブラウザ表示、ちらつき、読み上げは `web-ui-reviewer` で確認する。
- フェーズ 5 のレビュー。
