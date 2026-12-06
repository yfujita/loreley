# 0012 フェーズ 3: E v0.6

作成: 2026-12-05 / 工程: 実施(フェーズ 3)。担当: `document-writer`(E)。入力: 0005 の E の行、0030 C-1・I-n 追記候補、0031〜0033、0010・0011。

## 1. 成果物

`docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.6.md`(全文の新版。1,458 行。v0.5 は 1,388 行)。旧版 v0.1〜v0.5・F・他の文書は変更していない。機能設計 v0.4(`ui-admin-functions-v0.4.md`)は、メインエージェントが別に作成した(AF-16 に `rerun_of`。HO70-3b・C4-09。実装 `request_input.py:88`・`routers/sources.py:106` と照合)。

## 2. 対応表の行の結果(担当の報告。新しい節番号は v0.6)

- 反映: C1-01(5.4・5.5・5.7、FARC-P-31)、C1-02・IN-08(5.1・5.3、FARC-P-7)、C1-03(5.6)、C1-04・IN-07(6.3・6.5)、C1-05・IN-06(7.6)、C1-06(10.1)、C1-07(10.2)、C1-08(11.1・11.2)、C1-09(2.1・3.1・5.4・5.5・5.7・5.8・6.4・6.7・7.7・9.1・9.2・10.3)、C1-10(12.4)、HO26(4.2・4.3・4.5・I-89・FARC-P-18)、HO70-2・HO70-4(5.8・6.1・6.3・10.1)、IN-09(5.10)、X-H3-E(冒頭・1.1・3.3・3.5・3.6・5.2・7.5・10.2・12.7・12.8)、DEC-2(12.4 の U-19)、DEC-3(5.5)、DEC-4(12.4 の U-2・9.2)。
- 陳腐化: C1-11(新しい I-n は作らず、12.5 末尾に注。I-87・88・89・120・121・122・124・126 の扱い欄に v0.6 の状態を追記)。
- 見送り: C1-12(6.2 は現状維持。ユーザー決定。改訂履歴に 1 行)。
- E に該当なし: DEC-1、HO70-1・3a・3b、HO71-7B・7C・F1・F2、C4-01〜09、X-AHO、X-H3-F、X-B(他文書側の行)。

## 3. 対応表の行外の追記(5 件。冒頭と改訂履歴の両方に載せた)

(1) 3.3・3.5・3.6: web の実装値(Nginx の `client_max_body_size 2m`・`Host $http_host`、Dockerfile の `HEALTHCHECK`、compose の `WEB_HOST_PORT` 既定 8090・`compose.test.yaml`、D1 の web 判定の実装、`index.html` のインライン favicon)。(2) 6.7: O1 の `truncated` の件数は固定の 1,000 でなく `indices.length`。(3) 10.2: B-56 の 2 項目(`data-testid` 規約をテストにしない、413 などの E2E を書かなかった)、「タイムアウト・再試行・レポート」と「テストの置き場」の行。(4) 11.1: ESLint の追加規則と npm scripts の一覧。(5) 12.3: FARC-P-3・FARC-P-23 の区分欄への v0.6 注記。

## 4. 決定の区分と記録なしの項目

- 確定として書いた: 0031 の 3 章が個別確認した B-15・B-35・B-41・B-43・B-49(前半)、本タスクの 0001 Q3・Q5、実装タスク 0032 のユーザー決定(J2 の表示の食い違い・Space キー・リスク受容)、`tests/integration` を作らない決定(FMOD-U-8。実装タスク 0001)、HO-70 の承認済み文面。B-40・B-52 は「ユーザーのレビューのコメントへの対応」、B-56 の 3 項目は「ユーザー未確認」。U-3 は 0030 が「ユーザー回答 Q3」と記録するだけなので「0031 の個別確認の対象外」と書いた。
- 記録なし・実機未確認: `Host`・CSP・404 の `Cache-Control` の実機確認、インライン favicon でコンソールエラーが出ないこと、dev サーバー → web → api の連鎖、10,000 件の窓と実データの `truncated=true`、実機のスクリーンリーダー、指定版の Firefox 128・Safari 16.4(代替の Firefox 159・WebKit 27.2 の結果は書いた)、0030 D-1 の実機項目(0032 でリスク受容。実施しなかったのか記録がないだけかは区別できない)。

## 5. 記録と実装の食い違い(実装を正とした)

interceptor は 3 つ(0030 は「2 つ」。`client.ts:159-164`)。Admin 固有の code は 15 種・OpenAPI の code は 17 種(`errorTable.ts:121-126`・`errorTable.contract.test.ts:52-57`。HO-70 が `delete_rerun_not_allowed` を足した)。`featureFlag` は `SideNav.vue:17-21` の `isFeatureEnabled: () => false` 固定で外部リンク領域では評価せず、定義表は `id`・`label`・`source`(`externalLinks.ts:6-18`)。FARC-U-19 は 0030 が「cron の TZ 表示」と扱ったが設計の定義(ブラウザと Crawler の TZ 差)と違い、0001 Q5 で閉じた。`apps/web/openapi/admin-v1.json:117` の `ComponentId` の説明に `api` が配信すると古い記述が残る(コード側の問題で E の対象外。HO-60。E の 5.7・12.5 I-126・12.8 に事実として書いた)。Playwright は 5173・`!CI` でなく 15173・`reuseExistingServer:false`。

## 6. 担当の検証

`diff -u` を全ハンク通読し、全差分が対応表の行・追記 5 件・冒頭・改訂履歴のいずれかに対応。古い語句の grep(「S2 は更新ボタンなし」「interceptor 2 つ」「`!process.env.CI`」「`git diff --exit-code`」「5173」「`WEB_DIST_DIR`」「前提タスク B+C の完了後」)は履歴・廃止の注記・当時の記録の引用のみ。path:line 74 件を機械検査し 1 件(`polling.ts:21-37` → `14-35`)を直した。表 51 の列数一致、コードフェンスの閉じ、見出し 78 件に重複なし。

## 7. メインエージェントの検証

`git status` は新規 1 ファイル(未追跡)だけ。表の列数の不一致 0。実装との照合: `client.ts:155-166`(request・response・error の 3 つ)、`SideNav.vue:20`(`isFeatureEnabled: () => false`)、`externalLinks.ts:6-18`(3 項目)、`errorTable.ts:118-126`(`delete_rerun_not_allowed` 409)。他の事実は担当の報告のとおりで、自分では未確認(レビューで確かめる)。

## 8. 担当の要確認(直していない点)

12.7・12.8 の表の将来形の文言は当時の記録として残し読み方の注だけ。FARC-P-20・22 の内容欄は v0.2 のままで v0.6 の状態は区分欄の注。12.4 に「未決(維持)。解消(v0.6)」と続く行がある(履歴を消さない方針)。10.2 の「実 API の接続確認」は「作らないと決定」(根拠: 0031 の 3 章 1)。判断はレビュー結果を見て行う。

## 9. 次のアクション

E v0.6 を `document-reviewer` でレビュー(実施中)。F v0.7(`document-writer`。実施中)。その後、F をレビューし、指摘対応、作業記録(0013 以降)、PR-2。
