# 0003 フェーズ 2: Store と Crawler の実装

作成日: 2026-12-02 / 担当: code-implementer(メインエージェントが検証を再実行)

## 実施内容

プラン(0002)のフェーズ 2 を実施した。Crawler の `POST /sources`・`PUT /sources/{id}` が `description`(文字列または null。省略は null)を受け付けて保存し、応答に含める。

## 変更ファイル

- `infra/opensearch/schema/sources.json`: `description`(`text`・`index: false`)を追加
- `infra/opensearch/init-indices.sh`: `loreley-sources` にも `extend_mapping` を呼ぶ。コメントを strict も含む書き方に修正
- `apps/crawler/src/loreley_crawler/sources/records.py`: `SourceSettingsInput.description`(既定 None)、`SourceRecord.description`、`build_body`(`connector_type` の次に常に書く)、`parse_stored_source`(キー無し/null→null、文字列→そのまま、他の型→`invalid_fields=("description",)`)
- `.../sources/validation.py`: `check_description`(非文字列は `type`、孤立サロゲートは `format`。長さ・空白は見ない)
- `.../sources/__init__.py`: `check_description` を export
- `.../sources/source_store.py`: `_has_same_settings` で説明も比較
- `.../api/request_parsing.py`・`responses.py`: 説明の受け取りと応答への追加
- `apps/crawler/README.md`: `loreley-sources` の項目数(9→10)、既存環境への反映(`opensearch-init` の再実行)、登録 API の説明
- テスト: `tests/sources/`(support・store・validation)、`tests/api/`(register・update・request_validation・result_mapping)、`tests/crawl/test_start.py`(`settings_snapshot` が 6 項目のままで、説明がジョブ記録・開始通知に出ないこと)

## 検証(メインエージェントが再実行)

- `uv run pytest`: 3388 passed, 3 skipped(skip は既存のファイルシステム依存)
- `uv run ruff check`: 通過 / `uv run ruff format --check`: 通過
- `sh -n infra/opensearch/init-indices.sh`: OK

## 判断・設計上の理由

- `SourceSettingsInput.description` に既定値 None を付けたのは、省略=null の仕様に合わせ、既存テストの位置引数を壊さないため。`SourceRecord` は読み戻し専用で `parse_stored_source` が必ず設定するため既定値なし。
- 旧レコード(キー無し)は null として読む。更新で null を送ると Unchanged になる。
- README の登録 API 説明に `description` を 1 項目追記した(依頼範囲を少し超えるが、仕様説明として必要)。

## Admin API フェーズへの引き継ぎ契約

- Crawler リクエスト: 項目名 `description`、文字列または null、省略可(省略は null。PUT は全置換)。Admin API は常に明示送信する(null も)。
- Crawler 応答(201・200): `description` を常に含む(`connector_type` の次)。
- Crawler の 400 `invalid_request`: `{"field":"description","reason":"type"}`(非文字列)、`{"field":"description","reason":"format"}`(孤立サロゲート)。
- 1,000 文字上限(`range`)・前後空白除去・空→null は Admin API の責務。
- 孤立サロゲートは Admin API の pydantic strict を通る可能性がある。Admin 側で新たに弾かず、Crawler の `format` を既存の写像に載せて返す方針とする(メインエージェント判断。フェーズ 3 でテストする)。

## 未対応事項

- 実 OpenSearch での `extend_mapping` の実機確認と結合テストの更新(フェーズ 5)
- Crawler 設計書の更新(フェーズ 6)
