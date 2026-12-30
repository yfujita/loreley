# F4 api の実装

## 実施した作業

`code-implementer` が設計書の段取り1・2の `api` 側を実装した。guest の保存項目とセットアップ、有効判定、guard・`me`・`verify`、代理資格情報の発行口 `/internal/auth/v1/guest-credential`、`X-Loreley-Guest`、ユーザー管理 API の制約と公開の許可、OpenAPI と型の再生成。

## 変更した主な場所

`apps/api/`(`identity/`・`auth/`・`admin/`・`infrastructure/auth_store/`・`common/`・テスト)、`infra/opensearch/`(`users.json`・`init-indices.sh`)、`apps/web/openapi/admin-v1.json` と生成型。

## 判断

- 0002 の F4 にある Host 検査は追加していない(0003 の回答と設計書に合わせた)
- 想定外の 500 にも目印が付くよう、guard の内側で同じ 500 にする
- 既存テストの期待値を緩めた変更はない(新しい項目・code、予約名、一覧の guest、全ルート列挙の有効/無効の分割、偽の保存先の `_seq_no` 0 始まり)

## 検証(メインでも再実行)

`apps/api`: `uv run pytest` 5964 passed、`ruff check`・`ruff format --check` 成功。`apps/web`: `npm run gen:api:check` 成功。
`apps/web` の `typecheck`(テスト用 fixtures に新項目がない)と `vitest`(`cannot_modify_guest` が `errorTable` にない、2件)は契約追加で失敗する。F6 で直す。

## 未対応・次にやること

- F7 で確認: 利用者索引の `extend_mapping`、最初の `_seq_no` が 0、`web` から発行口に届かない、guest 有効化の影響を受ける既存結合テスト
- README 類は F7
- F5・F6 に進む
