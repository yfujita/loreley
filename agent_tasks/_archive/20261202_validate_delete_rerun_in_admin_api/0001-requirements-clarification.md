# 0001 要件確認

日付: 2026-12-04

## 実施した作業

requirements-clarifier で 0000 の不明点を洗い出し(`NEEDS_USER_INPUT`、質問 Q1〜Q3)、ユーザーが回答した。

## ユーザーの回答(確定)

- Q1 再実行の指定方式: EP-05 に任意クエリで削除ジョブ ID を渡す(`POST /sources/{id}/delete-jobs?rerun_of={job_id}`)。指定時のみ、対象が `deleting`・最新の削除ジョブ(`delete_job`)の ID が指定と一致・そのジョブが `failed` を検証し、不成立は 409。指定なし(初回削除 DLG-2)は従来どおり。EP-05 の「本文を読まない」規約は維持。再実行専用 EP は作らない(G3-1 維持)。
- Q2 409 の形: 新しいエラーコードを 1 つだけ追加(例 `delete_rerun_not_allowed`)、`details` なし。UI は precheck 失敗時と同趣旨の文面(「データソースの状態が変わりました。再読み込みしてください」)を表示して再読み込みへ誘導。対象データソースなしは従来どおり 404 `source_config_not_found`。
- Q3 EP-10 への導出: 広げない。EP-05 の検証のみ。`decide_rerun` は `source_delete` を `not_crawl` のままとし、J2 は現状の EP-02 による出し分けと precheck を維持する。

## 調査で確定した事実(requirements-clarifier の報告)

- EP-05 は初回削除(DLG-2)と削除再実行(S1・S2・J2 の `SourceDeleteRerunDialog`)で共用。どちらも `source_id` だけを送る(`apps/web/src/admin/queries/mutations/deleteSource.ts`)。
- S1・S2 は EP-01・EP-02 の `delete_job`(`deleting` のときだけ値あり)から削除ジョブ ID を得られるため、追加の読み取りは不要。
- Admin View 以外の EP-05 利用者は結合テスト(`tests/integration/api/support.py`)のみ。指定を任意にするため既存呼び出し元に影響なし。
- HO-66 の内容は削除再実行の可否と直接関係しない。

## 前提として置く事項(要件確認の提案。プランで再度ユーザー承認を取る)

- 設計書: 最新は `api-base-design-v0.2.md`(HO 最大 HO-69)と `admin/admin-api-v0.3.md`。リポジトリの慣例に従い新版を作る(例 base v0.3・B v0.4。必要なら C・E・F も)。新しい HO は HO-70、HO-66 は書き換えず HO-70 から相互参照する。
- 競合: Admin API の検証から Crawler 中継までの隙間は Crawler を変えずに受け入れる(単一ホスト・直列、Crawler のロックで二重起動は防止)。テストの「競合」は「画面表示・precheck の後に状態が変わり EP-05 検証で 409」のケース。
- 検証用の読み取りが失敗したら既存の 503 `unavailable`(中継しない)。
- 再実行できるのは削除ジョブが `failed` のときだけ(リース切れ=保存上 `running` は対象外。現行 S2 の条件と同じ)。
- S1・S2 に precheck は新設しない(API 検証で足りる)。
- 指定なしの EP-05 の動作は変えない。
- `apps/web/src/admin/lib/deleteRerun.ts` 等の「サーバーは確かめない」コメントと `apps/api/README.md` の EP-05 説明を新仕様に合わせる。

## 後続で決める事項

- パラメータ名と ID 形式不正時の 400 `invalid_request` の扱い(プランで確定)
- 結合テスト(実 Crawler・再登録の実機シナリオ)を足すか(planner が提案)

## 変更したファイル

- agent_tasks/20261202_validate_delete_rerun_in_admin_api/0001-requirements-clarification.md(新規)
- STATUS.md

## 次にやること

planner で作業プランを作成し、ユーザーの承認を得る。
