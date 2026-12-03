# 0006 フェーズ 4: Web(Admin View)の実装

作成日: 2026-12-02 / 担当: code-implementer(メインエージェントが検証を再実行)

## 実施内容

承認済みの `docs/v0.x/ui-design/admin/sources-v0.2.md` どおりに、S3・S4 の説明入力欄、S2 の「説明」行、読めない説明の警告を実装した。

## 変更ファイル(`apps/web/` 配下)

実装:
- `src/admin/lib/validation/limits.ts`(`DESCRIPTION_MAX_CHARS = 1000`)、`rules.ts`(`normalizeDescription`・`countDescriptionChars`・`validateDescription`、文言 `descriptionRange/Type/Format`)
- `src/admin/features/sources/form/`: `sourceFormModel.ts`・`rules.ts`・`toRequest.ts`(常に明示送信、trim、空は null)・`fromSettings.ts`(`UnreadableField` に `'description'`。`UNREADABLE_FIELD_LABELS` は説明を除く表)・`fieldMap.ts`・`fieldIds.ts`・`serverErrors.ts`
- `components/SourceForm.vue`(`v-textarea` rows=3・max-rows=10・auto-grow、`maxlength` なし、自前カウンタ「n / 1,000 文字」、ヘルプ、読めないときの注意)、`SourceFormAlerts.vue`(段落分け)、`SourceSettingsCard.vue`(`{{ }}` 補間のみ、`pre-wrap`、`data-testid="s2-description"`)
- `models/settingsView.ts`(「説明」行を種別と取得元のパスの間に。値の種類 `multiline` を追加)

テスト:
- 既存更新: form の各 `*.test.ts`、`models/settingsView.test.ts`、`lib/validation/rules.test.ts`、`pages/SourceCreatePage.test.ts`・`SourceEditPage.test.ts`
- 新規: `components/SourceSettingsCard.test.ts`(改行保持、`<b>`・`<img>`・`<script>` を要素にしない、未設定、読めないとき)
- フィクスチャ: `tests/support/fixtures/sources.ts`(`withDescription()`・`malformedDescription()`)
- E2E: `tests/e2e/sourceForm.spec.ts`・`sources.spec.ts`

## 検証

implementer 報告: すべての品質ゲート exit 0、`npm run test` 184 ファイル・2934 テスト、E2E 715 passed(19.1 分)。
メインエージェントの再実行: `gen:api:check`・`typecheck`・`lint`・`format:check`・`build` 通過、`npm run test` 184 ファイル・2934 テスト通過。E2E は再実行中(結果は 0007 以降または STATUS.md に記録する)。

## 判断・設計上の理由

- カウンタと読めない説明の注意は `FormField` の `#help` スロットに入れ、`FormField` は変更しない。そのため `aria-describedby` の順は既存規約(エラー→ヘルプ内の注意・ヘルプ・カウンタ)で、仕様書 2.7 の「注意→ヘルプ→カウンタ→エラー」とエラーの位置だけ異なる。画面横断の規約を優先した。
- Vuetify の既定(rows=3)では高さが 79px で仕様の 88px(375px 幅では 96px)に足りないため、`.v-field` に `min-height` を指定した。
- JS の `trim()` と Python の `strip()` は U+FEFF などごく一部で異なる。サーバーを正とし、食い違えばサーバーの 400 `range` が欄に出る。

## 未対応事項

- 設計書(UI デザイン仕様・モックの実装メモ)に、`aria-describedby` の順とフィールドの最小高さを反映するか、フェーズ 6 で検討する(implementer の提案)
- 結合テスト(フェーズ 5)、設計書(フェーズ 6)、レビュー
