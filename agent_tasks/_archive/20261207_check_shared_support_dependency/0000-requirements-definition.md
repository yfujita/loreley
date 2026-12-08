# 20261207_check_shared_support_dependency

GitHub Issue #62「E2E 用 support の shared から admin への依存を機械的に検査する」をもとに作成した。

## 背景・目的

Issue #59 (PR #61) で、`apps/web/tests/support/` を次のように振り分けた。

- `admin/`: Admin View 固有(`@/admin/**` の型・実装や Admin API `/api/admin/v1` に依存するもの)
- `shared/`: アプリケーション固有の実装・型・フィクスチャに依存しない共通基盤(`e2eTest.ts`・`unmockedApi.ts`・`e2eServer.ts`・`browser.ts`・`layout.ts` など)
- 直下: Vitest の setup と依存ルールの検査

`shared/` が `admin/` に依存しない状態は、現状は再編時の grep で確認しただけで、機械的に守られていない。将来、別アプリケーション(検索画面など)を追加するときに共通基盤として使えるよう、依存方向を検査で守りたい。

```text
admin/  ──▶  shared/      (許可)
shared/ ──✗  admin/       (禁止)
```

## 要件

### 現状(As-Is)

`tests/support/shared/` から `admin/` への依存がないことは、再編時に grep で確認しただけで、lint やテストでは検査していない。

### あるべき姿(To-Be)

`shared/` から `admin/` への依存を追加すると、lint またはテストが失敗する。

### 具体的にやること

- `tests/support/shared/` のファイルが、次に依存しないことを検査する。
  - `tests/support/admin/`(相対 import を含む)
  - `@/admin/**`
  - Admin API 固有のパス(`/api/admin/v1`)
- 既存の依存ルールの仕組み(`apps/web/tests/support/dependencyRules.test.ts`・`eslint.config.js`)に合わせて実装する。
- 許容する例外を明確にする。現状は次の2つが `shared/` にあるが、依存ではなく実行環境の設定値・テスト用の例である。
  - `e2eServer.ts` の `E2E_BASE_URL`(`/admin/`。Vite の base 由来)
  - `unmockedApi.test.ts` のサンプル URL
- 検査の内容を `apps/web/README.md` に記載する。

## 対象範囲

- `apps/web/tests/support/`(依存ルールの検査)
- `apps/web/eslint.config.js`
- `apps/web/README.md`

## スコープ外

- 将来追加されるアプリケーション用のディレクトリ・設定の作成
- `shared/` の汎用化(`e2eServer.ts` の base URL の分離など)。別アプリケーションの追加時に行う

## 制約・前提条件

- 既存のテストケースを削除しない。
- プロダクトの機能変更は行わない。
- `shared/` の定義は「アプリケーション固有の実装・型・フィクスチャに依存しない、共通利用を想定したテスト基盤。現時点での実行環境に固有の設定値は許容する」に従う(Issue 作成時の参照先は `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.5.md` 7.1。最新版で該当箇所を確認する。`apps/web/README.md` にも記載あり)。

## 完了条件

- [ ] `shared/` から `admin/` への依存(相対 import・`@/admin/**`・`/api/admin/v1`)を追加すると、lint またはテストが失敗する。
- [ ] 現在の `shared/` は検査を通る(許容する例外が明示されている)。
- [ ] 検査の内容が `apps/web/README.md` に記載されている。

## 成果物

- 依存ルールの検査(テストまたは ESLint 設定)
- `apps/web/README.md` の更新

## 補足・参考情報

- GitHub Issue #62
- #59 / PR #61(再編。申し送りとして記録)
- #56(CI の導入。検査を CI で実行することを想定)
