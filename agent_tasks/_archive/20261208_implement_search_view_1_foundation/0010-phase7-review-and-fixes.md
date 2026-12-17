# 0010 フェーズ 7: コード・テストのレビューと指摘への対応

- 日付: 2026-12-12
- 担当: `code-reviewer`・`test-reviewer`(レビュー)、`code-implementer`(対応)、メインエージェント(判断・検証の再実行・記録)
- プラン: `0002-work-plan.md` のフェーズ 7
- 比較基準: `fa86322f9827754e859b6e690cd4ba281a91c3e1` から `87fdc15`(レビュー対象のコミット)

## レビュー結果

### code-reviewer: 指摘なし(Suggestion 2・Nitpick 1)

要件・SFE と実装が一致し、Admin の振る舞いが変わる箇所は見つからない(`shared/api` への移動の等価性、45 秒・90 秒、`toApiError` の判定順、`StateBlock` のスロットなしの DOM、`vite.config.ts` の共通化、ESLint のゾーン、`search/api/client.ts`、Playwright の設定、Dockerfile の変更が `COPY` とコメントだけ)。

| 指摘 | 内容 | 対応 |
| --- | --- | --- |
| Suggestion | `src/admin|search` の中に置いたテストには SR-1 が効かない(tests の規則に相手のアプリの禁止がない) | **対応した**(下の項目 2)。SFE 13.2 の SR-1「admin/ と search/ は互いに import しない」に沿った追加 |
| Suggestion | response interceptor(`validateSuccessResponse`)が Admin と Search で同じ形に 2 つある | **対応しない**。SFE 12.1 の移す表にこの関数は入っておらず設計どおり。共通化は設計の変更になるため、必要ならタスク 2 以降で設計として扱う |
| Nitpick | `apps/web/.dockerignore` の冒頭コメントが、Dockerfile の `COPY` に足した `vite.search.config.ts`・`vite.shared.ts` と合わない | **タスク 4 に申し送る**(Q1 で `.dockerignore` はタスク 4。`dist-search/` の追加と一緒に直す) |

### test-reviewer: 要対応(Important 2・Suggestion 4・Nitpick 2。Critical なし)

移したテストは件数・内容とも等価(`toApiError.test.ts` → `normalizeFetchError.test.ts` が 24 → 24、`client.test.ts` → `fetchWithTimeout.test.ts` が 3 → 3。差は関数名と末尾カンマだけ)。変異確認は約 50 件で、検出できなかったのは 4 件(設定を固定するテストがない 3 件と、等価な変異 1 件)。SR 規則ごとの拒否・許可のテストはそろっている。

| 指摘 | 内容 | 対応 |
| --- | --- | --- |
| Important I-1 | テストの規則に SR-2(Search 版の R2)がなく、テストが `@/search/api/generated/**` を直接 import しても無警告 | **対応した**(項目 1) |
| Important I-2 | SEP-02 の `document_id` のエンコードを検証するテストがない(設計が検証を省く根拠が生成 SDK の `encodeURIComponent` であるため) | **対応した**(項目 3) |
| Suggestion S-1 | `setup.ts` の `configureSearchApiClient()` を消す変異が検出されない | **対応した**(項目 4) |
| Suggestion S-2 | `statusMaps` の `document` を固定するテストがない | **対応した**(項目 5) |
| Suggestion S-3 | `client.test.ts` の応答フィクスチャが生成型に結び付いていない | **対応した**(項目 6。`satisfies`) |
| Suggestion S-4 | 共通関数のテストの置き場(`fetchWithTimeout.test.ts` が Admin の `fetchStub` に依存、受信停止のタイムアウトなどのテストが Admin 側だけ) | **タスク 2 以降へ**(このタスクでは不要。`fetchStub` を `tests/support/shared` に移す際に検討) |
| Nitpick N-1 | `search/main.ts` の `sharedTheme` の許可が SR-5(`global.css` だけ)より広い(Admin の `main.ts` と同じ粒度) | 許容(設計との差として記録) |
| Nitpick N-2 | 検出できなかった変異のうち等価なもの(`router.ts` の `query: to.query`、205 の明示チェック) | テストの欠陥ではない。対応なし |

**実装者が見送った提案 (1)〜(7) の要否**(test-reviewer の判断):

| # | 提案 | 判断 |
| --- | --- | --- |
| 1 | `search/main.ts` の起動順序のテスト | タスク 2 に回す(`setupQuery` を足すときに `main.test.ts` を足し、`configureSearchApiClient` が最初に呼ばれることを確認する) |
| 2 | `setupVuetify.test.ts` | タスク 2 に回す(任意。Admin の 3 件の写しで済む) |
| 3 | 公開口 `@/search/api` の export を固定するテスト | **今入れる**(項目 7) |
| 4 | Search の応答の形の表と `openapi/search-v1.json` の契約テスト | タスク 2 に回す(冒頭で共通ヘルパーを `tests/support/shared` に出して足す。それまでは `satisfies` が弱い代替) |
| 5 | `shared/api/responseShape.ts` の `shared` 側の専用テスト | 不要(Admin と Search のテストが直接検査し、変異で検出される) |
| 6 | `statusMaps` の `document` を固定するテスト | **今入れる**(項目 5) |
| 7 | E2E スモークの replace(`goBack`)の変異確認 | 不要(vue-router の挙動を見るテストで、push にする変異は作れない) |

