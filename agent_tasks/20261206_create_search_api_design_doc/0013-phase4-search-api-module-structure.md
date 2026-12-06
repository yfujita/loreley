# 0013 フェーズ4: Search API モジュール構成設計書(SD')

- 日付: 2026-12-06
- 工程: フェーズ4(0002 の 6 章)
- 担当: `document-writer`
- 変更ファイル: `docs/v0.x/system-design/api/search/search-api-module-structure-v0.1.md`(新規。686 行。未コミット)、本記録、`STATUS.md`
- 確認(メイン): 次の確認はこの記録の後の `git status` で行う(S・SC・旧版・コードの変更がないこと)

## 概要

0〜10 章を作成した。`search` を Admin と同じ機能パッケージにし、直下に `app`・`dependencies`・`settings`・`openapi_export`、内部に `base`・`criteria`・`query`・`derivation`・`services`・`schemas`・`routers` の 7 つを置く構成。

- HTTP 非依存の境界: `base`・`criteria`・`query`・`derivation`・`services` は `fastapi`・`starlette`・`common.http` を import しない(MCP が同じサービスを使える境界。SC 2.4)。HTTP 用のエラー型は `routers/api_errors.py`
- Admin のソースは変更しない。既存コードの変更は `main`・`config`・`common/concurrency`・`infrastructure/opensearch`・`tests` に限る。`infrastructure/opensearch` への追加: `documents_reader.py` 新設、`create_search_connection`、パーサ `parse_scored_search`、`guarded_search`、`list_all(fields)` の任意引数
- 400 → 500: 検索・取得の Reader だけ 400 を `QueryRejectedError` として送出する。SEP-03 が使う既存 3 Reader は 400 → `Failed` → 503 のまま
- OpenAPI の調整処理は約 25 行を Search 側に持つ(Admin の関数は import しない)

## 区分と ID

- SAM-K-1〜4(0000 §4 の制約のみ)、SAM-P-1〜17、SAM-U-1〜4、SAM-F-1〜11、I-160〜162(I-163〜169 は予約)
- 新しいゲート3候補: N-1〜N-3、申し送り候補: HO-89〜92
- ゲート3候補 C-1〜C-12 は、SC の推奨案を前提とし、SD' 10.4 に「前提にした案」と「回答が異なったとき変わる SD' の記述」を表にした(区分は案)
  - 回答次第で最も広く変わるもの: C-1 の (b)/(c) は Admin の 12 ファイルとテスト 2 本に及ぶ。C-3 の (b) と C-4 の (ii) は専用クライアントの有無に関わる。C-5 の (b) は `Settings` に変数が増える

## 新しいゲート3候補

| ID | 事項 | 案 |
|---|---|---|
| N-1 | OpenAPI 有効化の設定の置き場 | (a') `SearchSettings(openapi_enabled)` を新設し、`build_config` が既存の `Settings.openapi_enabled` から詰める【推奨】/ (b') SC 9.4 のとおり `ApiConfig` 直下へ移す |
| N-2 | Search の OpenAPI の書き出しとコミット | (1) 書き出しの口だけ作り、生成物のコミットと CI の変更はしない【推奨】/ (2) コミット + CI 差分検査 / (3) 型生成まで(Search View の設計時に回す。HO-91) |
| N-3 | OpenAPI の調整処理を Admin と共有するか | (a) 複製【推奨】/ (b) 共有 |

## S・SC に直すべき点(writer の報告。S・SC は未変更)

1. SC 9.4・I-155・HO-87 の「設定の置き場を `AdminSettings` から api 共通へ移す必要がある」は不要(`Settings.openapi_enabled` が既に共通。`build_config` が各機能の設定型へ詰め替えている)。HO-87 は N-1 が (b') のときだけ残る。I-158(A 4 章の説明の修正)は残る
2. SC 10.6・S 6.2 の「400 → 500」は Search 用 Reader(検索・取得)だけ。S が SEP-03 を含めて読める書き方なら除外の注記が要る
3. SC 13.2: 「`EXPECTED_FIELD_TYPES` の拡張」は、`text` 型と `index_options` の確認が既存にない検査の追加になる(補足)
4. SC 2.3: 変更が及ぶ範囲に `tests/fakes/in_memory_readers.py`・`tests/api_config.py`・`tests/common/test_concurrency.py` も入る

## 申し送り候補

HO-89(A 7 章に、機能パッケージ内を HTTP 依存層と非依存層に分けてよいこと、`search` 追加時に許可表と `FEATURE_PACKAGES` を更新することを足す)、HO-90(AM の R2・R3 の記述が `search` 実装後も一致することを確認)、HO-91(Search View の設計時に OpenAPI のコミット・CI・型生成を決める)、HO-92(`apps/api/README.md` が Search API を未実装と書き、`api-base-design-v0.7.md` を指している(実際は v0.8)。I-160)

## 未対応事項

- Mermaid の構文は `mmdc` が環境になく目視のみ。描画は未検証。本書のコード断片(`main.build_app` の組み立て)は設計上の例で実行検証はしていない
- 実装時確認 SAM-U-1〜4: 入力違反の並べ替えの細部、`QueryRejectedError` が 500 になりログに値が出ないこと、`list_all(fields)` の `_source.includes` と `_id` の扱い、`SearchSettings` が `openapi_enabled` だけで足りるか
- R2 は未実施

## 次にやること

- R2: SC・SD' をまとめて `document-reviewer` でレビューし、Critical / Important に対応する
- フェーズ5: 統合(S への反映点・申し送りの一本化・A v0.9 の差分案・CLAUDE.md の追記案)→ R3 → ゲート3
