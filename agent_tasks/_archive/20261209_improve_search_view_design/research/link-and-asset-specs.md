# 外部リンクの安全対策と画像アセットまわりの外部仕様(調査結果)

> このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-10
- 依頼の要旨: Search View の検索結果タイトルのリンク(`target="_blank"`・`rel="noopener noreferrer"`・`new URL` による判定)と、画像の静的 import・Vuetify 部品の既定について、設計書 `ui-search-functions-v0.2.md`(3.4.2・9 章、SF-U-9)と `ui-search-frontend-v0.2.md`(SFE-U-15・SFE-U-6/12/14)の推測を一次情報で確かめる。
- 対象バージョン:
  - ブラウザ要件: Chromium 119+ / Firefox 128+ / Safari 16.4+
  - `apps/web/package.json`: `vite` `~8.3.8`、`vuetify` `4.3.4`(固定)、`vue` `^3.5`
  - Vite のドキュメントは GitHub のタグ `v8.3.8` の `docs/`、Vuetify はタグ `v4.3.4` のソースを参照した
  - HTML / URL / Infra は WHATWG Living Standard(調査日時点)、Mixed Content は W3C Editor's Draft(2023-02-23)、Referrer Policy は W3C Editor's Draft(2026-03-20)
- 止めた理由: 依頼の 5 項目すべてに、公式仕様・公式ソース・ブラウザ互換データの原文の根拠が付いた(1 周目で、参照先の Issue/PR・ソースの呼び出し先を 1 段たどった)。

## 結論