E2E のスモーク 2 件と `globalSetup` は壊れにくい作りと評価された(`Promise.all` で未処理の拒否にならない、固定の待機時間がない)。

## 対応した内容(`code-implementer`)

1. **[I-1] テストにも SR-2**: `eslint.config.js` の `buildTestRules` に Search 版を足した(`@/search/api/**` の group、相対パスの regex `(?:^|/)search/api/.`、動的 import の selector。F の R2 と同じ 3 本立て)。`search/api` 内のテストの `./generated` は許可される。`tests/support/setup.ts` は Search の `client.gen` を相対パスで import するため、Admin と同様に `eslint-disable-next-line no-restricted-imports` を付け、コメントを「SR-2 の例外」に直した。`dependencyRules.test.ts` に拒否 6 件・許可 3 件(`src/search/queries/x.test.ts`・`tests/support/search/x.ts`・`tests/e2e/search/x.ts` からの import など)
2. **[code-reviewer Suggestion] ソース内のテストに SR-1**: `buildAppSourceTestRules(ownApp, otherApp)` と新ゾーン `tests-src-admin`(`src/admin/**/*.test.ts`)・`tests-src-search`(`src/search/**/*.test.ts`)を足し、`loreley/zone/tests` の `ignores` にも両方を追加(flat config では同じ規則のブロックが複数あると後のものが前のものを置き換えるため、`tests/support/admin|search` と同じ形の専用ゾーンにした)。既存のテストで lint は壊れなかった。`dependencyRules.test.ts` に SR-1 のサンプル 11 件。`EXPECTED_ZONE` の一部(`src/admin/lib/viewState.test.ts`・`src/admin/api/errors/errorTable.contract.test.ts`・`src/search/lib/keyword.test.ts` など)を `tests` → `tests-src-*` に更新(意図した変更)
3. **[I-2]** `client.test.ts` に「リクエストの URL の組み立て(SEP-01・SEP-02)」。SEP-02 は `document_id: 'a/b?c#d 設計'` で、パスが `/api/search/v1/documents/a%2Fb%3Fc%23d%20%E8%A8%AD%E8%A8%88`、`search`・`hash` が空になることを確認。SEP-01 は `source_ids` の同じキーの繰り返し、`limit`・`offset`・`q` の形を確認(実際の生成 SDK の出力と一致)
4. **[S-1]** `client.test.ts` の先頭の独立した describe で、`configureSearchApiClient()` を呼ぶ前に setup 済みの client の response・error interceptor が 1 件ずつあることを確認。`setup.ts` の呼び出しをコメントアウトする変異で、この 1 件だけが失敗することを確認(元に戻して `git diff` で確認済み)
5. **[S-2]** `statusMaps.test.ts` に、`statusMaps.document` のキーが `extract_failed` だけで `{ tone: 'warning', label: '本文を抽出できませんでした' }` を含むこと、`findStatusEntry('document', 'indexed')` と未知の値が null であること
6. **[S-3]** 応答フィクスチャ 3 つに `satisfies DocumentSearchResponse`・`DocumentContentResponse`・`SearchSourceListResponse`(`@/search/api` から import)
7. **[(3)]** `src/search/api/index.test.ts`(新規)。値の export 5 件(`configureSearchApiClient`・`searchDocumentsOptions`・`fetchDocumentOptions`・`listSearchSourcesOptions`・`isApiError`)を固定し、`client`・SDK 関数・`*QueryKey` が出ていないことを確認。型は `@ts-expect-error` で生成の内部型が出ていないことを確認

## 検証(メインエージェントが再実行)

- `typecheck`・`lint`・`format:check` 成功
- Vitest 196 ファイル・3462 件成功(基準の 195 ファイル・3432 件から +1 ファイル・+30 件)
- E2E は実行していない(ESLint の設定とテストだけの変更)

## 判断

- SR-2 の相対パスの regex は Admin の R2 と同じ限界を持つ(文字列に `search/api/` を含まない相対指定は止まらない)。Admin と同じ水準にそろえた。
- `validateSuccessResponse` の共通化は設計の変更になるので、このタスクでは見送った。

## 申し送り

- **タスク 2 へ**: `main.ts` の起動順序のテスト(`setupQuery` を足すとき。`configureSearchApiClient` が最初に呼ばれること)、`setupVuetify.test.ts`(任意)、Search の応答の形の表と `openapi/search-v1.json` の契約テスト(冒頭で共通ヘルパーを `tests/support/shared` に出す)、共通関数のテストの置き場(S-4)、`validateSuccessResponse` の共通化の要否(設計の変更として)
- **タスク 4 へ**: `.dockerignore` の冒頭コメントを `COPY` の対象(`vite.search.config.ts`・`vite.shared.ts`)に合わせる(`dist-search/` の追加と一緒に)

## 次にやること

- 修正の再レビュー(`test-reviewer` を、修正の差分に絞って)
- フェーズ 8(設計書・規約の追従と文書のレビュー)
