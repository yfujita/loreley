# 0014 フェーズ 6: S3 データソース登録・S4 編集(中間 UI レビュー 2 を含む)

作成日: 2026-11-29 / 工程: 実施(フェーズ 6 完了)
ブランチ: `feature/implement-admin-view-source-form`(PR #28 マージ後の `main` = `6b61134` から作成)/ 比較基準: `6b61134` / 終了時 HEAD: `cc25287`(本記録のコミットは含まない)

## 1. 実施した作業の概要

0002 フェーズ 6 に従い、S3(登録)・S4(編集)のスタブを本実装に差し替えた。`code-implementer` が実装し、`code-reviewer`・`test-reviewer` を並列に実施して Important 3 件(いずれもテスト不足)と Suggestion を修正した。続いて専用 compose 環境で中間 UI レビュー 2(`web-ui-reviewer`。S1〜S4・DLG-1/2/5)を行い、Important 2 件ほかを修正して再確認した。フェーズ 5 の画面・ダイアログは、ここで初めて UI として確認した。

## 2. コミット

| コミット | 内容 |
| --- | --- |
| `f1ee0c7` | 実装(フォーム一式・form-parts・S3・S4・失敗時の invalidate・テスト) |
| `464df5d` | コード・テストレビューの修正 |
| `463df18` | 中間 UI レビュー 2 の修正(エラー要約の追従・小数桁の文言・FARC-U-13 ほか) |
| `cc25287` | 再確認で見つかった DLG-1 の拒否アラートの狭幅の崩れ |

## 3. 主な変更ファイル(`apps/web/` 配下)

- **フォーム**: `src/admin/features/sources/form/`(`connectors/fileSystem.ts`・`sourceFormModel`・`fromSettings`・`toRequest`・`rules`・`fieldMap`・`fieldIds`・`serverErrors`)、`composables/{useSourceForm,useSourceEditPage}.ts`、`components/{SourceForm,SourceFormAlerts,SourceEditView}.vue`、`pages/{SourceCreatePage,SourceEditPage}.vue`
- **共通部品**: `src/admin/components/form-parts/{PatternListInput,SettingSwitch,FormDisclosure}.vue`、`templates/FormPage.vue`(`sectioned`・`tag`)、`shared/ui/FormField.vue`(`help` スロット)、`lib/validation/rules.ts`
- **invalidate**: `queries/invalidation.ts`・`keys.ts`(`keepEditQueries`・`isSourceEditKey`)、`api/errors/describeError.ts`(`existingSourceStatus`)
- **UI レビューの修正**: `LockStateCard.vue`・`SourcesTable.vue`・`KeyValueList.vue`・`dialogs/OperationFailureAlert.vue`
- **テスト**: 各 `*.test.ts`、`tests/e2e/sourceForm.spec.ts`(新規 19 件)・`sources.spec.ts`、`tests/support/sourceFormPages.ts`

## 4. 決定事項

1. **0011 5 章最終行(失敗時の invalidate と S4 の編集用クエリ)= 案 a**(メインエージェントが決定)。`invalidateAfter` に `keepEditQueries`(`predicate` で `['sources','edit',*]` を除外)を足した。レビュー対応で、成功時も同じにした(S4 は成功後に S2 へ遷移するため、不要な EP-02 と、再取得失敗でフォームが外れる一瞬を避ける)。テストで固定(一覧・S2 は従来どおり再取得、編集用は再取得も無効化もしない)。
2. **FARC-U-13(ユーザー決定。2026-11-29)**: 9 桁の入力制限は維持し、超える既存値があるときは専用エラー「999,999,999 以下の整数で入力してください」(TTL の日・秒、最小件数)を出して保存できないようにする。S4 は初期表示から該当項目にエラーを出す。値は丸めも切り詰めもしない。2^53 を超える値は JSON のパース時点で精度が落ちる(**未対応。対象外**)。
3. **S2 の更新手段(ユーザー決定。2026-11-29)**: 設計を見直す。S1 と同様に手動の「更新」ボタンと最終更新日時の表示を足す。画面表示時・操作後の再取得は維持。定期的な自動更新、フォーカス時・再接続時の再取得は行わない。更新中・再取得失敗は既存の共通仕様に従う。関連する設計書も追従させる。**対応はフェーズ 10 まで**(現フェーズでは触らない)。
4. **しきい値の小数第 3 位の文言**(メインエージェントが決定。設計に文言がない): 「小数は第 2 位までで入力してください」(S3・S4 共通。要約と項目で同じ文。サーバーの `format` も同じ文に対応づけ)。
5. **エラー要約は現在のエラーに追従**(UI レビュー I-1)。DS 4.6 は更新の有無を規定していない。直した項目は要約から消え、件数が減り、0 件で消える。再フォーカスは送信時だけ。

## 5. 設計との差異・判断(設計書は改訂しない。Q2。追従は別タスクへ申し送り)

1. **カード構成と幅**: DS 6.3(640px・1 カード)と sources 2.2・モック(4 カード・720px)が食い違う。画面仕様に従い `FormPage` に `sectioned` を足した。
2. **丸めの注意**: F 3.9 は `SourceFormAlerts` に置くが、E 7.7(項目の下)に従い、しきい値欄の `help` に出す(`FormField` に `help` スロット)。
3. **S4 の削除中**: 全入力欄を disabled にしたフォームを再利用(モックの簡略版ではない)。
4. **`data-testid` の位置**: Vuetify は `data-*` を入力欄の root に付ける。テストは `id` かラベルで引く。
5. **反映の注意アラート**: 仕様の `role="note"` ではなく、`PageAlert` の「静的な注記は role なし」に合わせた。
6. **cron**: 前後の空白を除き、空は `null`。`unavailable.schedule_cron=malformed` のときは空にして警告だけ(必須にしない)。
7. **`connector_config`・種別が読めない・`file_system` 以外**: フォームを出さない。
8. **S4 の `status=null`**: フォームを出す(直接 URL で開いた場合)。判定はサーバーの 409 に任せる(`sourceActions` が「編集」を出さないこととの整合は未確認)。
9. **サーバーエラーの消去**: 「失敗時の値との比較」による導出(元の値に戻せば再び出る)。パターン行は件数が変わったら添字がずれるので、その一覧のエラーを全部消す。比較基準は送信直前の値。
10. **`describeError.existingSourceStatus`**(409 `source_already_exists` の `details.status`)。
11. **複数行の貼り付け**: sources 2.3.2 の案を実装(空の行なら 1 行目から、入力がある行なら下に足す。上限超過分は切り捨てない)。
12. **`config_invalid` の固定文**: Crawler の `config.py`・`patterns.py` の固定文を完全一致で対応づけ。上限は既定の 1024 バイト・100 件で、設定が違えば上部アラートに落ちる。
13. **S3 の結果不明の「もう一度登録」**: 直前に送った内容と送信時の識別子で再送する(E 6.5 の「同じ内容の再送は安全」。送信後の編集は送らない)。
14. **コンポーネント破棄後・`NavigationFailure`**: 破棄後は `router.push` しない。`push` が失敗したら `isCompleted` を戻す。
15. **FormPage の stale アラートと次の要素の間隔**: 実測 16px(S2 と同じ。固定のテストは置かない)。
16. **ビルドサイズ(FMOD-U-11)**: JS 718.92KB・CSS 395.06KB(未圧縮)。フェーズ 5 の JS 658.08KB・CSS 380.32KB から +60.84KB・+14.74KB(VExpansionPanels・VSwitch・VSelect ほか)。

## 6. 検証(メインエージェントが各段階で再実行。`apps/web`)

最終(HEAD `cc25287`): `gen:api:check`・`typecheck`・`lint`・`format:check`・`build` 成功。`npm run test` 140 ファイル・**2366 件**(フェーズ 5 後: 2064 件)、`npm run test:e2e` **243 件**(223 件)成功。5173・15173 は空き。

## 7. レビュー結果

- **`code-reviewer`**(`6b61134..f1ee0c7`): Critical・Important なし。Suggestion 6(破棄後の push、snapshot の基準、成功時の invalidate、`source_deleting` のフォーカス、IME の Enter、FARC-U-13)、Nitpick 4。FARC-U-13 以外と、確認リンクの送信時の `sourceId`・未使用定義・`NavigationFailure` を修正。しきい値の丸め注意の出し分けは見送り。
- **`test-reviewer`**: Critical なし、Important 3(S4 の ID 切替が `:key` を検証していない、UI の入力欄からリクエストへの配線、取得時点で削除中の S4)。変異 36 件のうち 26 検出。Important と S-1〜S-3、N-2・N-5・N-6 を修正し、変異で検出されることを確認。見送り: S-4(詳細対応表の表駆動化)、S-5(30ms 待ち)、S-6・N-1・N-3・N-4(重複・内部構造の整理)。
- **再レビューは省略**: Important はテストの不足だけで、追加テストが変異で守られているため(0013 と同じ判断)。
- **中間 UI レビュー 2**(専用 compose 環境の実 API。S1〜S4・DLG-1/2/5。375・768・1280px): Critical なし、Important 2(I-1 要約が追従しない、I-2 小数第 3 位の文言)。修正後に再確認し、I-1・I-2・FARC-U-13・S-2/3/5/6/7・N-1・N-2 が直ったこと、退行がないことを確認。再確認で見つけた Important 1(DLG-1 の拒否アラートの値が 414px 以下で潰れる。フェーズ 5 からの既存)は `cc25287` で修正し、375px の E2E を追加(修正なしで落ちることを確認: 値の幅 15.6px)。**この最後の修正は、専用環境の web を作り直しての実機再確認をしていない**(E2E の実ブラウザ測定で代替。環境は次の 8 章のとおり後始末済み)。

## 8. 専用 compose 環境(0003 3 章)

`loreley-adminview`、ポート 19200・18000・18090(127.0.0.1)。起動は 2026-11-29 06:39。事前確認(既存のコンテナ・ボリューム・ネットワークなし、ポート空き)と展開結果の確認の後に起動。UI レビューで作ったデータ: `uireview-a`・`uireview-noroot`・`uireview-new1`(削除したものは `uireview-del`)。再確認後に `down -v --remove-orphans` で後始末し、ラベル `loreley-adminview` のコンテナ・ボリューム・ネットワーク・専用ディレクトリが残っていないことを確認した。別プロジェクトの停止中のコンテナ(opensearch)には触れていない。

## 9. 実装時確認事項の結果

- **FARC-U-13**: 上の 4 章 2。
- **Form テンプレートの stale アラートの間隔**: 16px(5 章 15)。
- **`VExpansionPanels` の `eager`**: 閉じたまま送信しても検証対象になり、エラー要約のリンクが開いてから項目へフォーカスすることを E2E と実機で確認(S3)。
- **`hide-details`**: S3・S4 の入力欄に付与。空の `role="alert"` が 0 件であることをテストで確認。

## 10. 未対応・申し送り

- **フェーズ 10 まで**: S2 の「更新」ボタンと最終更新日時の表示(4 章 3)と、関連設計書の追従。**UI レビュー S-1**(クロール起動直後に S2 が「実行待ち」「まだクロールしていません」のまま矛盾する)は、この更新手段で解消する。
- **フェーズ 10**: 実機で `config_invalid` の固定文の照合、Nginx 経由の 1 MiB 超(413)、EP-14 の `cron_timezone`、Firefox・Safari(IME の Enter、`VExpansionPanels`)、320px、実機のスクリーンリーダー、`⋮` メニューの role(`listitem` → `menuitem`)、S4 の `status=null` と「編集」の整合、S1・S2 の `OperationFailureAlert` の 375px(DLG-1 以外)、EP-11 の文書一覧が 0 件だった件(フェーズ 8)。
- **UI レビューの見送り(Suggestion・Nitpick。フェーズ 10 の最終レビューで取捨)**: パターン貼り付けの途中の空行(S-4。仕様 2.3.2 の 1:1 のため現状維持)、入力途中のフィールドから「登録」を押すと最初のクリックがブラーのエラー文のずれで空振りしうる(既存)、要約の同じ文のリンクが項目を区別できない、375px の要約の 1 文字折り返し、S2 の値側の語中の折り返し、上限超過の貼り付けのアナウンス文言、削除受付スナックバーの文言(0011 と同じ)、スイッチの警告文が太字、送信中の `role=status` の重複、DLG-5 の `released=false` の本文、S4 削除中の取得元パス欄の枠(E2E 画像のみで確認)。
- **フェーズ 7 の前**: 4 ダイアログの重複の共通化(0011・0013)、J2・X1 の `notfound` の再取得 404(0013 4 章)。
- **設計書の追従改訂の申し送り候補(フェーズ 11)**: 上記 5 章の 1〜16、4 章 2〜5(FARC-U-13、小数桁の文言、要約の追従、S2 の更新手段)、リース期限の文の形(「…がロックを保持しています。リース期限: なし(実行待ち)」)、TTL・しきい値・最小件数のヘルプの単位、取得元パスのヘルプ「末尾の「/」は無視されます」(保存値は「/」付きのまま)。
- 0011・0013 の見送りは引き続き有効。

## 11. 次のアクション

- ユーザー: 本ブランチの push と PR の作成・base(`main`)を指示する(指示を受けるまで行わない)。
- フェーズ 7(J1・J2・DLG-3・DLG-4)。開始前に 4 ダイアログの共通化を検討する。比較基準は本記録のコミットの SHA。
