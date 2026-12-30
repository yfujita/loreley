# F8 文書レビュー

`document-reviewer`(README 類の差分): Critical 1、Important 3、Suggestion 6。すべて `document-writer` が対応し、再レビューで解消(追加の任意指摘2件もメインが対応)。

- Critical: 「公開構成に切り替えると改めて有効にするまで使えない」は、以前に公開構成で許可していた場合は誤り。文書を直した(動作は承認済みの D24 どおり)
- Important: 起動時 WARNING の3原因の見分け方、`LORELEY_PUBLIC_ORIGIN` を外す復旧の危険と順序、`apps/api/README.md` の正本の記述

F8 の全レビューは Critical・Important が解消した。次は F9(PR と CI)。