1. **`noopener` の既定**: HTML 仕様は `rel` に `opener` がなく `target` が `_blank` なら noopener を真にする(2019-02 の whatwg/html#4330)。対応版は Chrome 88 / Firefox 79 / Safari 12.1 で、要件のブラウザはすべて既定で noopener になる。`noreferrer` は Referer を送らない(参照元ポリシーを `no-referrer` にする)うえ、`noopener` の効果も含む。したがって、仕様上 `noopener noreferrer` の `noopener` は冗長。両方を書いても害はなく、意図を明示する意味しかない(解釈)。確度: 高。
2. **混在コンテンツ**: Mixed Content 仕様は、トップレベルの遷移を混在コンテンツの検査から外している(「not considered mixed content」)。https → http の新しいタブへの遷移は遮断されない。ただし別の仕組みとして、Chrome 154(2026-10)で「Always Use Secure Connections」が公開サイト向けに既定で有効になった。http の**公開**サイトへの遷移の前に警告が出うる。プライベート IP・単一ラベルのホスト名・一意でないホスト名には、既定では警告が出ない。確度: 混在コンテンツの対象外は高。Chrome の挙動は中(公式ブログと Chromium の文書に基づく。実機では確かめていない)。
3. **WHATWG URL**:
   - 基底 URL なしの `new URL('http:foo')` は `http://foo/` になる(WPT に `"http:example.com/"`、base null → `"http://example.com/"` がある)。同じスキームの基底 URL があると、相対として解決される(WPT に `"http:foo.com"`、base `http://example.org/foo/bar` → `http://example.org/foo/foo.com` がある)。
   - 前後の「C0 control or space」(U+0000〜U+001F と U+0020)は除かれる。途中のタブ・LF・CR は、位置によらずすべて除かれる。
   - スキームは小文字になる。`protocol` は「scheme + `:`」なので、`javascript:` と `data:` になる。
   - `canParse` は Chrome 120 / Firefox 115 / Safari 17 からで、要件の Chromium 119・Safari 16.4 では**使えない**。
   - 確度: 高。
4. **Vite 8.3.8**: 静的 import は本番ビルドで `/assets/img.2d8efhg.png` のようなハッシュ付きの URL を返す。`build.assetsInlineLimit` の既定は `4096`(4 KiB)、`build.assetsDir` の既定は `assets`。確度: 高(公式ドキュメント。ビルドの実物では確かめていない)。
5. **Vuetify 4.3.4**:
   - `VBtn` に `type` の prop はない。描画で `type={ Tag === 'a' ? undefined : 'button' }` を当てるので、`<button>` なら `type="button"` になる。
   - `VMenu`(`VOverlay`)の `attach` には既定値がない。未指定(かつ `contained` もなく、シャドウ DOM でもない)なら、`document.body` 直下の `.v-overlay-container` に Teleport される。
   - `VTextField` のフォーカスの表示は、`v-field--focused` クラス(`:focus` 相当。`:focus-visible` と区別しない)で、variant ごとに変わる。outlined なら枠の線が 2px・不透明度 1、filled なら overlay の濃さと下線。
   - `rounded="pill"` は `rounded-pill` クラスを付けるだけで、ピル専用のフォーカスの規則はない。
   - 確度: 高(ソース)。ただし、二重表示になるかの見た目は未確認(実物で確かめる必要がある)。

## 論点ごとの根拠

| 論点 | 答え | 根拠(URL・場所・短い引用) | 確度 |
|---|---|---|---|
| 1a. `target="_blank"` の既定の noopener(仕様) | `rel` に `opener` がなければ noopener | HTML LS §4.6.5「get an element's noopener」step 2: "If element's link types do not include the opener keyword and target is an ASCII case-insensitive match for "_blank", then return true." / whatwg/html#4330 "Make target=_blank imply noopener; support opener"(2019-02-07 マージ) | 高 |
| 1b. 各ブラウザの対応版 | Chrome 88・Firefox 79・Safari 12.1(要件のブラウザはすべて対象) | MDN BCD `html.elements.a.implicit_noopener`: chrome "88"、firefox "79"、safari "12.1" | 高 |
| 1c. `noreferrer` は Referer を送らないか | 送らない。参照元ポリシーが `no-referrer` になる | HTML LS §4.6.8 の表: "No Referer (sic) header will be included. Additionally, has the same effect as noopener." / §4.6.5「hyperlink referrer policy」step 1: "If subject's link types includes the noreferrer keyword, then return "no-referrer"." / MDN rel=noreferrer: "omit the `Referer` header and otherwise leak no referrer information" | 高 |
| 1d. `noreferrer` は `noopener` を含むか | 含む | HTML LS §4.6.5 step 1: "If element's link types include the noopener or noreferrer keyword, then return true." / §4.6.8.15: "also implies the `noopener` keyword behavior under the same conditions" / MDN: "additionally to behave as if the `noopener` keyword were also specified" | 高 |
| 1e. 両方書く意味 | 仕様上は `noreferrer` だけで足りる。`noopener` は冗長だが無害。意図(opener を切る)を読み手とテストに明示できる | 解釈: 1d から導出。`rel="noreferrer"` は Chrome 16 / Firefox 33 / Safari 5、`rel="noopener"` は Chrome 49 / Firefox 52 / Safari 10.1 から対応(BCD)。要件のブラウザでは、どちらかだけを解釈するブラウザはない | 高(導出) |
| 1f. 既定の Referrer-Policy | `strict-origin-when-cross-origin`(設計書 3.4.2 の 4 の推測どおり) | Referrer Policy ED §3: "The default referrer policy is "strict-origin-when-cross-origin"." | 高 |
| 2a. https → http のトップレベル遷移は混在コンテンツか | 対象外(遮断・警告の対象ではない) | Mixed Content ED §3.2 の注: "Navigation requests might target top-level browsing contexts; these are not considered mixed content." / §4.4 の注: "We exclude top-level navigations from mixed content checks, but user agents MAY choose to enforce mixed content checks on insecure form submissions." | 高 |
| 2b. 別の警告(HTTPS 既定化) | Chrome 154(2026-10)から「Always Use Secure Connections」が公開サイト向けに既定で有効。http の公開サイトでは、HTTPS に上げられないときに警告が出る。プライベートなサイトには既定で出ない | Google ブログ(2025-10-28)。Chrome 154 で "change the default settings of Chrome to enable “Always Use Secure Connections”"。私的なサイトの例は "local IP addresses like `192.168.0.1`"・単一ラベル・`intranet/`。Chromium の ask-before-http 導入ガイドは "Non-unique hostnames, local IP addresses, and single-label hostnames will also not show warnings"。`HttpsOnlyMode` を `force_enabled` にすると私的なサイトにも警告が出る。`HttpAllowlist` で除外できる | 中(一次の公式文書。実機では未確認。全ユーザーへの展開済みの一次情報は確認していない) |
| 3a. `new URL('http:foo')`(基底なし) | `http://foo/`(失敗しない。検証エラー扱いだが解析は成功する) | URL LS §4.4 scheme state: "Otherwise, if url is special, set state to special authority slashes state." special authority slashes state: "Otherwise, special-scheme-missing-following-solidus validation error, set state to special authority ignore slashes state and decrease pointer by 1." / WPT `url/resources/urltestdata.json`: input `"http:example.com/"`、base null、href `"http://example.com/"`。URL LS の例 `https:example.org` → `https://example.org/` | 高 |
| 3b. 基底 URL ありとの食い違い | 基底のスキームが同じ(`http:`)ときだけ、相対として解決される | URL LS §4.4: "Otherwise, if url is special, base is non-null, and base's scheme is url's scheme:" → "special relative or authority state" / WPT: `"http:foo.com"`、base `http://example.org/foo/bar` → `"http://example.org/foo/foo.com"` | 高 |
| 3c. 前後の空白・C0 制御文字 | 前後の U+0000〜U+001F と U+0020 を除く | URL LS §4.4 basic URL parser step 1: "Remove any leading and trailing C0 control or space from input." / Infra §4.6: "A C0 control is a code point in the range U+0000 NULL to U+001F INFORMATION SEPARATOR ONE, inclusive." "A C0 control or space is a C0 control or U+0020 SPACE." / WPT: `"\u0000\u001b\u0004\u0012 http://example.com/\u001f \u000d "` → `"http://example.com/"` | 高 |
| 3d. 途中のタブ・改行 | 入力の全体から U+0009・U+000A・U+000D を除く(スキームの中でも) | URL LS §4.4 step 3: "Remove all ASCII tab or newline from input." / Infra: "An ASCII tab or newline is U+0009 TAB, U+000A LF, or U+000D CR." / WPT: `"h\tt\nt\rp://h\to\ns\rt:9\t0\n0\r0/p\ta\nt\rh?q\tu\ne\rry#f\tr\na\rg"` → `"http://host:9000/path?query#frag"`、protocol `"http:"` | 高 |
| 3e. スキームの大文字小文字と `protocol` | スキームは小文字になる。`protocol` は scheme + `:` | URL LS scheme start state: "append c, lowercased, to buffer" / §6.1 protocol getter: "return this's URL's scheme, followed by U+003A (:)." / WPT: `"javascript:/../"` → protocol `"javascript:"`、`"data:/../"` → protocol `"data:"` | 高 |
| 3f. `href` が元の文字列と変わる例 | 前後の空白や途中のタブ・改行の除去、スキームの小文字化、特別スキームの `//` の補完と末尾の `/` の付加(`http:foo` → `http://foo/`)、空白などのパーセント符号化 | §6.1 href getter: "return the serialization of this's URL" / §6.2 の例: `new URL('https://example.com/?a=b ~')` → `"https://example.com/?a=b%20~"` / 3a・3c・3d の WPT | 高 |
| 3g. 解析失敗の扱い | コンストラクタは `TypeError` を投げる | URL LS §6.1: "If parsedURL is failure, then throw a TypeError." | 高 |
| 3h. `URL.canParse` の対応版 | Chrome 120 / Firefox 115 / Safari 17。要件(Chromium 119・Safari 16.4)を満たさない。`URL.parse` は Chrome 126 / Firefox 126 / Safari 18 | MDN BCD `api.URL.canParse_static`・`api.URL.parse_static`。コンストラクタは Chrome 19 / Firefox 26 / Safari 14.1(それ以前の Safari は partial) | 高 |
| 4a. 画像の静的 import の出力 | 本番ビルドではハッシュ付きの名前の URL を返す | Vite v8.3.8 `docs/guide/assets.md`: "`imgUrl` will be `/src/img.png` during development, and become `/assets/img.2d8efhg.png` in the production build." | 高 |
| 4b. `assetsInlineLimit` の既定 | `4096`(4 KiB)。これより小さい資産は base64 の data URL にインライン化される | Vite v8.3.8 `docs/config/build-options.md`: Default "`4096` (4 KiB)"、"Imported or referenced assets that are smaller than this threshold will be inlined as base64 URLs"。`build.assetsDir` の既定は "`assets`" | 高 |
| 5a. `VBtn` の既定の `type` | `type` の prop はない。`<a>` 以外で描くときは、描画で常に `type="button"` を付ける。`tag` の既定は `button` | Vuetify v4.3.4 `VBtn.tsx`: `type={ Tag === 'a' ? undefined : 'button' }`、`const Tag = (link.isLink.value) ? 'a' : props.tag`、`makeTagProps({ tag: 'button' })` | 高 |
| 5b. `VMenu` の `attach` の既定 | 既定値なし(undefined)。未指定なら `document.body` 直下の `.v-overlay-container` に Teleport される(シャドウ DOM の中なら、その ShadowRoot へ) | `VMenu.tsx` は `attach` を上書きしない(`omit(makeVOverlayProps({...}), ['absolute'])`)。`VOverlay.tsx`: `attach: [Boolean, String, Object]`(default なし)。`useTeleport` の引数: `const target = props.attach \|\| props.contained` … `return false`。`teleport.ts`: `_target === false ? document.body`、`container.className = 'v-overlay-container'` | 高 |
| 5c. `VTextField` の `rounded="pill"` 時のフォーカス表示 | `rounded="pill"` は `rounded-pill` クラスだけ。フォーカスの表示は variant 依存で、ピル専用の規則はない。プロジェクトの既定は `variant: 'outlined'`(`apps/web/src/shared/theme/defaults.ts:12-17`。Search View が同じ defaults を使うかは未確認)なので、フォーカス時は枠の線(`v-field__outline`)が 2px・不透明度 1 になる。フォーカスは `focus`/`blur` で判定し、`:focus-visible` と区別しない | `VField.tsx`: `variant` の default `'filled'`、`...makeRoundedProps()`、`roundedClasses.value`、`focusClasses.value`。`focus.ts`: `` [`${name}--focused`]: isFocused.value ``。`VField.sass`: `.v-field.v-field--focused .v-field__outline` → `--v-field-border-opacity: 1`、`.v-field--variant-outlined.v-field--focused .v-field__outline` → `--v-field-border-width: #{$field-focused-border-width}`(`_variables.scss`: `2px`)。`rounded.ts` は、文字列の値を `rounded-<value>` のクラスに変える | 高(ソース)。二重表示に見えるかは未確認 |

## 補足

- `href` に解析結果を入れる理由(設計書 3.4.2 の 2)は、3b で裏付けられた。ただし食い違いが起きるのは、Search View のページと `url` のスキームが**同じ**ときだけ。例: http で配信した Search View で `http:foo` を `href` にそのまま入れると、`http://<Loreley のホスト>/search/foo` のように解決される。https で配信していれば、`http:foo` は `http://foo/` になる。MVP は http 配信なので、実際に食い違いうる。
- 9 章の表の期待値と仕様の照合:
  - 4 行目: 前後の空白・改行は除かれる。
  - 5 行目: `java\tscript:` と `java\nscript:` は `javascript:` になるので、スキームの検査で除かれる。
  - 7 行目: `www.example.com`・`/docs/a`・`//evil.example/x` は、基底なしでは解析に失敗する(解釈: scheme start state で、英字以外で始まる値やスキームのない値は no-scheme の扱いになり、基底 null なら failure。`www.example.com` は `:` がないので、スキームとして読まれない)。
  - 8 行目: `https://` はホストがない(host-missing)。`http://exa mple.com` はホストに禁止の文字(空白)を含む。`https://[::1` は IPv6 が閉じていない。いずれも失敗するはず(解釈: URL LS のホストの解析の規則。WPT の個別の行は確かめていない)。
- 10 行目の国際化ドメイン(`https://例え.jp/`)の Punycode の具体値は確かめていない。期待値は、テストを書くときにブラウザ(または Node)の実行結果で固定するのが確実。
- `VBtn` の `type` について(解釈): Vue のフォールスルー属性は、ルート要素の props に後から合わさる。そのため `<v-btn type="submit">` と書けば上書きできるはず(未確認)。設計の「送信しないボタンは `type="button"` を明示する」は、既定と同じ値で、害はない。
- `VMenu` の中身は、DOM 上は `form` の外(body 直下)に描かれる。DOM の `submit` は DOM の祖先関係で決まるので、メニュー内のボタンや入力が `form` を送信することはない(解釈)。
- Admin の `ExternalLinks.vue` は `rel="noopener"` だけ。仕様上 opener は切れているが、Referer は既定のポリシー(`strict-origin-when-cross-origin`)に従ってオリジンが送られる(1f。設計書の申送案-j の判断材料)。

## 出典

| 情報 | URL | 公開/更新日 | 種別 | 状態 |
|---|---|---|---|---|
| HTML LS §4.6.5・§4.6.8(noopener / noreferrer / opener) | https://html.spec.whatwg.org/multipage/links.html | Living Standard(調査日時点) | 公式 | 開いて確認 |
| whatwg/html#4330 | https://github.com/whatwg/html/pull/4330 | 2019-02-07 マージ | 一次 | 開いて確認 |
| MDN rel=noopener | https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/noopener | 不明 | 記事(公式に準ずる) | 開いて確認 |
| MDN rel=noreferrer | https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/noreferrer | 2026-10-28 | 記事(公式に準ずる) | 開いて確認 |
| MDN BCD `html/elements/a.json` | https://raw.githubusercontent.com/mdn/browser-compat-data/main/html/elements/a.json | main(調査日時点) | 一次(互換データ) | 開いて確認 |
| MDN BCD `api/URL.json` | https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/URL.json | main(調査日時点) | 一次(互換データ) | 開いて確認 |
| Mixed Content(W3C ED) | https://w3c.github.io/webappsec-mixed-content/ | 2023-02-23 | 公式 | 開いて確認 |
| Referrer Policy(W3C ED) | https://w3c.github.io/webappsec-referrer-policy/ | 2026-03-20 | 公式 | 開いて確認 |
| Google ブログ "HTTPS by default" | https://blog.google/security/https-by-defau/ | 2025-10-28 | 公式(ベンダー) | 開いて確認 |
| Chromium ask-before-http 導入ガイド | https://chromium.googlesource.com/chromium/src/+/main/docs/security/ask-before-http/ask-before-http-adoption-guide.md | main(調査日時点) | 公式(ベンダー) | 開いて確認(`?format=TEXT` で取得) |
| Android Authority(Chrome 154 で全ユーザーに有効) | https://androidauthority.com/google-chrome-https-security-warnings-default-3725570 | 2026-10-21(検索結果の要約による) | 記事 | 未確認 |
| URL LS §4.4・§6.1・§6.2 | https://url.spec.whatwg.org/ | Living Standard(調査日時点) | 公式 | 開いて確認 |
| Infra LS §4.6 | https://infra.spec.whatwg.org/ | Living Standard(調査日時点) | 公式 | 開いて確認 |
| WPT urltestdata.json | https://raw.githubusercontent.com/web-platform-tests/wpt/master/url/resources/urltestdata.json | master(調査日時点) | 一次(適合テスト) | 開いて確認(前半 200,000 文字) |
| Vite v8.3.8 assets ガイド | https://raw.githubusercontent.com/vitejs/vite/v8.3.8/docs/guide/assets.md | タグ v8.3.8 | 公式 | 開いて確認 |
| Vite v8.3.8 build options | https://raw.githubusercontent.com/vitejs/vite/v8.3.8/docs/config/build-options.md | タグ v8.3.8 | 公式 | 開いて確認 |
| Vuetify v4.3.4 VBtn.tsx | https://raw.githubusercontent.com/vuetifyjs/vuetify/v4.3.4/packages/vuetify/src/components/VBtn/VBtn.tsx | タグ v4.3.4 | 公式(ソース) | 開いて確認 |
| Vuetify v4.3.4 VMenu.tsx / VOverlay.tsx / teleport.ts | https://raw.githubusercontent.com/vuetifyjs/vuetify/v4.3.4/packages/vuetify/src/components/VOverlay/VOverlay.tsx ほか | タグ v4.3.4 | 公式(ソース) | 開いて確認 |
| Vuetify v4.3.4 VField.tsx / VField.sass / _variables.scss / focus.ts / rounded.ts / VTextField.tsx | https://raw.githubusercontent.com/vuetifyjs/vuetify/v4.3.4/packages/vuetify/src/components/VField/VField.tsx ほか | タグ v4.3.4 | 公式(ソース) | 開いて確認 |

## 見つからなかったもの・取れなかったもの

- URL LS の本文に、`http:foo` そのもの(基底 null)の例はなかった。WPT の `"http:example.com/"`(基底 null)と、スキームの状態遷移で裏付けた。WPT の後半(200,000 文字以降)は読んでいない。
- WPT で、スキームの途中にタブ・改行がある `javascript:` の行(`java\tscript:` など)は、読んだ範囲にはなかった。仕様の step 3(全体からの除去)と、`h\tt\nt\rp://...` の行で裏付けた。
- Firefox の HTTPS-First(トップレベルの遷移を https に上げる既定)や、Safari の同種の挙動は調べていない。http の社内サイトへのリンクの体験に関わる可能性がある(次の手がかり: Firefox の `dom.security.https_first` のリリースノート)。
- Chrome 154 で全ユーザーに有効になったことを示すリリースノート(一次)は確認していない(記事の要約だけ)。
- `VTextField` を `rounded="pill"` にしたとき、外側のリングと Vuetify の枠が二重に見えるかは、ソースからは判断できない。見た目は実物で確かめる必要がある(SFE-U-6・SFE-U-14)。

## 確度と不確かな点

- 確認済み(公式仕様・公式ソース・互換データの原文): 1a〜1f、2a、3a〜3h、4a・4b、5a・5b、5c のクラス・CSS の規則。
- 単一ソース・中程度: 2b(Chrome の HTTPS 既定化。Google の公式文書 2 件。実機・リリースノートでは未確認)。社内の http のサイトが、Chrome の「プライベート」(プライベート IP・単一ラベル・一意でないホスト名)に当たらない場合(公開の TLD のホスト名を社内 DNS で引く場合など)は、警告が出うる。
- Vite は、ドキュメントの記述での確認。実際の出力名とインライン化は、ビルドの結果で確かめる(SFE-U-12 のとおり)。Vite 8 は Rolldown に移ったため、出力の命名の細部は版で変わりうる。
- 設計書の記述との食い違い:
  - 食い違いはない。推測のうち次は、すべて裏付けられた: SF 3.4.2 の 2(解決先が変わる。ただし、同じスキームの基底のときだけ)・3(noopener の既定)・4(既定のポリシーは strict-origin-when-cross-origin)・6(混在コンテンツの対象外)。9 章の 9 行目の期待値 `http://foo/`、SFE の `assetsInlineLimit` 4 KiB、`VBtn` の `type="button"`、`VMenu` の body 側への描画。
  - 補足すべき点: 3.4.2 の 6 の「警告・抑止をしない」は、混在コンテンツとしては正しい。ただし、Chrome 154 以降の HTTPS 既定化により、ブラウザ側で http の**公開**サイトに警告が出うる(Loreley 側の対策ではなく、ブラウザの挙動)。
  - 実装上の注意: `URL.canParse` は要件のブラウザ(Chromium 119・Safari 16.4)にないので、`toLinkHref` は `try { new URL(url) } catch` で書く必要がある(設計書は `new URL` を指定しており、整合している)。
