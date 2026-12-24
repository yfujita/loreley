# P5 実 API 確認(完了)

## 結果(2026-12-24、プロジェクト `loreley-llm-check`、架空のサンプル 3 件、`gpt-6-luna`、上限 4096・タイムアウト 60 秒)
- イメージを作り直し、要約無効でクロール: 3 件とも `disabled`。
- 有効化して `rewrite_mode=true`: 3 件とも `generated`、`summary_model=gpt-6-luna`(手順 3)。
- 再度 `rewrite_mode=true`: 3 件とも内容が更新された(手順 4)。クロール開始から 3 件の生成完了まで約 9 秒。
- Search API と Search View にサマリーが表示された。
- ログ(有効化後のコンテナ): キー形式の文字列、本文・要約の語、WARNING/ERROR はいずれも 0 件(手順 5)。
- `down -v` で片付け、残りなし。
- 手順 2(404)と残高不足(429)の結果は 0008。

## 未確認
- Ollama(このホストにない)・Claude(キーがない)との互換性。
- 長い文書での出力上限と所要時間。
- 応答待ち中の実プロセス停止。

## 更新
- `deploy/compose/README.md`・`apps/indexer/README.md` の「未確認」の記述を更新した。
