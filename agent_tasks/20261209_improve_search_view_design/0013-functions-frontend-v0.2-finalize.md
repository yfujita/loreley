# 0013 D1・D2: 機能設計 v0.2・フロントエンド設計 v0.2 の確定(VR-8〜11 と調査の反映)

- 作成日: 2026-12-10
- 担当: `system-designer`(同じエージェントを再開)。報告をメインが検証して記録。根拠は 0011・`research/link-and-asset-specs.md`(R4)。

## 変えたファイル

- `docs/v0.x/system-design/ui-search/ui-search-functions-v0.2.md`(271 行)
  - 区分: SF-K-3・SF-P-9・21・22・24 = 確定(VR-11)、SF-P-23 = 確定(VR-9。見出しはリンクにしない青いテキスト)、SF-K-11 新設 = 確定(VR-8。`url` を書くコネクタができたときに効く。実装とテストはモックのデータ)。SF-U-8 は解消、SF-U-9 は解消した点 (1)〜(5) と残る点 (a)〜(c) に分けた。
  - 3.4.2: `try { new URL(url) } catch` で書く(`URL.canParse`・`URL.parse` は対象ブラウザで使えない)。推測を R4 の根拠に置き換え。Chrome 154 以降の http の公開サイトへの警告の補足。
  - 9 章: URL の判定の期待値を固定(12 行)。解析できない値と Punycode の具体値は「実装で固定」。
  - 7.2: 申送案-k を新設(システムデザイン v0.10 の 298・386 行「`url` / `path` 原文への参照(表示用/表示のみ)」を次の改訂で直す。VR-11)。
- `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.2.md`(244 行)
  - SFE-P-27〜32 = 確定(VR-11)、SFE-P-33 = 確定(VR-10)。`VBtn` の既定 `type="button"`・`VMenu` は body 側に描かれる(R4)ので `SourceMenu` に `attach` を指定しない、を追記。`MascotStateBlock` を消し `StateBlock` のスロットに。SFE-U-14 は解消。SFE-U-12・15 は確認済みと残る点に分けた。

## メインの検証

- 両文書に「案」の区分が残っていない(凡例の行だけ)。
- `git status`: 新規ファイルのみ。v0.1・PD・UI・コードは変えていない(報告と一致)。

## 残る未決(実装時に確かめる)

- SF-U-9 (a)〜(c)・SFE-U-15(実装で固定する期待値、ブラウザの HTTPS への切り替えの実際)、SFE-U-6(ピルの検索欄のフォーカスの二重)、SFE-U-11(隠した h1 を Playwright が待てるか)、SFE-U-12(画像の出力名)、SFE-U-13(画像の import と ESLint のゾーン)。
- UI 側で未確定の案(h1・結果の区切り・顔をエラーにも使うか)は、SFE は UI を参照するだけ。

## 文言

- SF・SFE は新しいタブの読み上げの文言を固定せず、UI 仕様書を正とする。UI(0012)は「(別タブで開く)」(Admin の `apps/web/src/admin/shell/ExternalLinks.vue:26-29` と同じ)を案として採った。system-designer の推奨も同じ。ユーザー確認待ち。

## 申し送り(まとめ)

- 申送案-g(UI。ほぼ反映済み)、申送案-h(Search API の SAPI-P-44 の対象に `url`・`path`)、申送案-i(実装タスク 1〜4 の要件定義: v0.2 を最新とし、リンクの機能とテストの観点を加える)、申送案-j(Admin の `toSafeExternalUrl` と `rel`)、申送案-k(システムデザイン v0.10)、RF-17・RF-19。

## 次にやること

- ユーザーに残りの案と、モックへの納得を確かめる。
- 納得の後、D4・P4(`document-reviewer`・`web-ui-reviewer`)、P5(`task-reviewer`)。
