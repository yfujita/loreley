# 0005 実装: api と chat(フェーズ 1・2)

- code-implementer が実施。契約からの逸脱なし。
- api: `identity/delegated_credentials.py`(guest_credentials を置換)、`authenticate_by_id`、AU-10・AU-11(AU-09 廃止)、Search API の Bearer は代理トークンと API トークンだけ、単体テスト追従。
- chat: `AuthApiClient.authenticate(headers)` に一本化(Cookie・me・guest の処理を削除)。
- mcp: コメントのみ。
- 検証: ruff 成功。pytest api 6028 / chat 445 / mcp 337 passed。
- 差分メモ: AU-11 も未知のクエリは 400(設計 6.5 の表に行がない。文書レビューで確認して追記)。
