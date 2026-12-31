# Admin API 仕様書 v0.9(v0.7・v0.8 への追補: クロールの途中再開)

- 版: v0.9
- 更新日: 2026-12-31(v0.8 は 2026-12-27)
- 前版: [admin-api-v0.8.md](./admin-api-v0.8.md)(変更していない。v0.7 への追補)
- 本書の形: **追補**。Admin API の仕様は **v0.7・v0.8 と本書を組で読む**。食い違うところは新しい版を正とする。本書にない節は、それを持つ最も新しい版のまま。見出しの番号は v0.7 の節番号を指す。
- 出典: タスク `20261231_crawl_state_persistence`(GitHub Issue #179)の要件定義 `agent_tasks/20261231_crawl_state_persistence/0000-requirements-definition.md` の要件 3 と、作業プラン `0001-work-plan.md` の D9・D24。Crawler 側は `../../crawler/crawler-api-v0.8.md`(起動の指定)と `../../crawler/crawler-architecture-v0.10.md` の 3.3.1(ジョブ記録の項目の正本。以下 CA v0.10)。
- v0.9 の改訂の要点: クロール起動(EP-06)に `resume_if_available` を足す。ジョブ詳細(EP-10)に、指定と、再開の結果 `resume` を足す。
- **変えないもの**: エンドポイント・パス・エラー code・拒否の条件、`JobBrief`(ジョブ一覧・データソースの応答)、`rerunnable` の判定。
- 変更した節: 2.7、2.11、4.1、5.2、9.2。
- 区分: 再開の指定を API に足し、省略したときの動作を変えず、再開か新規かを確かめられるようにすることは**確定**(0000。AAPI-K-10)。項目名と応答の形は、**採用した案**(AAPI-P-49。ユーザーの包括指示による。個別の確認はない)。

---

## 2.7 への追記(`lock_held` の 409)

`details.requested` に `resume_if_available`(boolean)を足す。起動できなかったので、この指定も反映されていない(`options_applied=false`)。

## 2.11 への追記(共通の DTO)

**`JobAccepted`** に足す。

| 項目 | 型 | 説明 |
| --- | --- | --- |
| `resume_if_available` | boolean / null | 受け付けた指定。`source_delete` では null(`force_delete`・`rewrite_mode` と同じ扱い) |

`JobBrief`・`JobListItem` には足さない。一覧では使わないため。

## 4.1 への追記(EP-06)

**リクエスト**に足す。

| 項目 | 型 | 必須 | 既定 | 検証 |
| --- | --- | --- | --- | --- |
| `resume_if_available` | boolean | 任意 | `false` | 真偽値(`type`) |

- 本文なし・`{}` は、3 項目とも `false`。Crawler には 3 項目を常に明示して送る。
- `true` でも、再開できる状態がない、または設定・起動オプションが中断したときと違えば、最初から始まる。エラーにはしない。
- 202 の時点では、再開するか決まっていない。結果は EP-10 の `resume` で確かめる。
- **失敗ジョブの再実行(AF-5)**: 引き継ぐのは、これまでどおり `force_delete`・`rewrite_mode` だけ。画面は `resume_if_available: false` を送る。再実行は最初から始まり、中断した状態を置き換える。

```json
{ "force_delete": false, "rewrite_mode": false, "resume_if_available": true }
```

## 5.2 への追記(EP-10)

応答に足す。

| 項目 | 型 | 説明 |
| --- | --- | --- |
| `resume_if_available` | boolean / null | 起動時の指定。`source_delete`、この項目がない古いジョブ、読めない値は null |
| `resume` | object / null | 再開の判定の結果。判定の前(実行待ち、開始の途中)、判定の前に終わったジョブ、`source_delete`、古いジョブは null |

`resume` の項目。意味は CA v0.10 の 3.3.1。

| 項目 | 型 |
| --- | --- |
| `run_id` | string |
| `mode` | string(`new` / `resumed`) |
| `new_run_reason` | string / null |
| `resumed_from_job_id` | string / null |
| `attempt` | integer |
| `inherited_registered_count`・`inherited_pending_document_count`・`inherited_pending_target_count` | integer / null |

- `mode`・`new_run_reason` は、OpenAPI では列挙型にせず string にする。画面は、知らない値をそのまま表示する。
- `run_id`・`mode`・`attempt` のどれかが欠けているか、型が違うときは、`resume` 全体を null にする。ほかの項目は、読めなければその項目だけを null にする。
- 再開したジョブの `registration` は、中断の前の分を含む(CA v0.10 の 7.7)。

## 9.2 への追記(Crawler の写像)

| 方向 | 写像 |
| --- | --- |
| リクエスト | `resume_if_available` をそのまま送る |
| 202 | `resume_if_available` をそのまま返す。Crawler の応答にないか、真偽値でなければ、ほかの 2 項目と同じ扱い(応答の形の違反) |

---

## 11.2・11.3 への追記

| ID | 区分 | 内容 | 本書 |
| --- | --- | --- | --- |
| AAPI-K-10 | 確定(0000 の要件 3) | 再開の指定を足し、省略した既存のクライアントの動作を変えない。再開か新規かと、その理由を確かめられる | 4.1・5.2 |
| AAPI-P-49 | 採用した案 | 項目名 `resume_if_available`・`resume`。一覧には足さない。代わりの案: 一覧にも足す。使う画面がない | 2.11・5.2 |

## 実装への引き継ぎ

- 契約テスト: `apps/api/tests/contract` の期待値と、`apps/web` の OpenAPI の生成物・フィクスチャを、同じ PR で更新する。
- テスト: 省略・`false`・`true`・型違い(400)。409 の `requested`。EP-10 で、項目のない古い記録、`resume` の型の違い、`source_delete`。
