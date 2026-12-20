# Search View フロントエンド設計書 v0.2(差分版: タイトルのリンクと UI v0.2 の画面構成)

- 版: v0.2(**差分版**。v0.1 に対する変更だけを書く。記載のない事項・節・ID は `ui-search-frontend-v0.1.md` のまま。読む順は v0.1 → v0.2)
- 更新日: 2026-12-21(同一 v0.2 内の更新。2026-12-13・2026-12-17 にも更新)
- 前版: `ui-search-frontend-v0.1.md`(変更しない)
- 状態: タスク `20261209_improve_search_view_design` の D2(作業記録 0007)。本書が新しく決めた判断 `SFE-P-27`〜`34` は、**作業記録 0011 の VR-10(SFE-P-33)・VR-11(それ以外)で、すべて推奨どおり確定した**。区分欄には「確定(VR-n)」と書く。v0.1 の SFE-P-1〜26 は確定(VG3-n)のまま。UI v0.2 の見せ方の残りの案も、作業記録 0014 の VR-12〜14 とモック全体への納得で確定した(h1 とラベル「キーワード」は視覚的に隠す、結果の区切りは余白だけ、顔は E1(0 件・未登録・エラー・404)、立ち姿は使わない、上部バー 72px・検索欄 48px・最大 640px、切り替えに動きなし、新しいタブの読み上げは「(別タブで開く)」、フォーカス時は下線なし、DS は変えない)。寸法・見た目の値は UI v0.2 が正で、本書は参照するだけ。SFE-P-35(Search 専用の色の実装の置き場。4.4)も、作業記録 0020 の VR-16 で推奨どおり確定した。**本書に「案」は残っていない**。
- 同一 v0.2 内の更新(2026-12-10。作業記録 0011 のユーザー回答 VR-8〜11 と、外部調査 R4(`agent_tasks/20261209_improve_search_view_design/research/link-and-asset-specs.md`)の反映): SFE-P-27〜34 の区分を確定にした。3.7・3.8・4.3 の推測を R4 の根拠に置き換えた(`URL.canParse` を使わないこと、Vite の資産の出力、`VBtn` の `type`、`VMenu` の描画先)。SFE-U-14 を解消し、SFE-U-15 を「解消した点」と「残る点」に分けた。プレビューの見出しはリンクにしない(VR-9)。
- 同一 v0.2 内の更新(2026-12-10。作業記録 0014 の VR-12〜14 と、`document-reviewer` の指摘(0016)の反映): UI 側で案だった見せ方が確定したので、「UI 側でまだ案」の記述を確定に改めた(状態・3.8・4.3・8・11 章)。4.4 に Search 専用の色 `#1A0DAB` と白い地の実装の置き場を書いた(SFE-P-35。案)。4.3 の `useDisplay` を使わない判断(SFE-P-36)の理由を書き、4.1 との関係を注記した。キャラクターを出す条件を明確にした。読み上げの文言を「(別タブで開く)」に揃えた。12.3 に `StateBlock` の変更を注記した。
- 同一 v0.2 内の更新(2026-12-11。作業記録 0020 のユーザー回答 VR-16): SFE-P-35(Search 専用の値は Search のアプリの全体に効く CSS のカスタムプロパティに置く)を推奨どおり確定にした(0 章・4.4・20.3)。内容は変えていない。
- 同一 v0.2 内の更新(2026-12-11。PR #109 のレビュー(作業記録 0026)): SFE-P-36 の範囲を、シェル・検索フォーム・結果の一覧の配置に限った。`VDialog` の `fullscreen` のように Vuetify の部品のプロパティを幅で変えるものは、v0.1 のとおり `useDisplay` の `width` を使う(4.3・20.3。v0.1 で確定した 600px 未満の全画面と矛盾していたため)。
- 同一 v0.2 内の更新(2026-12-13。Search View の画面実装タスク `20261208_implement_search_view_2_ui`。実装の事実と実測の反映。新しい判断・ID はない): (1) SFE-P-36 の「`useDisplay` を使うもの」に `VPagination` の `total-visible` を足した(600px 未満は 3。UI v0.2 5.7 のユーザーの決定。4.3・20.3)。(2) 5.3 の応答の形の検査は、実装では画面の表示・分岐に使う項目まで増やしたことを書いた(正は `apps/web/src/search/api/responseShapes.ts`)。(3) 8 章に、`VMenu`・`VDialog` の `close-on-back` を切ること(理由は実装で見つかった不具合)を足した。(4) 4.3 のキャラクターを隠す幅を UI v0.2 7 章の値(359px 以下)に追従させた。(5) 20.4 の SFE-U-12・15 と、v0.1 の SFE-U-6・7・10 の結果を書いた(20.4・20.6)。出典は同タスクの作業記録(番号は各箇所)。
- 同一 v0.2 内の更新(2026-12-17。Search View の配信のタスク `20261208_implement_search_view_4_delivery`。新しい判断・ID はない): 16 章に、配信の前提タスク ST-1・ST-2 を実施したこと、v0.1 16 章で未決だった配信の確認の手段(手動の手順)と確認の結果、v0.1 3.4・16 章の「Issue #99 が先」が前提でなくなったことを書いた。出典は同タスクの作業記録 0003・0004。
- 同一 v0.2 内の更新(2026-12-21。タスク `20261220_add_japanese_full_text_search`。PR #132。新しい判断・ID はない): Search API の `q` の最大長が 256 から **100 コードポイント**に変わった(S v0.3 の SAPI-K-26)。v0.1 の `q` の正規化・長さの判定の「256 コードポイント」(5.6 の 1 の `q`・「検索の実行」の行、5.9 の `normalizeKeyword`)は **100 に読み替える**。実装は `apps/web/src/search/lib/keyword.ts` の `MAX_KEYWORD_LENGTH = 100`。正規化の手順(前後の空白を除く → NFC → コードポイント数)と「長すぎる」ときの動きは変えない。v0.1 16 章の確認項目 6(414 の例)の「256 文字の `source`」は `source_id` の別の上限で、読み替えない。
- 改訂の要点:
  1. **タイトルのリンク**(機能設計 v0.2 の 3.4.1・3.4.2。確定(VR-4・VR-7・VR-11)): `url` の検査を Search の純粋関数 `search/lib/externalLink.ts` に置き、結果の行がその結果で `a` 要素とテキストを切り替える(3.7・11 章)。
  2. **UI v0.2 の画面構成**(UI v0.2 4 章。方向は確定(VI-1・VR-1・VR-3)。本書の構成の判断は確定(VR-11)。寸法は UI が正): シェルが「上部バー 48px+`main`」から「`header`(ロゴ+検索の `form`)+`main`」に変わる。未入力と検索後を、URL の条件から導く `data-view` で切り替え、`form` を作り直さない(4.3)。
  3. キャラクターの画像を Search のソースのアセットに置き、静的な `import` でビルドに載せる(3.8)。Search の地を白(`surface`)にする方法、状態ブロックの顔の置き方を決める(4.4・12.4)。
- **変更した節**: 0.2(ID の追加)・3.8(新設)・3.7(新設)・4.3(置き換え)・4.4(新設)・5.3(2026-12-13 の追記)・8(行の追加)・9.1・9.2(行の追加)・11(ディレクトリ構成の追加)・12.4(新設)・14(行の追加)・16(ST-5 の内容の追加。2026-12-17 に配信の実施の追記)・17(RF-17〜20)・20.1・20.3・20.4・20.6(行の追加)。
- **変えていない節**: 1〜3.6、4.1(起動の組み立て。ただし 4.1 の 2 つ目の箇条の「幅の切り替えは CSS のメディアクエリか `useDisplay` の `width` で書く」は、v0.2 でシェル・検索フォーム・結果の一覧について CSS のメディアクエリだけに限った。Vuetify の部品のプロパティ(`VDialog` の `fullscreen` と `VPagination` の `total-visible`)は `useDisplay` のまま。4.3 の SFE-P-36)・4.2、5 章(データ取得層。5.6 の URL のパラメータ・正規化を含む。2026-12-13 の追記の 5.3 と、2026-12-21 の `q` の最大長の読み替え(冒頭の箇条)を除く)、6 章(エラー処理)、7 章(状態管理)、10 章、12.1〜12.3(`shared/api` の移動。ただし 12.3「Admin への影響」の変わるファイルに、v0.2 で `shared/ui/StateBlock.vue` と `StateBlock.test.ts`(`illustration` のスロットの追加。12.4)が加わる)、13 章(依存ルール。新しいファイルは既存の層に入る)、15 章、18・19 章。**URL・Query・API クライアント・エラーの扱いは変わらない**。

### 関連文書と略号(v0.1 の表の差し替え・追加)

| 略号 | 文書 |
| --- | --- |
| SF | `system-design/ui-search/ui-search-functions-v0.2.md`(差分版。v0.1 → v0.2 の順に読む) |
| UI | `ui-design/search-view-v0.2.md`(差分版。モック `ui-design/mockups/search-view-v0.2.html`。画像 `ui-design/mockups/assets/search-view/`) |
| 0004〜0007・0011・0014 | `agent_tasks/20261209_improve_search_view_design/` の作業記録(UI v0.2 の申し送り・VR-1〜7・VR-8〜11・VR-12〜14) |

---

## 0. この文書について(差分)

### 0.2 ID 体系(追加)

- v0.2 で新しく決めた判断は `SFE-P-27` から、未決は `SFE-U-11` から続ける。他文書への反映点は `RF-17` から。
- 区分は v0.1 の 0.1 の凡例のまま。v0.2 で足した判断(SFE-P-27〜35)は、本書が設計し、ユーザーが推奨どおり確定したもので、ID の接頭辞を変えずに区分欄に「確定(VR-n)」と書く。ユーザーの確定(VR-n)は 0005(VR-1)・0006(VR-2・3)・0007(VR-4〜7)・0011(VR-8〜11)・0014(VR-12〜14)・0020(VR-16)の記録が出典。本書に「案」は残っていない。SFE-P-36 は、確定した UI の方針と v0.1 の判断から導いたもの(区分は「導出」)。
- 外部仕様の根拠 R4: `agent_tasks/20261209_improve_search_view_design/research/link-and-asset-specs.md`(2026-12-10)。

---

# 第 I 部 アーキテクチャ(差分)

## 3. ビルド・配信(差分)

### 3.7 タイトルのリンクの判定(新設。SFE-P-27。確定(VR-11))

- 置き場: **`search/lib/externalLink.ts`** の純粋関数 `toLinkHref(url: string | null): string | null`。SF v0.2 3.4.2 の判定(基底 URL なしの `new URL(url)`、失敗、スキームが `http:`・`https:` 以外、またはユーザー情報(`URL.username`・`URL.password`)が空でなければ `null`、通れば解析結果の `URL.href`。ユーザー情報の扱いは VR-17)。**`try { new URL(url) } catch` で書き、`URL.canParse`・`URL.parse` は使わない**(対象ブラウザの Chromium 119・Safari 16.4 にない。R4 の 3h)。スキームの比較は `URL.protocol`(小文字のスキーム+`:`。R4 の 3e)で行う。`search/lib/` の規則(SR-4。`vue` などを import しない)に入る。
- 使う場所: 結果の行(`ResultRow`)が、props の `url` を `toLinkHref` に通し、結果が文字列ならタイトルを `a` 要素、`null` ならテキストで描く(11 章)。部品の中で直接 `new URL` を書かない(判定の規則を 1 か所に置き、単体テストで固定する)。プレビューの見出し(`PreviewDialog`)はリンクにしないので、この関数を使わない(確定(VR-9)。SF v0.2 の SF-P-23)。
- **Admin の `toSafeExternalUrl` を使わない・共有しない理由**: (1) Search は `admin/` を import できない(SR-1)。(2) Admin の関数(事実: `apps/web/src/admin/shell/externalLinks.ts:21-29`)は検査は同じ方式だが元の文字列を返す。Search は解析結果の直列化を返す(SF 3.4.2 の 2)。`shared/lib` に移して共有すると、Admin の戻り値が変わるか、2 つの振る舞いを持つ関数になる。(3) 関数は数行で、二重に持つ費用が小さい(`setupVuetify` の数行の重複を受け入れた SFE-P-8 と同じ判断)。
- 採らなかった案: (a) `shared/lib/externalUrl.ts` に移して Admin と共有し、両方とも解析結果を返す — Admin の振る舞いの変更(外部リンクの `href` の値)がこのタスクの範囲外(SF v0.2 の申送案-j)。(b) API(Search API)が `url` を検査して、リンクにしてよいかの項目を返す — Search API を変えない(SF-K-5 と本タスクの範囲)。判定は表示の都合で、MCP の利用者には関係しない。
- 属性: `target="_blank"`・`rel="noopener noreferrer"`(SF 3.4.2 の 3・4)。値は部品の中の定数にする(`referrerpolicy` 属性は付けない。`noreferrer` で参照元ポリシーが `no-referrer` になり、`noopener` の効果も含む。R4 の 1c・1d)。新しいタブの印のアイコン(`mdiOpenInNew`)と視覚的に隠した文「(別タブで開く)」は UI v0.2 5.6.1 のとおり(確定(VR-12)。Admin の前例と同じ。事実: `apps/web/src/admin/shell/ExternalLinks.vue:26-29`)。`mdiOpenInNew` は既に `shared/theme/icons.ts` にある(事実: `ExternalLinks.vue:8` が import している)。

### 3.8 キャラクターの画像(新設。SFE-P-31。確定(VR-11))

- 置き場: **`apps/web/src/search/assets/mascot/`**。UI v0.2 1.4 の切り出し済みの画像(`docs/v0.x/ui-design/mockups/assets/search-view/`)のうち、使う 5 点(`mascot-jump.jpg`・`mascot-face-smile.jpg`・`mascot-face-pout.jpg`・`mascot-face-think.jpg`・`mascot-face-surprised.jpg`)を複製する。5 点すべてを置く(顔は 0 件・未登録・エラー・404 に使う E1。確定(VR-12))。`mascot-rider.jpg`(不採用の案 B)は置かない(モックからも消す。VR-13)。立ち姿(中央の大きな 1 点)は使わない(VR-12)。
- 読み込み: 部品(`search/components/MascotImage.vue`)が**静的な `import`**(`import jumpUrl from '@/search/assets/mascot/mascot-jump.jpg'`)で URL を得る。本番のビルドでは、ハッシュ付きの名前の URL になる(Vite 8.3.8 の文書。`build.assetsDir` の既定は `assets` で、`base: '/search/'` と合わせて `/search/assets/…`。R4 の 4a・4b)。`build.assetsInlineLimit` の既定は 4096 バイト(4 KiB)で、それより小さい資産は base64 でインライン化されるが、画像は約 16〜45 KB なのでファイルになる。実際の出力名・容量はビルドの結果で確かめる(SFE-U-12。Vite 8 は Rolldown に移ったので命名の細部は版で変わりうる。R4)。Nginx の `/search/assets/` の location(v0.1 3.4。`immutable` のキャッシュ)でそのまま配信できる。型は `tsconfig.app.json` の `types: ["vite/client"]` が画像の import を宣言する(事実: `apps/web/tsconfig.app.json`)。
- 採らなかった案: (a) `publicDir`(`src/search/public/`)に置いて固定のパスで参照する — ハッシュが付かず、Nginx の `/search/` の `no-cache` で毎回確認になる。v0.1 3.2 の `publicDir` を指定しない方針も変わる。(b) Base64 でインライン化 — JS が太り、初期表示が遅くなる。(c) モックの `docs/…/assets/` を直接参照する — `docs/` はビルドの対象外で、Dockerfile もコピーしない。
- 画像の容量は 1 点 100 KB 未満(UI v0.2 1.4)。ビルドの出力で容量とハッシュ付きの名前を確かめる(SFE-U-12)。
- 動的 `import()` は禁止(v0.1 13.2 の末尾)なので、状態ごとの顔の切り替えは、静的に import した URL の表から選ぶ(`search/components/` の中の定数)。

---

## 4. アプリ構成(差分)

### 4.3 シェル・画面の形と `document.title`(v0.1 の 4.3 を置き換える。SFE-P-24 は維持。シェルの構成は SFE-P-28・29。確定(VR-11))

**DOM の形**(UI v0.2 4.1。シェルは `search/components/SearchShell.vue`)

```text
SearchPage
└─ SearchShell(props: view)                     <div :data-view="view">
   ├─ header                                      banner
   │   ├─ SearchLogo(props: view)                ロゴ(見出しにしない・リンクにしない)
   │   ├─ MascotImage(未入力の検索欄の上。表示条件は下)
   │   └─ slot "search" ← SearchPage が SearchForm を入れる
   │        SearchForm                            <form role="search">。入力欄・「検索」・長さのエラー
   │          └─ slot "filters" ← SourceFilter    データソースの行(form の中。UI v0.2 4.1)
   └─ main
       ├─ h1「文書を検索」(視覚的に隠す。sr-only)
       └─ slot(既定)← 件数行・結果・状態・ページング
```

- **`data-view` の導き方**(SFE-P-29): `search/lib/searchParams.ts` に純粋関数 `viewOf(conditions): 'idle' | 'results'` を足す。`readConditions`(v0.1 5.6)の**正規化後の条件**で、キーワードがある(長すぎるキーワードを含む)かデータソースが 1 つ以上あれば `results`、どちらもなければ `idle`。`SearchPage` が `computed` で求めて `SearchShell` に渡す。
  - 正規化後の値で決める理由: URL の `source` が形式違いだけ(すべて除かれる)なら条件はなく、`idle`(SF-P-1 の未入力と同じ判定。SEP-01 の `enabled`(v0.1 5.6)と食い違わない)。
  - 長すぎるキーワードを `results` にする理由: URL から長すぎるキーワードを復元したときは、検索せずに入力欄にエラーを出す(v0.1 5.6)。UI v0.2 4.2 はエラーを上部バーの下に出すので、検索後の形で描く(UI v0.2 4.1「キーワードかデータソースが 1 つでも URL にあれば `results`」と同じ)。
  - 0 件・エラー・読み込み中でも条件がある限り `results` のまま。「データソースの選択を外す」・空のキーワードでの実行で条件がなくなったら `idle`(UI v0.2 4.1)。
  - 入力中の未実行のキーワードでは変わらない(URL の条件だけで決まる)。
  - データソースが未登録(SEP-03 が 0 件)で条件がないときも `idle`(UI v0.2 5.8 の未登録は未入力の形)。
- **`form` を作り直さない**(UI v0.2 11.3 の 8): `SearchForm` と入力欄に、`view` で変わる `key`・`v-if`・`v-show` の切り替えを付けない。形の違い(位置・大きさ)は `SearchShell` の `data-view` 属性に対する CSS だけで表す(`SearchForm` は `view` を知らない。検索欄の高さの違いは、`[data-view]` の子孫セレクタで当てる)。`SearchLogo` は `view` で大きさを変えるが、要素は作り直さない。これで、検索の実行で `idle` → `results` に変わっても、フォーカスを持つ要素は作り直されず、フォーカスは外れない(アプリはフォーカスを動かさない。Enter なら入力欄、「検索」をマウスで押したならボタンに残る。UI v0.2 5.2.3)。
- **`form` の中のボタン**: データソースの行(`SourceFilter`)が `form` の中に入るので、「データソースを選ぶ」「データソースの選択を外す」・アラートの操作など、送信しないボタンはすべて `type="button"` にする。Vuetify 4.3.4 の `VBtn` は `<a>` 以外で描くとき常に `type="button"` を付ける(`type` の props はない。R4 の 5a)ので、既定のままで満たす。`VBtn` に `type="submit"` を渡す箇所(フォームの「検索」を `VBtn` で作る場合)だけが送信する。部品のテストで、データソースの操作を押しても `submit` が起きないことを固定する(回帰の防止)。`SourceMenu` の中身(`VMenu`)は、`attach` を指定しなければ `document.body` 直下の `.v-overlay-container` に Teleport される(R4 の 5b)ので、`form` の DOM の外になり、メニューの中の操作が `form` を送信することはない。`SourceMenu` に `attach` を指定しない。
- **キャラクターを出す条件**(UI v0.2 1.4・5.8・7 章): `view === 'idle'` のときに出す。ただし **SEP-03 が成功して 0 件(データソースが未登録。未登録の状態ブロックを出している)のときだけ出さない**(顔の状態ブロックと重ねないため。UI v0.2 5.8)。SEP-03 の読み込み中・失敗のときは出す(未登録かどうかが分からないので、通常の未入力として扱う)。`results` のときは出さない。幅による出し分け(359px 以下で出さない・600px 未満と 600〜667px で 120px。同一 v0.2 内の更新 2026-12-13 で、以前の「約 340px 未満」から UI v0.2 の値に追従した)は UI v0.2 4.4・7 章の値で、CSS(メディアクエリ)で表す。
- **ナビ・Admin への導線を置かない**(確定(VG1-6))・ブランドをリンクにしない・スキップリンクなし: v0.1・UI のまま。
- **`document.title`**: v0.1 のまま(`searchTitle(conditions)`。SFE-P-24)。
- **幅の切り替え**: UI v0.2 7 章の値(1145・840・600px。v0.1 4.1 と同じ 3 つ)を CSS のメディアクエリで書く。1145px は、v0.2 で検索後の上部バーの 1 段 / 2 段の境にも使う。列の最大幅(720px。確定(VR-3))・検索欄の最大幅(640px。確定(VR-12))などの「Search の寸法」(UI v0.2 10 章)は、Search の部品のスタイル(CSS のカスタムプロパティ。`SearchShell` に定義)に置き、`shared/theme` のトークンにしない(UI v0.2 10 章「トークンではない」)。
- **シェル・検索フォーム・結果の一覧の、幅による配置の切り替えは CSS のメディアクエリだけで書き、`useDisplay`(JavaScript で幅を見る)は使わない**(SFE-P-36。導出)。v0.1 4.1 は「CSS のメディアクエリか `useDisplay` の `width`」のどちらでもよいとしていたが、v0.2 ではこの範囲を CSS だけに限る。理由: (1) UI v0.2 の幅による違い(上部バーの 1 段 / 2 段、列の幅、キャラクターの大きさと出し分け、結果の行の積み方。UI 7 章)は、すべて同じ DOM の位置・大きさ・表示の違いで、要素の有無・順序は変わらない。(2) 4.3 の「`form` を作り直さない」を守るには、幅で `v-if`・`key` を変えないことが要る。幅を JavaScript の値で持つと、テンプレートの分岐に使われやすい。(3) UI v0.2 7 章が「実装は画面幅のメディアクエリでよい」とし、モックもコンテナクエリ(CSS)で描いている。**ただし、Vuetify の部品のプロパティを幅で変えるもの**は、プロパティを CSS では切り替えられないので、v0.1 のとおり `useDisplay` の `width` を使ってよい。今あるのは、本文プレビューの `VDialog` の `fullscreen`(600px 未満。UI v0.1 11.1、v0.1 8 章の表の 3 の E2E)と、ページングの `VPagination` の `total-visible`(600px 未満は 3。UI v0.2 5.7。同一 v0.2 内の更新 2026-12-13 で追記。事実: `apps/web/src/search/components/ResultPagination.vue`)の 2 つ。この場合も、幅の値をシェル・`form`・結果の行のテンプレートの分岐(`v-if`・`key`)に使わない(ダイアログは `form` の外で、`body` 直下に Teleport されるので、作り直しの懸念はない。`VPagination` は `form` の外の部品で、番号の数だけを変える)。v0.1 4.1 の起動の組み立て(共有の `displayOptions` をそのまま渡す)は変えない。
- 採らなかった案: (a) 未入力と検索後で別の部品(`IdleView`・`ResultsView`)を `v-if` で切り替え、それぞれに `SearchForm` を置く — 入力欄が作り直され、フォーカスが外れる(UI v0.2 4.1 に反する)。(b) `data-view` をルーターの route で分ける(`/search/` と `/search/results`)— URL の形(v0.1 5.6。確定(SF-P-17))が変わる。

### 4.4 Search の地とタイトルの青(新設。地は SFE-P-32。確定(VR-11)。色の置き場は SFE-P-35。確定(VR-16))

値(地は `surface` の `#FFFFFF`、タイトルの青は `#1A0DAB`)の正本は UI v0.2 10 章(確定(VR-1・VR-6・VR-14)。DS は変えない)。本節は**実装の置き場**の正本。

**置き場(SFE-P-35。確定(VR-16))**: Search 専用の値は、**Search のアプリの全体に効く CSS** に置き、Vuetify のテーマ(`shared/theme` の `lightTheme`)にも、DS のトークンにもしない。

- 場所: `search/app/App.vue` の**スコープなしの `<style>`**(または `App.vue` が import する `search/app/searchRoot.css`)。Search のビルドにだけ含まれるので、Admin には効かない(別のビルド。v0.1 3 章)。
- 中身:
  - `:root { --q-title: #1A0DAB; }`。結果のタイトル(リンク・リンクでない両方)・新しいタブのアイコン・プレビューの見出しは `color: var(--q-title)` で使う(使う場所は UI v0.2 10 章の `--q-title` の行のとおり。ほかには使わない)。
  - 地: `.v-application`(`v-app` のルート)の背景を `rgb(var(--v-theme-surface))` にする。`SearchShell` のルートにも同じ背景を指定してよい。
- `:root` に置く理由: プレビューのダイアログ(`VDialog`)とデータソースのメニュー(`VMenu`)は、`document.body` 直下の `.v-overlay-container` に Teleport される(R4 の 5b)。そのため `SearchShell` の要素に定義したカスタムプロパティは、ダイアログの見出しに届かない。`:root` なら Teleport の先にも届く。
- `SearchShell` に置くもの: 列の幅・検索欄の幅などの「Search の寸法」(`--q-column`・`--q-hero-w` など。4.3)。これらはシェルの中でしか使わないので、`SearchShell` に置いたままでよい。
- 採らなかった案:
  - (a) Search の `createVuetify` に、`lightTheme` を複製して色 `search-title` を足したテーマを渡す(UI v0.2 の改訂前の 10 章の表の括弧書きにあった例)。`text-search-title` のクラスと `--v-theme-search-title` が使えるようになる。しかし SFE-P-8・SFE-P-32 の「共有のテーマを 1 組に保ち、Search で差し替えない」に反する。Search だけの 1 色のために、テーマの定義が 2 つのアプリで分かれる。
  - (b) `SearchShell` の要素にカスタムプロパティを定義する: 上の Teleport の理由で、ダイアログの見出しに届かない。
  - (c) 部品ごとに `#1A0DAB` を直に書く: 同じ値が 3 か所以上(タイトル・アイコン・ダイアログの見出し)に散る。
- **UI 側で揃えたこと**(RF-20。反映済み): UI v0.2 10 章の `--q-title` の行の「実装は Search のテーマの追加色 `search-title` など」を、「実装の置き場はフロントエンド設計 v0.2 4.4 を正とする(Search のアプリの全体に効く CSS のカスタムプロパティ。テーマの色にしない)」に改めた。値と使う場所の正本は UI 10 章のまま。

**地(SFE-P-32。確定(VR-11))**: UI v0.2 10 章(確定(VR-1))の「Search の地を `surface`(`#FFFFFF`)にする」は、上の置き場の CSS で **`v-app` のルート(と `SearchShell` のルート)の背景を `rgb(var(--v-theme-surface))` にする**形で実装する。`search/app/setupVuetify.ts` に渡すテーマ(`shared/theme` の `lightTheme`)の `background` は書き換えない。
- 理由: v0.1 4.1(SFE-P-8)の「DS 3 章の設定を 1 組に保つ(共有の値を差し替えない)」に合わせる。テーマの `background` を Search だけ `#FFFFFF` にすると、`background` の意味(DS 2.1 の「ページの地」)が 2 つのアプリで変わり、`shared/ui` の部品が `background` を使う箇所の見え方が Search でだけ変わる(推測: 現在そのような箇所があるかは未確認)。
- 代替: Search の `createVuetify` に、`lightTheme` を複製して `background` だけ `#FFFFFF` にしたテーマを渡す。CSS の上書きは要らなくなるが、上の理由で採らない。実装で CSS の上書きが効かない箇所(`VMain` の既定の背景など)が見つかったら、実装の中で代替に切り替えてよい(見た目は同じ)。切り替えたら本節を直す。
- DS は変えない(確定(VR-14)。UI v0.2 12.13)。Search の地とタイトルの青は、UI v0.2 10 章にだけ書く。

---

## 5. データ取得層(差分)

### 5.3 応答の形の検査(実装の事実。同一 v0.2 内の更新 2026-12-13)

v0.1 5.3 の表の response interceptor の行は、検査する項目を SEP-01 の `items`・`total` などの数項目だけ挙げていた。**実装では、画面の表示・分岐に使う項目まで検査を増やした**(仕組み・失敗時の `invalid_response` は v0.1 のまま)。

- 増やした範囲: SEP-01 は件数行・結果の行・ページングに使う項目(`offset`・`limit`、各行の `source_id`・`index_status`・`summary`・`url`・`path`・`source_updated_at`・`score` など)。SEP-02 は見出し・出典・本文・続きの読み込みに使う項目。SEP-03 は絞り込みの選択肢に使う項目。`null` を許す項目も、欠けていれば失敗にする(画面は `null` のときに欄を出さないので、欠けると空の欄が出るため)。
- **項目の一覧の正は `apps/web/src/search/api/responseShapes.ts`**(本書に一覧を写さない)。OpenAPI との整合(項目が `required` で、型と `null` の許容が一致すること)は `responseShapes.contract.test.ts` が確かめる。
- 根拠: 実装タスクの要件定義の申し送り(「描画が前提とする項目・型を必要な分だけ足す」)の範囲(作業記録 0007)。配列の要素の型を表すため、`shared/api/responseShape.ts` の型に `'string[]'` を足した(Admin の振る舞いは変わらない)。

---

## 8. アクセシビリティ・Vuetify の注意(差分。行の追加)

- **h1**: `<h1>文書を検索</h1>` は `main` の最初の要素で、`shared/theme/global.css` の `.sr-only` で視覚的に隠す(UI v0.2 5.2.1。確定(VR-12))。ロゴは見出しにしない。キーワードの入力欄のラベル「キーワード」も `<label>` を残して視覚的に隠す(確定(VR-12))。v0.1 9.2 の E2E の `globalSetup` は Q1 の `h1`「文書を検索」を待つ。視覚的に隠した要素を Playwright が「表示されている」と見なすか(`.sr-only` は 1px の大きさを持つ。事実: `apps/web/src/shared/theme/global.css:94-`)は確かめる(SFE-U-11)。見なさないなら、待つ要素をキーワードの入力欄(ラベル「キーワード」)にする。
- **タイトルのリンク**: 結果の行の `article` の `aria-labelledby` はタイトルを指す(UI v0.1)。リンクの中には視覚的に隠した「(別タブで開く)」を入れる(確定(VR-12)。リンクの読み上げの名前は「{タイトル}(別タブで開く)」。UI v0.2 5.6.1)。`id` はタイトルの文字だけを囲む要素に付け、`article` の名前に「(別タブで開く)」が混ざらないようにする(構造は UI v0.2 5.6.1 のとおり)。キーボードのフォーカス時は下線を出さず、フォーカスのリングだけ(確定(VR-12))。
- **フォーカス順**: 各行のタイトルのリンクが、「要約をすべて表示」「本文をプレビュー」の前に入る(DOM の順)。ページの移動後に件数行の `h2` へフォーカスを移す規則(v0.1 8 章)は変わらない。
- **`form` を作り直さないこと**(4.3)を、部品のテストで固定する(9.1)。
- Vuetify の要確認(v0.1 8 章の表)に、UI v0.2 11.3 の 6・7・9 を足す(SFE-U-6 の範囲を広げる)。

| # | 項目 | 確かめ方 | 期待と違ったとき |
| --- | --- | --- | --- |
| 6 | ピルの検索欄(`VTextField` の `rounded="pill"` 相当)で、外側のフォーカスのリングと内側の `VTextField` のフォーカスの表示が二重にならない。`:has(input:focus-visible)`。調べて分かったこと(R4 の 5c): `rounded="pill"` は `rounded-pill` のクラスを付けるだけで、ピル専用のフォーカスの規則はない。`VTextField` のフォーカスの表示は `v-field--focused`(`:focus` 相当で `:focus-visible` と区別しない)で、outlined なら枠の線が 2px・不透明度 1 になる。二重に見えるかは実物で確かめる | E2E(Chromium)と目視(UI レビュー) | `VTextField` の既定のフォーカスの表示を Search のスタイルで消し、外側のリングだけにする。`VTextField` で形が作れないときは、素の `input` と `VBtn` で作る(UI v0.2 11.2 の「モックの DOM に合わせてよい」) |
| 7 | Search の地(4.4)が `v-app`・`VMain`・`body` のどこで効くか | 目視(1280・375px)とダイアログのスクリムの下 | 4.4 の代替(Search のテーマの `background`)に切り替える |
| 9 | 1145px 以上の 1 段の上部バーで、検索欄が画面の中央(未入力と同じ位置・幅)で、ロゴと重ならない | E2E で、未入力と検索後の入力欄の `boundingBox` の x・幅が同じことを比べる(1280・1024・768・375px。1024px は 2 段の上部バーの確認) | UI v0.2 11.3 の 9 のグリッドの作り方に合わせる |

- 上の 6・7・9 の結果は 20.4(SFE-U-6)。
- **`VMenu`・`VDialog` は `close-on-back` を切る**(`:close-on-back="false"`。同一 v0.2 内の更新 2026-12-13。実装の事実。作業記録 0011・0014): 既定(有効)では、Vuetify がルーターの `beforeEach` のガードを登録し(`VDialog` は閉じていてもマウントされていれば登録する)、すべての画面遷移を `setTimeout` 1 回分遅らせる。そのため、データソースのメニューを開いたまま「検索」を押すと、キーワードが失われた(E2E で再現)。ブラウザの「戻る」での閉じ方は Search の部品で扱う: メニューは `popstate` で下書きを反映せずに閉じ(UI v0.2 5.4)、ダイアログは URL の条件が変わったら閉じる。

---

## 9. テスト方針(差分)

### 9.1 Vitest(行の追加)

| 対象 | 種類 | 主な確認 |
| --- | --- | --- |
| `search/lib/externalLink.ts` | 単体 | SF v0.2 9 章の表の全行(スキームの許可リスト・大文字・前後の空白と C0 制御文字・途中のタブと改行・`javascript:` の変形・相対・解析できない値・`http:foo` → `http://foo/`・パーセント符号化・認証情報・国際化ドメイン)。戻り値が元の文字列でなく解析結果であること。SF 9 章で「実装で固定」とした行(解析できない値・Punycode)は、Vitest の実行結果で期待値を確かめて書く(Vitest の環境(jsdom)が使う `URL` の実装も、対象ブラウザと同じ WHATWG URL の仕様に従う前提。推測。E2E の 1 シナリオでブラウザ上の `href` も確かめる) |
| `search/lib/searchParams.ts` の `viewOf` | 単体 | 条件なし → `idle`、キーワードだけ・データソースだけ・長すぎるキーワード → `results`、形式違いの `source` だけ(正規化で空)→ `idle` |
| `ResultRow`(部品) | 部品 | SF v0.2 9 章の「表示」の全項目(`a` の有無・`href`・`target`・`rel` の 2 語・新しいタブの文・出典の行がリンクでない・「(タイトルなし)」・`extract_failed`・HTML の断片がテキストになる)。`aria-labelledby` の名前に新しいタブの文が混ざらない |
| `SearchShell`・`SearchPage`(部品) | 部品 | `view` の切り替えで入力欄の要素が同じ(作り直されない。切り替えの前後で `element` が同一で、フォーカスが残る)。`data-view` の値。`form` の中のデータソースの操作を押しても `submit` が起きない(`VBtn` の既定の `type="button"` の回帰の防止)。`PreviewDialog` の見出しに、`url` が条件を満たす文書でも `a` 要素がない(VR-9)。キャラクターの表示条件(未入力・未登録の状態ブロックとの排他)。`h1` が DOM にある |
| `MascotImage`(部品) | 部品 | `alt=""`・画像の URL が静的 import の値 |

### 9.2 E2E(範囲の追加)

- v0.1 の範囲に足す: (1) 未入力 → 検索で `data-view` が変わり、入力欄のフォーカスが残る。URL に条件がある状態で開くと、最初から検索後の形。(2) タイトルのリンク: モックの SEP-01 にリンクになる行・ならない行(`javascript:`・`url=null`)を混ぜ、`a` の有無と `href`・`target`・`rel` を確かめる。外部への遷移はしない(クリックを確かめるなら、遷移先を `context.route` で横取りし、外に出さない。v0.1 の未モックの通信の検出(`tests/support/shared/unmockedApi.ts`)は `/api/` が対象で、外部ホストへの遷移を検出しない見込み(推測)なので、クリックの E2E を書くなら横取りを必ず置く)。(3) 1280・1024・768・375px で、未入力と検索後の検索欄の位置・幅が同じ(8 章の 9)。(4) タイトルの文字色が `--q-title`(`#1A0DAB`)で、プレビューの見出しも同じ色(4.4 の置き場が Teleport の先に届くこと)。
- 画像の配信(`/search/assets/` のハッシュ付きの jpg が 200)は、配信の完了条件(v0.1 16 章の 3)で、JS・CSS と一緒に確かめる。

---

# 第 II 部 モジュール構成(差分)

## 11. ディレクトリ構成(差分。SFE-P-30。確定(VR-11))

```
apps/web/src/search/
├── assets/
│   └── mascot/                 # 新設(3.8)。jpg 5 点
├── lib/
│   ├── externalLink.ts         # 新設(3.7)。toLinkHref
│   └── searchParams.ts         # viewOf を足す(4.3)
└── components/                 # 足す部品: SearchLogo・MascotImage
```

- 部品の分担の変更(UI v0.2 11.1):

| 部品 | v0.2 の変更 |
| --- | --- |
| `SearchShell` | 「上部バー 48px+`main`」→「`header`(ロゴ・キャラクター・`search` のスロット)+`main`(隠した `h1`・既定のスロット)」。`view` を props で受け、`data-view` を付ける。Search の地(4.4)と「Search の寸法」のカスタムプロパティを持つ |
| `SearchForm` | ピルの検索欄(入力欄・虫眼鏡・欄の中の「検索」)・長さのエラー・`filters` のスロット。`view` を知らない(4.3) |
| `SourceFilter`・`SourceMenu` | 中身は v0.1 のまま。置き場が `SearchForm` の `filters` のスロット(`form` の中)に移る。ボタンは `type="button"` |
| `ResultRow` | カードの枠なし(UI v0.2 5.6)。タイトルを `toLinkHref` の結果で `a`(新しいタブの印・隠した文)とテキストに切り替える(3.7) |
| `ResultList` | `VCard` を使わない(UI v0.2 5.6)。行の区切りは余白だけ(線を引かない。確定(VR-12)。値は UI v0.2 5.6) |
| `SearchLogo`(新設) | マーク+ワードマーク+「検索」。`view` で大きさを切り替える(要素は作り直さない)。見出し・リンクにしない |
| `MascotImage`(新設) | `<img alt="">`・`pointer-events: none`・`user-select: none`。種類(ジャンプ・4 つの顔)を props で受け、静的 import の URL の表から選ぶ(3.8) |
| `PreviewDialog` | 見出しはリンクにしない(`toLinkHref` を使わない)。色は一覧のタイトルと同じ青(UI が正)(SF v0.2 の SF-P-23。確定(VR-9))。404・取得失敗の状態ブロックに顔(12.4) |
| `StateBlock` の利用(Search 側) | 顔+バッジを `shared/ui/StateBlock.vue` の `illustration` のスロットに入れる(12.4。確定(VR-10))。顔を使う状態は 0 件・未登録・エラー・404(E1。確定(VR-12)。UI v0.2 1.4) |

- 層と依存ルール(v0.1 13 章)は変えない。`assets/` は TS・Vue のファイルを持たない(ESLint のゾーンの対象外)。`components/` から `@/search/assets/…` の画像を import してよいことを、ESLint のゾーンの設定(ST-6)で確かめる(SFE-U-13)。

## 12. `shared/` の範囲の見直し(差分)

### 12.4 状態ブロックの顔(新設。SFE-P-33。確定(VR-10))

UI v0.2 1.4・11.1 は、`StateBlock` の四角のアイコンを「キャラクターの顔+小さなアイコンのバッジ」に替える(Search だけ)。置き方を次のとおりにする。

- **`shared/ui/StateBlock.vue` に、名前付きのスロット `illustration` を足す**(確定(VR-10)。既定の中身は今の四角のアイコン。Admin は何も渡さないので見た目・振る舞いは変わらない)。Search は `MascotImage` とバッジをスロットに入れる。枠をなくす・余白などの Search だけの見た目は、Search 側のクラスで当てる。実施は前提タスク ST-5(`shared/` の見直し)に足す。
- 理由: `StateBlock` は見出しのレベル・`role="alert"`(error のとき)・操作の領域・スケルトンの規則を持つ(事実: `apps/web/src/shared/ui/StateBlock.vue:62-77`)。Search 側に同じものを作ると、a11y の規則(`role`・見出し)が 2 か所に分かれ、片方だけ直る。スロットは足すだけの変更で、Admin の既存のテスト(`StateBlock.test.ts`)がそのまま通る見込み(推測)。
- UI v0.2 11.1 は「Search 側の薄いラッパー」を推奨していた。ただし今の `StateBlock` にはイラストの部分を差し替える口(スロット・props)がなく(`icon` は SVG のパスだけ。事実: 同ファイル 17 行)、外側から包むだけでは顔に替えられないので、ラッパーにするなら中身の複製になる。ユーザーはスロットを足す形を選んだ(VR-10)。UI 側の記述の追従は RF-17。
- 採らなかった案: (a) Search 側に `search/components/MascotStateBlock.vue` を作り、`StateBlock` の構造(見出し・`role`・操作)を複製する — `shared/ui` を変えない。上の重複が残る。(b) `StateBlock` に `image`(URL)の props を足す — 顔とバッジの組み方(UI v0.2 1.4 の寸法)を `shared` に持ち込むことになり、Search 固有の見た目が共有部品に入る。

---

## 14. 画面 → route → ページ → composable → SEP の対応表(差分。操作の行の追加)

| 操作 | 部品 | 結果 |
| --- | --- | --- |
| タイトルのリンクを押す | `ResultRow` | ブラウザの既定の動き(新しいタブ)。Search View の状態・URL は変わらない。JavaScript の処理(`click` のハンドラ・`window.open`)を持たない |
| 画面の形の切り替え | `SearchPage` → `SearchShell` | URL の条件が変わると `viewOf` の結果で `data-view` が変わる(4.3)。独自の操作はない |

---

# 第 III 部 前提タスク・反映点・確認状況(差分)

## 16. 前提タスク(差分)

| ID | 追加の内容 | 本書の節 |
| --- | --- | --- |
| ST-5(追加) | `shared/ui/StateBlock.vue` に `illustration` のスロットを足す(既定は今のアイコン)。Admin のテストが通ること(SFE-P-33。確定(VR-10)) | 12.4 |
| ST-6(追加) | `src/search/assets/` の画像を `search/components/` から import できること(ゾーンの規則・`loreley/zone/unclassified` の対象外であること) | 11 章 |

- 画像の複製(`docs/…/assets/search-view/` → `src/search/assets/mascot/`)は前提タスクではなく、Search View の実装タスク(キャラクターを使う部品を作るとき)で行う。

**配信(ST-1・ST-2)の実施(同一 v0.2 内の更新 2026-12-17。タスク `20261208_implement_search_view_4_delivery`)**

- **実施**: v0.1 3.4・3.5 のとおり、ST-1(`apps/web/nginx/default.conf` の `= /search` の 301、`/search/`・`/search/assets/` の location、`= /` の 302 の行き先を `/search/`)と ST-2(`apps/web/Dockerfile` の配信段の `COPY --from=builder /app/dist-search /usr/share/nginx/html/search`、`.dockerignore` の `dist-search/` の除外と冒頭コメント)を同じ変更で入れた。ヘルスチェックは `/admin/` のまま。A v0.9 の HO-97 は対応済み。
- **確認の手段(v0.1 16 章で未決だった点)**: **手動の手順**にした。手順と期待値は `apps/web/README.md` の「配信の確認(手動)」に置く(ビルドしたイメージを単体で起動し、curl で確かめる)。スクリプト・CI のジョブにはしなかった(手段はユーザーが選んだ。同タスクの作業記録 0001)。理由(メインエージェントの整理): 確認の対象が Nginx の設定の数行で変更の頻度が低く、Admin の配信にも同種の自動の確認がなく、MVP では仕組みを足さない。
- **結果**: v0.1 16 章の 6 項目がすべて期待どおり(同タスクの作業記録 0003)。3 の `/search/assets/` には、v0.2 3.8 のキャラクターの jpg 5 点を含めた(200・`image/jpeg`・`immutable`)。6 の長い URL は 414(Nginx の上限は変えていない)。補足: `/search` は 301 で `/search/?…`(`/search?q=…` のクエリは `$is_args$args` で引き継ぐ。2026-12-17 の PR #120 のレビュー指摘で、初版の「落ちる(`/admin` と同じ)」から変えた。`/admin` は引き継がない)、`/search/foo/bar` は 200(フォールバック)、`/search/assets/missing.js` は 404、`/index.html` は 404。あわせて compose の全スタックで、`/` → `/search/` の遷移・検索・データソースの絞り込み・本文プレビュー・0 件・クエリ付きの直接表示・`/admin/`(Dashboard で `web` が正常)を確かめた(作業記録 0004)。
- **Issue #99 の前提**: v0.1 3.4・16 章(と 18 章の申送-F-2、SFE-P-26)の「Issue #99 が先に終わっていること」は、前提でなくなった。ユーザー判断で `web` のアクセスログに検索語が残ることを許容し、#99 は対応しないことにしたため(A v0.9 の HO-93 は取り下げ。2026-12-17)。v0.1 の記述は変えていない。

## 17. 他文書への反映点(差分)

| ID | 文書 | 節 | 内容 |
| --- | --- | --- | --- |
| RF-17 | UI v0.2 | 11.1 | `StateBlock` の顔の置き方を、本書 12.4 の結論(`shared/ui/StateBlock.vue` にスロットを足す。確定(VR-10))に合わせる。画像の置き場は本書 3.8。反映済み(UI v0.2 11.1) |
| RF-18 | UI v0.2 | 14 章の 10・12 | SFE への申し送り(シェル・`data-view`・`form` を作り直さない・列の幅・2 段の境)は本書 4.3 で反映した。v0.1 に「列は左寄せ・880px」「2 段は 840px 未満」と書いた箇所はなく(v0.1 4.1 は幅の切り替えの値だけ)、v0.1 の「上部バー 48px」(4.3)は本書 4.3 で置き換えた |
| RF-19 | F(Admin のモジュール構成) | 3.2(`shared/ui` の表) | `StateBlock` に `illustration` のスロットがあることを書き足す(SFE-P-33。確定(VR-10)。Admin の使い方は変わらない) |
| RF-20 | UI v0.2 | 10 章(`--q-title` の行) | 「実装は Search のテーマの追加色 `search-title` など」を、「実装の置き場はフロントエンド設計 v0.2 4.4 を正とする(Search のアプリの全体に効く CSS のカスタムプロパティ。テーマの色にしない)」に改める(SFE-P-35)。地の行の「Search のルートの背景」も 4.4 を正とする。反映済み(UI v0.2 10 章) |

## 20. 確認状況(差分)

### 20.1 確認した事実(2026-12-10。追加)

- `apps/web/src/admin/shell/externalLinks.ts:21-29`(`toSafeExternalUrl`: `new URL` とスキームの許可リスト、元の文字列を返す)、`ExternalLinks.vue:26-29`(`target="_blank" rel="noopener"`・`mdiOpenInNew`・視覚的に隠した「(別タブで開く)」)。
- `apps/web/src/shared/ui/StateBlock.vue`(イラストは `icon`(SVG のパス)の props だけで、差し替えのスロットはない。`role="alert"` は `kind === 'error'` のとき)。`apps/web/src/shared/lib/`(`datetime.ts`・`number.ts` だけ)。`apps/web/src/shared/theme/global.css:94-`(`.sr-only`)。`apps/web/tsconfig.app.json`(`types: ["vite/client"]`)。`apps/web/src/` に `search/` はまだない。
- `apps/web/nginx/default.conf:6`(`listen 80`)。
- 読んだ文書: SF v0.1・v0.2(本タスクで起草)、UI v0.2(2026-12-10。VR-12〜14 の反映後)、作業記録 0001・0004〜0007・0011・0014・0016、調査 R4。

### 20.3 判断(SFE-P。v0.2 で追加。SFE-P-27〜35 は確定、SFE-P-36 は導出)

| ID | 内容 | 節 | 区分 |
| --- | --- | --- | --- |
| SFE-P-27 | タイトルのリンクの判定を `search/lib/externalLink.ts` の純粋関数 `toLinkHref` に置く(`try { new URL() } catch`。`URL.canParse` は使わない)。Admin の関数とは共有しない。属性は `target="_blank"`・`rel="noopener noreferrer"` | 3.7 | 確定(VR-11。リンク・新しいタブは VR-4・VR-7) |
| SFE-P-28 | シェルを `header`(ロゴ・キャラクター・検索の `form`)+`main`(隠した `h1`)にし、`SearchForm` を `header` のスロット、`SourceFilter` を `form` の中のスロットに置く。`SourceMenu` に `attach` を指定しない | 4.3・11 章 | 確定(VR-11。構成の方向は VI-1) |
| SFE-P-29 | `data-view` は正規化後の URL の条件から純粋関数 `viewOf` で導く(長すぎるキーワードも `results`)。`form`・入力欄を `view` で作り直さず、形の違いは CSS だけ | 4.3 | 確定(VR-11) |
| SFE-P-30 | ディレクトリ・部品の追加(`assets/mascot/`・`externalLink.ts`・`SearchLogo`・`MascotImage`)と分担の変更 | 11 章 | 確定(VR-11) |
| SFE-P-31 | キャラクターの画像を `src/search/assets/mascot/` に置き、静的 `import` でハッシュ付きの資産にする(`publicDir` を使わない) | 3.8 | 確定(VR-11) |
| SFE-P-32 | Search の地は Search のルートの CSS で `surface` にし、共有のテーマの `background` を書き換えない | 4.4 | 確定(VR-11。地を白にすることは VR-1) |
| SFE-P-33 | 状態ブロックの顔は、`shared/ui/StateBlock.vue` に `illustration` のスロットを足して入れる | 12.4 | 確定(VR-10) |
| SFE-P-34 | テストの追加(9.1・9.2)と、Vuetify の要確認に UI v0.2 11.3 の 6・7・9 を足す | 8・9 章 | 確定(VR-11) |
| **SFE-P-35** | Search 専用の値の実装の置き場: `search/app/App.vue` のスコープなしの CSS で、`:root` に `--q-title: #1A0DAB` を置き(Teleport されるダイアログにも届くため)、`v-app` のルートの背景を `surface` にする。Vuetify のテーマの色・DS のトークンにしない | 4.4 | 確定(VR-16。値と DS を変えないことは VR-6・VR-14) |
| **SFE-P-36** | シェル・検索フォーム・結果の一覧の幅の切り替えは CSS のメディアクエリだけで書き、`useDisplay` を使わない(v0.1 4.1 の「`useDisplay` の `width` も可」を v0.2 で狭める)。Vuetify の部品のプロパティを幅で変えるもの(`VDialog` の `fullscreen`、`VPagination` の `total-visible`(2026-12-13 に追記))は `useDisplay` の `width` を使ってよい | 4.3 | 導出(UI v0.2 7 章の「実装は画面幅のメディアクエリ」と 4.3 の「`form` を作り直さない」から) |

### 20.4 未決・実装時確認(SFE-U。v0.2 で追加)

| ID | 内容 | 確認方法 | 時期 |
| --- | --- | --- | --- |
| SFE-U-11 | `globalSetup` が待つ `h1`(視覚的に隠した)を Playwright が「表示されている」と見なすか | ST-7 で試す。見なさなければ、待つ要素をキーワードの入力欄にする | ST-7 |
| SFE-U-12 | 画像の静的 import がハッシュ付きのファイルとして `dist-search/assets/` に出ること、容量。**文書で確認済み**(R4 の 4a・4b: ハッシュ付きの URL、`assetsInlineLimit` の既定 4096)。~~**残る点**: 実際の出力名・容量(Vite 8 の Rolldown で命名の細部が変わりうる)~~ **解消(2026-12-13。実装タスクの作業記録 0011)**: `npm run build` でハッシュ付きの名前で出力された。容量は jump 44.45 kB、顔 4 点は 15.9〜17.5 kB(すべて 100 KB 未満)。未入力の画面で読むのは jump だけ | ST-3 の後、画像を使う部品を作るときに `npm run build` の出力で確かめる | 実装 |
| SFE-U-13 | `search/components/` から `@/search/assets/*.jpg` を import したとき、ESLint のゾーンの規則(`no-restricted-imports` のパターン・`loreley/zone`)で拒否されないか | ST-6 で `eslint` を実行して確かめ、必要ならゾーンの許可に足す | ST-6 |
| SFE-U-14 | **解消(R4 の 5a・5b)**。Vuetify 4.3.4 の `VBtn` は `<a>` 以外で常に `type="button"`。`VMenu` は `attach` を指定しなければ `document.body` 直下に Teleport され、`form` の DOM の外に描かれる(4.3 に反映) | 部品のテスト(9.1)で回帰を防ぐだけ | — |
| SFE-U-15 | リンクの外部仕様(SF v0.2 の SF-U-9)。**解消した点**(R4): `noopener` の既定、`noreferrer` の効果、混在コンテンツの対象外、`new URL` の解析の規則(`http:foo` → `http://foo/` など)、`URL.canParse` が対象ブラウザで使えないこと。SF 3.4.2・9 章と本書 3.7 に反映した。**残る点**: SF 9 章の「実装で固定」の行(解析できない値・Punycode の具体値)、Chrome の HTTPS 既定化・Firefox と Safari の HTTPS-First の実際の挙動(SF-U-9 の (a)〜(c))。**2026-12-13 に (a)(b) を解消**(実装タスクの作業記録 0006。結果は SF v0.2 8.3 の SF-U-9 と 9 章の 8 行目の注記。Chromium だけ `http://exa mple.com` がリンクになる差がある)。**残るのは (c) だけ** | 単体テストを書くときに実行結果で期待値を固定する。ブラウザの警告は運用で問題が出たときに確かめる(Loreley の実装の対象外) | 実装((c) は運用) |

**v0.1 の SFE-U と SFE-U-11・13 の結果(2026-12-13。v0.1 20.4 の表は変えず、結果を本書に書く。実装タスク `20261208_implement_search_view_2_ui`)**

| ID | 結果 | 出典 |
| --- | --- | --- |
| SFE-U-6 | **確認済み**。Playwright の Chromium で、先行の試作と本物の部品で確かめた。1(`VMenu`): 開いてもフォーカスは中に移らず、外側のクリックで閉じると `body` に落ち、親から直接閉じると `update:modelValue` が出ない。v0.1 8 章の表の方針どおり、不足する動きを `SourceMenu` で補った(初期のフォーカス・起動ボタンへの戻し・`retain-focus`。反映は `update:modelValue` ではなく開閉の状態の `watch` で、下書きが変わったときだけ 1 回。「戻る」「進む」は反映しない)。2(`VPagination`): 前後のボタンの名前は日本語のまま(ロケールの上書きは不要)、現在のページは `aria-current="page"` を渡して描く。600px 未満の番号の数は UI v0.2 5.7(ユーザーの決定)。3(`VDialog`): `scrollable` で見出しが固定され本文だけがスクロールする(flex の代替は不要)。`aria-labelledby` は自動で付かないので渡す。閉じた後のフォーカスの戻しは `usePreviewDialog` に書いた。5(line-clamp): 要約の 4 行と開閉が期待どおり。v0.2 8 章の 6(二重のリング): 出ない。7(Search の地): 開発サーバーと本番ビルドで白。9(1 段の上部バー): 1280〜320px と 1145/1144px で未入力と検索後の位置・幅が一致。WebKit・Firefox(Playwright)でもリング・line-clamp・ダイアログは期待どおり(WebKit の素の Tab は除く。UI v0.2 8 章の制限)。UI v0.1 11.3 の 4(`type="search"` の消去ボタン): 出ない(Vuetify の reset CSS が消している。Playwright の Chromium・WebKit・Firefox で確認。作業記録 0020) | 0004・0011・0012・0014・0015・0020 |
| SFE-U-1・3・5・9・11・13 | **確認済み**(土台のタスク。内容は api-base-design v0.9 の HO-101) | HO-101 |
| SFE-U-7 | **確認済み。基準に当たらないので上限は設けない**。50 回の追記で直前 10 回の中央値 78〜99 ms、175 回では 1 回の追記が 200 ms を超える(基準の外)。スクロールの引っかかり(long task)はなし。ヘッドレスの Chromium での計測で、実画面・低速な端末・Safari・Firefox は未確認。数値と方法は A v0.9 の HO-99 | 0014 |
| SFE-U-10 | **確認済み**。Python 3.12.11(Unicode 15.0.0)の `str.isspace()` は 29 文字で、v0.1 5.9 の集合と一致した | 0003 |


### 20.6 外部仕様の確認点(追加)

| # | 論点 | 状態 | 根拠 |
| --- | --- | --- | --- |
| 7 | Vuetify 4.3.4: ピルの `VTextField` のフォーカスの二重表示、`VBtn` の既定の `type`、`VMenu` の `attach` の既定 | `VBtn`・`VMenu` は確認済み(SFE-U-14 は解消)。`VTextField` のフォーカスの規則はソースで確認済みで、二重に見えるかは未確認(SFE-U-6。実物で確かめる)。**2026-12-13: 実物で二重にならないことを確かめた**(20.4 の SFE-U-6) | R4 の 5a〜5c、実装タスクの作業記録 0004・0011 |
| 8 | Vite 8.3: 画像の静的 import の出力先・`assetsInlineLimit` の既定 | 文書で確認済み。実際の出力はビルドで確かめる(SFE-U-12)。**2026-12-13: ビルドで確かめた**(SFE-U-12 は解消) | R4 の 4a・4b、実装タスクの作業記録 0011 |
| 9 | ブラウザ: `rel="noopener noreferrer"`・`target="_blank"` の既定・混在コンテンツ・WHATWG URL の解析・`URL.canParse` の対応版 | 確認済み(Chrome の HTTPS 既定化は確度が中。実装時の確認点は SFE-U-15 の残り) | R4 の 1〜3 |
