# D2 設計レビューと反映

## 実施した作業

- `document-reviewer` が D2 の 3 文書をレビューした。Critical 0、Important 6、Suggestion 9。
- `system-designer` が 15 件すべてを反映した。
- 再確認の結果: Important はすべて解消。残りは Suggestion 5 件。

## 残る Suggestion(G1 の回答を反映するときに直す)

- R-1: 直前が `not_found`・`no_citation` のとき、その前の出典を読み直さないことを CAA 3.3 の既知の制限に足す。
- R-2: 送り先の読み直し(CEP-02)に失敗しても画面の状態を変えないと定める(CF 3.1・4.1。呼び方も 4.3 に揃える)。
- R-3: 開発用の Chat 転送先の既定は、`LORELEY_DEV_API_TARGET` に追従しないと書く(CAA 6.3)。
- R-4: LLM のエラー文は、キーを伏せてから切り詰める(CAA 7.3)。
- R-5: CSP の画像の遮断は、テストから画像要素を直接差し込んで確かめる(CAA 9)。

## G1 でユーザーに提示した判断

12 件(置き場所、回答の作り方、配信方式、会話の扱い、出典と根拠不足、上限値、他サイト対策、表示、URL、CSP、Search View の入口、ログ)。

## 次にやること

G1 の回答を設計書に反映し、D3 に進む。
