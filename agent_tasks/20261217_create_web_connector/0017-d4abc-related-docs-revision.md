# 0017 D4a・D4b・D4c: 関連設計書・PD の改訂(新しい版の作成)

日付: 2026-12-18
担当: system-designer(D4a・D4b)、document-writer(D4c)。報告をメインエージェントが保存。D4d(UI デザイン)は別の作業記録に残す

## 作業の概要

`connector-web-v0.4.md`(確定 CW-K-6〜27、案 CW-P)に合わせて、既存の設計書・PD を**新しい版のファイルとして**改訂した。旧版は変更していない(メインエージェントが `git status` で確認: 変更は新規ファイル(`??`)のみ、既存ファイルへの M はなし)。

### D4a: Crawler 系(`docs/v0.x/system-design/crawler/`)

- `connector/connector-interface-v0.4.md`: `create` にキーワード専用の `interrupt`、`ConnectorInterrupted`、`Completed { secret_url_excluded_count = 0 }`、`source_updated_at` を任意(null 可)、CI-P-5 の例外(列挙中の HTTP 取得の Connector 内リトライ)、`content_hash` は変換後のバイト列を原本とする注記。9章を全面改訂。新規 ID: CI-K-11〜15(確定)、CI-P-19〜21(案)
- `connector/connector-file-system-v0.4.md`: FS は `interrupt` を受けて使わず、件数 0。5.4 は変えない。CFS-P-32(案)
- `crawler-architecture-v0.7.md`: 3.2(`web` を登録済みの種別に)、3.3.1(警告 `secret_urls_excluded`)、4.5・4.6・4.7(中断の問い合わせの節を新設)、6.1(CA-K-23。列挙中のリトライの例外)、6.2・6.3(取得中の中断は計数しない)、11章、13.1〜13.8。新規 ID: CA-K-23〜25(確定)、CA-P-79・80(案)
- `crawler-module-structure-v0.8.md`: 2.2・3章(`connectors/web/`)・4.5・4.7・4.10・5.5・6章・7.1〜7.7。CM-U-8 を解消。新規 ID: CM-K-12(確定)、CM-P-40〜42(案)
- `crawler-design-decisions-v0.6.md`: 2〜10章(Web の確定判断の追従)。何も決めず、各新版の区分を写した
- `crawler-api-v0.7.md`: 4.4.1・4.4.3(`connector_type` の説明を `web` が登録済みになる事実に合わせた軽微な改訂。契約は変えていない。メインの判断: 承認不要)

### D4b: Indexer・search-index・admin-api・ui-admin 系

- `indexer/indexer-api-v0.11.md`: `source_updated_at` を任意(省略と null を「値なし」として受ける)、4.3 の変更なし判定(両方になければ同じ、片方だけなら updated)、デプロイの順序(Indexer を先に、戻すときは Crawler を先に)、文字コードの前提
- `indexer/indexer-architecture-v0.12.md`: 3.4・4.2(Connector が変換して送る原本との関係。UTF-16 の BOM と ISO-2022-JP で Connector と Indexer の結果が食い違う 2 点を記載)・4.3・16.1・16.2(テスト観点 C-10c・S-7a・S-7b を追加)。K71 は変えていない
- `opensearch/schema/search-index-v0.11.md`: `source_updated_at` は任意。マッピングは変えていない
- `api/admin/admin-api-v0.7.md`: 1.4・2.5・2.10・2.11・3.3・5.2(warnings の例に `secret_urls_excluded` の `count`)・6.1(EP-11 の `source_updated_at` は「なければ null」)
- `ui-admin/ui-admin-functions-v0.5.md`: AF-1(種別に web)・AF-8(Web の警告)・AF-12・AF-14(更新日時が値なしの文書は「値がない」として示す)
- `ui-admin/frontend/ui-admin-frontend-architecture-v0.8.md`、`ui-admin-frontend-module-structure-v0.10.md`: `expectedFields` から `source_updated_at` を外す、`KNOWN_WARNINGS` に `secret_urls_excluded` を追加、`connector_config` を種別ごとに組み立てる、`connectors/web.ts`、「種別の選択」(F 3.9)

### D4c: プロダクト設計

- `product-design/product-design-v0.23.md`: 1.4・2章・4.1(Web Connector の小見出し)・4.2・4.6・6.1・6.2・7章・8.1・8.2・8.4・9.1・9.2・10章。確定した事項(CW-K)だけを書き、CW-P に依存する内容は入れていない(robots.txt の既定(CW-P-16)、サイトマップ(CW-P-15)、プロキシ非対応(CW-P-33)、`login_url_prefixes`、範囲内の 401・403 を失敗にすること、固定拒否の IPv6・クラウドのアドレスの追加(CW-P-57)、警告コード名は入れていない)。PD の改訂範囲は当初の 4.1・8.4 から拡げた(挙動・運用上の制約も書くため)

