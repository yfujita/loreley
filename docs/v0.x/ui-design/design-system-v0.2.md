# Loreley Web UI デザインシステム v0.2(差分版: 実装への追従)

- 版: v0.2(**差分版**。v0.1 に対する変更だけを書く。記載のない事項・節・ID・トークンは `design-system-v0.1.md` のとおり。読む順は v0.1 → v0.2)
- 更新日: 2026-12-05
- 前版: `design-system-v0.1.md`(v0.1。変更しない)
- 改訂の要点: 完了した Admin View の実装(`apps/web/src`)に合わせて、v0.1 の記述を訂正・補足する。**新しいデザイン判断は足さない。「案」は作らない**(各項目は下の決定の区分のどれか)。主な訂正は次のとおり。(1) `PageAlert`・`PageBreadcrumbs` は Vuetify の `VAlert`・`VBreadcrumbs` ではなく自前(3.2・4.7)。(2) 入力欄の density は `compact`(40px)で、v0.1 の 2.3 と 3.2 の矛盾を解消(2.3・3.2)。(3) フォームの幅は、1 カードが 640px、複数カード(S3・S4)が 720px(6.3)。(4) 表の見出しは Enter だけで並べ替わる(Space は受容)・`:mobile="null"`(4.3)。(5) 確認ダイアログは実行中(pending)に Esc で閉じず、本文だけがスクロールする(4.8)。(6) エラー要約は現在のエラーに追従する(4.6)。(7) フォーカスリングを共通 CSS で定義(2.6)。(8) 実機確認事項(FARC-U-14)の結果(10.3)。(9) `ActionSpec` にアイコンはない(4.2・4.13)。(10) シャード配置のページ送りは `aria-disabled`(4.15)。(11) 直書きの色の列挙(2.1)。(12) サイドバー下端の外部リンクの 2 行折り返しを仕様として受容(5.1)。(13) 日時はブラウザのローカル時刻のまま、cron のタイムゾーンは S1・S2(と S3・S4 のヘルプ)に併記(4.9・14 章。HO-33 を閉じる)。(14) 外部リンクの定義は route `meta` ではなく `shell/externalLinks.ts` の定義表(5.3。HO-26)。**対応表の行外の追記が 2 つある**: (15) 4.14 に、O1 のタブでは件数の数字ボックスを省略できること(admin-view v0.2 の 10.4 の持ち越し。実装で確定)、(16) 14 章の `@mdi/js` の項を確認済みに(区分=確定。出典: 実装タスク `20261127_implement_admin_view` の 0001 Q3 のユーザー回答。本タスクの 0001 の Q3 とは別の件)。
- 出典: タスク `20261202_update_design_docs_for_admin_view`(Issue #39)の 0001(要件確認の回答。Q2 差分版・Q3 新規 I-n なし・Q4 2 行折り返しの受容・Q5 日時とタイムゾーン)・0002(プラン)・0005(対応表。DS の行は C3-DS-01〜11・IN-01〜03・DEC-1・DEC-2・DEC-4・HO26・HO33)。実装の記録: アーカイブしたタスク `20261127_implement_admin_view` の 0030(設計との差異一覧と申し送り。0031 の訂正を反映)・0032(ユーザー決定)・0033(サイドバー外部リンクの実測)・0028(S2 の操作は文字のみ。ユーザー承認)。実装の確認: `apps/web/src` を 2026-12-05 に読み直した(下の根拠のパスと行は、その時点)。
- 関連文書: `design-system-v0.1.md`(親)、`admin-view-v0.3.md`(同日の差分版)、`mockups/design-system-v0.2.html`(5.1 の注記だけを足した部品見本)
- **変更した節**: 0.2(新設。決定の区分)・2.1・2.3・2.6・3.1・3.2・4.2・4.3・4.6・4.7・4.8・4.9・4.13・4.14・4.15・5.1・5.3・6.3・10.3・14。**上書きする記述**: v0.1 の 0.1 の表の「案のまま」の行(実機確認事項)は、10.3 の結果が上書きする。v0.1 の 10.1 の表の「アイコン」の行の「社内ポリシー上の扱いは未確認」は、14 章が上書きする(本文は変えない)。**変えていない節**: 0・1・2.2・2.4・2.5・3.3・3.4・4.1・4.4・4.5・4.10〜4.12・4.16〜4.20・5.2・6.1・6.2・6.4・7〜9・10.1(上書きは前述)・10.2・11〜13、すべてのトークンの値、ステータスタグ、シェルの 840px 閾値、ページテンプレート 4 型、危険度の段階。
- **見送った項目**(本文には実装の挙動を書いたが、モックには反映しない): 5.1 の注記(DEC-1)以外のすべての変更は `mockups/design-system-v0.1.html` の見た目を変えない(実装に合わせた記述の訂正で、見本の値・構成は v0.1 のままで差がない、または見本の対象外)。**理由: 仕様書を正とし、モックは見た目の確認用。実装済みのため、次の画面改訂で追従する。**

## 0.2 決定の区分(本版)

本版の各変更には、次のいずれかを付ける。**案(ユーザー承認待ち)は作らない**。

| 区分 | 意味 |
| --- | --- |
| **実装で確定** | 実装を確認した事実。実装担当・メインエージェントの判断や、レビューの指摘への対応を含む。**ユーザーの確認ではない** |
| **確定(出典)** | ユーザーが決めた。出典は要件確認(本タスクの 0001 の Q 番号)、実装タスクの 0032、または実装タスクの 0001 の Q 番号(ユーザー回答) |
| **承認済み(出典)** | ユーザーが承認した。出典を付ける |

---

## 2.1 色(C3-DS-11。実装で確定)

2.1 の「その他」の表のうち、次の 2 色は theme の色名ではなく、`shared/theme/global.css` の CSS 変数に**直書き**している(`:root`。`global.css:14-15`)。値は 2.1 のとおりで、変えていない。

| 変数 | 値 | 用途 | 使う場所 |
| --- | --- | --- | --- |
| `--color-ink-link` | `#9CC9EE` | スナックバー(`ink` 面)の上のリンク | `shared/ui/AppSnackbar.vue:56` |
| `--color-placeholder` | `#66727E` | 入力のプレースホルダー | `shared/theme/global.css:209` |

- `focus`(`#0B57D0`)・`ink`(`#26323E`)・`line-strong`(`#6F7C88`)は theme の独自色名(`shared/theme/tokens.ts:48-52`)。2.1 の「プレースホルダー」の行(面と文字の表)は、色名ではなく上の CSS 変数で使う。
- **上の 2 色のほかに、`#fff` の直書きが 3 か所ある**(`#FFFFFF`=`surface` と同値。theme の `surface` を引かずに書いている): ブランドのロゴマークの波線の `stroke="#fff"`(`admin/shell/SideNav.vue:46`)、スイッチのつまみの `background-color: #fff`(`admin/components/form-parts/SettingSwitch.vue:107`・`admin/components/auto-refresh-switch/AutoRefreshSwitch.vue:66`)。`tokens.ts`・テスト・フィクスチャ・生成コードを除いて `#[0-9a-f]{3,8}` を探した結果は、上の 2 色と `#fff` の 3 か所だけ(2026-12-05)。`rgb(255` や `white` の直書きはない。
- `rgba()` の直書きは、本文色 `#1A2530`(`26,37,48`)の影だけ(スキップリンク `admin/shell/SkipLink.vue:25` は不透明度 .16、確認ダイアログ `ConfirmDialog.vue:147` は .2)。

## 2.3 余白・寸法(C3-DS-02・IN-02。実装で確定)

v0.1 の 2.3(入力欄 40px)と 3.2(`density: 'comfortable'`)は矛盾していた。Vuetify 4.3.4 で実測した結果、**入力欄の高さは `density: 'compact'` が 40px、`comfortable` が 48px**だった。実装は 2.3 の値(40px)を守り、`compact` を使う(3.2 を訂正する。下の 3.2)。

| 項目 | 実装 | 根拠 |
| --- | --- | --- |
| 入力欄(`VTextField`・`VSelect`・`VTextarea`・`VCombobox`) | `density: 'compact'`=40px。幅 600px 未満は 44px | `shared/theme/defaults.ts:2,12-35`、`global.css:163-165` |
| ボタン | 通常 36px(Vuetify の既定)。小型は 32px(Vuetify の既定は 28px)で、アイコンだけの小型ボタンは 32×32px。幅 600px 未満は、通常・小型・アイコンとも 44px | `global.css:146-162` |
| 表 | `density: 'comfortable'`。見出し 40px、行は `min-height: 48px`(2 行になる行は 60px 前後)。ホバーは `primary` の 5% | `defaults.ts:38-39`、`admin/components/data-table/dataTable.css` |
| ページ見出しの `⋮`(S2 の `PageActions`) | 36×36px(Vuetify の既定の 48px だと、隣の 36px のボタンと縦にずれるため)。幅 600px 未満は 44px | `admin/templates/PageActions.vue:110-115` |
| 行の `⋮`(S1 の `RowActions`) | 小型のアイコンボタン=32×32px | `global.css:150-153` |

2.3 の「Vuetify の `density` との対応は実装後に実測して調整する(未確認)」は、上の実測で解消した。

## 2.6 フォーカス・動き(C3-DS-07。実装で確定)

フォーカスリングはアプリ共通 CSS(`shared/theme/global.css:104-138`)で、次のとおり定義している(Vuetify 既定の不透明度 0.12 の重ねは見えにくく、`VSwitch`・`VCheckbox`・`VRadio` ではリング自体が出ないため。レビューの指摘への対応)。

| 対象 | リング |
| --- | --- |
| 一般(`:focus-visible`) | `outline: 2px solid rgb(var(--v-theme-focus))`・`outline-offset: 2px` |
| 入力欄(`.v-field--focused`) | 同じ 2px のリング・`outline-offset: 1px`。内側の `input`・`textarea`・`select` の `:focus-visible` は `outline: none`(二重に出さない) |
| スイッチ・チェックボックス・ラジオ(`VSelectionControl`) | ネイティブの `<input>` は `opacity: 0` で一般のリングが描かれないため、見えている部品の周囲に 2px のリングを描く。チェックボックスとラジオはボックス(`.v-selection-control__input > .v-icon`。`outline-offset: 0`、角丸 4px、ラジオは 50%)、スイッチはトラック(`.v-switch__track`。`outline-offset: 2px`)。Vuetify 既定の重ね(`::before`)は不透明度 0 にする。表示するのは Vuetify が付ける `v-selection-control--focus-visible`(キーボード操作のとき)だけ |

動き(スケルトンの光沢・進行バーのみ。`prefers-reduced-motion: reduce` で停止)は v0.1 のとおり。

## 3.1 テーマ設定(`mobileBreakpoint`。実装で確定)

`createVuetify` の `display.mobileBreakpoint` は `'md'`(`shared/theme/display.ts` の `displayOptions`)。Vuetify 4.3.4 の実機で、**839px で `mobile`、840px で `mobile` でない**ことを確認した(0030 の FARC-U-14)。v0.1 の「公式ソースの読解による。実機 4.3.4 で要確認」は、この確認で解消した。

## 3.2 コンポーネントの既定値(`defaults`)(C3-DS-01・C3-DS-02・IN-01・IN-02。実装で確定)

v0.1 の表を、次のとおり訂正する(ほかの行は v0.1 のまま。実装は `shared/theme/defaults.ts`)。

| コンポーネント | v0.1 | 実装 |
| --- | --- | --- |
| `VTextField` / `VSelect` / `VTextarea` / `VCombobox` | `density: 'comfortable'` | **`density: 'compact'`**(40px。2.3)。`variant: 'outlined'`・`color: 'primary'`・`hide-details: 'auto'` は v0.1 のとおり |
| `VAlert` | `variant: 'flat'`・`*-container`・左帯(`border: 'start'`) | **使わない**。自前の `PageAlert`(`shared/ui/PageAlert.vue`。4.7)。`defaults` の行もない。理由: `VAlert` は `role="alert"` を固定で付け、`role` を持たない注記(情報)を作れないため(Vuetify 4.3.4 で確認) |
| `VBreadcrumbs` | 区切りは `mdiChevronRight`・`density: 'compact'` | **使わない**。自前の `PageBreadcrumbs`(`admin/templates/PageBreadcrumbs.vue`。5.2)。理由: 末尾の項目に `aria-current="page"` が付かず、区切りのアイコンも自前で描く必要があるため。`defaults.ts:46` に `VBreadcrumbs` の行が残るが、`v-breadcrumbs` を使う箇所はない |
| `VDataTable` / `VDataTableServer` | `density: 'comfortable'`・`hover: true`(`hover` が 4.3.4 にあるかは未確認) | `density: 'comfortable'`・`hover: true`。**`hover` は 4.3.4 にある(確認済み)** |
| `VNavigationDrawer` | 840px 以上で常時表示・未満で `temporary`。幅 232px。`permanent` の付け方は公式ソースの読解で、実機で要確認 | `defaults` は `width: 232` だけ。**静的な `permanent` を付けず**、常時表示・一時表示の切替は Vuetify の `mobile` 判定(`mobileBreakpoint: 'md'`)に任せる。**一時表示(`mobile`)のときの幅は 272px**(`AppShell.vue:130`)。`retain-focus`・`capture-focus` は一時表示のときだけ有効(`:retain-focus="mobile"`・`:capture-focus="mobile"`)。**Esc は Vuetify が扱わない**(4.3.4 で確認)ので、`AppShell` が自前で受けて閉じる(`AppShell.vue:99-105`) |
| `VList`(ナビ) | `nav: true`・`density: 'comfortable'`・`color: 'primary'` | v0.1 のとおり |

## 4.2 ボタン・4.13 状態に応じた操作の出し分け(C3-DS-09。実装で確定。S2 の文字のみは承認済み(ユーザー承認 0028))

- **`ActionSpec`(状態→操作の表の 1 項目)は 5 項目で、アイコンを持たない**: `{ id, label, visible, disabledReason, level }`(`admin/lib/actions.ts:17-25`)。`level` は `normal`(通常)・`confirm`(要確認・標準)・`confirm-warning`(要確認・警告つき)・`confirm-typed`(要入力確認)で、4.8 の水準に対応する。画面ごとの表は `features/sources/sourceActions.ts`・`features/jobs/jobActions.ts`。
- **ページ見出しの操作(`PageActions`)**: 主操作は `primaryId` で指す 1 つだけ(primary=塗り)、それ以外は outlined。`visible: false` は出さない。`disabledReason` があれば無効にし、理由を**ボタンの下**に補助文字(右寄せ・最大 28 文字幅)で出して `aria-describedby` で結ぶ。**水準が `confirm-typed`(要入力確認。データソースの削除)の操作は、常設のボタンにせず、末尾の `⋮` のメニューに入れる**(危険な操作を常設しない。`RowActions` と同じ規則)。
- **S2 の「編集」「クロール起動」は文字のみ**(アイコンなし。ユーザーが承認。0028)。v0.1 の 4.2 の「アイコン付きにする場合はアイコンを左に置く」は、アイコン付きにするボタンがある場合の規則として残る。
- 行の主操作(S1 の「クロール起動」)だけは、表のカード幅が 720px 未満(viewport 約 1010px 未満)のとき**アイコンのみ**(`mdiPlayCircleOutline`)になる。アクセシブルネームは「操作名(識別子)」のまま、ツールチップ(`title`)に操作名を出す(`admin/components/data-table/RowActions.vue`、`features/sources/components/SourceRowActions.vue`)。

## 4.3 データテーブル(C3-DS-04・DEC-4。実装で確定。Space は確定(ユーザー決定。0032))

v0.1 の 4.3 のうち、次を訂正・確定する。

- **見出しの並べ替えは Enter だけ**。Space キーでは並べ替わらない(Vuetify 4.3.4 の見出しのソートボタンの挙動)。**この制約を仕様として受容する**(確定(ユーザー決定。0032)。E の FARC-U-2 の「Space 対応は再検討」を閉じる。E 側の記述の更新はフェーズ 3)。v0.1 の「Enter(Space は実装時に確認)」を「Enter のみ」に読み替える。並べ替えは単一列(複数列のソートは使わない)。
- **`:mobile="null"` を明示する**: `VDataTable*` の `mobile` の既定は `false` で、そのままでは `display.mobileBreakpoint`(`md`)に従った切替が働かない。`null` を渡すと従う(`AdminDataTable.vue:66`)。幅 840px 未満の「行をカード状に積む」切替は、この `mobile`(viewport 基準)のまま。
- **見出しの `<th>`**: `scope="col"` を自前で付ける。並べ替えできる列が今の並びの対象でないときは `aria-sort="none"` も自前で付ける(Vuetify は並んでいる列にしか付けない)。`admin/components/data-table/tableModel.ts:23-40`。
- **`VDataTableServer` のイベント**: `@update:options` は初期表示でも 1 回発火するため、`update:page`・`update:itemsPerPage`・`update:sort-by` の個別のイベントで受ける(二重に取得しない)。
- **フッター(ページ送り)は Vuetify の既定**(`VDataTableFooter`)。端のボタンは native の `disabled` になり、押した直後にフォーカスが `body` へ落ちる。4.15 の `aria-disabled` の規則は O1 のシャード配置のページ送りだけが対象で、表のフッターには適用しない(実装側の見送り。0026 の S-6)。
- `hover`(`primary` の 5%)は、4.3.4 の `hover: true` で満たす(3.2)。

## 4.6 フォーム項目と検証エラー(C3-DS-06。実装で確定)

v0.1 の「送信時はフォーム上部に件数付きのエラー要約を出し、フォーカスを要約に移す」について、実装の挙動を次のとおり定める(レビューの指摘への対応)。

- **要約は、送信時の内容を控えず、現在も残っているエラーに追従する**。直した項目は要約から消え、件数も減る。残りが 0 件になったら要約を閉じる(`features/sources/composables/useSourceForm.ts:110-125`)。要約の文言は項目のエラーと同一。
- フォーカスを要約へ移すのは**送信時だけ**(直している間は移さない)。要約の見出しは「入力内容を確認してください(N 件)」(`shared/ui/ErrorSummary.vue`。`role="alert"`・`tabindex="-1"`)。項目へのリンクは、押すと該当の入力欄へフォーカスを移す(折りたたみの中の項目は、先に開いてからフォーカスする)。

## 4.7 通知(アラートとスナックバー)(C3-DS-01・IN-01。実装で確定)

- **ページ内・ダイアログ内のアラートは `PageAlert`(自前)**。左帯 4px の `*-container` 面(`type`=`info`・`warning`・`error`・`success`)、内側余白 12px 16px、角丸 4px、アイコン 24px、太字の 1 行目(任意)、本文、操作ボタンのスロット(`shared/ui/PageAlert.vue`)。**`role` は props で切り替える**: 取得失敗・操作の失敗は `alert`、読み込み後の情報は `status`、静的な注記は付けない。v0.1 の表の「取得失敗は `role="alert"`」は、この規則の一部。
- スナックバーは `VSnackbar`(`timeout: 6000`・`location: 'bottom'`・`color: 'ink'`)。表の「ダイアログ内アラート」は、`OperationFailureAlert`(`admin/dialogs/OperationFailureAlert.vue`)が `PageAlert` を使って出す。

## 4.8 確認ダイアログ(C3-DS-05。実装で確定)

`ConfirmDialog`(`admin/components/confirm-dialog/ConfirmDialog.vue`)の実装で、v0.1 の 4.8 に次を足す。

- **実行中(`pending`)は、Esc でも背面クリックでも閉じない**(`persistent` を水準に関わらず有効にする)。実行ボタンとキャンセルも無効にする(二重送信を防ぎ、結果のアラートの見逃しを防ぐ)。v0.1 の「Esc で閉じる」は、実行中でないときの規則。
- **内容が画面より高いとき(両方のオプションを開いた DLG-1、失敗のアラートつきなど)は、本文だけがスクロールする**。上端の帯・見出し・操作ボタン(キャンセル・実行・閉じる)は常に見える(本文以外は `flex: none`、ダイアログは `max-height: 100%` の縦並び)。
- 拒否(再試行できない失敗)のあとは、実行ボタンを外し、キャンセルの文言を「閉じる」に置き換える(admin-view 7.7 のとおり)。
- 初期フォーカス・閉じ込め・閉じたときの復帰は、設計どおり動くことを確認した(10.3)。

## 4.9 日時・数値・識別子の表記(DEC-2・HO33。確定(ユーザー決定。0001 Q5))

- 日時は**ブラウザのローカル時刻のまま**にする。**ブラウザと Crawler のタイムゾーンが異なる場合の追加表示はしない**(v0.1 の「未決」を閉じる。A の HO-33 も同じ決定で閉じる。A 側の状態の更新はフェーズ 4)。書式は `YYYY-MM-DD HH:mm`(秒が必要な箇所だけ `:ss`)、タイムゾーンの略称は付けない。
- 実装: `shared/lib/datetime.ts`(書式はロケールに任せず `Intl.DateTimeFormat` の部品から組み立てる)・`shared/ui/TimeText.vue`(`<time datetime>`。読めない値・値なしは「—」+視覚的に隠した文言。既定は「なし」)。
- **Crawler の cron が解釈されるタイムゾーンは、日時とは別に明示する**(現行どおり): S1 の説明文と S2「実行周期」の補足、S3・S4 のヘルプに、**同じ情報**(Admin API(EP-14)の `cron_timezone`)を出す。取得できないときは、入力・操作を止めずに、取得できない旨を出す。**文言は画面ごとに違う**: S1 は説明文「実行周期の時刻は {タイムゾーン}(Crawler の設定)で解釈されます。」(`features/sources/composables/useSourcesListPage.ts:13-25`。admin-view v0.3 の 7.2)、S2 は補足「{タイムゾーン}(Crawler の設定)で解釈」(`models/settingsView.ts:115-125`)、S3・S4 はヘルプ「この cron は {タイムゾーン}(Crawler の設定)で解釈されます。」と、取得不能時の警告(`components/SourceForm.vue:425-440`)。S2〜S4 の文言は sources(フェーズ 2)で書く。

## 4.14 件数つきタブ(`CountTabs`。対応表の行外。実装で確定。出典: admin-view v0.2 の 10.4 の持ち越し)

**件数の数字ボックスは省略できる**: タブの定義の `count` を省略したタブは、数字ボックスを出さない(件数のないタブ。O1 の「クラスタ状態」「リクエスト送信」。ほかの見た目は v0.1 の 4.14 のとおり)。実装は `admin/components/count-tabs/CountTabs.vue:4,52-62`(`item.count !== undefined` のときだけ描く)、O1 のタブ定義は `admin/features/opensearch/opensearchTabs.ts`(2 タブとも `count` なし)。

## 4.15 シャード配置のマトリクス(C3-DS-10。実装で確定)

- **端のボタンの `aria-disabled` は、実機 4.3.4 で確認した**(v0.1 の「実機 4.3.4 で要確認」を解消)。端の「前へ」「次へ」は `aria-disabled="true"` にし、`disabled` にしない(押した直後に無効になってもフォーカスを失わないため)。`VBtn` は `aria-disabled` を透過するがクリックは発火するので、ハンドラの先頭でも端のページを判定する(範囲外では何もしない)。`admin/components/shard-matrix/ShardPager.vue:3-4,22,41,58`。
- 表(4.3)のフッターのページ送りは Vuetify の既定(native `disabled`)で、この規則の対象外(4.3)。

## 5.1 構成(DEC-1。確定(ユーザー決定。0001 Q4))

**サイドバー下端の外部リンク(OpenSearch Dashboards)は、デスクトップ幅で 2 行に折り返す。これを仕様として受容する**(コードは変えない)。

- 1280px(サイドバー 232px)では、リンクの幅は 207px(左右の余白 12px を引いた内側は 183px)、アイコン(16px)は右端(リンクの左端から x=179〜195、右の余白 12px)、ラベル「OpenSearch Dashboards」は 2 行(ラベルの幅 155px)になり、リンクの高さは約 44px(最小 40px)。実測の出典は 0033 の 4 章(実装と、設計のモック `mockups/admin-dashboard-v0.1.html` を同じ幅で測った。どちらも 207px・約 44px で 2 行)。`mockups/design-system-v0.1.html` も同じ構造(サイドバー 232px の列・左右の余白 12px・右の境界 1px)なので、計算上は 207px(232−1−24)。高さの約 44px は目視で、再現手順は記録していない。
- モバイルのドロワー(幅 272px)では 1 行(247×40px)。375px・320px とも同じで、崩れない。
- サイドバーの幅・余白・フォントは変えない。直す場合は、デザインとして幅・余白・フォントのいずれかを決め直す(別の判断)。
- 見本: `mockups/design-system-v0.2.html` の `#extlink`(デスクトップ幅とドロワー幅を並べた注記)。

## 5.3 ナビ項目の一元管理(route `meta`)(HO26。実装で確定)

v0.1 の 5.3 のうち、外部リンクと `featureFlag` の記述を、実装(`router/meta.d.ts`・`shell/externalLinks.ts`・`shell/ExternalLinks.vue`・`shell/navItems.ts`・`shell/SideNav.vue`)に合わせる。**HO-26 の「DS を直すか本設計を直すか」は、DS を直す側で解消する**(出典: プラン(本タスクの 0002。ユーザー承認 2026-12-05))。**E 4.5・F 3.5 は、外部リンクの定義表に `featureFlag` を持ち、外部リンク領域でも評価すると書いている。実装は評価しないため、E・F の追従はフェーズ 3 で行う。**

| v0.1 の記述 | 実装 |
| --- | --- |
| 「ナビ項目の定義は route `meta` にだけ持ち、別のナビ項目の定義ファイルを持たない」 | 画面(route)を持つナビ項目は route `meta.nav` だけが定義する(v0.1 のまま)。**route を持たない外部リンク項目は、route `meta` ではなく定義表 `shell/externalLinks.ts` に持つ**(下の表) |
| `nav` の `nav.external`(外部リンク領域に出す) | **`nav.external` はない**。`meta.nav` は `{ label, icon, group, order }` の 4 項目(`router/meta.d.ts:14`)。外部リンクは route を持たない |
| `featureFlag`(設定されていないときにナビとルートを隠す) | `featureFlag` は route `meta` のキー(`meta.d.ts:16`)。**評価はナビ(`SideNav`)だけで、ルートは隠さない**(ルーターのガードで評価しない)。MVP の `/meta`(EP-14)にフラグはなく、`featureFlag` を持つ route もない。`SideNav` は「フラグを持つ route は出さない」(`isFeatureEnabled: () => false`)の安全側にしてある(`SideNav.vue:18-22`、`navItems.ts:27,46`) |

**外部リンクの定義表**(`admin/shell/externalLinks.ts`): `externalLinks: readonly { id, label, source }[]`。`source` は URL の取得元で、MVP は `'dashboards'`(EP-14 の OpenSearch Dashboards の URL)の 1 件(`id: 'opensearch-dashboards'`・`label: 'OpenSearch Dashboards'`)。項目を足すときはこの表に 1 行足し、`source` の取得元を `ExternalLinks.vue` が対応づける。

- 表示するかは `/meta`(EP-14)の値で決まる。URL が `null`(未設定・EP-14 の失敗を含む)なら、領域ごと出さない。`toSafeExternalUrl` で `http:`・`https:` 以外(`javascript:` など)は出さない。
- 描き方: `<ul aria-label="外部リンク">`。リンクは `target="_blank" rel="noopener"`、ラベルの右にアイコン `mdiOpenInNew`(16px・右端・`on-surface-variant`)、視覚的に隠した「(別タブで開く)」。高さは最小 40px、左右の余白 12px、ホバーは `primary` の 8%(`ExternalLinks.vue`)。
- `featureFlag` の評価は、外部リンク領域では行わない(定義表に `featureFlag` の項目はない)。

`navGroups`(グループ ID・順序・表示名)は v0.1 の表のとおり(`router/navGroups.ts`)。未定義のグループ ID を書いたときは、開発時に警告を出し、末尾のグループとして出す(v0.1 のとおり)。

## 6.3 フォーム / 編集(`form`)(C3-DS-03・IN-03。実装で確定。レビュー・設計書間の矛盾の解消)

v0.1 の 6.3 は「最大幅 640px の 1 列のカード」の 1 種類だった。実装は 2 種類で、`FormPage` の `sectioned` で切り替える(`admin/templates/FormPage.vue`)。

| 型 | 構成 | 最大幅 | 使う画面 |
| --- | --- | --- | --- |
| 1 カード | 1 枚のカード(内側余白 24px)の中にフォーム | **640px** | カードを分けないフォーム(v0.1 のとおり) |
| 複数カード(`sectioned`) | フォーム本体が持つ複数のカードを縦に並べる | **720px** | S3・S4。カードは **4 枚**: 「基本」「取得設定」「実行周期」「削除の判断」(`features/sources/components/SourceForm.vue`) |

- 複数カードのフォームの操作行(「キャンセル」「保存」)は、**カードの外**、最後のカードの下に右寄せで置く(折り返しあり。`source-form__actions`)。保存ボタンはキャンセルの右。
- 4.6 の「1 行のフォームは 1 列、最大幅 640px」は、1 カードの型の規則。S3・S4 の幅は `admin/sources-v0.1.md` 2.2(720px のカードの縦並び)のとおりで、**DS と画面仕様の矛盾はこれで解消する**。
- それ以外(読み込み中・検証エラー・送信エラーの状態、保存後の戻り先、離脱確認なし)は v0.1 のとおり。stale のアラートとフォームのカードの間隔は 16px。

## 10.3 Vuetify を使う上での注意(C3-DS-08。実装で確定)

v0.1 の「実機 Vuetify 4.3.4 での確認事項」の結果(実装タスクの 0030 の FARC-U-14。ほかは 0006・0011・0020・0026)。

| 確認事項 | 結果 |
| --- | --- |
| `mobileBreakpoint: 'md'` と常時表示・一時表示の切替 | 確認済み。839px で `mobile`、840px で `mobile` でない(3.1) |
| `VNavigationDrawer` の Esc・フォーカス | Esc は Vuetify が扱わないため自前(3.2)。`retain-focus`・`capture-focus` は `mobile` のときだけ。`permanent` は付けない |
| `VDialog` のフォーカス・Esc・復帰 | 設計どおり(閉じ込め・Esc・開いた操作への復帰。4.8) |
| `VDataTableServer` の `hover` | ある(確認済み。3.2)。`aria-sort="none"` は自前、見出しのキー操作は Enter のみ(4.3) |
| `VAlert` の左帯 | 満たすが、`role` を固定するため使わず自前(3.2・4.7) |
| `VBreadcrumbs` の `divider` | 末尾の `aria-current` が付かないため、使わず自前(3.2) |
| `VExpansionPanels` の遅延描画と検証 | 満たす(閉じたまま送信するとパネルが開き、要約リンクが該当の入力へフォーカスする。4.20) |
| メニュー項目から開いたダイアログを閉じたときの復帰 | 満たす(`⋮` のボタンへ戻る。メニューを閉じてから `action` を出す) |
| `VBtn` の `aria-disabled` | 一部だけ。パターン追加の上限と O1 のページ送りは `aria-disabled`、表のフッターのページ送りは native `disabled`(4.3・4.15)、確認ダイアログの実行ボタンは native `disabled`+理由文(4.8) |
| density・高さ | DS どおり(2.3。S2 の `⋮` は 36×36 に補正済み) |
| `VTabs`、J1 の全列の最小幅 916px(フォント依存) | **この結果には記録がなく、未確認のまま** |

指定ブラウザ(Firefox 128・Safari 16.4)での確認は、指定版を入手できず未確認(代替の Firefox 159.0・WebKit 27.2 で D1・S1・J1・O1・S2・DLG-1 を確認。0030 の FARC-U-15)。

## 14. 未解決事項・ユーザー確認が必要な点(差分)

v0.1 の 14 章の箇条書きのうち、次の 3 つの状態を更新する(ほかは v0.1 のまま)。

- **日時の表示タイムゾーン: 閉じた**。ブラウザのローカル時刻のままとし、cron のタイムゾーンは S1・S2(と S3・S4 のヘルプ)に併記する(4.9。確定(ユーザー決定。0001 Q5))。A の HO-33 も同じ決定で閉じる(A 側の状態の更新はフェーズ 4)。
- **`VDataTable` の行高・`density` と各部品の props の実測: 確認済み**(2.3・3.2・10.3。実装で確定)。`VTabs` と J1 の最小幅は未確認のまま(10.3)。
- **`@mdi/js`(Apache-2.0)の社内ポリシー上の扱い: 確認済み**(使ってよい。出典: 実装タスク `20261127_implement_admin_view` の 0001 Q3(ユーザー回答)。0030 の FARC-U-3。**本タスクの 0001 の Q3(新規 I-n を作らない)とは別の件**。区分=確定(出典: 実装タスクの 0001 Q3。ユーザー回答)。対応表の行外)。**14 章が、v0.1 の 10.1 の表の「アイコン」の行の「社内ポリシー上の扱いは未確認」を上書きする**(10.1 の本文は変えない)。

追従改訂が必要な既存設計(SD §7.5。最新は v0.9 で、§7.5 は v0.9 でも「Web UI の技術スタックは未決定」のまま未更新。配信方式)は、v0.1 のまま(本タスクの範囲外)。

---

## 改訂の記録(v0.2)

| 項目 | 内容 | 区分 | 対応するモック |
| --- | --- | --- | --- |
| C3-DS-01・IN-01(3.2・4.7) | `PageAlert`・`PageBreadcrumbs` は自前 | 実装で確定 | 見送り(下の理由) |
| C3-DS-02・IN-02(2.3・3.2) | density は `compact`(40px) | 実装で確定 | 見送り |
| C3-DS-03・IN-03(6.3) | フォーム幅は 640px(1 カード)と 720px(複数カード・4 カード) | 実装で確定 | 見送り |
| C3-DS-04・DEC-4(4.3) | Enter のみ・`:mobile="null"` | 確定(ユーザー決定。0032)/ 実装で確定 | 見送り |
| C3-DS-05(4.8) | pending 中は Esc 無効・本文のみスクロール | 実装で確定 | 見送り |
| C3-DS-06(4.6) | エラー要約は現在のエラーに追従 | 実装で確定 | 見送り |
| C3-DS-07(2.6) | フォーカスリング | 実装で確定 | 見送り |
| C3-DS-08(3.1・10.3) | FARC-U-14 の結果 | 実装で確定 | 見送り |
| C3-DS-09(4.2・4.13) | `ActionSpec` にアイコンなし。S2 の操作は文字のみ | 実装で確定 / 承認済み(ユーザー承認 0028) | 見送り |
| C3-DS-10(4.15) | ページ送りの `aria-disabled`(O1)・表のフッターは native `disabled` | 実装で確定 | 見送り |
| C3-DS-11(2.1) | 直書きの色(CSS 変数 2 色+`#fff` 3 か所) | 実装で確定 | 見送り |
| DEC-1(5.1) | サイドバー外部リンクの 2 行折り返しを受容 | 確定(ユーザー決定。0001 Q4) | **反映**(`design-system-v0.2.html` の `#extlink`) |
| DEC-2・HO33(4.9・14) | 日時はローカル時刻のまま、cron の TZ は S1・S2(と S3・S4 のヘルプ)に併記 | 確定(ユーザー決定。0001 Q5) | 見送り |
| HO26(5.3) | 外部リンクは `shell/externalLinks.ts` の定義表。`featureFlag` はナビだけで評価 | 実装で確定(DS を直す側で解消する方針は、プラン 0002 のユーザー承認 2026-12-05) | 見送り |
| (対応表の行外)3.2・4.2・4.3・4.7 の補足 | 各節の中の、実装の事実の小さな補足(一時表示のドロワー幅 272px、`PageActions` の理由表示と要入力確認の `⋮`、表のイベントとフッター、`OperationFailureAlert`) | 実装で確定 | 見送り |
| (対応表の行外)4.14 | O1 のタブでは件数の数字ボックスを省略できる | 実装で確定(出典: admin-view v0.2 の 10.4 の持ち越し) | 見送り |
| (対応表の行外)14 章 | `@mdi/js` の社内ポリシー上の扱いを確認済みに | 確定(出典: 実装タスク `20261127_implement_admin_view` の 0001 Q3。ユーザー回答。対応表の行外) | 見送り |

見送りの理由(共通): **仕様書を正とし、モックは見た目の確認用。実装済みのため、次の画面改訂で追従する。**
