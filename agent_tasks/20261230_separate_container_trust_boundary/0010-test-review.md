# 0010 テストレビューと反映

- test-reviewer: 信頼度は十分(Critical なし)。
- 反映(すべて): guest の代理トークンを一度使った後の無効化・閲覧範囲の変更の単体テスト(Important)、管理者のトークンであることの確認(x-loreley-guest=0)、公開構成の `__Host-` Cookie の AU-10、静的検査で networks の余分なキーを拒否。
- 検証: api pytest 6030、chat 445、.github/scripts 177、ruff 成功(tests/integration/api/conftest.py の E501 は既存・未変更)。
- chat の結合テストは test_55 を変えたので全件を再実行する(結果は次の記録)。
