# 0016 P5 レビュー(R-S・R-X・R-UI)

## 実施した作業

- 3 本のレビューを並列に実施した。比較基準は基準 SHA `c77897603c148cba8e02cea130888421c5baf6bc`(E・F は前版との `git diff --no-index`)。
- R-UI 用に静的 HTTP サーバーを `127.0.0.1:8765`(`docs/v0.x/ui-design/mockups`)で起動した(レビュー後に停止する)。
- code-reviewer・test-reviewer は 0002 の 5 章のとおり省略(成果物は文書と静的モックだけで、`apps/` のコード・テストを変更しない)。

## 結果の要約

| レビュー | 担当 | 判定 | Critical | Important | Suggestion | Nitpick |
|---|---|---|---|---|---|---|
| R-S(SF・UI・SFE・DS v0.3) | document-reviewer | 軽微な修正で可 | 0 | 4 | 5 | 7 |
| R-X(E v0.7・F v0.9・A の追記) | document-reviewer | 軽微な修正で使える | 0 | 1 | 4 | 6(+参考 1) |
| R-UI(モック) | web-ui-reviewer | 修正後可 | 0 | 2 | 3 | 7 |

## Important の一覧

- R-S-1: SFE 5.6・SFE-P-23 の「同じ URL なら `refetch()`」は `enabled: false` を無視するため、未入力で Enter を押すと SEP-01 が呼ばれる(SF-P-1 違反)。`refetch()` は検索対象のときだけにする
- R-S-2: SF に P2・P3 に委ねたままの記述が残っている(3.2 の「すぐに再検索」、スコア・要約・プレビュー・パラメータ名・前の結果など)。決定先を追記する
- R-S-3: 0 件の「虫眼鏡」アイコンが `icons.ts` と UI 11.1 の「足すもの」(VG2-4 で承認)に無い。`mdiMagnify` を足すか、既存の `mdiFileSearchOutline` を使うか → ユーザーに確認
- R-S-4: SFE 11 章に「案」、12.1・12.2・16 章に「推奨」の表記が残っている
- R-X-1: A の HO-96 の要約に ST-5(`statusMaps.ts`・`icons.ts`)と ST-7(`setup.ts`・`globalSetup.ts`)が抜け、9.2.17 の冒頭が「内容の正本は本節」としていて SFE 16 章と正が割れる
- R-UI-I-1: フォーカス中のボタンを native の `disabled` にするとフォーカスが body に落ちる(実測)。「続きを読み込む」「再試行」は送信中 `aria-disabled` にする(DS v0.2 4.15 の前例)
- R-UI-I-2: 長い `source_id`(最大 256 文字)でデータソースの行がはみ出し、結果の行では省略記号で切れる。折り返すようにする

## 主な Suggestion・Nitpick

- R-S: 関連文書の表の版(E v0.7・F v0.9・DS v0.3)、SF・SFE に HO 番号の対応、SEP-02・03 の想定外の 4xx の文言、非 JSON の 4xx の再試行の矛盾、最後の続きの読み上げ文、SFE の細かい表記(「次の 3 つ」→4 つ、推測→事実、RF-16・I-175 の状態)、SF-P-18 の要約にタイムアウト、モック `#state-no-sources` の注記、`max_length` の送り方の記述の揃え
- R-X: SFE-U-9・10 を HO-101 に、A の改訂履歴の節番号(HO-49 は 9.2.10)、E・F から HO-96・97 への参照、E・F の DS v0.3 と F 3.2 の `statusMaps`・`icons`、未来形の記述、E 1.3 の列挙、E 10.2 の `baseURL` の書き分け、F の R13 の範囲、HO-85 の「S v0.2」、FARC-U-17 と FMOD-U-7 の「決める場所」の揃え、SFE の関連文書の版
- R-UI: プレビューのダイアログの高さ(S-1)、`aria-busy` の内側の status(S-2)、見本の不足(S-3: SEP-03 失敗+URL の選択あり、未登録で 0 件)、N-1〜N-7(プレビューの出典の行、`h2` の `tabindex`、`role="status"` の常設、`autocomplete`、ページ番号の数、回転の印、見出しの 1 字送り)

## 確認できたこと(指摘なし)

- PD 4.6・S v0.2 との整合、ゲート 1〜3 の反映、4 文書間の数値・文言の一致、トレーサビリティ、スコープ順守、SFE が参照する実ファイルの行
- E・F・A の差分は改訂履歴どおり、既存 ID・決定は壊れていない、「現行の実装は未変更」は事実、申し送りはすべて HO に入っている
- モック: 26 状態すべて、320〜1280px で横スクロールなし、コントラスト基準を満たす、外部通信なし、DS トークン一致、Tab 順が仕様どおり。前回懸念のプレビューの見本(820px・「続きを読み込む」)も解消

## 次にやること

- P6: ユーザーに R-S-3(アイコン)と、承認済みの見せ方に関わる修正(R-UI-I-1・I-2)を確認する(ゲート 4)
- 担当を分けて修正: system-designer(SF・SFE)、document-writer(E・F・A)、web-ui-designer(UI・モック・DS v0.3)。修正後に指摘したレビュアーで再レビュー