## 手順の逸脱(自己申告)の確認

- D4a: architecture v0.7 の 13.8 の参照先セル 2 か所を `sed -i` で書き換えた(Edit のみの指示に反する)。対象は新版の中だけで内容は意図どおり。実害なし
- D4b: 新版ファイルの作成に `/bin/cp -n`(上書きなし)を使った(文書合計約 1.7MB で Write は非現実的。依頼文で `/bin/cp -f` を許していた範囲)。既存ファイルは変更していない
- メインエージェントの判断: いずれも新しい版のファイルの中に限られ、内容は意図どおりで、`git status` でも既存ファイルの変更はない。D5 のレビューで内容を確認するので、このまま進める

## 新しく分かった問題・食い違い

- **I-12(D4a が発見。ユーザー判断)**: Web 設計書 5.2 の規則 1 は、クエリ・フラグメントの `\` を `/` に置き換えず、規則 7 でも符号化しない。一方 interface の規則 2(CI-P-1)は、共通処理が `external_id` の `\` を `/` に置き換える。そのため、クエリに `\` を含む URL では、Web 5.2 の「規則 2 で値は変わらない」が成り立たない。結果として `external_id` と `url` が食い違い、`\` と `/` だけが違う 2 つの URL が衝突してジョブが `failed` になりうる(発生はまれ。推測)。選択肢: (a)(推奨)Web の正規化でクエリの `\` を `%5C` に符号化する(URL の規則の版の一部。CW-P-58 は案なので承認前に直せる)、(b)既知のリスクとして書く
- 範囲外の旧参照: D4a の 6 文書が、indexer-api-v0.10・admin-api-v0.6・ui-admin 系の旧版を参照している(D4b の完了前に作ったため)。D5 で版の参照を揃える
- 既存テストとの食い違い(実装で直す): `apps/indexer/tests/api/test_validation.py:280-292`(`source_updated_at` が欠けると 400 を期待)、`apps/web/src/admin/features/sources/form/fromSettings.test.ts:256`(`'web'` を未対応とする)
- connector-web-v0.4 の 15.1・16章が指す FE の行番号(`expectedFields.ts:73,89`、module-structure の 503・968 行)は旧版の行番号。D5 で新版の節に直す
- PD 1.4 の「削除の安全性」に、Web の既知のリスク(起点以外のページが一時的に一部の 4xx を返すと文書が消えうる。CW-K-25)を足した。保証の記述を変えたことになるので、U3 でユーザーに確認する

## ユーザー判断が要る点(U3 で確認する)

1. I-12(クエリの `\` の符号化。推奨 (a))と CW-P-58(`\` の置き換え。推奨は置き換え)
2. 設計 PR のマージで承認とみなす案の範囲: CI-P-19〜21、CA-P-79・80、CM-P-40〜42、CFS-P-32、D4b の案(CP-47・42 の形)。特に CM-P-40(通信部品を `web/` の内部に持つ。CM-U-8 の回答)と CA-P-79・CM-P-41(`ConnectorInterrupted` の変換を `_end_abnormally` の 1 か所に置く)
3. CM-P-42(補助スレッドを module R9・2.2 の対象外にする注記): 並行モデルは承認済みの案(CM-P-13)。注記の追加でユーザー確認が要る
4. 「種別の選択」(ui-admin-frontend-module-structure F 3.9): `connector_type` から項目定義への対応を 1 か所に持ち、form と S2 の `file_system` 固定の分岐をやめる案
5. Web の項目のうち、S3・S4 でどれを常に送るか: (a)(推奨)全項目を常に送る(`file_system` と同じ。CW-P-52 により `[]` も省略と同じ)、(b)既定のある任意の項目は空のとき省く。D4d の画面仕様と合わせて決める
6. PD 1.4 の「削除の安全性」の記述の変更
7. robots.txt の既定・サイトマップを MVP の対象外にすることの PD への追記(U3 で確定した後)

## 未対応事項・次にやること

- D4d(UI デザイン)の結果を受け取る(0018)
- U3: 上のユーザー判断 + D4d のデザイン判断 + 案 CW-P-7〜58 の確認
- D5: document-reviewer で、設計書 v0.4 と改訂した関連文書全体(版の参照・ID・節番号・確定/案の区分の整合)をレビューする
