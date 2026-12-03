# 0007 フェーズ 6: 設計書の更新

作成日: 2026-12-02 / 担当: document-writer 2 名((a) Crawler 系、(b) PD・SD・Admin・UI)/ メインエージェントが成果物の存在と旧版の不変を確認

## 作成した設計書(すべて新規。旧版は変更なし)

(a) Crawler 系(`docs/v0.x/system-design/crawler/`)
- `crawler-architecture-v0.5.md`: 3.1 マッピング表(`description`・`text`・`index: false`)、strict の `loreley-sources` への反映は `extend_mapping`(既存環境は `opensearch-init` を再実行)、3.2 項目表、7.4、12 章 #44、13.3 CA-P-78
- `crawler-api-v0.5.md`: 4.4.1 項目表、4.4.2 例・応答・比較規則(説明を含む完全一致。説明だけ違えば登録は 409・更新は書き込み)、4.4.3 全置換、5.3 CAPI-P-31
- `crawler-module-structure-v0.6.md`: 4.1・4.3 `check_description`、4.5 `settings_snapshot` は 6 項目のまま、7.3 CM-P-39

(b) PD・SD・Admin・UI(`docs/v0.x/` 配下)
- `product-design/product-design-v0.20.md`: 4.1・4.5(`list_sources` が説明を返す)・4.6(Admin View で説明を設定)
- `system-design/system-design-v0.9.md`: §5.3 `list_sources` を「`source_id`、種別、説明、文書数、最終クロールの状態と時刻」に(「名前」は CAPI-U-4 に合わせて削除)、§5.1 `GET /api/sources`、§1.3・§3 の Store 項目。※プランの「§1.4」は実際には §1.3 だった
- `system-design/api/admin/admin-api-v0.2.md`(AAPI-P-43・P-44)、`admin-api-architecture-v0.2.md`(AAA-P-46)
- `system-design/ui-admin/ui-admin-functions-v0.2.md`(UC-20、AF-P-9)
- `system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.3.md`(FARC-P-47)、`ui-admin-frontend-module-structure-v0.3.md`(FMOD-P-36)
- `ui-design/admin/sources-v0.2.md`: 6 章「実装メモ」を追記(`aria-describedby` の順でエラーが先になる点、`.v-field` の `min-height`)。さらにメインエージェントが、冒頭の「ユーザー承認待ち」表記と 0.2 の決定状態を「承認済み(ユーザー回答 2026-12-02)」に直した(0005 の承認を反映する軽微修正。決定内容は不変)

決定の区分: ユーザー回答の部分は「ユーザー回答 2026-12-02」、検証の分担・マッピング・読み方などは「案/実装で決めた内容」とし、確定(`-K-`)には付け替えていない。

## 判断・設計上の理由

- 旧版の改訂記録を残し、ID は既存の採番規則(最大番号 +1)に従った
- 実装コードと 0003・0005・0006 を突き合わせ、食い違いなしと両担当が報告
- `admin-api-module-structure-v0.1.md`・`api-base-design-v0.1.md`・Indexer 文書は、項目の列挙がない/開始通知のスナップショットで説明を含めない決定のため、更新不要と判断された

## 追加候補(今回は変更していない。document-reviewer の判断を踏まえて決める)

- `ui-design/admin-view-v0.1.md` 4 章(AF-1・AF-2)・10.1(通し番号一覧)・S3 入力欄の一覧(`#39` に触れていない)
- `docs/v0.x/system-design/crawler/crawler-design-decisions-v0.4.md`(要約文書。新版の作成は低優先)
- `api-base-design-v0.1.md` 申し送り章への追従申し送り(CLAUDE.md の運用)
- `apps/web/README.md:105`・`apps/web/eslint.config.js:3`(フロントエンド設計 v0.2 を参照)、`apps/api/README.md:35,104` と `tests/integration/api/*.py` の docstring(admin-api・architecture の v0.1 を参照)。節番号は同じで動作に支障はない

## 未対応事項

- フェーズ 5 の結果が出たら、`crawler-architecture-v0.5.md` 3.1 の「実機での確認は未実施」を更新するか判断する(同じ版内の追補にするか v0.6 にするかは既存の運用に合わせる)
- document-reviewer のレビュー(新版 10 本+`sources-v0.2.md`)
