# 0011 フェーズ 7 の再レビューとフェーズ 8: 設計書・規約の追従と文書のレビュー

- 日付: 2026-12-12
- 担当: `test-reviewer`(再レビュー)、メインエージェント(設計書・README・規約の更新)、`document-reviewer`(文書のレビュー)
- プラン: `0002-work-plan.md` のフェーズ 7(再レビュー)・フェーズ 8

## フェーズ 7 の再レビュー(`test-reviewer`、コミット `a657356`)

総合判定は**指摘なし**(Critical・Important なし)。0010 の Important 2 件、Suggestion 3 件、公開口の export 固定はすべて解消。新ゾーン `tests-src-admin`・`tests-src-search` と `loreley/zone/tests` の `ignores` の変更で、既存のテストの規則(R2・R3)が失われたり、ゾーンが重なったり取りこぼされたりすることはなく、誤検出もない。変異確認は 12 件を検出(未検出の 3 件は、冗長な group・生成コード内部のクエリ値のエンコード・等価な変異)。残った任意の指摘(対応しない):

- Suggestion: クエリ値のエンコード(`q`)の固定テストがない(`q: 'a&b=c#d'` で `new URL(url).search` の生文字列を確認する案)。生成コードの内部の退行なので、このタスクでは見送り
- Nitpick: SR-2 の group が regex と重複(Admin の R2 と同じ構造。対応不要)
- Nitpick: `src/shared/**/*.test.ts` から `@/admin`・`@/search` への import は lint で止まらない(変更前からの挙動)。→ **タスク 2 以降で確認**: R1 をテストにも掛ける設計か。掛けるなら `tests-src-shared` ゾーンを足す

## フェーズ 8: 設計書・規約の追従

### 実施した更新

- `docs/v0.x/system-design/api/api-base-design-v0.9.md`(版は上げず、冒頭の改訂履歴に「同一 v0.9 内の更新(2026-12-12)」の行と、更新日を追加)
  - HO-91: 「実装は未実施」→「2026-12-12 に実施済み」
  - HO-96: 内容の「最初のフェーズ」を「独立した土台のタスク(ユーザー判断。2026-12-08)」に。状態を「対応済み」に(ローカルでの結果であり、PR の CI の確認と PR 番号は PR の作成後に追記すると明記)。ST-8 の確認結果(`ci.yml`・`ci_changes.py` は変更不要)、Dockerfile は `COPY` の追加とコメントだけ、共通の Vite 設定は `vite.shared.ts`、SFE 13.3 の列挙にない実装(`search-app-setup-query`・`tests-src-*`・テストへの SR-1・SR-2)
  - HO-97(配信): ST-2 のうち、ビルド段の `COPY` は HO-96 で済んだこと。残りは配信段の `COPY --from=…`、`.dockerignore`(冒頭コメントの `COPY` の列挙の更新と `dist-search/` の除外)
  - HO-98: 「対応済み」
  - HO-101: 「一部対応」。「確認済み(ローカル)」に (1)(2)(3)(5) のローカルの値と SFE-U-11・13、「未確認」に (3)(5) の CI の実測(PR の CI の後に追記)・(4)・(6)
  - 9.1 の注記(「実装はまだ変わっていない」)に、ST-3〜8 の実施済みと、配信は未実施であることを追記
- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.9.md`(同上)
  - 3.2 の `StateBlock.vue` の行に `illustration` スロット(RF-19)
  - 「実装との関係」: 「未実施」「未作成」「まだ変わっていない」は、(a) `tests/support/search/`(今も未作成)と (b) 配信(HO-97)を除いて実施済みと読むと明記。誤解を招く 2 か所(`shared/api` の移動、6 章の `eslint.config.js`)は「実施済み」に直し、木の `vite.search.config.ts` の行に `vite.shared.ts` を追記
  - 本文の残り約 30 か所の「未実施」「未作成」は書き換えていない(設計時点の記述)
- `apps/api/README.md`: 「Search API の出力は今はコミットしない」→ Admin・Search の JSON をどちらも `apps/web/openapi/` にコミットする(HO-98 の docstring と同じ)
- `apps/web/README.md`: 冒頭に Search View の土台があることを追記。「依存ルール」に SR-1〜10・ゾーン・テストへの規則の段落。「設計書」の参照を最新版(architecture v0.7・module-structure v0.9)に直し、SFE を追加。E2E の範囲の表の Admin の行を `openapi/admin-v1.json` に絞った(Search の行は `openapi/search-v1.json`)
- `.claude/rules/e2e-testing.md`: 抜粋の Admin の行を `openapi/admin-v1.json` に絞った(README と同期)

### `document-reviewer` の結果(Critical なし。Important 6 件・Suggestion 4 件・Nitpick 4 件)

数値・名前・挙動(HO-101 の確認結果)、E2E の範囲・ポート・コマンド(規約と README の 2 つの正本)、配信は未実施という記述、`StateBlock` のスロット、ルート `README.md` の `openapi` の行はいずれも実際と一致。

| 指摘 | 対応 |
| --- | --- |
| Important: `apps/api/README.md` に docstring と逆の記述 | 直した |
| Important: HO-97 が土台で済んだ `COPY` を反映していない | 直した |
| Important: HO-96 の「対応済み」がローカルの結果であること、ST-8 の結果がない | 直した |
| Important: HO-101 の「確認済み」に CI の実測が未了の (3)(5) が混ざる | 「確認済み(ローカル)」と「未確認」に分けた |
| Important: F v0.9 の「未作成・未実施」の断りが、本当に未作成のもの(`tests/support/search/`・配信)と区別されていない | 「実装との関係」に除外 2 点を明記し、誤解を招く 2 か所を直した |
| Important: `apps/web/README.md` の依存ルール・設計書・冒頭が Search に追従していない | 直した |
| Suggestion: Admin の `openapi/` の行が Search の行と食い違う | `openapi/admin-v1.json` に絞った(README・規約) |
| Suggestion: 「全件」の行のローカルの範囲(`admin/ + infrastructure/ + search/`)は現時点で全件と同じ集合 | 範囲は妥当(共通基盤の変更は Search にも効く)。「全件との違い」の 1 文を足すのは、変更前からの既存の問題なので見送り |
| Suggestion: `*InfiniteOptions` が生成されないのは設定の結果 | 直した(HO-101 の表現) |
| Suggestion: 更新日が 2026-12-08 のまま | 直した(A・F) |
| Nitpick: ルート README の更新が履歴にない / Dockerfile は `COPY` とコメント / SFE 13.3 の列挙にないものの表現 / README の古い v0.8 の参照 | 直した |

## 検証

- `apps/web` の `npx prettier --check README.md`: 成功(整形後)
- 設計書・README・規約だけの変更で、コード・テストは変えていない(Vitest・E2E の再実行は不要)

## 次にやること

- フェーズ 9: PR の作成と `ci-result` の確認。CI の実測(HO-101 の (3)(5))を A v0.9 に追記して追加のコミット
- 申し送り(タスク 2): `main.ts` の起動順序テスト(`setupQuery` を足すとき)、`setupVuetify.test.ts`、契約テスト、共通関数のテストの置き場、`validateSuccessResponse` の共通化の要否、`src/shared` のテストへの R1、`tests/support/search/`(F の木で未作成のもの)
- 申し送り(タスク 4): `.dockerignore` の冒頭コメントの更新と `dist-search/` の除外、配信段の `COPY --from=…`(HO-97 に追記済み)
