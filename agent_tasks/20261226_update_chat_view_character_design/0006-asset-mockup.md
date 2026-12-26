# 追加素材のモックへの反映(フェーズ 3)

## ユーザーの回答

0005 の確認(縮小・再圧縮・改名をして反映し、モックの確認を待たずに実装まで進めるか)に、ユーザーは「モックを先に確認」と回答した(2026-12-26)。変換して反映し、実装はモックの確認後に進める、と扱った。

## 実施した作業

- `task_docs/additional_image_1.jpeg`(元の画像は残す)を、`sips` で 400×400px・JPEG 品質 90(約 59KB)に変換し、`mascot-face-chat-think.jpg` として 2 か所に置いた。絵は描き変えていない。
- `web-ui-designer` がモックの生成中の顔の既定を新しい素材にし、顔の見比べに加えた。設計書は「受け取り済み・ユーザーのモック確認待ち」にした。

## 変更したファイル

- `apps/web/src/shared/assets/mascot/mascot-face-chat-think.jpg`(新規)
- `docs/v0.x/ui-design/mockups/assets/search-view/mascot-face-chat-think.jpg`(新規)
- `docs/v0.x/ui-design/mockups/chat-view-v0.2.html`
- `docs/v0.x/ui-design/chat-view-v0.2.md`

## 確認した結果(モック上。実アプリは未確認)

- 56px で生成中から完了に切り替えても、顔の枠・話者名・本文の位置と寸法は変わらない。
- 56px では上目づかいはほとんど分からず、笑顔との違いは主に口の開閉。状態は横の文言で分かる。

## 次にやること

ユーザーがモックを確認する。承認されたら、設計書の状態欄を直し、フェーズ 4(実装)に進む。
