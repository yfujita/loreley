# フェーズ 0B: Vuetify の先行確認(SFE-U-6。2026-12-13)

`code-implementer` が、一時ページ(Search の `setupVuetify`・`global.css`・Vuetify 4.3.4)と Playwright の Chromium で確認した。試作はすべて消し、追跡ファイルの差分はない。WebKit・Firefox と実際の読み上げは未確認。

**以下の「指示」はフェーズ 4〜6 の実装者が読む。**

## 1. `VMenu` 内のチェックボックス(フェーズ 4)

事実(手当てなし): 開いてもフォーカスは起動ボタンに残る(直後の `nextTick` の `focus()` は失敗)。`close-on-content-click` の既定は true。`retain-focus` がないと Tab・Shift+Tab で閉じて外へ出る。Esc・中の「閉じる」では起動ボタンに戻るが、外側の余白のクリックでは body に落ちる。

指示(SFE の表 1「不足する動きだけ補う」の範囲内):

- `<v-menu v-model :close-on-content-click="false" retain-focus :activator-props="{ 'aria-haspopup': 'dialog' }">`
- 初期フォーカスは `@after-enter` で最初のチェックボックスの `input` に `focus()`
- `@after-leave` で `document.activeElement === document.body` のときだけ起動ボタンに戻す(利用者が他の要素を押したときは奪わない)
- 親の状態を直接 `false` にする閉じ方では `update:modelValue` が出ない。**反映は開閉の ref の `watch` で行う**(全ての閉じ方で 1 回)
- `role="dialog"`・名前・`data-testid="q1-source-menu"` は中の `VCard` に付ける
- `retain-focus` ありの Tab 順は、チェックボックス →「選択を外す」→「閉じる」→ 先頭(UI 5.4 どおり)。Space で切り替わる

## 2. `VPagination`(フェーズ 5)

事実: 前後のボタンの名前は「前のページ」「次のページ」(上書き不要)。番号は「{n}ページ目に移動」・「現在のページ、ページ {n}」。`aria-label` は `nav` に付き、`data-testid` は上書きできる。`length=1` でも描かれる。現在のページは `aria-current="true"`(UI 5.7 は `page`)。ボタンは 48px、600px 未満でも `min-width` により 56×44px。矢印キーでページが変わる(内蔵)。端に達すると body にフォーカスが落ちる。

指示:

- `#item="{ isActive, page, props }"` で `<v-btn v-bind="props" variant="text" color="on-surface" :aria-current="isActive ? 'page' : undefined">`
- 1 ページのときは `v-if` で出さない
- scoped CSS: `:deep(.v-pagination__list)` に `flex-wrap: wrap; gap: 4px`、`> li` に `margin: 0`、`.v-btn` に `width`・**`min-width`**・`height` 36px(600px 未満は 44px)
- 現在のページは `:deep(.v-pagination__item--is-active .v-btn)` を `primary` の塗り・`on-primary` の文字にし、`.v-btn__overlay` を `opacity: 0`(overlay の打ち消しは未実測)
- 端に達した後のフォーカスは、件数行の `h2` への移動で拾う
- **600px 未満の番号の数は下の「ユーザー判断」を参照**

## 3. `VDialog`(フェーズ 6)

事実: `scrollable` と「`VCard` > 見出しの `div` + `VCardText`」で見出しは固定され本文だけがスクロールする(表 3 の flex の代替は不要)。`aria-labelledby` は自動で付かない。`activator` がないと閉じた後は body に落ちる。見出しからの Shift+Tab は背後へ抜ける。閉じた後のスクロール位置は保たれる(開いている間の `scrollY` は 0 と読めるので E2E で比較しない)。

指示:

- `:fullscreen="width < 600" scrollable max-width="880" max-height="90%" aria-labelledby="…" data-testid="dlg-preview"`
- 全画面のとき `VCard` は `rounded="0"`・`:border="false"`
- 見出しは `@after-enter` で `focus()`
- 見出しに `@keydown.shift.tab.exact.prevent` を付け、ダイアログ内の末尾の操作(続きのボタン、なければ本文の領域)へ移す
- フォーカスの戻りは `SearchPage` に書く。開くときに `event.currentTarget` を控え、`@after-leave` で `isConnected` を確かめて `focus()`(`activator` は使わない)

