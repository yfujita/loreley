# 0022 digest の最大長の決定(ユーザー回答)と設計書 v0.2 の起草

日付: 2026-12-07
前提: PR #97 の外部レビュー(0021)。ユーザーの指示「指摘が適切であれば対応して。サイズ制限については制限不要と言ったけど、ゼロベースで検討し直して」。

## ユーザーの回答(AskUserQuestion。ユーザー本人の回答。設計書の SG3-29〜31 の正本)

1. **SG3-29**: digest は **API 側で切る**(案S: 要求ごとの乱数つき目印で当たり位置を保って切る)。従来の SAPI-P-3「API 側で切らない」を覆す。
2. **SG3-30**: 1 断片の最大長(窓幅 N)は **300 コードポイント**。
3. **SG3-31**: **同じ PR #97 で**設計書改訂 → 実装まで行う。
4. Suggestion-2(同時実行数・リソース制限の再評価)・Suggestion-3(Nginx のアクセスログに検索語。HO-93)は **GitHub Issue に登録**する → #98・#99 を登録した。

## 設計書の起草(system-designer。前任の Opus 5.5 は API エラー(529)で 3 回中断し、fable で仕上げた)

- S・SC・SD' を **v0.2 の新しいファイル**にした(慣習: 版ごとに新しいファイル。v0.1 は改訂前のまま)。`search-api-v0.2.md`・`search-api-architecture-v0.2.md`・`search-api-module-structure-v0.2.md`。
- 設計の方向: 目印の型 `HighlightMarks` は `base`、乱数で作る関数は `services/highlight_marks.py`、`query`・`derivation` は目印を引数で受ける純粋関数のまま。依存規則・許可表・`main.py` は変えない。
- 「ユーザー確定」は上の 3 つだけ。**細目 15 件は「案」(ユーザー未確認)**: 目印の形(U+E000 + 乱数 / U+E001 + 同じ乱数)・乱数(`secrets.token_hex(8)`)・本文との衝突は受け入れる・窓は当たりを中央に置き端では反対側へ寄せて常に 300・中心は最初の当たりだけ・省略記号なし・切り詰めの項目なし・コードポイント単位で NFC にしない・`summary` は切らない・最大長は契約の上限(下げるのは互換、上げるのは非互換)・応答全体の上限や `limit` の追加制約なし・キーワードなしでも同じ目印つきの設定・置き場と注入の形・`build_search_body(criteria, marks)`・最大長の定数は `base/constants.py` で OpenAPI の `maxLength` は付けない・アーキテクチャテストは変えない。
- メインの作業: S・SC の v0.1 → v0.2 のファイル分離(`/bin/cp -f` と `git checkout --`。system-designer は Bash が読み取り専用のため)、SC 4.2 の JSON の例の不可視文字(U+E000・U+E001)をエスケープ表記(``・``)に直した。
- 食い違い・申し送り: 他の設計書(`api-base-design-v0.9.md` など)・`apps/api/README.md`・結合テストの docstring は Search の設計書を v0.1 で指す(v0.1 は残るのでリンク切れなし。実装時に README・docstring は v0.2 に直す)。test-results 8 章の「設計書への影響」は実装後に更新する。SC 5.2 の「PUA と非文字の差は実測で出なかった」は根拠が見つからず削除(実験者の報告には「差は出なかった」とあるが、0021・test-results に数値がない)。目印の形(U+E000 + 16 桁 16 進)そのものは未実測(実験は 6 文字)なので、実装で実測する(SAA-U-13)。

## 次にやること

1. document-reviewer でレビュー(v0.1 のコミット済みファイルとの差分)。
2. 「案」の細目のうち確認が要るもの(最大長を契約の上限とするか、省略記号・切り詰め項目なし、OpenAPI に `maxLength` を出さない)をユーザーに確認 → 回答を system-designer に反映。
3. 実装(code-implementer。SD' 3.3・7.6)→ code-reviewer・test-reviewer → 全件再実行 → test-results・README の更新 → CI。
