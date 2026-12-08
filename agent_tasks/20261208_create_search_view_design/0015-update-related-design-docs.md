# 0015 P4 関連設計書の追従改訂とゲート 3 の反映

## 実施した作業

ゲート 3(0014)の回答を反映し、反映点 RF-1〜16 に沿って関連文書を改訂した。担当とファイルが重ならないように並列で実施した。

| 担当 | ファイル | 内容 |
|---|---|---|
| system-designer | `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md` | SFE-P-1〜26 の区分を確定(VG3-n)に。17 章の RF-12(ST-7 で直す)・RF-16(P4 で判断)を 0014 の補足に合わせた |
| system-designer | `docs/v0.x/system-design/ui-search/ui-search-functions-v0.1.md` | RF-13: 4.3 にクライアントのタイムアウトの行(504 と同じ表示。I-175)、SF-U-3・4・5 を解消。機能設計書の未決は 0 |
| document-writer | `docs/v0.x/ui-design/search-view-v0.1.md` | RF-14: 5.8(前の結果を残すのは同じ条件内のページ移動だけ)、5.9・6.5(タイムアウトの行)、6.4(描画の上限)、14 章 |
| メインエージェント | 同上・`mockups/search-view-v0.1.html` | writer の保留点を修正: URL パラメータ名(`q`・`source`・`page`)、SF-7 の方式、SEP-03 失敗にタイムアウトを含める、部品の置き場の見出し。モックの `#state-refetch` の見出し・注記を決定に合わせた |
| document-writer | `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.7.md`(新規。v0.6 の差分改訂) | RF-3〜8(1.3・3.3・3.5・5.2・5.3・10.2・11.1・11.2、FARC-U-17 解消)。追加で 3.4(`dev:search`)・3.6・10.1(Vitest の setup)・12.4 の冒頭・凡例(VG の区分)・関連文書の A を v0.9 に。v0.6 比 +84/−15 |
| document-writer | `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.9.md`(新規。v0.8 の差分改訂) | RF-9〜11(1.2・2.1・2.3・2.4・3.2・3.3・6 章・7.1、FMOD-U-7 解消)。追加で 1.1・2.2・6 章冒頭・8.8 の古い記述、関連文書の E を v0.7・A を v0.9 に。v0.8 比 +65/−23 |
| document-writer | `docs/v0.x/system-design/api/api-base-design-v0.9.md`(版は上げず追記) | RF-1・2・16: 改訂履歴、0 章(HO-1〜101)、2.2(`/search/…` の行、`/` の行、BAPI-U-4 解消)、9.1、9.2(HO-49・76・91 を一部対応、HO-85・93 を追記、HO-58 の状態欄、9.2.17 に HO-94〜101 を新設)、10.4(BAPI-U-4 解消、BAPI-U-3 は Issue #12 へ持ち越し)、関連文書の表(SF・SFE・UI 仕様・S v0.2 を追加、E v0.7・F v0.9・DS v0.3)。+56/−17 |

## 新しい申し送り(A 9.2.17)

| HO | 内容 |
|---|---|
| HO-94 | SAPI-U-15〜18 に対する Search View の見解(Search API の変更は求めない) |
| HO-95 | Admin → Search の導線(別タスク) |
| HO-96 | 前提タスク「土台」ST-3〜8(RF-12 の e2e 規約・README を ST-7 に含む) |
| HO-97 | 前提タスク「配信」ST-1・2 と `/` の切り替え(Issue #99 が先) |
| HO-98 | `openapi_export.py` の docstring(I-173) |
| HO-99 | プレビュー描画の実測 |
| HO-100 | 429 の実測で Search の再試行を見直す |
| HO-101 | 実機での確認(SFE-U-1・3・5・6) |

## 判断

- 各 writer が範囲外として保留した古い記述は、整合のためにすべて直させた(放置すると改訂後の文書内で食い違うため)。
- A の HO-49・76・91 の状態を「一部対応」にした writer の判断は、9.1 の用法に合うため採用。申送案-b・申送-F-3〜7 を確定済みと読む解釈(SF-P-10 が VG1-1、VG3-4 の一括承認)も採用。
- RF-15(DS)は変更なし。RF-16(SD' 8 章)は改訂せず、A の HO-91 の状態欄に「`search-v1.json` 用の diff 追加は不要」を注記した。RF-12 は前提タスク ST-7(HO-96)で直す。

## 確認したこと

- `git diff --stat <基準 SHA> -- apps deploy docs/v0.x/product-design docs/v0.x/system-design/api/search` が空(スコープ外の変更なし)。
- A の HO は 101 件で重複なし。E v0.6・F v0.8 は未変更。

## 未対応事項

- Issue #99 への追記(URL 反映で対策範囲に Referer と `/search/` の HTML 取得の行が加わる)は、P8 でユーザーの了承を得てから行う。

## 次にやること

- P5 レビュー: R-S(新規 3 文書+DS v0.3)・R-X(E v0.7・F v0.9・A の追記)を document-reviewer、R-UI(モック)を web-ui-reviewer で並列に
