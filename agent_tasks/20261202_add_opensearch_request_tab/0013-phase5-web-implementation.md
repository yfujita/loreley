# 0013 フェーズ 5: Web(Admin View)の実装(code-implementer)

実施日: 2026-12-03 / 比較基準 SHA: 6d39d7a。コミットはしていない。

## 1. 実装結果(`apps/web/` 配下の相対パス)

新規:
- `src/admin/queries/mutations/sendOpensearchRequest.ts`(+ test): EP-15 の mutation(`retry: 0`、invalidate なし)
- `src/admin/features/opensearch/opensearchTabs.ts`: タブ ID と `parseOpenSearchTab`
- `src/admin/features/opensearch/models/requestForm.ts`(+ test): パス検証、送信値の組み立て、400 の写像、エラー要約
- `src/admin/features/opensearch/models/responseBody.ts`(+ test): トークン単位の JSON 整形、本文の見せ方
- `src/admin/features/opensearch/models/responseStatus.ts`(+ test): ステータスの区分・ラベル
- `src/admin/features/opensearch/composables/useOpenSearchRequest.ts`
- `src/admin/features/opensearch/components/OpenSearchRequestPanel.vue`、`ResponseStatusTag.vue`
- `src/admin/features/opensearch/pages/OpenSearchRequestTab.test.ts`(65 件)、`tests/e2e/opensearchRequest.spec.ts`(10 件)

変更: `src/admin/api/responseShapes.ts`・`index.ts`・`errors/describeError.ts`(新しい文脈 `sendOpensearchRequest`。「結果不明」を出さない)、`queries/opensearch.ts`(`enabled` 引数)、`components/count-tabs/CountTabs.vue`・`countTabs.ts`(`count` を省略可)、`features/opensearch/opensearchParams.ts`・`composables/useOpenSearchPage.ts`・`pages/OpenSearchPage.vue`、`src/shared/theme/icons.ts`(`mdiSendOutline`)、`eslint.config.js`(`vue/no-v-html: 'error'`)、`tests/support/fixtures/opensearch.ts`、既存テストの更新(opensearchParams・OpenSearchPage・api/index・responseShapes・responseShapes.contract(2xx 件数 16→17)・describeError・CountTabs・queries/opensearch)。`docs/`・`apps/api`・生成物・openapi は未変更。

仕様の実現: `tab` は `request` のときだけ URL に載せ未知の値は replace で除く、タブ切替は push・`q`/`state` の変更は replace・両タブで保持。「最終更新」「更新」はクラスタ状態タブのみ。クラスタ取得は `enabled` ラッチ(`hasShownCluster || isClusterTab`)で `?tab=request` では取得せず往復しても再取得しない。タブの中身は `v-if`、入力・結果・mutation はページの composable に保持。リクエスト送信パネルは UI 仕様の文言・data-testid どおり、`role=status` は 1 要素、`v-html` 不使用、503 の再試行ボタンなし。40-16 の補足文など承認されていない「案のまま」の文言は仕様どおりに実装した。

## 2. 設計(F v0.4 など)との差異・判断

- タブ部品: 素の `VTabs` ではなく既存の `CountTabs` を再利用(`count` を任意にし、無いときは数字ボックスを出さない)。DS 4.14 のキーボードフォーカス自動選択・id・`aria-controls` を維持するため。
- `models/responseStatus.ts` を別ファイルにした(F は `responseBody.ts` に置く想定)。
- 整形ガード(8 MiB)を追加した: 深いネストで整形後が極端に大きくなる本文は整形せず null を返しそのまま表示(20,000 段のネストをテスト。約 760 KB の JSON の整形は 56 ms)。→ 設計にない追加なので、code-reviewer で妥当性を確認する。
- `details` が無い 400、または未知の field だけの 400 は要約だけに出す(E 6.8 の例外)。要約リンクはパス入力欄に飛ばす。`invalid_response`(Nginx の HTML など)は診断を出さず通常のエラーブロック(E 6.8)。
- `content_type` を `responseShapes` に含めた(E の FARC-U-28 は「省略してよい」。OpenAPI 側に存在するため)。
- `vue/no-v-html`: `flat/recommended` では warn だったため `base-rules` で error に上げた。

## 3. 実機確認(FARC-U-27・FARC-U-29)

- FARC-U-27(1): `staleTime` 0 では、取得済みのあと `enabled` を false→true に戻すと再取得される → ラッチ(`clusterEnabled`)が必要で実装済み。往復しても再取得しないことをテスト(page と queries)で確認。
- FARC-U-27(2): mutation は再実行を始めると前回の成功の `data` が `undefined` になる → 成功した応答は自前の ref に保持。テストあり。
- FARC-U-29: VSelect のラベルと初期値(`for` と id が対応、初期値は GET で読める。jsdom)/ VTextarea は HEAD で disabled・値は保持・`aria-describedby` がヘルプ文に結ばれる / VTabs は 1 パネル構成で `aria-controls` が単一の tabpanel を指し、矢印キー移動と同時選択を E2E で確認 / 実ブラウザでは `input[role=combobox]` が `.v-field__input` に覆われ Playwright の `getByRole('combobox').click()` が失敗する(pointer events を奪われる)ため、見えている `.v-field` を押す(利用者の操作には問題なし)/ `tabindex=0` の本文領域は Tab キー到達時に既定のフォーカスリングが出る(マウス直後にスクリプトの `focus()` では `:focus-visible` が成立せずリングなし。ブラウザの標準挙動。独自 CSS は足していない)/ jsdom では 2 回目以降のタブ切替が Vuetify のタブ群の選択で最大約 50ms 遅れる(テストは `vi.waitFor` ヘルパー `openTab` で待つ)/ NDJSON は本文を文字列のまま送るので整形の対象外。

## 4. 検証結果

実装者の報告: `gen:api:check`・`typecheck`・`lint`・`format:check`・`build`・`test`(189 ファイル 3111 件)・`test:e2e`(725 件、20.6 分、ポート 15173)がすべて成功。

メインエージェントが再実行して確認(2026-12-03):
- `npm run gen:api:check`・`typecheck`・`lint`・`format:check`・`build` → すべて exit 0
- `npm run test` → exit 0、Test Files 189 passed(189)、Tests 3111 passed(3111)
- `npx playwright test opensearch` → 61 passed(OpenSearch 関連の E2E。新規 10 件と既存を含む)。全 725 件の E2E は実装者の結果を採用(再実行は web-ui-reviewer 後・最終確認時に実施)
- `ps`・`lsof -i :15173` に vite・playwright の残りなし

## 5. 未対応事項・次のアクション

- 設計書 F の名前の差異(`responseStatus.ts`、`CountTabs` の再利用、整形ガード 8 MiB)の追従はフェーズ 7。
- マウス操作後の `focus()` でフォーカスリングを出したい場合は `:focus-visible` に頼らない独自スタイルが必要だが、仕様にないため入れていない(web-ui-reviewer で評価)。
- 次: フェーズ 6(結合テストと実機確認)。並行して Web の code-reviewer。test-reviewer(Web)は、実物の `web` の Docker ビルドを妨げないよう(ソースの一時変更をするため)フェーズ 6 の後に実施。web-ui-reviewer はテスト環境を起動してから。