## 4. ピルの `VTextField`(フェーズ 4)

事実: 素のままだと `global.css` のリングと 2px の枠が二重の太い線になる。**`append-inner` の `type="submit"` は、そのままではクリックでも Enter でも送信されない**(`VField` の `onClick` が `preventDefault()` する)。mousedown で入力欄にフォーカスが移る。

指示(素の `input` への切り替えは不要):

- ボタンは `<v-btn type="submit" rounded="pill" @mousedown.stop @click.stop>`(クリック・入力欄の Enter・ボタンの Enter と Space で送信され、フォーカスが残ることを確認)。**部品テストか E2E に、クリックと Enter の送信を必ず入れる**
- `VTextField` は `id` + `rounded="pill"` + `type="search"` + `autocomplete="off"`。外側の `<label for class="sr-only">キーワード</label>` を使う(`label` の prop は使わない)
- scoped CSS の要点(`--field-h` は 56 / 48 / 52px。56px で実測):

```css
:deep(.v-field) {
  --v-input-control-height: var(--field-h);
  --v-field-padding-start: 0px; --v-field-padding-end: 10px;
  --v-field-input-padding-top: 0px; --v-field-input-padding-bottom: 0px;
  --v-field-padding-top: 0px; --v-field-padding-bottom: 0px;
  padding-inline: 18px 4px; background: rgb(var(--v-theme-surface));
}
:deep(.v-field.v-field--focused) { outline: none; }
:deep(.v-field:has(input:focus-visible)) { outline: 2px solid rgb(var(--v-theme-focus)); outline-offset: 2px; }
:deep(.v-field--variant-outlined .v-field__outline) { --v-field-border-width: 1px; --v-field-border-opacity: 1; }
:deep(.v-field--error .v-field__outline) { --v-field-border-width: 2px; }
:deep(.v-field__input) { font-size: 1rem; line-height: 1.5rem; min-height: var(--field-h); padding-inline: 10px; }
:deep(.v-field__prepend-inner), :deep(.v-field__append-inner) { align-items: center; padding: 0; }
:deep(.v-field__append-inner .v-btn) { height: calc(var(--field-h) - 10px); padding-inline: 22px; }
```

- 未調整の値: 虫眼鏡の 20px・`on-surface-variant`(エラー時は Vuetify が赤にするので打ち消す)、48・52px、600px 未満の左右 18px

## 5. 部品テスト(jsdom)の注意

- 既定では `transition` がスタブになり `after-enter`・`after-leave` が発火しない。`global.stubs: { transition: false }` を付ける
- `VPagination` の日本語の名前は jsdom でも確認できる。Tab の循環は E2E で確かめる

## ユーザー判断が要る点

UI v0.1 5.7・7 章の「600px 未満は番号 5 個・ボタン 44px」は 1 行に収まらない。375px で使える幅は 343px、中間ページは 9 個 × 44px = 396px が必要で、既定のままだとページ全体に横スクロールが出る。SFE の表 2 の対処の範囲を超える。**フェーズ 5 の前までに確認する。**

| 案 | 内容 | 375px | 320px |
| --- | --- | --- | --- |
| A(推奨) | 600px 未満は `total-visible=3`、折り返しを許す | 1 行(7 個) | 中間ページだけ 2 行 |
| B | 5 個のまま折り返す | 2 行 | 2 行 |
| C | ボタンを 44px 未満にする | タッチの最小値に反する | 同左 |

## 記録のみ(直さなくても実装できる記述と実物の違い)

- UI v0.1 6.6「`aria-labelledby` は `VDialog` が付ける(要確認)」: 付かないので実装で渡す
- SFE-U-14「`VBtn` は常に `type="button"`」: 正しくは既定値で、`type="submit"` で上書きできる
- SFE の表 1「`update:modelValue` の false(閉じ方によらない)」: 親から直接閉じると出ない(`watch` で回避)
- UI v0.1 5.4「閉じると起動ボタンに戻る」: 外側の別の操作を押して閉じた場合は戻さない
- UI v0.1 8 章「矢印キーに頼る部品は作らない」: `VPagination` は内蔵で矢印キーに反応するが、頼ってはいないのでそのままにする
