# フェーズ 7: 横断の確認と総合検証(2026-12-13)

## 変更したファイル(`apps/web/`。製品コードは不変)

`tests/e2e/search/layout.spec.ts`(新規。10 件)、`src/search/components/MascotImage.test.ts`(新規)、`SearchResults.test.ts`・`PreviewDialog.test.ts`・`ResultRow.test.ts`(漏れの追加)、`README.md`(古くなった記述の更新)

## テストの対応表

単体・部品は `src/search/`、E2E は `tests/e2e/search/` の相対名。

| 観点 | テスト |
| --- | --- |
| SFE 9.1: 条件の正規化・空白と数え方・ページング・エラーの写像・題名 | `lib/{searchParams,keyword,pagination,errorView,title}.test` |
| SFE 9.1: api(冪等・形の検査・Nginx の HTML・空本文・中断) | `api/client.test`・`responseShapes{,.contract}.test` |
| SFE 9.1: 再試行の全行、key、前のデータを残す範囲、続き、範囲外の補正 | `queries/{queryClient,retry,documents,placeholder,document}.test`・`composables/useOutOfRangeRedirect.test` |
| UI 5.8・5.9・6.5 の各状態、414・400 の回復操作 | `components/{SearchResults,PreviewDialog,PreviewBody,SourceFilter}.test` |
| フォーカスの移動 | `pages/SearchPage{,.results,.preview}.test` |
| メニューの反映は 1 回、URL の push・replace、未入力・長すぎで呼ばない | `components/SourceMenu.test`・`pages/SearchPage.test`・`composables/useSearchConditions.test` |
| SF v0.2 9 章: リンク判定の表 1〜12b | `lib/externalLink.test` |
| SF v0.2 9 章・SFE v0.2 9.1: 行の表示、`data-view` で作り直さない、`submit` しない、見出しに `a` がない、キャラクターと `h1` | `components/{ResultRow,SearchShell,PreviewDialog,MascotImage}.test`・`pages/SearchPage.test` |
| SFE 9.2: 未入力→検索、SEP-03 失敗でも検索 | `searchForm.spec` |
| SFE 9.2: メニューの反映 | `sourceFilter.spec` |
| SFE 9.2: ページ移動・「戻る」・URL 直接指定・0 件・未登録・各エラーと再試行・リンクの属性 | `results.spec` |
| SFE 9.2: プレビュー | `preview.spec` |
| SFE v0.2 9.2 (3)(4)、375・1280px(1024・320px も) | `searchForm.spec`・`layout.spec`・`preview.spec` |

## WebKit・Firefox(確定事項 Q2)

Playwright の WebKit 27.2・Firefox 159.0、本番ビルドを `vite preview`、API はモック、幅 1280・1024・375px。**WebKit は Safari そのものではない。実機の Safari・Firefox、iOS、読み上げは未確認。**

- `:has()` とフォーカスのリング、1 段・2 段の位置と幅、line-clamp、ダイアログ(フォーカス・追記でのスクロール維持・375px の全画面)、キーボードの送信・Esc・Tab の循環(WebKit は Option+Tab)は期待どおり。コンソールのエラーなし。コンテナクエリは使っていない。直した不具合はない
- ブラウザ側の挙動(直さない): WebKit はマウスで「検索」を押すとフォーカスが body に移る。375px の見出しが語の途中で改行される(`auto-phrase` が効かない。UI 7 章の許容範囲)。Firefox はマウス操作の直後のプログラムのフォーカスにリングを出さない

## ユーザー判断が要る点

WebKit の素の Tab(macOS・Safari の既定の設定。ボタンが Tab の順に入らない)では、ダイアログとメニューの外へフォーカスが出る(UI 6.6「外へ出ない」を満たさない。Option+Tab では満たす)。Vuetify のフォーカストラップが DOM 上の先頭と末尾でだけ折り返すため。案 A(推奨): このままにする。案 B: Search のダイアログとメニューに移動先を指定する処理を足す。

## 検証

メインエージェントが再実行: `gen:api:check`・`typecheck`・`lint`・`format:check`・`build` 成功、`npm test` 234 ファイル・4057 件成功(+9)、E2E `search/` 58 件成功(+10)。`7d2fb15` 以降 `src/shared`・`tests/support/shared` に差分がないので、`admin/`・`infrastructure/` は再実行していない(PR の CI で確認する)。

## 次にやること

フェーズ 8(最終レビュー: code-reviewer と web-ui-reviewer → 対応 → test-reviewer)
