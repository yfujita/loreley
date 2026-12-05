# 0012 設計書の改訂と設定コメントの訂正(フェーズ 7・8)

- 日付: 2026-12-05
- 担当: メインエージェント(設計書は document-writer 3 件に分担、コメントの訂正はメインエージェント)
- 起点: main = 5f15695(`git fetch` で main に新しい版がないことを確認)
- 方針: **全 58 項目の値は変えない**(0011 で承認)。根拠(実測・計算と余裕の倍率)の追記、誤った記述の訂正、別 Issue(#70・#71・#72)への対応方針の記載のみ

## 1. 作成した設計書(いずれも新版。旧版は変更なし)

| 文書 | 新版 | 主な内容 |
| --- | --- | --- |
| `system-design/api/api-base-design` | v0.4 | 5.6 に実測の根拠と Crawler 応答 60 秒の結論(結果不明の 504 で受ける。受付の期限は #70)、BAPI-U-6 解消、HO-9 U-10 解消、HO-45 訂正、HO-47・48 一部解消、HO-71 新設(他文書への追従の申し送り) |
| `system-design/api/admin/admin-api` | v0.5 | 9.1 に実測、AAPI-U-5 解消、「最大約 3 分」3 か所の訂正 |
| `system-design/api/admin/admin-api-architecture` | v0.4 | 3.7・3.8・4.1・4.7・5.9・6.1・8.1〜8.4・9・10・12.4 を更新。AAA-U-6・7・10 解消。EP-05 `rerun_of` が `opensearch` 区分を使う旨を 8.1 に追記。猶予 60 秒を確定(240 秒案は不採用。窓の縮小は #70) |
| `system-design/ui-admin/frontend/ui-admin-frontend-architecture` | v0.5 | 3.3・5.3 に根拠、FARC-U-16 解消 |
| `system-design/crawler/crawler-api` | v0.6 | CAPI-U-10 解消(結果不明の 504 で受ける。#70)、猶予 60 秒の維持と窓の理論最悪約 216 秒 |
| `system-design/crawler/crawler-architecture` | v0.6 | 11 章に根拠の表。delete_documents 4,200 秒の根拠を訂正(厳密な最悪 5,760 秒。通常時の余裕で確定)。起動時の回復の見積もりを訂正(T-51)。F9 の運用上の注意と #71。CA-U-1 は一部解消 |
| `system-design/indexer/indexer-architecture` | v0.11 | 15.8 を新設(値と根拠。M-3・M-12)。2.4・12 章の停止の説明。K72 を追加(K39・0021 §2 の方針への例外を明示) |

system-design-v0.9 は、横断的な値の記述がないので改訂しない(indexer 担当の判断。メインも了承)。

## 2. 訂正・コメントの変更(値は変えない)

| ファイル | 変更 |
| --- | --- |
| `apps/crawler/Dockerfile` | start-period 180 のコメントを実測に更新(回復の操作数、停滞時は約 93 秒で失敗)。stop_grace_period の「(別タスク)」を削除(M-1) |
| `apps/indexer/Dockerfile` | HEALTHCHECK のコメントに実測を追記 |
| `apps/indexer/README.md` | HEALTHCHECK の記述に実測と F9 の運用注意。「仮値」の記述を arch 15.8 に合わせた |
| `apps/web/nginx/default.conf` | `proxy_read_timeout` のコメントに EP-05 `rerun_of` の最大約 83 秒を追記 |
| `apps/web/src/admin/api/client.ts` | `READ_TIMEOUT_MS` のコメントを「仮値(FARC-U-16)」から実測の根拠に更新 |
| `deploy/compose/compose.yaml` | 「実機未確認」のコメントを実測に更新。stop_grace_period の根拠に HTTP リクエスト完了待ちと実測 |
| `deploy/compose/README.md` | 起動の所要時間(3 回の実測)、クロール中に Indexer を再起動しない注意(#71)、Crawler の停止の実測、起動時の回復の見え方を更新 |

## 3. 検証(コメント・文書のみの変更なので、対応する範囲)

- `apps/web`: `prettier --check`(client.ts)、`eslint`、`typecheck` 成功。`vitest run src/admin/api` 10 ファイル 475 テスト成功
- `docker compose config -q`: 成功。`nginx -t`(default.conf を nginx:stable-alpine で検査): 成功
- Dockerfile の変更はコメント行のみ(差分の非コメント行なし)
- テストの期待値・設定の既定値は変えていない。**値を変えないため、連動テストの変更はない**(test-reviewer は省略。理由: テストを変更していない)
- CI は PR で全件(ci_changes.py の表で `apps/*`・`deploy/compose/*` の変更により全コンポーネントの UT・IT・E2E が選ばれる)

## 4. サブエージェントの報告で分かった点と対応

- **T-37**: 設計書側(C 6.1・D AAM-P-27)には元から誤りがなく、誤りは棚卸し側の解釈だった。admin-api-architecture v0.4 の改訂履歴に「設計書に誤りはなかった」と書き、「再試行なし」を明示した。AAM-P-27 は改訂しない
- **「最大約 3 分」の残り**: admin-api v0.5 の 3 か所はメインエージェントが訂正した。ui-admin-frontend 側に残っていないことを grep で確認した
- **K72**(indexer-architecture): 0010・0011 のユーザー承認を出典にした(K39・0021 §2 の例外。値の正本は README・config・Dockerfile・compose のまま)
- **M-2**(EP-13 の web 判定が設計書で不一致)は #39 の範囲として、api-base-design HO-71 に申し送った
- **crawler-module-structure CM-U-6**・`apps/crawler/README.md` 4 章の「仮値」: 時間・回数の値が確定したため追従が必要。crawler-architecture v0.6 の 13.7 に依頼として書いた(今回は文書を改訂しない。未対応事項)
- ui-admin-frontend 12.7 の S-N2 行(「proxy_read_timeout の既定は未測定」)は、3.3・5.3 の確定と読み合わせが必要(内容は矛盾しない)。未訂正
- 旧版を参照する他文書・テスト(`indexer-architecture-v0.10` など)の参照更新は、節番号を変えていないので今回しない

## 5. 未対応事項

- レビュー(document-reviewer、code-reviewer)の結果と対応
- 上の CM-U-6・README の「仮値」・S-N2 の追従(次の改訂で)
- PR 作成・CI 確認・task-reviewer
