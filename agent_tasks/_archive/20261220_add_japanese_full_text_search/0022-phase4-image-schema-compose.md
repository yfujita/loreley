# 0022 フェーズ 4: イメージ・スキーマ・compose・契約テスト

実装は `code-implementer`。

## 変更したファイル

- `infra/opensearch/Dockerfile`(新規。公式 3.9.0 + `analysis-kuromoji`・`analysis-icu`)
- `infra/opensearch/schema/search-index.json`(Schema v0.12 4.4 の JSON)、`init-indices.sh`(コメント)
- `deploy/compose/compose.yaml`(`build:` と `loreley-opensearch:…`)、`.env.example`
- `apps/api/tests/contract/test_schema_contract.py`
- `tests/integration/indexer/support.py`、`crawler/support.py`、`crawler/web_support.py`(親フィールドの検索をサブフィールドに)
- CI の変更は不要(`ci_changes.py` の既存の規則で足りる)

## 検証

| 内容 | 結果 |
| --- | --- |
| api `uv run pytest`(メインでも再実行) | 5176 件成功、1 件 xfail |
| `ruff check`(同上)・`ruff format --check`・`uv lock --check`・`sh -n`・`git diff --check` | 問題なし |
| indexer の結合テスト | 40 件成功 |
| crawler の結合テスト | 43 件成功 |
| 専用プロジェクトでの起動、プラグイン・マッピング・`_analyze`(Schema 4.1 の入力) | 期待どおり |

- `apps/api` に型検査の設定はないため、型検査はしていない。
- compose v2.3.3 は、イメージがなければ `--build` なしの `up` でもビルドした(U-9 (a) の手元分。CI の compose は未確認)。

## 判断

- xfail(strict)は、クエリが親の項目を参照しているための一時的なもの。フェーズ 5 で外す。
- SC 13.2(アナライザの細部は固定しない)と Schema v0.12 の JA-3(契約テストで固定する)が食い違っていた。JA-3 に合わせ、SC 13.2 の文を直した。

## 次にやること・未対応

- フェーズ 5(クエリ・ハイライト・digest・`q` の上限 100)。
- フェーズ 6: `test_80_search.py`(792・828 行付近を含む)、JA-2 の `_analyze` の結合テスト、README(`deploy/compose/README.md` の公式イメージ前提の記述を含む)。
