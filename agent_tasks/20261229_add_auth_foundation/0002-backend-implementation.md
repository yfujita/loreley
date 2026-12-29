# 0002 バックエンドの実装(段1・2a・2b・2c・2d)

- 設計書と画面仕様を追加し、`document-reviewer` の指摘(Critical 1・Important 7・Minor 10)を反映した。
- 段1(索引・`auth_store`・`identity`)、2a(Auth API・guard・`main`)、2b(Search の認可)、2c(ユーザー管理 API)、2d(`mcp`・`chat` の伝播)を `code-implementer` が実装した。
- 検証: `apps/api` の pytest 5744 件成功。`apps/mcp` 336 件・`apps/chat` 432 件成功(ruff も成功)。
- 設計との主な差分: `Username`・パスワード規則・Origin 正規化は `common` に置いた。`password`・`name` の対にならないサロゲートは 400。EP-03 の前処理用に `sources_reader` へ `check_existence` を追加。
- 未対応: Web の契約テスト 4 件の失敗(段3a で直す)、`chat` の必須環境変数 `LORELEY_CHAT_AUTH_API_URL` などの compose 反映(段3b)、README(段4)。
