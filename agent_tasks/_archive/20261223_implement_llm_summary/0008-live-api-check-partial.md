# P5 実 API 確認(途中)

## 実施した作業(プロジェクト `loreley-llm-check`、架空のサンプル文書 3 件)
- 手順 1(要約無効): 3 件とも `disabled`。Search API で検索できた。成功。
- 手順 2(存在しないモデル、`rewrite_mode=true`): `pending` のまま。ログは `kind=provider_error status=404` と `document_id` のみ。成功。
- 手順 3(`gpt-6-luna`): HTTP 429 で `pending` のまま。コンテナ内から最小のリクエストを 1 回送って `type=insufficient_quota`、`code=credit_balance_exhausted`(クレジット残高の不足)と確認した。キーは表示していない。
- 手順 4 は未実施。手順 5 は失敗時のログについて確認(下の実行結果を参照)。手順 7: `down -v` で片付けた。

## 次にやること
- ユーザーが OpenAI のクレジットを追加した後、手順 1 から作り直して手順 3〜5 を実施する。
