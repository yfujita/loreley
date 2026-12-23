# 0029 P1-1(Crawler の共通部分)・P1-2(Indexer)の実装

日付: 2026-12-18
担当: code-implementer 2 名(並列)。メインが検証・コミット

## 実施内容

- **P1-2 Indexer**(コミット d82ee61): `DocumentBody.source_updated_at` を `Timestamp | None = None` に。`DocumentInput` を `datetime | None` に。`build_source` は値があるときだけ項目を書く。`is_unchanged` は変えていない(なし → なしは unchanged、あり ↔ なしは updated)
- **P1-1 Crawler**(コミット下記): `DocumentMetadata.source_updated_at` を `datetime | None`、`Completed.secret_url_excluded_count`、`ConnectorInterrupted`(`Exception` の子)、`create` のキーワード専用 `interrupt`、`_check_shape` の件数検査(bool・負数・非整数は `connector_internal_error`)、`crawl/start.py` の `_interruption_query`(メンテナンスフラグは見ない)、`_end_abnormally` の中断の変換(取り消し → `cancelled`、喪失 → `failed`(`lock_lost`)、検出なし → `failed`(`internal_error`))、警告 `secret_urls_excluded`、`indexer_client` の項目の省略。FS は `interrupt` を受け取って使わない

## 検証(メインが再実行)

- apps/indexer: `pytest` 2133 passed、ruff・format 問題なし
- apps/crawler: `pytest` 3432 passed・3 skipped(macOS の FS で作れない名前の 3 件。変更前と同じ)、ruff・format 問題なし
- 残存プロセスなし

## 既存テストの変更

- `apps/indexer/tests/api/test_validation.py`: `source_updated_at` を「欠落は 400」の並びから外した(仕様変更)。`no-tz`・`int` は 400 のまま
- `apps/crawler/tests/fakes/fake_connector.py`: `create` に `interrupt` の引数を追加(テスト支援。新しい抽象シグネチャに合わせた)。既存テストの本体は無修正
- 変異確認(実装者の簡易確認): 警告の記録の削除、`_end_abnormally` の変換の削除で、対応するテストが落ちた

## 判断・設計書とのずれ

- 設計書とのずれなし
- Indexer の私用領域ガードは既に実装済み(`_contains_private_use_char`)。テストのベクタで固定した(U+F8FF は CP932 の復号では作れないので、関数を直接呼ぶテストと CP932 のバイト列のテストに分けた)。Crawler の `charset` のテスト(P1-4 以降)にも同じベクタを置き、「片方を変えたらもう片方も変える」と書く
- `DocumentToRegister.source_updated_at` は既定値なしの `datetime | None`。ワイヤ上の JSON のキーの位置が `size` の後ろに移った(Indexer は順序を使わない)
- `<meta charset="shift_jis">` が UTF-8 本文に残る HTML の抽出は、実装を直さずに通った(`html.py` が復号済みの `str` を渡すため。設計 9.5 欠点 4 の前提どおり)

## 未対応事項・次にやること

- `tests/integration/api/support.py:1056` のコメント「Indexer は必ず書く」が事実と合わなくなった(コメントのみ。api の IT が CI の対象になる)。P1-9 で IT に触れるときに直す
- 設計書 16章の `crawl` のコードとテストの行は P1-11 で「実装済み」に更新する
- 次: P1-3(依存・設定・骨組み)
