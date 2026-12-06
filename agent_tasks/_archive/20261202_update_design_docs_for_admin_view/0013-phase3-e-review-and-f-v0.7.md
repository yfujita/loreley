# 0013 フェーズ 3: E v0.6 のレビュー対応と F v0.7

作成: 2026-12-05 / 工程: 実施・レビュー(フェーズ 3)。担当: E=`document-writer`、F=`document-writer`、レビュー=`document-reviewer`(E・F 各 1 回)。

## 1. E v0.6 のレビュー(Critical 0・Important 7)と対応

実装との一致は非常に良好(約 60 か所の path:line、`client.ts` の 3 interceptor・`RESPONSE_SHAPES` 15 件・エラー code 15/17 種・`default.conf`・Dockerfile・compose・playwright・ci.yml・package.json に事実の誤りなし)。弱かったのは出典と帰属。

| 指摘 | 対応 |
| --- | --- |
| B-40: 置き場所(欄の `help`)をユーザーのレビュー指摘への対応と書いていた。0014 §5-2 では実装担当の判断で、PR #29 Minor-3(0015)への対応は出し分け | 直した(置き場所は実装担当の判断。出し分けと「100 以上は保存できない旨」は PR #29 Minor-3 への対応) |
| B-52: notfound の表示の細部を PR #31 Important-2 への対応と書いていた。0019 の Important-2 は想定外の応答(`title` 欠落)。notfound は 0018 §2-2 | 直した(notfound は実装で確定。0030 の B-52 の記録との食い違いを注記) |
| FARC-P-7 の出典の B-n が無関係(B-1・B-4)。正しくは B-9・B-10 | 直した |
| FARC-U-22: 0031 §3-3 が訂正した「(3)(5) は再現できず」が再導入されていた | 直した((5) のみ再現できず、(3) は不使用の設計判断) |
| 行外の追記 5 件に漏れ(3.4・6.7 の HO-29 の段落ほか) | 7 件に |
| 出典の参照が曖昧(「本タスク」が設計タスクと #39 のタスクで混在、U4 にタスク名なし) | 読み方を冒頭に定義し、タスク名を付けた |
| 関連文書の表の F が v0.6 のまま | **F v0.7 の確定後に直した**(0 章の位置づけ・関連文書の表・v0.1 の行) |

Suggestion(12.4 の状態語、3.3 の「実装」の注、U-25・B-3 の「ユーザー」の注記、冒頭の食い違い (1) の書き方、A v0.5 HO-70 との食い違いの注記)と Nitpick も対応。見送り・触らなかったもの: 12.7・12.8 の将来形の文言(当時の記録として残す。節の先頭の読み方の注で足りる)、FARC-P-20・22 の内容欄(v0.2 のまま。区分欄に v0.6 の状態)。

## 2. F v0.7(新規。1,074 行。前版 v0.6 は 1,025 行)

### 対応表の行の結果

C2-01(3.3: interceptor 3 つ・`parseAs`・`responseValidator`・`index.ts` の公開口・`errorTable` 15 種)・C2-02(3.9: S2 の `SourceRefreshControl`・`canReleaseLock`・4.1 の「更新」列・FMOD-P-31)・C2-03(2.1・7.1・7.2・FMOD-P-18・19・FMOD-U-8・8.8・8.9。`tests/integration` は作らない)・C2-04(2.1・2.4・3.4〜3.9・6 章・FMOD-P-1・10・12・17・18)・C2-05(3.5 の外部リンク定義表 `id`・`label`・`source`、3.7、R10、FMOD-P-29。route 側の `featureFlag` は変えない)・C2-06(8.4 の FMOD-U-1〜13 に「v0.7」を追記、8.5 の I-134 解消。新しい I-n なし)・HO70-2(3.4・3.8・3.9・4.1〜4.3・5.4 の項目 6・7.2)・HO71-F1(3.3 の「仮値」の語を外した。値は変えない)・HO71-F2(8.6・8.8・8.9)・IN-08・IN-09・X-H3-F(冒頭の前提タスク・関連文書の表・1.1・3.3・5.2・5.3・8.1・8.9)。見送り・陳腐化・解消済みの行はない。

### 行外の追記(9 件。冒頭の版行と改訂履歴の両方に載せた)

(1) 3.4 `queries/params.ts`(B-12)。(2) 3.4 `invalidation.ts` の `useInvalidatingMutation`(実装で確定。B-12)と 404 のキャッシュ破棄 `discardSourceQueries`・`useDiscardSourceQueries`・`keys.documents.ofSource`(確定。B-15。0022 の 1 章。破棄の範囲は実装判断)。(3) 3.6 `DetailCard`(S2・S3・S4・J2・O1 が使う)。(4) 3.9 sources の補助ファイルと「補助ファイルは網羅しない」の注記。(5) 3.9 sources のフォーム関連の行(`SourceFormAlerts` の書き直し、`fromSettings.ts` の読めない cron の明示選択=B-41)。(6) 2.1 冒頭と 7 章冒頭の「『案』『作らない』は設計タスクの制約」の注記。(7) 8.1 の「v0.7 の読み方」。(8) 8.5 の I-138。(9) 8.8 の CI の記述(Issue #56 で実装済み)。

### 決定の区分

確定(ユーザー決定): FMOD-U-8(`tests/integration` を作らない)、B-35(S2 の「ロックを解放…」が `status` に依存しない)、B-43(S2 の「最終更新+更新」と案 A。2026-11-29・2026-12-01)、B-49 の前半(J2 の出し分けを EP-02 の現在の状態で決める。選択肢 ①)、B-41・B-15。`precheck` 単独は「実装で確定。単独のユーザー確認の記録なし」(0031 は B-49 を分割していない)。B-10・B-40・B-52 は「ユーザーのレビューのコメントへの対応」(B-40 は置き場所が実装担当の判断で出し分けが対応。B-52 は F に反映先なし)、B-56 は「ユーザー未確認」。B-3・FMOD-U-11 は 0030 が「ユーザー」と記録(0031 の個別確認の対象外。FMOD-U-11 は 0022 の 1 章にユーザー決定「現状維持」の記録あり)。

### F v0.7 のレビュー(Critical 0・Important 6)と対応

| 指摘 | 対応 |
| --- | --- |
| `SourceFormAlerts` の `resendDisabled` を「保存中は押せない」と書いた誤り(実装は `isSubmitting` と `resendDisabled`(入力が直前に送った内容と違う)を別に持つ。`SourceFormAlerts.vue:27-31,132`)。この行の書き換えが行外の追記に載っていなかった | 直した。行外の追記に追加 |
| 3.3 の jsdom の baseUrl の「未確認」が 7.1 と矛盾 | 直した |
| B-43・B-49 のユーザー決定を「実装で確定」と過小に書き、E と食い違い | 確定に直した(`precheck` は限定) |
| B-40 の帰属が E のレビューと同じ誤り | 直した |
| 8.9 の「状態の列を足した」が実体と違う | 直した |
| `client.ts` の冪等性の説明が設計時のまま(実装は `error.exists(toApiError)`。`client.ts:148`) | 直した |

Suggestion 10 件(3.3 の応答の表に 2 行追加と U-22 の結果、「14 EP」の注記、設計タスクの制約の注記、`invalidation.ts` の追記、補助ファイルの方針、記録番号の読み方の定義、B-10 の表現、FMOD-P-17 の確度、`useCronTimezone.ts` の export 名ほか)と Nitpick も対応。**S-9 は、メインエージェントの指示(「`queries/meta` の `useCronTimezone` を使う」)が実装と違っていたので、担当が実装どおりに直した**(`composables/useCronTimezone.ts` の export は `useCronTimezoneState`。`useMetaQuery` を使い、`queries/meta.ts:27` の `useCronTimezone` とは別の関数)。

## 3. メインエージェントの検証

F v0.7: 表の列数の不一致 0、コードフェンス 8 個(対)。実装との照合: `useCronTimezoneState`(`useCronTimezone.ts:7`)、`useMetaQuery`・`useCronTimezone`(`meta.ts:10,27`)、`discardSourceQueries`・`useDiscardSourceQueries`・`useInvalidatingMutation`(`invalidation.ts:68,80,122`)、Dockerfile の `COPY tests`(:38)、`client.ts:148`、`SourceFormAlerts.vue:27-32,132`、`tests/support/setup.ts:19`。2.1 の木と `find` の突き合わせは担当とレビュアーが差異 0 を確認(私は `queries/`・`lib/`・`shell/`・`api/` の実ファイルがすべて F に記載されていることを確認)。E v0.6: 列数の不一致 0。

## 4. 実装側の既知のずれ(コードのコメントのみ。この PR では直さない)

`apps/web/tests/support/setup.ts:14` のコメントが「interceptor 2 つ」のまま(実際は request・response・error の 3 つ)。次にコードを触る PR で直す(#48 などで確認)。設計書側は E・F とも「3 つ」と正しく書いている。

## 5. 未対応事項・次のアクション

- E の追加修正(レビュー対応後の差分)と F v0.7 の修正を `document-reviewer` で再確認(Important の修正後なので。範囲は修正差分)。
- 機能設計 v0.4 は、メインエージェントが作成(0011)。レビューは E・F の再確認に含める。
- PR-2 の作成(本文に、E・F・機能設計の内容、決定の区分、ユーザー確認が要る点があればそれ)。
- 持ち越し: B v0.5(`admin-api-v0.5.md` L1082・L1472)の `LORELEY_API_WEB_DIST_DIR`(フェーズ 4 の B v0.6)。documents・jobs の補助ファイルは F に載せない方針(3.9 冒頭の注記)。E 10 の「テストコード・設定ファイルは作らない」の注記(E の次の改訂)。
