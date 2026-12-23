# 0036 P2-1 Admin View の Web Connector 対応

日付: 2026-12-18
担当: code-implementer(報告をメインエージェントが保存)
コミット: `8107cc8`

## 実施したこと

- 登録・編集の画面に、種別「Web サイト」と 7 項目のフォームを追加した。Crawler の固定文を、行・項目のエラーに対応付けた。編集画面には、起点・範囲を変えたときの注意を出す
- 詳細画面の設定値カードに、web の行を追加した
- 文書の更新日が null のときは「なし」と表示する(キーの欠落と型違いは「読み取れません」のまま)
- 警告 `secret_urls_excluded` を追加し、JOB-P-2 の文言の変更と「設定を確認」のリンクを反映した
- ルート `README.md` と `apps/crawler/README.md` の「Admin View は Web に未対応」の記述を直した
- 種別ごとの違いは `apps/web/src/admin/features/sources/form/connectors/registry.ts` にまとめた。変更は 55 ファイル

## 検証(`apps/web`)

- メインエージェントが再実行: typecheck・lint・format:check・build は成功。`npm run test` は 236 ファイル・4259 件が成功
- 実装担当の実行: `tests/e2e/admin/` と `tests/e2e/infrastructure/` の 729 件が成功。実行の後に、整形、警告アイコンの余白(CSS 2 か所)、`export` の非公開化を直した(この後の E2E は回していない。P2-2 で実行する)
- 固定文は `connectors/web/config.py` と突き合わせ、UI 仕様 2.3.4 との食い違いはなかった

## 実装担当が判断した点(V1 のレビューで確かめる)

1. 「巡回する範囲」の説明の太字は、UI 仕様 2.3.1 の文にした(モックは「(追加ではありません)」で食い違う)
2. 種別の選択は、UI 仕様ではネイティブの `<select>` だが、FS の見た目を変えないために既存の `v-select` のままにした
3. 編集画面の変更の注意は、起点・include・exclude が、並べ替え・前後の空白・空の行を除いて変われば出す
4. 型の違反は、UI 仕様 2.3.4 に従い、web では「想定外の応答です」にした
5. web の保存値に未知の項目があると、編集フォームを出さない(UI 仕様 1.4・2.6)
6. クエリの `;` 区切りのセッション ID を Crawler が「秘密情報」の固定文で返す場合、画面は「認証値」の文になる(画面側では区別できない)
7. robots.txt の状態の文字は、`aria-describedby` に含めた(UI 仕様 2.7)
8. 仕様にない挙動: 登録画面で種別を切り替えると「送信済み」の状態を解き、エラー要約を閉じる
9. 種別の説明文は、編集画面の読み取り専用の欄の下にも出る

## 未対応・次にやること

- P2-2(Admin API のテストと Playwright)
- 追補 v0.5 の「承認待ち」の表記を直す
- `.claude/rules/e2e-testing.md` の Vitest 専用ファイルの列挙に `tests/support/admin/sourceFormValues.ts` がない(`.claude` は変えていない)
