# 0014 PR #114 への外部レビューへの対応

- 日付: 2026-12-12
- 担当: `code-implementer`(実装)、メインエージェント(確認・検証の再実行・記録)

## 外部レビューの内容

ユーザーが貼り付けた PR #114 のレビュー(総合 92/100。Critical 0・Important 2・Suggestion 3。CI 成功を確認した上で、Important の 2 件を対応してからのマージを推奨)。各指摘を手元で再現して確かめた。

## 指摘の確認と対応

| 指摘 | 確認 | 対応 |
| --- | --- | --- |
| Important I-1: `tests/support/shared/` が Search に依存できる(Admin だけ禁止している) | **再現した**: `@/search/api` の型 import・`../search/fixtures`・`'/api/search/v1/…'` が lint を通った | **対応した**。`buildTestsSupportSharedRules` を Admin と Search で対称にした(静的・型だけ・再 export・相対・動的 `import()`・型位置の `import()`・`/api/search/v1` の Literal とテンプレート)。Admin のメッセージは不変。`e2eServer.ts` の `/search/` を含む URL は誤検出されない |
| Important I-2: テストの SR-2(と Admin の R2)が `../api/generated/…` の相対パスで回避できる | **再現した**: `src/search/queries/*.test.ts` から `../api/generated/client.gen` の静的 import と `import('../api/generated/sdk.gen')` が無警告 | **対応した**。`src/admin|search` のテスト(ゾーン `tests-src-admin`・`tests-src-search`)に、公開口(`../api`・`../api/index`)以外の `api/` への相対 import の禁止を足した(静的・動的。esquery の正規表現でも先読み `(?!…)` が使えた)。`src/shared`・`tests/` のテストには広げていない(`shared/api` などの無関係な `api/` を誤検出するため) |
| Suggestion S-1: `src/shared/api/fetchWithTimeout.test.ts` が Admin のテスト補助(`fetchStub`)に依存。`src/shared` のテストにも R1 を | **同意するが、今回は対応しない**。指摘より範囲が広い: `src/shared/ui` のテスト 8 件(`mountInLayout`)も `tests/support/admin/mount` に依存しており、R1 を掛けるにはこれらの補助を `tests/support/shared/` へ移す必要がある(Admin のテストの広い範囲に影響) | タスク 2 への申し送り(0013 のとおり)。範囲の根拠をここに残す |
| Suggestion S-2: `search/api` の応答検証は画面実装に合わせて補強(`digest` の要素の型など) | SFE v0.1 5.3 の検査範囲どおりで、今回の不具合ではない | タスク 2 で、描画が前提とする項目・型を確認して必要な分だけ足す(申し送りに追加) |
| Suggestion S-3: `validateSuccessResponse` の共通化は不要 | 同意(設計変更になるため見送りとした判断と一致) | 申し送りの優先度を下げる(今後、両方に同じ修正を繰り返すようになったら検討) |

レビューの「ユーザー判断が必要な事項」への推奨(SR-8 の vue-router は現状維持、204・205 の `invalid_response` は承認、設計書の更新範囲の拡大は承認、タスク 2・4 の要件定義への反映は実施推奨、ローカルの Node も 24 に揃える)は、現状の実装・記録と一致する。承認はユーザーが行うもので、タスク 2・4 の要件定義の更新はユーザーが行う(0013)。ローカルの Node(v25.2.1)は環境の問題で、24 に揃える(`apps/web/.nvmrc` は 24.15.0)ことをユーザーにお願いする。

## 変更したファイル(`apps/web/`)

- `eslint.config.js`: `buildTestsSupportSharedRules`(Admin・Search の対称化、`/api/search/v1` の禁止)、`buildAppSourceTestRules`(R2・SR-2 の相対パス版)
- `tests/support/dependencyRules.test.ts`: I-1 の拒否 15 件・許可 5 件、I-2 の拒否・許可のサンプル(Admin・Search 各)
- `src/admin/queries/mutations/sendOpensearchRequest.test.ts`: **既存の R2 違反を解消**。規則を厳密にしたところ、このテストが `../../api/client` から `WRITE_TIMEOUT_MS` を相対パスで import していて(`@/admin/api/client` と書けば既存の R2 で止まるのを回避していた)違反になった。実装者は一時的に Admin だけ許容する例外を入れたが、メインエージェントが、このテストの 1 件(`WRITE_TIMEOUT_MS` が 90 秒であることの確認)を**削除**して例外を外した。同じ検査(`READ_TIMEOUT_MS` 45 秒・`WRITE_TIMEOUT_MS` 90 秒、リテラルで固定)が `src/admin/api/client.test.ts` の「タイムアウトの値」にあり、POST の 90 秒の時間切れも同ファイルが確認しているため、検査の抜けは生じない。サンプル(Admin の `../../api/client` は R2 で拒否)を `dependencyRules.test.ts` に固定した
- `apps/web/README.md`: 依存ルールの段落に、テストの相対パスの回避も止めること・`tests/support/shared/` は Admin にも Search にも依存しないことを追記
- `docs/v0.x/system-design/api/api-base-design-v0.9.md`: HO-96 の「SFE 13.3 の列挙にないものを実装で足した」に、上の 2 つの規則を追記

## 検証(メインエージェントが再実行)

- `typecheck`・`lint`・`format:check` 成功
- Vitest 196 ファイル・3501 件成功(3462 → +39。拒否・許可のサンプル +40、削除したテスト −1)
- 変異確認(`code-implementer`): shared から `search` を外す(15 件失敗)、動的 import の規則を無効化(4 件)、公開口の除外を外す(3 件)、`/api/search/v1` のテンプレート規則を外す(4 件)で、いずれもテストが失敗した
- E2E は実行していない(ESLint の設定とテストだけの変更。Admin のテストを 1 件削除したが Vitest の範囲)

## 申し送り

- タスク 2: `src/shared` のテストへの R1(`mountInLayout`・`fetchStub` を `tests/support/shared/` へ移す必要がある。9 ファイル)、`search/api` の応答検証の補強(S-2)。共通化(S-3)は優先度を下げる
- `shared/api` への相対 import を `src/admin|search` のテストに書くと、R2・SR-2 の新しい規則が誤検出する(`@/shared/api/…` を使う)
