# 0029 フェーズ 11: ドキュメント整備・外部リンクのアイコン・設計書(UI)の整合

作成: 2026-12-01 / 工程: 実施(フェーズ 11)。ブランチ `feature/admin-view-phase11`(基準 `a8631a5`=main。PR #33 は反映済み)。
結果の一覧(実装時確認事項・設計との差異・設計書追従の申し送り・未解決事項)は **0030**。

## 1. 実施した作業

1. **サイドバー外部リンクのアイコンを右側だけにした(実装の修正)**。ユーザー決定(0028)は「右側だけ」だったが、0028 は「実装の変更なし」と書いており、実際のコードは左右とも `mdiOpenInNew` の 2 つだった(`ExternalLinks.vue` の左 `link.icon`+右)。決定に合わせて左を除いた(`ExternalLinks.vue` -1 行、`externalLinks.ts` の `icon` 項目と import を除去)。`SideNav.test.ts` に「アイコンは 1 つだけ・先頭要素は `span`」のテストを追加(左アイコンを戻すと失敗することを確認)。**0028 の「実装の変更なし」は誤り**(この記録で訂正)。E2E にアイコンへの依存はない。
2. **UI 設計書・モックの整合**(`web-ui-designer`): 外部リンクを「ラベルの右の別タブアイコン 1 つだけ」に(DS モック・画面モック 6 つ・DS と admin-view のワイヤー)。S2 の「編集」「クロール起動」を文字のみに(sources のワイヤー・S2 モック)。DS モックの詳細ページ型の見本の同じアイコンはメインエージェントが除いた(S2 と同じ構成のため)。DS・sources・admin-view の版の行に 2026-12-01 の更新を 1 行ずつ追記。DS 5.1 本文は元から「ラベルの右」で変更なし。ほかの食い違い(範囲外 page・⋮ のサイズ・ロック状態の文言など)は別の申し送り(0030 C)で、触っていない。
3. **`apps/web/README.md` を全面更新**(`document-writer`。46 行→約 130 行): 概要(9 画面+404)、Node の版、コマンド(全 11 scripts)、品質ゲートの順序と前提(uv・Playwright のブラウザ・ポート 15173)、`gen:api`/`gen:api:check`、テスト(Vitest・Playwright・`tests/support/`)、依存ルール、ディレクトリ構成と設定ファイル、設計書への参照、dev の `/api` の転送先、Docker ビルド。
4. **`deploy/compose/README.md` は変更なし**: `web` サービス節・冒頭・前提・トラブルシューティングを `nginx/default.conf`・`compose.yaml`・`Dockerfile` と照合し、食い違いなし(`proxy_read_timeout 90s`・301/302/404・`client_max_body_size 2m` など)。`document-reviewer` も反証なし。実機の「読み取りは約 10 秒で 503」は README にないが、食い違いではなく追記の任意事項として入れていない。
5. **0030 を作成**: 実装時確認事項の結果一覧(FARC-U-1〜26・FMOD-U-1〜13)・設計との差異一覧(61 件)・設計書追従改訂の申し送り・全体の未解決事項。

## 2. 変更ファイル

- 実装: `apps/web/src/admin/shell/ExternalLinks.vue`・`externalLinks.ts`・`SideNav.test.ts`
- ドキュメント: `apps/web/README.md`
- UI 設計: `docs/v0.x/ui-design/design-system-v0.1.md`・`admin-view-v0.1.md`・`admin/sources-v0.1.md`、`mockups/` の `design-system`・`admin-dashboard`・`admin-documents`・`admin-jobs`・`admin-opensearch`・`admin-sources`・`admin-sources-detail`(各 `-v0.1.html`)
- 作業記録: 本書・0030

## 3. 検証(メインエージェントが実行。Node 24.22.3)

Node はホストが 25.2.1(`.nvmrc` は 24.15.0)のため、nodejs.org の `node-v24.22.3-darwin-x64.tar.gz`(SHA256 照合済み)をスクラッチパッドへ展開して使った(フェーズ 1 と同じ)。README の手順どおり、`apps/web` で次を実行:

- `npm ci`(`npm audit` の案内が出るのみ。`overrides` 済み)→ `gen:api:check`・`typecheck`・`lint`・`format:check`・`build`: 成功(`build` の出力は 14.5 秒・既知のチャンクサイズ警告のみ。パイプで終了コードを隠した実行だったが、出力に失敗はなく、後続のテストも通った)
- `vitest`(単独で再実行し終了コード 0 を確認): 183 ファイル・**2876 件成功**(0028 の 2875 +1: 外部リンクのアイコンのテスト)
- `test:e2e`(Chromium。全件): **708 件成功**(17.9 分・skipped 0)
- 実装の変更確認: `SideNav` の単体 13 件成功。左アイコンを戻すと追加テストが失敗する(変異)
- モックの目視(Playwright で `file://`): S2 の「編集」「クロール起動」は文字のみ(スクリーンショット確認)。外部リンクのアイコンは D1・S2 のモックとも DOM 上 1 つ(右)・先頭は文字。**サイドバー下端の見た目(右端寄せ・色)は目視していない**(スクリーンショットの範囲外。CSS は DS モックと同じ定義)
- 後続の README の追記(指摘対応)後に `prettier --check README.md` 成功。README の他の例のコマンド(`npm run test -- src/admin/router`・`playwright test … -g` の `--list`・`smoke.spec.ts`)は `document-writer` が Node 25 で実行して成功を確認(Node 24 での再実行は上の全件で代替)。`npx playwright install chromium` の実行確認は、導入済みのため未実施(手順は 0002・0004 に基づく)

## 4. レビュー(`document-reviewer`)と対応

Critical 0・Important 1・Suggestion 5・Nitpick 4。総評「軽微な修正で可」。

| 指摘 | 対応 |
| --- | --- |
| Important: 品質ゲートの前提(uv・Playwright のブラウザ・ポート 15173)がゲートの場所にない | **対応**(ゲートの直前に「前提」を追記) |
| S: admin-view の外部リンクのワイヤー変更に版の行がない | **対応**(1 行追記) |
| S: DS の版の行が DS モックの S2 見本のアイコン除去に触れていない | **対応**(追記) |
| S: module-structure L338(v0.1 L234)の外部リンクの定義表(「アイコン」「`featureFlag`」)が実態と合わない | 申し送りへ(0030 C-2) |
| S: `npm run dev` に compose の `web` が要ると読み取れない | **対応**(コメントに追記) |
| S: 「`127.0.0.1` では接続できない」の断定 | **対応**(「環境によっては」に) |
| S: ディレクトリ構成に設定ファイルがない | **対応**(設定ファイルの 1 行を追記) |
| N: 「作業記録の検証と同じ並び」/ 画面記号の説明 | **対応**(削除/追記) |
| N: admin-view のワイヤーの罫線のずれ(変更前からあり)/ 未使用の `i-pencil` の `symbol` | 見送り(軽微・任意。変更前から存在または無害) |

**ユーザー判断なしで実施した点**: 外部リンクの左アイコン除去(ユーザー決定(0028)の実装への反映。コード差分は 5 行)と、DS モックの詳細ページ型見本のアイコン除去(同決定の適用)。異論があれば戻せる。

## 5. 未対応・次のアクション

- **フェーズ 12(`task-reviewer`)**: 本書・0030 を含む全作業記録が確認対象。`STATUS.md` を最新化済み。
- PR の作成・コミットはユーザーの指示を待つ(ブランチ `feature/admin-view-phase11`)。コード変更は `ExternalLinks.vue` 系の 3 ファイルのみ。コード・テストのレビュー(`code-reviewer`・`test-reviewer`)は、差分が 5 行+テスト 1 件で変異確認済みのため省略(フェーズ 11 のレビュー表は `document-reviewer` のみ)。必要ならフェーズ 12 の前に実施できる。
- 0030 D の未解決事項(特に **J2 のリース切れ時の自動更新の表示とポーリングの食い違い**=対応の記録なし、実機未確認の項目)。
- ユーザー判断が要る既存事項はなし。
