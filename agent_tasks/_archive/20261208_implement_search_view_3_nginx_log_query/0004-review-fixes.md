# レビュー指摘への対応

- 日付: 2026-12-17

## レビュー結果と対応

| レビュー | 指摘 | 対応 |
| --- | --- | --- |
| `code-reviewer`(Critical・Important なし) | S: Referer がないと `""` で出る / そのケースのテストがない | `map` に `default "-"` を足し(パスも同じ)、ケースを足した |
| | N: 名指しの一覧が 0002 より広い(`size`・`state`・Admin 画面の `source`) | 追加の理由は 0003(実在する画面のパラメーターで、検索語ではない) |
| `document-reviewer` | I: E の `default.conf` の行番号がずれた | 行番号を外した |
| | I: 判断の区分に Referer・`upstream_status`・`request_time` がない | HO-93 と E 3.3 (6) に足した |
| | S: HO-97 に注意がない / 出典の番号 / 過去の記述の区切り。N: 表現 2 件 | すべて直した |
| `test-reviewer` | I: 名前の区切り・値の終わりを一部のパラメーターしか検証していない | 14 個をまとめて確かめるケース `parameter-name-boundaries` を足した |
| | S: `= /`・`= /admin` の上書きを検出できない | `/`・`/admin` のケースを足した |
| | N: Referer のフラグメントを検証していない | フラグメントだけの Referer のケースを足した |
| | S: User-Agent を含まない追加のログ出力は検出できない | **対応しない**。確認の対象はアクセスログの行(0002)。`main` 形式の併記は User-Agent を含むので、行数の確認で検出できる |

AIT-89 は 12 テストになった。README の件数は通常の全件 154。

## 検証

| 内容 | 結果 |
| --- | --- |
| `scripts/run-api-integration-test.sh -k "test_01 or test_89"` | 17 passed、156 deselected |
| `default.conf` のコピーを壊す確認(14 の `map` × 3 通り: 値を `.*`、`&` を外す、`[?&]`) | 42 通りすべて `parameter-name-boundaries` の条件で検出(元の設定は通る) |
| `ruff format`・`ruff check`、`--collect-only`(173 = 154 + 既定で skip の 19) | 成功 |

実バックエンドのスモークは、`default "-"` を足した後は再実行していない(ログの `map` だけの変更)。PR の CI の `admin-real-backend` で確かめる。

## 次にやること

- `test-reviewer`・`document-reviewer` の再レビュー → PR と CI → `task-reviewer`
