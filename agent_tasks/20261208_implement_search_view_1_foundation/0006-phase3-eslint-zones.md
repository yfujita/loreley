# 0006 フェーズ 3: ST-6 ESLint のゾーンと依存規則のテスト

- 日付: 2026-12-12
- 担当: `code-implementer`(実装)、メインエージェント(検証の再実行・記録)
- プラン: `0002-work-plan.md` のフェーズ 3

## 実施した作業

`eslint.config.js` に Search のゾーンと SR-1〜10 を足し、R1・R3・R13・R15 の文言と対象を直し、`loreley/ignores` に `dist-search/` を足した(SFE v0.1 13 章・SFE-P-19・20)。依存規則のテストに Search の行を足した。`src/search/` に実ファイルは作っていない。

## 変更したファイル(`apps/web/`)

- `eslint.config.js`
  - `MODULES` に `@/search/{api,lib,queries,composables,components,pages,app}`
  - ゾーン: `search-api`・`search-lib`・`search-queries`・`search-composables`・`search-components-vue`(`vuetify: 'any'`)・`search-components-ts`・`search-pages`・`search-app-setup-vuetify`(`'setup'`)・`search-app-setup-query`・`search-app`・`search-main`(`'main'`)、SR-6 用の `tests-support-admin`・`tests-support-search`(既存の `tests` ゾーンの `ignores` から 2 つを外した)
  - SR-1・R1 は相手のアプリ(`@/admin`・`@/search`)を丸ごと禁止。SR-2 は R2 と同じ形。R3 は `fetch` 等を使ってよい場所に `search/api`、API のパスの文字列は `'/api/search/v1'` を `search/api` だけ、`'/api/admin/v1'` は従来どおり。`vue: 'none'`(SR-4)を新設
  - `tests/support/shared` の規則を汎用の関数(`appIsolationRules`・`extendTestRules`)で書き直した(報告のメッセージと判定式は不変)。app 系の 3 ゾーンは `appZones` で Admin と Search の両方を作る
- `tests/support/dependencyRules.test.ts`: R1・R3・R13・R15(Search 分)、SR-1〜10、SFE-U-13、Search の未所属の違反・許可のサンプル。`EXPECTED_ZONE` に Search と SR-6 の行(`tests/support/admin/mount.ts` は `tests` → `tests-support-admin`)。「Search の置き場(SFE 11 章)のゾーン」の describe
- `tests/support/dependencyMatrix.test.ts`: Search のモジュール 8 列とゾーン 13 行。既存の Admin・shared の行で Search のモジュールが禁止になることも検査

## 判断・設計上の理由(設計書の表との違い・解釈)

1. `search-app-setup-query` ゾーンを足した。13.3 の列挙にはないが、SR-3 で `search/app/setupQuery.ts` だけが vue-query を使ってよいため専用のゾーンが要る(13.3 は「名前・書き方は実装で決めてよい」)。
2. `search-components` は `-vue`・`-ts` の 2 ゾーン(Admin の `vuetifyVueOnly` と同じ形)。
3. **SR-8 は vue-router を禁止していないので、`search-components` では vue-router を禁止していない**。SR-8 の理由欄は「F の R7 と同じ」だが、SR-8 の本文(SFE v0.1 534 行)は禁止対象を `queries`・`@/search/api`(値)・`pages`・`app` と明示しており、R7(864 行)の `vue-router` は含まない。設計書の本文が正なので、メインエージェントの判断で今のままとした(ユーザーには確認しない。設計どおりのため)。
4. SR-4 は文言どおり vue を型の import も含めて禁止(Admin の R5 の `import type` の例外は付けない)。
5. `search-pages`・`search-app` の vuetify は禁止(13.3 が許すのは components・setup・main だけ。テンプレートでの部品の利用は自動 import で可能)。
6. `search-main` が import してよいのは SR-5 のとおり `searchApp`・`searchApi`・`sharedTheme`(と `vue`)だけ。
7. SR-1 を丸ごと禁止で実装したので、MODULES にない `@/search/assets` なども Admin・shared から止まる。相対 import での越境は既存の親ディレクトリへの相対 import の禁止で止まる。
8. SR-6 は `tests/support/shared` の規則と同じ範囲(静的・型・再 export・動的 `import()`・型位置の `import()`、相手の名前のディレクトリへの相対 import)。
9. メッセージの規則番号は Admin と Search で兼用(例: `R4・SR-3`)。

## 実機での確認(SFE-U-13)

拒否されない。仮のパス `src/search/components/X.vue` から `@/search/assets/mascot/x.jpg` を import しても依存規則の報告は 0 件(ゾーンは `search-components-vue`)。`@/search/assets` は MODULES にないので Search のゾーンではどの規則にも掛からない。Admin・shared からの import は SR-1・R1 で拒否される(テストあり)。`X` は 1 語なので `vue/multi-word-component-names` に掛かるため、テストは依存規則の報告だけを見る(複数語の `MascotImage.vue` では報告 0 件も確認)。

## 検証(メインエージェントが再実行)

- `typecheck`・`lint`・`format:check` 成功
- Vitest 3369 件成功(3196 → +173。dependencyRules +160、dependencyMatrix +13)
- `code-implementer` の報告: 設定をわざと壊す変異確認 6 通り(Admin 側の SR-1 を外す・search-lib で vue を許す・pages から app を許す・`/api/search/v1` をどこでも許す・SR-6 を外す・search-api の `allowGenerated` を外す)で、いずれもテストが失敗した
- E2E はプランどおり実行していない(ESLint の設定とテストだけの変更)

## 採らなかった提案(設計にないため)

- tests の共通の規則の R2 に相当するものを Search(SR-2)にも掛ける(今は tests から `@/search/api/generated` を直接 import できる)
- `tests/support/shared` に `@/search`・`'/api/search/v1'` の禁止を広げる

いずれも設計書(SFE 13 章)にない規則の追加になるため、本タスクでは実装しない(要件にない機能を追加しない)。必要ならタスク 2 以降で設計の変更として検討する。

## 後のフェーズへの申し送り(フェーズ 8 で検討)

- F v0.9 の 6 章の「現行の `eslint.config.js` はまだ変わっていない」、冒頭の「`tests/support/admin/` には tests の規則だけを適用する」は、SR-6 の実装後は事実と違う。0004 の申し送り(予定の記述を実施済みに直すか)と合わせて判断する。

## 次にやること

- フェーズ 4(ST-3 Search のビルドと入口、`search/api`)
