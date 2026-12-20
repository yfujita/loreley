# 0023 フェーズ 5: クエリ・ハイライト・digest・`q` の上限 100

実装は `code-implementer`。

## 変更した内容

- api: 3 段のクエリ(SC 4.2)、ハイライト(`content.kuromoji` + `matched_fields` + `highlight_query`)、`q` の上限 100。
- 読み取り層: `DocumentsReader.search` がハイライトのキー `highlight_field` を引数で受ける(`infrastructure` は `search` を import できないため。SC 5.4 の形)。
- web: `MAX_KEYWORD_LENGTH` を 100 にし、単体テストと E2E の spec を更新。ルート `README.md` の「256 文字」も修正。
- `digest` の切り出しの規則と OpenAPI は変えていない。契約テストの xfail は外した。

## 検証

| 内容 | 結果 |
| --- | --- |
| api `uv run pytest`・`ruff check`・`ruff format --check`(メインでも再実行) | 5193 件成功、問題なし |
| web `vitest`(同上) | 4292 件成功 |
| web `lint`・`format:check`・`build`・`gen:api:check` | 問題なし、差分なし |
| 検索の E2E(`searchForm`・`results`。API はモック) | 28 件成功 |
| 使い捨ての OpenSearch で、本文の組み立て → 読み取り → `digest` | 期待どおり(`東京都` のノイズなし、`ﷺ` × 100 は既知の制限どおり) |

実装担当の待機ループが自分自身に一致して終わらなくなり(約 5 時間)、メインがそのループだけを停止した。テストの結果には影響しない。

## 次にやること・未対応

フェーズ 6: api の結合テスト(SC 13.3・13.6・13.10、JA-2 の `_analyze`)、`deploy/compose/README.md`、`tests/integration/api/README.md`、UI デザイン仕様とモックの 256、ローカル文章の手の確認、admin の E2E。
