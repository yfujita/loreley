# F3 設計の確定

## 実施した作業

- レビュー指摘(0006)を `system-designer`・`web-ui-designer` が反映。再レビュー(静的な確認のみ)は Critical・Important なし、前回の指摘はすべて解消
- 軽微な追記2件(guest が管理画面に出ないときの README 項目、#3 の書き直し失敗の扱い)はメインが反映
- ユーザー承認(2026-12-30): D37(guest 文書が壊れたら guest だけ無効。画面の案内なし)と、D34〜D36・D38。区分を承認済みの案に改めた

## 変更したファイル

`docs/v0.x/system-design/auth/auth-design-v0.2.md`、`docs/v0.x/ui-design/auth-views-v0.2.md`(新規)

## 次にやること

F4: `api` の実装(`code-implementer`)。3段階で進める。
