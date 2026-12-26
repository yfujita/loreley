# Chat View のスクロール不具合 2 件の修正(Issue #156)

要件は Issue #156。ユーザーの指示(承認は不要、PR 作成まで)で進めたため、要件定義(0000)と作業プランは作っていない。

## 原因と修正

1. 文字を打つたびにページが下へ動く: 固定した入力欄は `scroll-padding-bottom` の範囲から出られず、ブラウザがカーソルを出そうとしてスクロールする。入力欄にフォーカスがある間は、この指定を外した。
2. 長い質問が上部バーの下まで寄らない: 送信前の高い入力欄の `--q-dock-h` のままスクロールしていた。次の描画の前に高さを測り直してから寄せる。

## 変更ファイル

- `apps/web/src/chat/components/ChatShell.vue`
- `apps/web/src/chat/composables/useExchangeScroll.ts`
- `apps/web/tests/e2e/chat/scroll.spec.ts`(新規)
- `docs/v0.x/ui-design/chat-view-v0.2.md`(スクロール・固定部の記述を追記)

## 検証

- 修正前のコードで、追加した E2E が失敗することを確認した。
- フォーカスのテストは、`scroll-padding` の上下どちらを外しても失敗することを確認した。
- chat の E2E 31 件が成功(レビュー指摘の反映後は `scroll.spec.ts` を再実行して成功)。
- 単体テストは、初回に 4 ファイル・7 件が失敗し、再実行で 4481 件すべて成功。初回の失敗の原因は調べていない。
- typecheck・lint・format:check・build が成功。
- ブラウザは Chromium だけで確認した。

## レビュー

code-reviewer(テストも対象)。Critical・Important の指摘なし。

- 反映: テストの判定(固定した帯の上端と比較、端数の余裕、送信後のスクロール完了を待つ)、`!important` の理由、設計書の見出し。
- 見送り: `offsetHeight` と `blockSize` の丸めの違い(実害がほぼない)。

web-ui-reviewer と task-reviewer は省略した。見た目の変更がなく、動作は E2E で実ブラウザ(Chromium)の位置を確かめているため。

## 未対応事項

- 短い回答で最下部にいるとき、入力欄の行を消すと、ページが 24px 上へ動く(実測)。入力欄が縮んで文書が短くなり、スクロール位置が切り詰められるためとみられる。Issue #156 の再現手順とは別の場面で、本タスクでは直していない。
