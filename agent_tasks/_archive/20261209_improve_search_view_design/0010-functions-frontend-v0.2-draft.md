# 0010 D1・D2: 機能設計 v0.2・フロントエンド設計 v0.2 の起草

- 作成日: 2026-12-10
- 担当: `system-designer`(STATUS: NEEDS_USER_INPUT)。報告をメインが検証して記録。根拠は 0007 の VR-4〜7。

## 作ったファイル(いずれも差分版・新規)

- `docs/v0.x/system-design/ui-search/ui-search-functions-v0.2.md`(263 行)
  - 冒頭に「覆した確定済みの判断」の表(SF-K-3、SF-P-9 の出典の部分、3.4 の「出典を遷移させない」とその導出、1 章の自動リンク化の根拠、3.5 の「唯一の手段」、SF-13)。
  - 区分: SF-K-3(変更)= 確定(VR-4)、SF-K-10(新しいタブ)= 確定(VR-7)、SF-P-21〜24 = 案、SF-U-8・9 = 未決。0007 の「メインの解釈」(対象は `url` だけ)は、ユーザー未回答のため案として扱った。
- `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.2.md`(241 行)
  - v0.1 4.3 の「上部バー 48px」が UI v0.2 と食い違うことと、URL の検査の置き場を決める必要から作成。SFE-P-27〜34(案)・SFE-U-11〜15・RF-17〜19。データ取得・URL・Query・エラー・依存ルールは変えていない。

## メインの検証

- **SF-U-8 の事実を確認した**: コネクタはファイルシステムだけ(`apps/crawler/src/loreley_crawler/connectors/` に `filesystem` のみ)で、`connectors/filesystem/fetch.py:156` が `url=None` を入れている。**現在の実データでは、タイトルはリンクにならない**。リンクが出るのは `url` を書くコネクタができてから。ユーザーが承知しているかは未確認。
- `git status`: 新規は指定の 2 ファイル。v0.1・PD・UI・Search API・コードは変わっていない。

## ユーザーの確認が要る案(推奨を先頭)

1. SF-P-21 リンクの条件と範囲: 対象は `url` だけ(`path` は対象外)。リンクはタイトルの文字だけ(出典の行・行全体はリンクにしない)。`extract_failed` の行も条件を満たせばリンク。条件を満たさない `url` は理由を示さずテキスト。
2. SF-P-22 安全対策: `new URL(url)`(基底 URL なし)で解析し、`http:`/`https:` だけ許す(`startsWith` は使わない)。`href` は解析後の `URL.href`。`target="_blank" rel="noopener noreferrer"`(Search の URL に検索語 `q` があるため Referer を送らない)。書き換え・ホストの許可リスト・確認ダイアログなし。`http:` もリンク。認証情報つきの URL も除かない。
3. **SF-P-23 プレビューの見出し: SF は「リンクにしない」を推奨、UI(0009)は「リンクにする」を推奨で食い違う**。SF の理由: 見出しはダイアログの名前で、開いたときのフォーカスの移動先。閉じると同じ行のボタンに戻るので、原文へのリンクはすぐ近くにある。
4. SFE-P-27 検査の置き場: `search/lib/externalLink.ts` の `toLinkHref`。Admin の `toSafeExternalUrl` は共有しない(SR-1 で import できない・元の文字列を返すので振る舞いが違う・数行)。
5. **SFE-P-33 状態ブロックの顔: SFE は `shared/ui/StateBlock.vue` に `illustration` のスロットを足すことを推奨、UI v0.2 11.1 は Search 側の薄いラッパーを推奨で食い違う**(今の `StateBlock` にイラストを差し替える口がなく、ラッパーは中身の複製になるため)。
6. SFE-P-28〜30 画面構成: `data-view` は正規化後の URL の条件から純粋関数 `viewOf` で導く。`form` と入力欄は作り直さない。`SearchForm` は `header` のスロット、`SourceFilter` は `form` の中。
7. SFE-P-31 画像: `src/search/assets/mascot/` に静的 import(5 点。rider は置かない)。
8. SFE-P-32 白い地: Search のルートの CSS で `surface`。共有テーマの `background` は書き換えない。
9. SF-P-24・SFE-P-34 テストの観点(URL の判定の 10 行の表など)。

## 外部調査の論点(SF-U-9・SFE-U-15)

- `target="_blank"` の `noopener` の既定、`rel="noreferrer"` の効果、https の画面から http への新しいタブの遷移、WHATWG URL の解析(`new URL('http:foo')`・空白・制御文字)、Vite の画像の静的 import と `assetsInlineLimit`、Vuetify 4.3.4(`VBtn` の既定の `type`・`VMenu` の `attach`・ピルの `VTextField` のフォーカス)。
- system-designer の見込み: どの結果でも対策の内容は変わらない(理由の書き方とテストの期待値が変わる)。メインが `web-researcher` に依頼した(出力先 `research/link-and-asset-specs.md`)。

## 申し送り(報告より)

- PD v0.22: 判定の正本は SF v0.2 3.4.2(申送案-f)。
- UI v0.2: 申送案-g(5.6 の「リンクにしない」の改訂・新しいタブの文言(Admin の前例は「(別タブで開く)」)・`aria-labelledby` に新しいタブの文を混ぜない・フォーカス順・フォーカス時の下線・プレビューの見出し・`data-testid`)。多くは 0009 で反映済み。文言の揃え(「新しいタブで開きます」と Admin の「別タブで開く」)は要確認。
- Search API: SAPI-P-44 の対象に `url`・`path` がない(申送案-h。今回は変えない)。
- 実装タスク 1〜4: v0.2 を最新とし、リンクの機能とテストの観点を加える(申送案-i。要件定義はユーザーが書く)。
- Admin: `toSafeExternalUrl` は元の文字列を返し `rel` は `noopener` だけ。揃えるかは別タスク(申送案-j)。

## 次にやること

- ユーザーに上の案(特に SF-U-8 の事実、3 と 5 の食い違い)を確認し、回答を「確定済みの回答」として `system-designer`・`web-ui-designer` を再呼び出しする。
- その後 D4(`document-reviewer`)で PD・SF・SFE・UI の整合を確認する。
