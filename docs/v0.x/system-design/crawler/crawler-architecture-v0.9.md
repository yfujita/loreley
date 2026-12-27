# Crawler アーキテクチャ設計書 v0.9(v0.7・v0.8 への追補: 列挙中の個別エラーのスキップ)

- 版: v0.9
- 更新日: 2026-12-27(v0.8 は 2026-12-19)
- 前版: `crawler-architecture-v0.8.md`(変更しない。v0.7 への追補)。v0.7 も変更しない
- 本書の形: **追補**(v0.8 と同じ形)。Crawler のアーキテクチャは **v0.7・v0.8・本書の 3 つを組で読む**。食い違うところは、本書 → v0.8 → v0.7 の順に優先する。本書にない節は v0.8(v0.8 にもなければ v0.7)のまま。見出しの番号は v0.7 の節番号を指す。
- 出典: タスク `20261227_crawler_skip_errors`(GitHub Issue #158)の要件定義 `agent_tasks/20261227_crawler_skip_errors/0000-requirements-definition.md`(以下「0000」)と、作業プラン `0001-work-plan.md`(以下「プラン」)の D1・D5〜D8。Connector 側は `connector/connector-interface-v0.7.md`(以下 interface v0.7)、`connector/connector-web-v0.8.md`(以下 connector-web v0.8)、`connector/connector-file-system-v0.6.md`(以下 connector-file-system v0.6)。
- 位置づけ: **連続の上限(6.3)、警告 `enumeration_errors_skipped`(3.3.1)、ジョブの状態の条件(4.2)は、本書を正本とする**。
- v0.9 の改訂の要点:
  - 列挙中に Connector が申告した個別エラー(`EnumerationSkip`。以下「列挙中のスキップ」)を受けて、列挙を続ける。
  - 列挙中のスキップが 20 件続いたら、ジョブを `failed`(`enumeration_failed`)にする。
  - 件数・分類・例を、ジョブ記録の `warnings` に `enumeration_errors_skipped` として残す。
  - **ジョブの状態の条件を変える**: スキップ(列挙・取得・登録のどの段階でも)だけなら `succeeded`。`partially_succeeded` は、識別子エラーがあるときだけになる。
- **変えないもの**: `registration` の項目、件数の不変条件、`last-seen`、終了通知の内容、スキップ記録、Indexer の削除判断、取得段階・登録段階の連続スキップの上限、失敗理由コードの一覧。
- 変更した節: 3.3.1、4.2、4.5(手順 10・11)、4.6、4.8、6.1〜6.4、7.7、12章、13.2(CA-K-27)、13.3(CA-P-82〜85)。

本書で使う区分: 「確定」は、0000 の「確定方針」(ユーザーが起票した Issue の本文)にある内容。「採用した案」は、プランの判断、または本書で補った細部で、ユーザーの包括指示(承認は不要。推奨案で進める)に基づいて採用したもの。**個別の内容をユーザーが確認したものではない**。ほかは v0.7 の凡例のとおり。コードの事実は main `3fedd4c` の時点。

本書で足す ID: CA-K-27(確定)、CA-P-82〜85(採用した案)。

---

## 3.3.1 への追記(警告コード `enumeration_errors_skipped`)

警告コードの一覧に `enumeration_errors_skipped` を加える(記録することは確定 CA-K-27。名称・項目は採用した案 CA-P-83)。

```json
{
  "code": "enumeration_errors_skipped",
  "count": 23,
  "reasons": [
    {"reason": "access_denied", "count": 21},
    {"reason": "unreachable", "count": 2}
  ],
  "examples": [
    {"reason": "access_denied", "target": "https://wiki.example/private/a"},
    {"reason": "unreachable", "target": "https://wiki.example/docs/b?…"}
  ]
}
```

| 項目 | 内容 |
| --- | --- |
| `count` | 列挙中のスキップの件数。**文書の数ではない**(ディレクトリや、リンクを辿るだけのページを含み、その先にあった文書は数えられない) |
| `reasons` | 分類(interface v0.7 の `EnumerationSkipReason`)ごとの件数。1 件以上のものだけを、件数の多い順(同数なら先に現れた順)に並べる。`count` の合計は最上位の `count` に一致する |
| `examples` | 先に現れた順に最大 20 件。`target` は `EnumerationSkip.display_name`(秘密を伏せ、切り詰めた表示形)。説明文は載せない(ログで見る) |

- 1 件以上スキップしたジョブに、1 つだけ記録する。0 件なら記録しない。
- **ジョブの終わり方によらず残す**: 成功・失敗・取り消しのどれでも、それまでの件数を残す。終わるまでの途中では保存しない。そのため、Crawler の再起動で `failed`(`crawler_restart`)になったジョブには残らない(その分はログの WARN で分かる)。
- 警告を並べる順は `enumeration_errors_skipped` → `page_limit_reached` → `secret_urls_excluded`。管理者が対処を要する度合いの順(v0.8 の CA-P-81 の考え方を引き継ぐ)。
- 観測のための記録で、ジョブの状態・終了通知・削除を変えない。
- `loreley-jobs` のマッピングと Admin API は変えない。`warnings` は索引しない項目で、Admin API は要素をそのまま返す(実装で確認した事実)。

## 4.2 の置き換え(`succeeded` と `partially_succeeded` の条件)

v0.7 の 4.2 の表の 2 行を、次に置き換える(`succeeded` にすることは、列挙と取得のエラーについて確定 CA-K-27。登録段階のスキップを含めることと `partially_succeeded` の条件は採用した案 CA-P-84)。

| 遷移 | 条件 |
| --- | --- |
| `running` -> `succeeded` | 列挙が終端(`Completed`)に達し、終了通知の 202 を確認し、ポーリングを終えた。識別子エラーがない。**列挙中のスキップ、取得・登録のスキップ(`skipped_count`)の有無によらない**。成否は、受理の確認の結果に依存しない |
| `running` -> `partially_succeeded` | 同上で、識別子エラー(`invalid_external_id`。CA-P-25)が 1 件以上ある |

- スキップがあったことは、`registration.skipped_count`(取得・登録)と警告 `enumeration_errors_skipped`(列挙)で分かる。
- 識別子エラーを `partially_succeeded` に残す理由: 個別の一時的なエラーではなく、名前の規則に合わず毎回登録できない文書で、以前から承認された扱い(CA-U-7)がある。0000 の対象(取得・列挙のエラー)に入らない。
- 状態名の一覧と、Admin API の `status` の値は変えない。
- **利用者に見える変化**: これまで「一部成功」だった、読めない文書のあるクロールは「成功」になる。一覧の状態だけではスキップに気づけなくなる。

## 4.5・4.6 への追記(処理フロー)

列挙の終わり方は `Completed` か `Failed` の 2 つのまま。`next()` が `EnumerationSkip` を返したら、`crawl` は次の順に処理する(採用した案。CA-P-82)。

1. 件数・分類・例を集計に加える。
2. WARN を 1 行出す(module-structure v0.11 の 4.5)。
3. `consecutive_count` が上限に達していれば、列挙を打ち切ってジョブを `failed` にする(6.3)。達していなければ、列挙の続きを読む。

- 列挙中のスキップは、チャンクの件数・`last-seen`・取得・登録の対象に入らない。スキップが続いてチャンクが満ちない間も、`crawl` の確認点(取り消し・所有権)は 1 回の `next()` ごとに通る(v0.7 のまま)。
- 上限に達したとき、**読み取り中のチャンクは登録しない**(列挙の `Failed` と同じ。4.6)。それより前のチャンクは登録済みのまま残る。
- 手順 10 で `Completed` を受けたとき、`enumeration_errors_skipped` を `warnings` に加える(ほかの警告より先)。失敗・取り消しで終わるときは、最終状態の記録(手順 13)の直前に加える。
- 手順 11(記録の整理・終了通知)は、列挙中のスキップがあっても変えない。終了通知は `enumeration_completed` で、列挙中のスキップの件数は Indexer に渡さない。Indexer の削除判断は変えない(確定。CA-K-27)。

## 4.8 への追記(異常系)

- 列挙の `Failed` の行の「`enumeration_incomplete`」は、「列挙中のスキップが上限まで続いた」場合を指す。ジョブは `failed`(`enumeration_failed`)、終了通知は `failed` で、何も削除しない。失敗理由コードは足さない。
- Crawler の資源の不足(`EMFILE` など、Web の名前解決のスレッドの上限)は、起点以外の対象で起きても列挙中のスキップにならない。Connector が `connector_internal_error` で列挙を終え、同じく `failed`(`enumeration_failed`)になる(connector-web v0.8 の 8.2、connector-file-system v0.6 の 7.1)。
- 列挙中のスキップが続いたときの `failure_detail` は次の形(既存の「分類名: 説明文」に合わせる。採用した案。CA-P-82)。上限の件数と、最後のスキップの説明文を入れる。長さの上限(512 文字)と整形は既存のまま。

```text
enumeration_incomplete: 列挙中のエラーが 20 件続いた(直近: アクセスする権限がない(HTTP 403): https://wiki.example/private/t)
```

---

## 6.1・6.2 への追記(列挙中のリトライとスキップ)

- v0.7 の例外(列挙中の HTTP 取得のリトライ。CA-K-23)に、FS の列挙中の OS の呼び出しを加える(interface v0.7 の CI-P-26)。値は connector-file-system v0.6 の 4.6 が正本。
- リトライが尽きたとき、起点なら列挙の `Failed`、起点以外なら列挙中のスキップになる(確定。CA-K-27。CA-K-23 の「尽きたら列挙の `Failed`」を改める)。`crawl` は、どちらも再試行しない。
- 6.2 の表に次の行を加える。

| 失敗 | 出所 | リトライ | 尽きたら、または即時 | 連続スキップの計数 |
| --- | --- | --- | --- | --- |
| 列挙中のスキップ(`EnumerationSkip`) | 列挙 | `crawl` ではしない(Connector が済ませている) | 列挙を続ける。スキップ記録は書かない | 数える(列挙段階) |

## 6.3 への追記(連続スキップの打ち切り)

スキップの連続を、**列挙・取得・登録の 3 つの段階で別々に**数える(採用した案。CA-P-82)。

| 段階 | 数える側 | 0 に戻す条件 | 上限に達したとき |
| --- | --- | --- | --- |
| 列挙(v0.9) | Connector(`EnumerationSkip.consecutive_count`) | データソースから正常に読めた(Web は connector-web v0.8 の 6.9、FS は connector-file-system v0.6 の 4.6) | `failed`(`enumeration_failed`) |
| 取得 | `crawl` | 取得に成功した(v0.7 のまま) | `failed`(`skip_limit_exceeded`) |
| 登録 | `crawl` | `status: ok`(v0.7 のまま) | 同上 |

- 上限は、3 つの段階で同じ設定 `CONSECUTIVE_SKIP_LIMIT`(既定 20)を使う。新しい環境変数は足さない。
- 列挙の失敗理由を `skip_limit_exceeded` にしない理由: 管理者の対処が違うため。`skip_limit_exceeded` の案内は「文書の確認」(スキップ記録)へ導くが、列挙中のスキップはスキップ記録を持たない。`enumeration_failed` は取得元の設定とアクセスの確認へ導く。
- 総数・割合の上限は設けない。散在するエラーの多さは警告で示し、大量の削除は Indexer の割合ルールが止める。
- 個別の対象の失敗でも、間に正常な対象(ファイルシステムでは、読めるディレクトリ。先を読めたリンクを含む)を挟まずに 20 件続けば止まる(例: 権限のない兄弟のディレクトリが 20 個以上並ぶ)。その場合は、対象を除外設定で除くか、上限の設定を上げる。上げると、3 つの段階すべての上限が上がる。
- v0.7 の 6.3 の例「20 件はスキップされ、ジョブは `partially_succeeded` になる」は、`succeeded` に改める(4.2)。

## 6.4 への注記(スキップ記録)

列挙中のスキップは、`document_id` を算出できないので、`skip` 記録を書かない(`SkipStage` も足さない)。Admin View の文書の確認の一覧には出ず、ジョブの警告で確認する。

以前の `skip`・`oversize` 記録を持つ文書が、列挙中のスキップで今回列挙されなかったときは、6.4 の (b)「列挙されなかった文書の記録」として消える(導出。`max_pages` の外に出た文書と同じ)。

---

## 7.7 への追記(登録結果の集計)

- `registration` に項目を足さない(採用した案。CA-P-83)。列挙中のスキップは、`enumerated_count`・`skipped_count`・`error_count`・`invalid_id_count` のどれにも入らない。
- 不変条件「`enumerated_count` = 登録 + スキップ + 原本サイズ超過」は変わらない。
- 0 件列挙の警告(CA-P-52)は変えない。スキップだけで 1 件も列挙できずに `Completed` になったときも、これまでどおり判定し、`enumeration_errors_skipped` と両方が残りうる。
- 識別子エラーの「ジョブは `partially_succeeded` にする」は変えない。

---

## 12章 への追記(テスト観点)

| # | 観点 | 期待 |
| --- | --- | --- |
| 45(新規) | 列挙中のスキップの継続(4.5・4.6) | スキップの後の文書が登録され、ジョブは `succeeded`、終了通知は `enumeration_completed`。`enumerated_count` と件数の不変条件が崩れない。`skip` 記録は増えない |
| 46(新規) | 連続の上限(6.3) | 19 件続いて正常な対象を挟めば継続。20 件続けば `failed`(`enumeration_failed`)で、`failure_detail` が 4.8 の形。読み取り中のチャンクは登録されず、終了通知は `failed`、何も削除しない。取得段階の計数と混ざらない(列挙 19 件と取得 19 件で止まらない) |
| 47(新規) | 警告(3.3.1) | `count`・`reasons`(並びと合計)・`examples`(20 件で打ち切り)。0 件なら記録しない。連続の上限による失敗、取り消し、列挙より後の失敗でも残る。3 種類の警告が同時に載るときの順 |
| 48(新規) | 状態(4.2) | 列挙・取得・登録のスキップだけなら `succeeded`。識別子エラーがあれば `partially_succeeded`。両方あっても `partially_succeeded` |
| 49(新規) | 削除(結合テスト) | 列挙できなかった既存の文書は、期限を過ぎ、割合ルールの範囲内なら削除される。超えれば `skipped_by_ratio` で削除されない |
| 50(新規) | 中断 | 列挙中のリトライの待ちでの取り消しは `cancelled`、所有権の喪失は `failed`(`lock_lost`)。連続の計数に入らない |

- v0.7 の #21(識別子エラーで `partially_succeeded`)は変わらない。v0.7・v0.8 の「スキップなどがあれば `partially_succeeded`」は、4.2 のとおり `succeeded` に読み替える。

## 13.2 への追記(確定)

| ID | 内容 | 出典 |
| --- | --- | --- |
| CA-K-27 | 個別の URL・ファイル・サブディレクトリの失敗は、対象をスキップしてクロールを続ける。スキップがあっても、列挙が通常の終端に達すれば `succeeded` とし、エラーの件数・分類をジョブ記録と Admin View で分かるようにする。列挙できなかった既存の文書は、既存の規則(TTL・割合ルールなど)で削除されてよく、エラーを理由に削除を抑止する仕組みを足さない。Indexer の削除判断は変えない。起点の失敗、システム全体の障害、契約違反、取り消し、所有権の喪失は、これまでどおり異常終了または中断する | 0000 の「確定方針」 |

CA-K-23 は、「尽きたら列挙の `Failed`」の部分が、起点以外について CA-K-27 で改まる。

## 13.3 への追記(採用した案)

| ID | 内容 | 本書 | 代わりの案 |
| --- | --- | --- | --- |
| CA-P-82 | 列挙段階にも連続の上限を設ける。既存の `CONSECUTIVE_SKIP_LIMIT` を共用し、取得・登録とは別に数え、達したら `enumeration_failed` にする | 4.5、4.8、6.3 | 列挙専用の環境変数を足す(必要になってから足す)。総数や割合の上限を足す(割合ルールと役割が重なり、適切な値を決める根拠もない) |
| CA-P-83 | 件数・分類・例を、警告 `enumeration_errors_skipped` に載せる。`registration` は変えない | 3.3.1、7.7 | `registration` に項目を足す(Admin API・OpenAPI・型の生成まで変更が広がり、文書の件数と取り違えやすい) |
| CA-P-84 | 登録段階のスキップも `succeeded` とし、`partially_succeeded` は識別子エラーがあるときだけにする(CA-P-10 の条件を改める) | 4.2 | 列挙・取得のスキップだけを `succeeded` にし、登録段階のスキップは `partially_succeeded` のままにする。同じ `skipped_count` が段階によって状態を変え、説明しにくい |
| CA-P-85 | 失敗・取り消しで終わったジョブにも警告を残す。途中では保存しない | 3.3.1、4.5 | チャンクごとに保存する。再起動で失われる場合が減るが、書き込みが増える。ログでも確認できるので見合わない |
