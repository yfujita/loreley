# レビューと指摘への対応(フェーズ 5)

## 結果

| レビュー | 結果 |
| --- | --- |
| `code-reviewer` | 指摘なし |
| `test-reviewer` | Critical なし、Important 2、Suggestion 5。変異を入れて、位置・寸法の確認が失敗することを確かめている |
| `web-ui-reviewer` | 今回の差分が原因の問題はなし。以前からあるとみられる不具合が Important 1、Suggestion 1 |

## テストの指摘への対応(メインエージェントが直接修正。数行のため)

- Important 1(生成後の話者名が未確認): `ChatPage.test.ts` の各終わり方で「Loreley」を確かめる。
- Important 2(区切りのない長い質問が未確認): `layout.spec.ts` の質問を長い URL にした。
- Suggestion: 「見つからない+打ち切り」の行を足し、先読みの確認を順序に依存しない形にした。

対応しなかった Suggestion と理由:

- `chat.spec.ts` を `img` の件数 1 にする: 確定した設計書の方針(キャラクター以外の `img` が 0 件)のままで、意図を保てている。
- 中止の終わり方の位置の E2E: 同じ話者の行の DOM で、他の 4 つの終わり方を確認している。顔の種類は単体テストで確認している。
- 質問の面の最大幅の E2E: 見た目の値で、`web-ui-reviewer` が実画面で 85% / 92% を確認した。

修正後の `test-reviewer` の再レビューは依頼していない(指摘の直し方のとおりの数行で、Important 2 の直し方は `test-reviewer` が検出力を確認済み)。

## 今回の範囲外とした不具合(ユーザーに扱いを確認する)

該当するコード(`ChatShell.vue`・`useExchangeScroll.ts`)は今回変えていない。`552f301` の画面での再現は確認していない。要件が「現行のスクロール動作を変えない」としているので、この PR では直さない。

1. (Important)入力欄で 1 文字打つごとに、ページが約 65px 下へ動く(最下部でないとき)。`ChatShell.vue` の `scroll-padding-bottom` を 0 にすると動かない。
2. (Suggestion)複数行の長い質問を送ると、質問が上部バーの下まで寄らない。送信前の高い入力欄の高さでスクロールするため。

## ほかの変更

`apps/web/README.md` の Chat の E2E の件数(目安)を 18 から 26 に直した。

## 検証(修正後、`apps/web`)

`typecheck`・`lint`・`format:check` 成功。`npm run test` 245 files / 4481 passed。`npx playwright test tests/e2e/chat/` 26 passed。

## 未確認

ブラウザの拡大機能での 200%(640×360 で代用)、Safari・Firefox・実機、スクリーンリーダー、日本語変換中の Enter、本番ビルドでの画像の読み込み。

## 次にやること

フェーズ 6(`task-reviewer`)、フェーズ 7(PR)。
