# 0018 D4d: Admin View の UI デザイン仕様・モックの改訂

日付: 2026-12-18
担当: web-ui-designer(報告をメインエージェントが保存)

## 作業の概要

Web Connector を Admin View から登録・編集・確認するための UI デザイン仕様書 3 本と静的モック 3 本を、新しい版として作った。旧版・旧モックは変更していない(メインエージェントが `git status` で確認: 既存ファイルへの変更なし。`.playwright-cli/` のスクリーンショットは gitignore 対象。Playwright 関連の残存プロセスなし)。既存の FS フォームの構成と部品(DS 4.18 パターン一覧入力、4.19 設定スイッチ、4.20 折りたたみ)を再利用し、新しい色・フォント・ライブラリは足していない。アプリ・サーバーは起動していない(モックは file:// で確認)。

## 作成したファイル(すべて `docs/v0.x/ui-design/` 配下)

- `admin/sources-v0.4.md`(差分版。前版 v0.3): 1.4(S2 設定値カードの Web 行)、2.3(種別セレクトに「Web サイト」)、2.3.1(Web の項目定義表)、2.3.2(URL 一覧入力)、2.3.3(折りたたみ)、2.3.4(Crawler の固定文と画面の文言の対応表。完全一致で照合)、2.3.5(運用上の注意)、2.4(`config_invalid` の固定文)、2.5(送る内容と S4 の注意)、2.6・2.7(状態・アクセシビリティ・`data-testid`)、3〜7 章
- `admin/documents-v0.3.md`(差分版。前版 v0.2): 6.2・6.4(「更新日」列の表示規則)、8・11
- `admin/jobs-v0.3.md`(差分版。前版 v0.2): 2.7(警告の表に `secret_urls_excluded` を 1 行)、2.5(`enumeration_failed` の次の行動の中立化)
- `mockups/admin-sources-detail-v0.4.html`(S2×2、S3×5、S4×4 の状態。1 ファイル完結、外部依存なし)、`mockups/admin-documents-v0.3.html`(「更新日」の 3 通り)、`mockups/admin-jobs-v0.3.html`(警告の行と失敗アラート)
- スクリーンショット: `.playwright-cli/d4d-*`(1280px・375px。gitignore 対象。s4-web-normal・s4-web-default の 375px は未撮影)

確認結果: 375px で横はみ出しなし。例の表(7 行)は 600px 未満で 1 行を縦に積む形に直し、仕様書にも反映。高さは詳細を開いて約 1,490px、範囲の決まり方まで開くと約 2,010px。

## 確定として書いたもの

CW-K-6(匿名のみ・認証項目なし)、CW-K-14(null 許容)、CW-K-22(警告の経路)、運用上の注意の内容(CW-K-15・17・18・19・23〜27)

## ユーザー承認が要るデザイン判断(すべて「案」。推奨は仕様書記載のとおり)

sources-v0.4(WU-P-1〜11):
- WU-P-1: 種別セレクトを 2 択(「Web サイト」)にし、切り替えで取得設定を差し替える。入力は画面を離れるまで保ち、送るのは選択種別の項目だけ(代案: 切り替えで初期化)
- WU-P-2: 起点 URL だけ常時表示し、残りは「詳細な取得設定」に入れる(S3 は閉じる、S4 は既定と違う値があれば開く、エラー時は開く)。小見出し「範囲」「巡回の速さと上限」「robots.txt」(代案: 範囲も常時表示)
- WU-P-3: URL 一覧入力に DS 4.18 を再利用。`start_urls` は 1 行から。上限 20/50/100/20 件、1 行 2,048 バイト。画面の検証は最小限(空行・スキーム・空白・バイト数・件数・数値範囲)で、それ以外はサーバーの固定文を完全一致で照合
- WU-P-4: 数値 2 項目は既定値(1 / 10000)を入力済みで始め、常に 7 項目を送る(代案: 空欄で始める)
- WU-P-5: robots.txt スイッチは「オフ」のときに警告を出す。S2 でもオフを強調。DS 4.19 に「警告を出す側」の指定を足す
- WU-P-6: URL 前後の空白は自動で除く(FS と違う。Crawler も除くため結果は変わらない)
- WU-P-7: 運用上の注意を、常時表示の短い 1 段落と、閉じた折りたたみ 8 項目で見せる(代案: 5 項目に絞る、確認ダイアログ)
- WU-P-8: S4 で起点・範囲・除外が変わったときだけ「登録済み文書に影響」の注意を出す
- WU-P-9: 固定文と画面の文言の対応(2.3.4)
- WU-P-10: S2 設定値カードの Web の行(「自動」の見せ方、robots.txt オフの強調)
- WU-P-11: 範囲の導出プレビューは置かない(置くなら Admin API の拡張が前提)

documents-v0.3: DOC-P-1 `source_updated_at` が null のとき、補助色の文字「なし」を表示する(代案: 既存の「—」+読み上げ「なし」。見た目が「読み取れません」と区別できない)

jobs-v0.3: JOB-P-1 `secret_urls_excluded` の見出し「認証値を含みうる URL を範囲外にしました(N 件)」と詳細文。JOB-P-2 `enumeration_failed` の次の行動を取得元の種類に依らない一般文「取得元の設定とアクセスを確認してから、再実行してください。」にし、「設定を確認」ボタンを足す(あわせて `enumerated_zero_after_nonzero` の詳細から「共有のマウント」を外す)。承認されなければ現行のまま(Web の失敗に FS 専用の案内が出る)

## 既存仕様・モックとの整合

- FS の画面・状態・部品は変えていない。部品の拡張が 2 点: 設定スイッチ(DS 4.19)に「警告を出す側」と状態文字の指定、パターン一覧入力(DS 4.18)の文言・上限・バイト数表示・初期行数を一覧ごとに渡せること。トークンは増やしていない。DS 本体は書き換えていない
- documents-v0.1 の「更新日」は「値があるはずの列」で、null が「読み取れません」と出ていた(`expectedFields.ts:73,89`・`documentRows.ts` が原因)。仕様書は「異常ではない」に変えた
- jobs-v0.2 の失敗アラートの「共有のマウント」は FS 専用の言い方で、Web の失敗(`enumeration_failed` 共用)に不適切(JOB-P-2)

## system-design 側(D4b)への申し送り(実装・D5 で確認する)

`expectedFields.ts` から `source_updated_at` を外す(テストも)、`documentRows.ts` が null を `{kind:'none'}` にする、`MissingMark`・`DateCell` に表示文字つきの `none`、`warningCatalog.ts` の `KNOWN_WARNINGS` に `secret_urls_excluded`(欠くと未知の警告として出る。Web 公開前に必須)、`serverErrors.ts`・`fieldMap.ts` に Web の固定文の完全一致の表(固定文は connector-web-v0.4 3.2 と一致させる)と `ADVANCED_FIELD_PREFIXES`、`fromSettings.ts` と `fromSettings.test.ts:256`・`settingsView.ts` の `connectorTypeLabel`・`sourceFormModel.ts`、`failureReasons.ts`・`warningCatalog.ts` の文言(JOB-P-2 承認時のみ)、Admin API 経由の警告の `{code,count}` の確認。これらの多くは D4b の新版(ui-admin-frontend-module-structure-v0.10 など)に反映済み。D5 で突き合わせる

## 未確認

- 実際の Admin API / Crawler が返す `details.errors[]` の `field`・`detail` が Web で仕様どおりの形かは未検証(connector-web-v0.4 3.2 に基づく)。`Crawl-delay` による間隔の延長の文言は 7.3 の記述に基づく。実機での配色・フォントの差、Chromium 以外でのモックの JS は未確認
- 手順の逸脱(自己申告): モックの CSS 修正に一度 Bash(python)を使った。自分が作った新規ファイル 1 か所の置換のみ。以降は Edit。実害なし

## 変更したファイル

- 本作業記録、`STATUS.md`

## 未対応事項・次にやること

- U3: 0017 のユーザー判断 7 件と、上の WU-P-1〜11・DOC-P-1・JOB-P-1・2、および設計の案(CW-P-7〜58)を確認する
- 確認後、system-designer・web-ui-designer・document-writer に反映させて D5(全体レビュー)へ進む
