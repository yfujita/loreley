# 0005 フェーズ 3: Admin API と OpenAPI の実装 / フェーズ 1 デザイン承認

作成日: 2026-12-02 / 担当: code-implementer(メインエージェントが検証を再実行)

## フェーズ 1 のデザイン承認(ユーザー回答 2026-12-02)

0004 のデザイン案について、ユーザーが次のとおり承認した。

- #39-1〜#39-7(S2・S3・S4 の配置・文言・カウンタ・エラー文言・読めない説明の警告): 案どおり承認
- U-2(読めない説明の誤消去への対応): 警告のみ(「未設定にする」選択部品は置かない)
- U-3(DS への昇格): しない / U-4(S2 の行数制限): 置かない / U-5(v0.2 は差分版のまま): 推奨どおり

## 実施内容(フェーズ 3)

Admin API の EP-03・04 が `description` を受け付ける。前後空白除去・空→null・1,000 コードポイント超は 400 `invalid_request`(`field=description`, `reason=range`)。EP-02・03・04 の応答に `description` を含める。EP-01 は変更なし。Crawler へは常に明示送信(null も)。

## 変更ファイル

- `apps/api/src/loreley_api/`: `admin/base/constants.py`(`DESCRIPTION_MAX_CHARS`)、`admin/schemas/sources.py`・`common.py`、`admin/services/source_commands.py`(`_normalized_description`)、`admin/services/crawler_responses.py`、`infrastructure/crawler_client/client.py`・`payloads.py`、`admin/derivation/settings_view.py`、`admin/crawler_mapping/table.py`
  - EP-02 の組み立て(`admin/services/source_catalog.py`)は `dataclasses.asdict(view)` のため、コード変更なしで `description` が入る
- `apps/api/tests/`: `admin/services`・`admin/routers`(commands・sources・write_eps_over_http)・`admin/derivation`・`admin/crawler_mapping`・`infrastructure/crawler_client`・`fakes/fake_crawler_client.py` などに境界値(1,000/1,001、サロゲートペア、全角空白、改行、HTML 文字列)・EP-02 の 4 通り・EP-01 に項目が無いこと・Crawler の 400 写像のテストを追加
- `apps/web/openapi/admin-v1.json`、`apps/web/src/admin/api/generated/types.gen.ts`: `npm run gen:api` で再生成
- `apps/web/tests/support/fixtures/sources.ts`: `sourceSettings()` に `description: null`(生成型で必須になり typecheck が落ちたための最小追従)

## 検証(メインエージェントが再実行)

- `apps/api`: `uv run pytest` 3503 passed / `ruff check` 通過 / `ruff format --check` 通過
- `apps/web`: `npm run gen:api:check` 通過 / `npm run typecheck` 通過
- 起動したプロセスの残りなし(`ps` で確認)

## 判断・設計上の理由

- `CrawlerSourceSettings.description` は既定値なしの必須にした(Crawler への常時明示送信を型で強制)
- 孤立サロゲートは Admin 側で弾かず、Crawler の 400 `format` を既存の写像で返す(0003 の方針どおり。ルーターのテストで確認)
- Crawler 応答の `description` が型違いなら、登録・更新の応答は 502 `crawler_error`(他の項目と同じ扱い)
- `malformed` の並びは `connector_type` の次

## Web フェーズへの契約(生成型)

- `RegisterSourceBody.description?: string | null`、`UpdateSourceBody.description?: string | null`(省略可。更新は全置換なので省略で消える)
- `SourceDetailResponse.description: string | null`(必須キー。読めないときは null+`unavailable.description = 'malformed'`)
- `SourceSettings.description: string | null`(EP-03・04 応答。必須キー)
- `SourceListItem`(EP-01)には無し
- 400 の `details.errors[].field = 'description'`、`reason` は `range`・`type`・`format`
- クライアント側の文字数は、前後 trim 後に `[...text].length`

## 未対応事項

- Web 本体(フェーズ 4)、結合テスト(フェーズ 5)、設計書(フェーズ 6)
