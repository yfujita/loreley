# 0011 タスクレビューと完了

作成日: 2026-12-02

## task-reviewer の結果

軽微な修正で完了可。Critical なし。要件(0000 の完了条件・0001 の確定要件)は実装・設計書・検証のすべてで満たされていると判定された。指摘は次の 2 件の Important(記録の欠落)と Suggestion。

## 指摘への対応

### Important 1: document-reviewer の Important 修正後の再レビュー記録がない → 対応済み

document-reviewer(同一エージェントを再開)に修正箇所の再確認を依頼した。結果: **Important 3 件・Suggestion はすべて解消。修正による新たな食い違いはなし**。確認した対象は、モック v0.2、`sources-v0.2.md`、`crawler-architecture-v0.5.md`(確認した事実と導出の書き分け。根拠は 0008 の再実行 17 passed)、`apps/crawler/README.md` の件数、crawler-api v0.5・module-structure v0.6 の改訂記録、admin-api v0.2 983 行目、frontend-architecture v0.3 85 行目、UC-20 の出典、SD v0.9 §5.1、`admin-view-v0.1.md` の #39 更新、`apps/api/README.md:35`。新規の指摘は Suggestion 1 件(`admin-view-v0.1.md` 10.1 の見出しに #39 を入れる)と Nitpick 1 件のみ。

- Suggestion(10.1 の見出し): **対応済み**。見出しに「#39 もゲート C 後のユーザー回答による追加で、承認済み」を一文追加した
- Nitpick(`sources-v0.2.md` §5 U-3 の `design-system-v0.2`): **対応しない**。DS を昇格する場合の改版先を指す書き方で、実在する版の参照ではない。今回の変更とは無関係

### Important 2: 再検証の結果が作業記録に残っていない → ここに記録する

- **E2E の再実行**(メインエージェント、2026-12-02): `apps/web` で `npm run test:e2e`、**715 passed(20.3 分)**、終了コード 0。ログに `✘` が 1 行あるが、`smoke.spec.ts` の「未モック検出が失敗にする」ことを確かめる意図的なテストで、結果は passed。実行後に vite・playwright のプロセスは残っていない。0006 の「再実行中」の続き
- **test-reviewer の再確認**(0009 の続き): Important(API の 1,000 文字ちょうどの受理テスト)と Suggestion 1(クロール層の 2 件)は解消。Suggestion 2〜4・Nitpick の見送りにも異論なし。再確認で読んだテストは `apps/api/tests/admin/services/test_source_commands.py:93-103` と `apps/crawler/tests/crawl/test_start.py:219-246`。Nitpick: 型違いのテスト名 `..._naming_only_the_field` は、他の欠落項目も `failure_detail` に出るため実際の検証より強く読める(実害なし。対応しない)
- 上記修正後のメインエージェントの再検証(0009 記載): `apps/api` の該当テスト 29 passed・`ruff check` 通過、`apps/crawler` 3390 passed・3 skipped・`ruff check`・`ruff format --check` 通過

### Suggestion: `admin-view-v0.1.md` を同一版内で更新した理由

プランは対象外としていたが、document-reviewer が「`#39` が索引に定義されておらず、索引から説明の仕様に辿れない」ことを理由に今回対応を判断した。同文書は #33(2026-12-01)・#38 などでも新版を作らず「同一 v0.1 内の更新」としてきた既存の慣行で、今回もそれに従った。更新箇所は更新記録・10.1 の別表・4.1 の S2〜S4・5 章の AF-1・AF-2・見出しの一文のみ(S1 は変更なし)。ユーザー承認は個別には取っていない(決定内容は変えず、承認済みの #39 を索引に反映しただけの追従のため)

### Suggestion: `sources-v0.2.md` の履歴的な一文

「冒頭の承認待ちの表記は修正済み」を削除した

## 完了時点の検証結果(まとめ)

| 項目 | 結果 | 確認者 |
| --- | --- | --- |
| Crawler 単体 | 3390 passed・3 skipped(ruff・format 通過) | メインエージェント再実行 |
| Admin API 単体 | 3503 passed(ruff・format 通過) | メインエージェント再実行 |
| Web(gen:api:check・typecheck・lint・format:check・build・test) | 通過、単体 184 ファイル 2934 passed | メインエージェント再実行 |
| Web E2E | 715 passed(20.3 分) | メインエージェント再実行 |
| Crawler 結合 | 17 passed(40.24s) | メインエージェント再実行 |
| Admin API 結合 | 26 passed(580.41s) | メインエージェント再実行 |
| UI(S2・S3・S4。実スタック) | Critical 0・Important 0 | web-ui-reviewer(0010) |

## 未対応事項(別タスク候補)

- 孤立サロゲートを Admin API → 実 Crawler で通す結合テスト(test-reviewer の Suggestion。単体で両側を個別確認済み)
- 旧文書(`description` キー無し)を Crawler・EP-02 経路で読む結合テスト(単体で補完)
- JS の `trim()` と Python の `strip()` の差を固定するテスト(差は U+001C〜001F・U+0085・U+FEFF のみ。サーバーの 400 `range` が安全網)
- 削除中の S4 で無効にした入力欄の見た目(Vuetify 既定の薄い表示。仕様は破線の枠。v0.1 の他の無効欄と共通のため、フォーム全体の課題として別タスク)
- `crawler-design-decisions-v0.4.md` の新版(参照先が crawler-architecture v0.4・crawler-api v0.4・module-structure v0.5 のまま)
- 旧版を参照する `apps/web/README.md:105`・`apps/web/eslint.config.js:3`・`apps/api/README.md:104`・`tests/integration/api/*.py` の docstring(節番号は新版でも成り立つ)
- `docs/v0.x/test-results/` の結合テスト実行結果文書の更新(ユーザー判断)
- 実機の MCP Server(`list_sources` の実装)と Search View は、このタスクの範囲外。`list_sources` と `GET /api/sources` の返却項目への `description` 追記は設計書のみ(SD v0.9)
- 変更はすべて未コミット(コミット・PR はユーザーの指示を待つ)
