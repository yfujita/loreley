# 0008 PR 作成とタスクレビューへの対応

作成日: 2026-12-06

## 実施内容

- コミット 976f033 を作成し、ブランチ `docs/issue-49-pd-sd-opensearch-request` を push、**PR #90** を作成した(`closes #49`)。マージはユーザーが行う。
- PR #90 の `ci-result` は **成功**(2026-12-06。docs だけの変更のため、テスト系のジョブは skipping)。ただし下の v0.6 参照の追従で、コード側のファイル(テストの docstring)を変えたので、push 後に `ci-result` を再確認する。
- task-reviewer がタスク全体を確認した。Critical なし、Important 3 件、Suggestion 3 件、Nitpick 1 件。要件(0000)の完了条件は満たされ、プランからの乖離は 0006・0007 に理由つきで記録されている、との判断。
- プラン(0002)はユーザーが承認済み(2026-12-06。0002 の冒頭の「承認待ち」は作成時点の記述。承認は 0003 と STATUS.md に記録)。Q1・Q2 のユーザー回答は 2026-12-06 に得た(0002 の 2.1)。

## 指摘と対応

| 重要度 | 指摘 | 対応 |
| --- | --- | --- |
| Important | docs の外(README 3 か所、テストの docstring 2 件)に `api-base-design-v0.6.md` への参照が残り、v0.7 ができて旧版になった。0002 の P11・0005 の確認は PD・SD の版参照だけで、A は対象外だった | **ユーザーに確認し(2026-12-06)、この PR で v0.7 に直した**(`apps/api/README.md`、`deploy/compose/README.md`(2 行)、`tests/integration/api/test_01_startup.py`、`tests/integration/api/test_90_component_failures.py`)。参照先の 6 章・8 章・9 章の HO-45・HO-55 は v0.7 で変わっていない(確認済み)。docstring・README だけの変更で挙動は変わらない。`py_compile` は通った(ruff は環境になく未実行) |
| Important | STATUS.md の「次のアクション」が実態(コミット済み・PR #90 作成済み)とずれている | STATUS.md を更新した(PR #90、ブランチ、次のアクション) |
| Important | 完了チェックリスト「未対応事項を最新の作業記録に書く」が 0007 では満たされていない | 下の「未対応事項」に全量をまとめた |
| Suggestion | 0002 の冒頭に「承認待ち」が残る | 上に記載した(既存の作業記録は書き換えない) |
| Suggestion | Q1・Q2 の一次記録が 0002 の表だけ | 上に「Q1・Q2 のユーザー回答を 2026-12-06 に得た」と記載した。0000 の「スコープ外: #39 の他の項目」に HO-1 は含まれない(HO-1 は #39 の項目ではなく、HO-69 の対象 SD §14 と同じ段落の既知の誤り。Q1 でユーザーが含めると回答) |
| Suggestion | タスクレビュー結果と PR 状況の作業記録 | 本書 |
| Nitpick | STATUS.md の「(P4)」などプラン内部の記号 | 文で書き直した |

## 変更したファイル(本書の対応で)

- `apps/api/README.md`、`deploy/compose/README.md`、`tests/integration/api/test_01_startup.py`、`tests/integration/api/test_90_component_failures.py`(`api-base-design-v0.6.md` → `v0.7.md`)

## 未対応事項(全量)

- docs 内の旧版参照(B・C・D・E・F・機能設計・画面仕様・crawler・indexer 系の「PD v0.19」「SD v0.8」「API 基本設計 v0.6」など)は、各文書の次の改訂で追従する。
- 機能設計 v0.4 の 6.1・AF-U-2(「PD 追従が必要」)は古いまま。機能設計の次の改訂で追従する(A v0.7 の HO-69・HO-6 の状態欄に記載済み)。
- HO-6 の残り(AF-18 Loreley ダッシュボード、AF-3 `rewrite_mode` の画面指定の PD への追記)は別タスク。
- SD §12.5 は未決のまま(Admin API が中継する経路の一覧は B 1.1 で 6 経路に決定済みだが §12.5 は変えていない。HO-1 の「起動順・compose の healthcheck の定義は実装時に決める」も同じ)。
- 突合に関する SD の旧方針(§3.6、§14.2 の「突合ジョブ」の行、§13 の用語)は旧方針のまま(PD v0.16 で MVP から削除済み)。
- HO-2〜4 は SD v0.10 が反映していないので状態を変えていない。
- `/healthz` の 2xx だけの判定(BAPI-P-13)は承認済みの案で、確定ではない。
- PR #90 のマージ(ユーザー)。マージ後に STATUS.md を `done` にする(別 PR または追加コミット)。

## 次にやること

1. push 後に PR #90 の `ci-result` を確認する。
2. ユーザーが PR #90 をマージする。マージ後、STATUS.md を `done` にする。
