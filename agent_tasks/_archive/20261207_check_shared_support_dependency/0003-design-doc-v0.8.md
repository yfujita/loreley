# 0003 プランの承認と設計書 v0.8 の起草・レビュー(フェーズ 1・2)

## プランの承認

- 作業プラン 0002 は、2026-12-07 にユーザーが承認した(「プランを承認する」)。

## 実施した作業

- フェーズ 1: system-designer が `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.8.md` を v0.7 からの差分改訂として新規作成した(v0.7 は変更していない)。
- フェーズ 2: document-reviewer が 3 回レビューした(初回 → 反映後の再レビュー → 解消確認)。最終結果は「指摘なし」。
  - 初回: Critical 0・Important 1(型の位置の `import()` が検査をすり抜ける)・Suggestion 4・Nitpick 2
  - 再レビュー: Important 1(新しく書いた (f) の判定式の例が typescript-eslint 8.74.0 で効かない)・Suggestion 1(0003 の出典)・Nitpick 1(帰属の書き分け)
  - 解消確認: 指摘なし。(d)・(f) の判定式は、document-reviewer が scratchpad から `ESLint#lintText` で効くことを確かめた

## ユーザー回答(2026-12-08)

- 案1: 新しい規則に R 番号を付けず、6 章の注記「`tests/support/shared/` の依存の制限」にする。
- 案2: ゾーン名 `tests-support-shared`(ブロック `loreley/zone/tests-support-shared`、印 `loreley-zone:tests-support-shared`、メッセージ接頭辞 `依存ルール(tests/support/shared):`)。
- 案3: 相対 import は「`./`・`../` で始まり、`admin` という区切りを含む指定」で判定する(`tests/e2e/admin/` への import も止まる)。
- 案4: 検査の限界を受け入れる(動的 `import()` は文字列リテラルのときだけ検査、コメント・`.ts` 以外は対象外)。
- 案5: `EXPECTED_ZONE` の代表パスに `tests/support/shared/e2eTest.ts` と `tests/support/shared/unmockedApi.test.ts` を使う。
- 型の位置の `import()`(`TSImportType`。`typeof import(...)` を含む)は検査で止める((f) として追加)。
- shared で `@/admin/api/x` を import したときの R2 との二重報告は許容する。R2 はそのまま引き継ぎ、新規則のメッセージに「shared では公開口 `@/admin/api` の型も使えない」と書く。

## メインエージェントの判断(レビュー指摘への対応)

- `import.meta.glob('../admin/*')` は止めず、「検査の限界」に書く(要件にない経路で、止めるには別の検査が要るため)。
- (a)(b) のメッセージ文言は「admin という名前のディレクトリへの相対 import」(案3 の範囲に合わせる)。
- 回帰テストの引き継ぎの行は `@/admin/api/**`(R2)・`@hey-api/*`・`fetch`・`XMLHttpRequest`(R3)とし、ruleId だけでなく R 番号を含むメッセージで判定する。(f) の違反行も `依存ルール(tests/support/shared)` を含むメッセージで判定する。
- `EXPECTED_ZONE` に `tests/support/setup.ts` → `tests` の行も足す(直下が新ゾーンに入らないことの確認)。
- (d)・(f) の判定式の例を設計書に載せる。(f) は `TSImportType[source.value=/^(?:@\/admin(?:\/|$)|\.{1,2}\/(?:.*\/)?admin(?:\/|$))/]`(typescript-eslint 8.74 では `TSImportType.source` が `Literal`)。
- E(architecture v0.6:176)・A(api-base-design v0.9:96)の F の版参照(v0.7)は本タスクでは変えない(版番号が最大のものが最新という規約で読む)。

## 変更したファイル

- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.8.md`(新規)
  - 冒頭・改訂履歴(v0.7 からの変更点)、2.1・2.4、6 章冒頭の適用範囲、6 章の新しい注記、7.1、8.3 FMOD-P-18・19

## 未対応事項・次にやること

- フェーズ 3(code-implementer)で実装する。依頼に次を含める。
  - `eslint.config.js:3`、`apps/web/README.md` の 137 行・175 行の設計書の版参照を v0.8 に直す
  - (f) の `TSImportType` のセレクタが実際に報告することを回帰テストで確かめる
- 実装の比較基準のコミット SHA は 0004 に記録する。
