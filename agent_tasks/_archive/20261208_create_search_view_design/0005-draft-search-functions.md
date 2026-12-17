# 0005 P1 機能設計書の起草

## 実施した作業

- system-designer に機能設計書の起草を依頼し、`docs/v0.x/system-design/ui-search/ui-search-functions-v0.1.md`(新規、455 行)を受け取った。R1・R2 の調査結果を根拠として取り込んでいる。
- 書き込みはこの 1 ファイルだけであることを `git status` で確認した。

## 変更したファイル

- `docs/v0.x/system-design/ui-search/ui-search-functions-v0.1.md`(新規)

## 文書の要約

- MVP: SF-1 キーワード検索、SF-2 データソースによる絞り込み、SF-3 件数の表示、SF-4 ページング、SF-5 結果の表示、SF-6 本文プレビュー(MVP 入りは案)、SF-7 検索条件の URL への反映(案)、SF-8 状態の表示
- 将来拡張: SF-9〜15(文書形式・更新日の絞り込み、並べ替え、当たり箇所の強調と位置、原文への遷移、認証など)。Chat View は対象外
- 確定 SF-K-1〜9(0001・0003 由来)、案 SF-P-1〜20、未決 SF-U-1〜6、不整合 I-165〜167(I-168・169 は未使用)

## ゲート 1 の論点(設計書 8.4。すべて案・未回答)

| # | 論点 | 推奨 |
|---|---|---|
| 1 | 結果の表示項目とスコア(SF-P-9〜12) | タイトル・関連箇所(`digest` 全断片)・要約・出典(`url`・`path`・`source_id`。テキスト表示)・更新日・`extract_failed` の印。スコアは出さない |
| 2 | 本文プレビュー(SF-P-13〜16) | MVP に入れる。1 回 `max_length=10,000`、続きは `next_offset` で明示操作により追記 |
| 3 | ページング(SF-P-8) | ページ番号方式、10 件固定、最大 1,000 ページ |
| 4 | URL への反映(SF-P-17) | キーワード・データソース・ページを反映。条件変更は push、不正値の修正は replace |
| 5 | 置き場・ビルド構成・`/` の 302(SF-U-1) | R1 推奨: 同じ `apps/web` 内で別 Vite 設定・別ビルド、URL `/search/`、`/` の 302 を `/search/` へ |
| 6 | Admin↔Search の導線(SF-P-20) | Search → Admin の導線は出さない。Admin → Search は申し送り(スコープ外) |
| 7 | その他の案の一括承認 | SF-P-1〜7・18・19 など |

## 申し送り案(HO 番号は P4 で採番)

- a: HO-85 に Search View の観点を追記(新 HO は作らない)
- b: SAPI-U-15〜18 について MVP では Search API の変更を求めない
- c: HO-93 を事実(R2)に更新
- d: BAPI-U-4・HO-49・HO-76・FARC-U-17・FMOD-U-7 に置き場の決定を反映。Nginx・Dockerfile・CI の変更は前提タスク。BAPI-U-3 は Issue #12 へ
- e: Admin → Search の導線を別タスクで検討

## 未決事項

- SF-U-1 置き場(ゲート 1)、SF-U-2 `replaceState` の閲覧履歴(判断に影響しない見込み)、SF-U-3 プレビュー追記の描画性能(P3)、SF-U-4 trim の境界差(P3)、SF-U-5 自動再試行(P3)、SF-U-6 長い要約の初期表示量(P2)

## 次にやること

- P1R: document-reviewer で機能設計書をレビューする
- ゲート 1 で論点 1〜7 をユーザーに確認する
