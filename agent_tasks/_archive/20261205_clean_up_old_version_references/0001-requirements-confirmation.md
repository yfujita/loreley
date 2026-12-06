# 0001 要件確認(requirements-clarifier の結果)

作成: 2026-12-06 / 工程: 要件確認。#39 の完了(PR #81〜#85 マージ、Issue クローズ)後に着手。

## 1. 確認した事実(`requirements-clarifier` の報告を、版・行番号は主エージェントも抜き取りで確認)

- 0000 の版指定は古い。crawler の最新版は architecture v0.6・api v0.6・module-structure v0.7(0000 は v0.4/v0.4/v0.5)。indexer-architecture v0.11、indexer-api v0.10。A v0.6・B v0.6・C v0.6・D v0.4・E v0.6・F v0.7・admin-view v0.3・sources v0.3・opensearch v0.3。
- 0000 の行番号もずれている。`apps/web/README.md:105` に版参照はなく、該当は 5 行(admin-view v0.1)・137 行(F v0.2)・175 行(E・F v0.2)。`apps/api/README.md` は 104 行のほか 3・5・35 行も旧版。`eslint.config.js:3` は F v0.2 の 6 章(v0.7 でも R1〜R17 のまま)。
- 0000 にない同種の旧版参照が多い: README 6 本、`apps/indexer` の本番コードの docstring 4 本とテスト 1 か所、結合テスト(IT)の docstring(api 8 ファイル・crawler 6・indexer 6)、Web のコメント約 12 か所(sources v0.2・opensearch v0.2)。履歴・出典・当時の記録・データの出所は直さない対象として分けた。
- 「節番号は新版でも成り立つ」は全件には当てはまらない(例: `tests/integration/indexer/test_01_startup.py:10` の「indexer-architecture 9.8 起動時の整理」は v0.10 でも 9.8 が別の節。元から古い記述。範囲外として作業記録に挙げる)。
- test-results: `crawler-integration.md` の記録は 14 passed(0000 の「13→17」は「14→17」)。#11 の 3 件の追加と実行(2026-12-02、17 passed)が未記録。`admin-api-integration.md` は 41 passed で今の件数と合うが、#11 の実行(26 passed)の記録が抜けている。`indexer-integration.md` はずれなし。文書は「実際に実行した結果だけを書き、再実行は上書きせず追記する」性格。
- decisions の新版は「各設計書の区分を写す」文書。参照先だけ替えると、CAPI-U-10 の解消などの区分が参照先と食い違う。
- CI: docs だけなら CI のジョブは動かない。`eslint.config.js`・`apps/indexer/**` を変えると E2E や IT が動く(ローカルでは lint・format・単体テスト・`pytest --collect-only` を行い、IT・E2E は CI に任せる)。
- #54 は完了済み(0000 の「#54 と合わせて対応してよい」は判断不要)。#39 の A-16(E・F・admin-view の関連文書の版参照と、DS・dashboard の未来形)はユーザー決定で「次の改訂で追従」のため、#48 の範囲外。

## 2. ユーザーへの質問(推奨案つき)

- Q1 decisions v0.5 の直す範囲: (1)参照先と区分の写しを追従(推奨)/(2)参照先の版だけ/(3)新版を作らず冒頭に注記
- Q2 0000 にない同種の参照: (1)docs の外の同種の参照をすべて直す(推奨)/(2)0000 の箇所だけ/(3)docs 内の相互参照も直す(A-16 の決定を覆す)
- Q3 test-results: (1)#11 の実行を記録から追記(推奨)/(2)今の main で IT を再実行して追記/(3)更新しない

## 3. 前提として置く事項

版の書き方は今のまま(ファイル名と版を明記)。履歴・出典・当時の記録は直さない。合わない節番号は直さず作業記録に挙げる。`setup.ts`・`playwright.config.ts:5` のコメントは版ではなく記述の古さなので範囲外(持ち越しのまま)。新版は旧版をコピーして作り、旧版は変えない。ドキュメントは document-reviewer、コード側は code-reviewer。

## 4. ユーザーの回答(2026-12-06。すべて推奨案)

- Q1: **参照先と区分の写しを追従する**。crawler-design-decisions v0.5 を作り、参照を arch v0.6・api v0.6・module v0.7・indexer-arch v0.11 などに替え、各新版の改訂履歴にある区分の変化も写す。新しい決定はしない。
- Q2: **docs の外の同種の旧版参照をすべて直す**。README 6 本・コードの docstring・IT の docstring・Web のコメント。履歴・出典・当時の記録・データの出所は直さない。docs 内の相互参照は #39 の A-16 のとおり次の改訂で追従する(範囲外)。
- Q3: **test-results は #11 の実行を記録から追記する**。再実行しない。出典は #11 の作業記録(0008・0011)。
