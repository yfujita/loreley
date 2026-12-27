# Admin API 仕様書 v0.8(v0.7 への追補: 列挙中のスキップの警告と、ジョブの状態の意味)

- 版: v0.8
- 更新日: 2026-12-27(v0.7 は 2026-12-18)
- 前版: [admin-api-v0.7.md](./admin-api-v0.7.md)(変更していない)
- 本書の形: **追補**。Admin API の仕様は **v0.7 と本書を組で読む**。食い違うところは本書を正とする。本書にない節は v0.7 のまま。見出しの番号は v0.7 の節番号を指す。
- 出典: タスク `20261227_crawler_skip_errors`(GitHub Issue #158)の要件定義 `agent_tasks/20261227_crawler_skip_errors/0000-requirements-definition.md` と、作業プラン `0001-work-plan.md` の D7・D8。Crawler 側は `../../crawler/crawler-architecture-v0.9.md`(以下「Crawler v0.9」)。
- v0.8 の改訂の要点: Crawler の変更に合わせて、`warnings` の例と `status` の意味の説明を足す。
- **変えないもの**: エンドポイント・パス・DTO の項目と型・`status` の値の一覧・エラー code・OpenAPI・Admin API のコード。`warnings` は、これまでどおり要素をそのまま返す(実装で確認した事実: `apps/api/src/loreley_api/admin/derivation/job_view.py`)。
- 変更した節: 2.11、5.2。新しい AAPI の ID は作っていない。
- 区分: エラーの件数・分類をジョブ記録から分かるようにすることと、個別のスキップがあっても終端に達すれば `succeeded` にすることは**確定**(CA-K-27)。警告のコード名・項目(CA-P-83)と、`partially_succeeded` の条件(CA-P-84)は、プランで採用した案(ユーザーの包括指示による。個別の確認はない)。

---

## 2.11 への注記(`status` の意味)

`status` の値は変えない。`succeeded` と `partially_succeeded` の条件が Crawler v0.9 の 4.2 で変わった。

| 値 | 意味 |
| --- | --- |
| `succeeded` | クロールが終端まで進んだ。取得・登録・列挙のスキップが**あってもこの値になる** |
| `partially_succeeded` | クロールが終端まで進み、識別子が不正で登録できない文書(`registration.invalid_id_count`)が 1 件以上ある |

- スキップの有無は、`registration.skipped_count`(取得・登録)と、`warnings` の `enumeration_errors_skipped`(列挙)で見る。
- 最終クロール完了日時(`last_completed_at`)は、両方の値を「完了」とみなすので、変わらない。

## 5.2 への追記(`warnings` の例)

v0.7 の 5.2 の `warnings` の例に、次を加える。各項目の定義の正本は Crawler v0.9 の 3.3.1。

- `enumeration_errors_skipped`: 列挙できずに飛ばした対象(Web のページ、ファイル、ディレクトリ)があったとき。項目は `count`(件数)、`reasons`(`reason`・`count` の配列)、`examples`(`reason`・`target` の配列。最大 20 件)。
- `count` は `registration` のどの件数にも含まれない。文書の数ではない。
- 失敗・取り消しのジョブにも載ることがある。

```json
{
  "status": "succeeded",
  "warnings": [
    {
      "code": "enumeration_errors_skipped",
      "count": 3,
      "reasons": [{"reason": "access_denied", "count": 2}, {"reason": "unreachable", "count": 1}],
      "examples": [
        {"reason": "access_denied", "target": "docs/private"},
        {"reason": "access_denied", "target": "docs/hr"},
        {"reason": "unreachable", "target": "archive/2019"}
      ]
    }
  ]
}
```

(応答のうち、関係する項目だけを示した。)
