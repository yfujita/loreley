# フェーズ 4: シェル・検索フォーム・データソースの絞り込み(2026-12-13)

## 変更したファイル(`apps/web/`)

- 追加: `src/search/assets/mascot/`(画像 5 点。複製元と SHA-1 一致)、`src/search/components/{MascotImage,SearchLogo,SearchShell,SearchForm,SourceFilter,SourceMenu,SourceTag}.vue` と部品テスト、`src/search/lib/sourceListState{,.test}.ts`(プランの一覧にない。SEP-03 の状態を表示用にまとめる純粋関数)、`src/search/pages/SearchPage.test.ts`、`tests/support/search/{mount,mockApi}.ts`、`tests/e2e/search/{searchForm,sourceFilter}.spec.ts`
- 変更: `pages/SearchPage.vue`(置き換え)、`app/App.vue`(`--q-title`・`--q-shadow-menu`・白地)、`tests/support/search/runComposable.ts`、`tests/e2e/search/smoke.spec.ts`(モックを追加。未知のクエリは正規化で落ちるので期待値を 1 つ変更)、`README.md`

## フェーズ 5・6 が使う公開の形

| 部品 | props | emits / expose | スロット・testid |
| --- | --- | --- | --- |
| `SearchShell` | `view`、`isMascotShown` | なし | `search`、default(`main` の 720px の列。`h1` はシェルが持つ)。ルートに `data-view` |
| `SearchForm` | `keyword`、`isKeywordTooLong` | `submit(raw)` / `focusKeyword()` | `filters` |
| `SourceFilter` | `selectedIds`、`listState` | `apply(ids)`・`clear`・`retry` / `focusOperation()` | `q1-source-filter`、`q1-source-filter-error` |
| `SourceMenu` | `sources`、`selectedIds`、`isDisabled`、`describedBy?` | `apply(ids)` / `focusButton()` | `q1-source-menu`、`q1-source-option-{id}` |
| `SourceTag` | `sourceId` | なし | 結果の行・プレビューでも使う |
| `MascotImage` | `kind`(`jump`・`face-smile`・`face-pout`・`face-think`・`face-surprised`) | なし | 大きさは置く側の CSS で指定 |

- `SearchPage` は `useSearchDocuments` を呼び出し済み(SEP-01 はすでに飛ぶ)。`clearSources()` は 0 件・414 の状態ブロックでも使う。未入力の案内は `q1-state-idle`
- テスト支援: `mountSearch`、`createSearchTestContext`、`mockSearchApi(page, { sources, documents })`、`apiError`

## 判断

- **`VMenu` は `:close-on-back="false"`**。既定だと Vuetify が `router.beforeEach` に `setTimeout` を入れ、メニューを開いたまま「検索」を押すとキーワードが失われた(E2E で再現して修正)
- **フェーズ 6 への注意**: `VDialog` も同じガードを登録する(閉じていても、マウントされていれば)。`close-on-back` を切るか開くときだけマウントし、UI 6.6 の「戻る」は自前で扱う
- メニューを開いている間に URL の選択が変わったら、下書きを取り直す
- 未入力の案内(UI 5.8)はこのフェーズで入れた(未登録のときは出さない)

## 実機の確認(Playwright の Chromium)

| 項目 | 結果 |
| --- | --- |
| UI 11.3-6(二重のリング) | なし |
| 11.3-7(白地) | dev と本番ビルドで白。画像の四角は見えない。共有テーマは未変更(Admin の画面は起動して見ていない) |
| 11.3-8(作り直し) | `form` は作り直されず、フォーカスも残る(E2E) |
| 11.3-9(中央の 640px) | 1280〜320px と 1145/1144px で未入力と検索後の位置・幅が一致。ロゴと重ならない |
| 11.3-11(キャラクターを消す幅) | ロゴと重なるのは 332px 未満。**339px 以下で隠す**と決めた |
| SFE-U-6 の 1・4 | 本物の部品でも 0004 のとおり |
| banner ランドマーク | `header` が banner。`main` は 1 つ |
| SFE-U-12(画像) | ハッシュ付きで出力。jump 44.45kB、顔 4 点は 15.9〜17.5kB。未入力で読むのは jump だけ |

## モックとの違い

- 小型ボタンの文字はモック 14px、実装は Vuetify の 12px(Admin と同じ)
- ロゴのマークは Admin サイドバーの図形(UI v0.1 4 章のとおり)

## 検証

メインエージェントが再実行: `typecheck`・`lint`・`format:check`・`build` 成功、`npm test` 222 ファイル・3934 件成功(+52)、E2E `search/` 24 件成功。スクリーンショットは scratchpad(コミットしない)。

## ユーザー判断が要る点

1. SEP-03 の「再試行」が成功するとボタンが消えてフォーカスが `body` に落ちる(UI 8 章に規定なし)
2. メニューを開いたままブラウザの「戻る」を押すと、URL は戻りメニューは開いたまま残る。閉じると下書きを反映して新しい履歴を積む(規定なし)

## 次にやること

フェーズ 5(結果の表示・状態・ページング。600px 未満の番号は 0005、UI 仕様 v0.2 への追記を含む)
