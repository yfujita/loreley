# 0018 フェーズ 8: X1 文書確認ビュー

作成日: 2026-11-30 / 工程: 実施(フェーズ 8)+コード・テストレビュー対応
ブランチ: `feature/implement-admin-view-documents`(基準 `aa98260`=main。PR #30 マージ後)

## 1. 実施した作業の概要

`DocumentsPage.vue` のスタブを本実装に置換し、X1(文書確認ビュー)を実装した。実装は `code-implementer`、レビューは `code-reviewer`・`test-reviewer`(並列)。

- 4 タブ(スキップ・抽出失敗・原本サイズ超過・要約未生成)。URL の kebab id ↔ API の snake を `documentTabs` の 1 か所で持つ。各タブが行型とアダプタ(判別キー `existence`・`last_seen_at`・`detected_by`・`indexed_at`)を持つ。
- `tab_counts` はデータソースが同じ間だけ前回値を残し、タブごとに独立してエラー表示(そのタブの数字だけ「—」)。登録文書数(AF-15)・`existence`・未選択状態(1 件だけなら `replace` で自動選択。削除中は選べない)・見つかりません(404)。
- 共通部品: `components/count-tabs/`(CountTabs)、`FilterBar` に `FilterOption.disabled` と `trailing` スロット、`ListPage` に `cardTestid`、`useListParams.update(patch, { replace })`、`lib/pagination.ts` に `parsePage`・`parseItemsPerPage`(`jobsParams` から共通化。挙動不変)、`shared/lib/number.ts` に `formatBytes`・`formatByteCount`。

## 2. 変更ファイル(`apps/web/` 配下)

- 新規: `src/admin/components/count-tabs/`、`src/admin/features/documents/{catalogs/,components/(cells/ 15 個含む),composables/useDocumentsPage.ts,models/,columns.ts,documentTabs.ts,documentsLayout.ts,documentsParams.ts}`(各 +test)、`pages/DocumentsPage.test.ts`、`tests/e2e/documents.spec.ts`
- 変更: `pages/DocumentsPage.vue`、`components/filter-bar/FilterBar.vue`、`composables/useListParams.ts`、`features/jobs/jobsParams.ts`、`lib/pagination.ts`、`templates/ListPage.vue`、`shared/lib/number.ts`、`tests/support/fixtures/documents.ts`(`documentListOf`・`manyDocuments`)、`tests/support/setup.ts`(`scrollIntoView` スタブ)と各テスト

## 3. 設計との差異・判断(設計書は改訂しない。Q2。追従は申し送り)

1. J2 のリンク(`tab=skipped|oversize|extract-failed`)と `documentTabs` の id は一致(E2E で遷移確認)。`skipped` は既定なので URL 正規化(replace)で `tab` が外れる。
2. `notfound`(再取得 404)ではタブ・件数・行・「データソースの詳細」を出さず、保持値も破棄(0013 4 章)。レビュー対応で `shownData` を導入し、`total`・`windowLimit`・`itemsLength`・`windowExceeded`・`counts` も composable 側で `notfound` では出さない(`rows` と対称)。セレクトは残り選び直せる。
3. タブ既定(skipped)は URL から省略。`sort` はそのタブの列の昇順だけを持ち降順は省略。タブ切替で sort 解除・1 ページ目。
4. レイアウト 3 種(full / compact / stacked。viewport 基準)。840px 以上で「回数・ジョブ・初回の検出」を補足行へ、840〜1144px で「形式」も補足行へ。
5. 1 件のデータソースの自動選択は `router.replace`(戻るの罠を避ける)。削除中の 1 件は自動選択しない。
6. 矢印キーでのタブ選択: Vuetify の `VTabs` は矢印でフォーカスのみ移動するため、`:focus-visible` で選択する(マウスは click のみ)。
7. タブ移動時のスクロール: 押した時点でタブ上端が画面上に外れていれば `scrollIntoView({block:'start'})`(先頭 0 までは戻さない)。
8. 想定外の応答(アダプタ不一致)は診断つき(`unexpected_documents_response / HTTP 200`)の再試行可能なエラーブロック。
9. 新規文言(パネルのエラー説明・`notfound` の見出し・スキップ以外の空状態)。空状態のアイコンは既定の info(モックはチェック。`ViewStateBody` に icon 指定なし)。840px 未満の積み表示は値が右揃え(S1・J1 と同じ。モックは左揃え)。

## 4. 実装時確認事項の結果

- **FMOD-U-13(確定)**: フェーズ 2 の `expectedFields.ts` を B 6.1 と documents 6 章に照らして確認。変更不要。skipped=`document_id`・`external_id`・`stage`・`reason`・`attempts`・`consecutive_skips`・`first_skipped_at`・`last_skipped_at`・`last_job_id`(`existence` は非 null、`unknown`・行の `unavailable` は「確認できません」)/ extract_failed=`document_id`・`external_id`・`mime_type`・`size`・`source_updated_at`・`last_seen_at`(`title` null は「(タイトルなし)」)/ oversize=`document_id`・`external_id`・`detected_by`・`first_detected_at`・`last_detected_at`・`last_job_id`(`size` null は「不明」)/ summary_pending=`document_id`・`external_id`・`mime_type`・`source_updated_at`・`indexed_at`。行の `unavailable` のキーは `existence` だけ。
- **FARC-U-2(X1)**: 初期表示・タブ切替とも取得 1 回(E2E)。
- **Vuetify の挙動(フェーズ 10 の a11y 確認)**: 選べない選択肢(削除中)は `v-list-item--disabled` クラスのみで `aria-disabled` 属性は付かない(クリックで選択されないことは確認済み)。`VTabs` の `show-arrows` は 375px で矢印が出てタブ列だけが横スクロール。ページ全体の横スクロールは 5 幅・4 タブで 0 件。

## 5. 検証(メインエージェントが再実行。`apps/web`)

`gen:api:check`・`typecheck`・`lint`・`format:check`・`build` 成功(JS 825.88KB・CSS 411.01KB 未圧縮。FMOD-U-11。0017 から JS +45.67KB・CSS +11.73KB)。`npm run test` 179 ファイル・**2806 件**(0017: 163 ファイル・2638 件)。`npm run test:e2e` **428 件**成功(0017: 376 件。ばらつきによる失敗なし)。レビュー対応の前後で 2 回再実行。

変異(実装担当): Vitest 44 件中 43 件検出(生存 1 件は等価変異)、E2E 6 件(J2 リンクのタブ id 不一致・`notfound` 時のタブ残存・スクロール 2 種・前回件数の保持・タブ単独エラー)すべて検出。レビュー対応では `shownData`・`kept` 破棄・`selectTab` 同一タブガードの変異を検出。`test-reviewer` の手動変異も 18 件中 15 件検出。

## 6. レビュー結果と対応

`code-reviewer`: Critical・Important なし(Suggestion 3・Nitpick 2)。`test-reviewer`: Critical・Important なし(Suggestion 5・Nitpick 5。実装担当の変異 + レビュー側の手動変異 18 件中 15 件検出、未検出 2 件は等価変異、実質の抜けは caption 昇順の 1 件)。

| 指摘 | 判断 |
| --- | --- |
| コード S1: `notfound` の件数ガードが `rows` と非対称 | **対応**(2 章) |
| テスト S-1: 再読み込み E2E の後半が空振り | **対応**(reload 前の要求数を控え `expect.poll`) |
| テスト S-4: caption 昇順が未検証 | **対応**(`DocumentsPage.test.ts`) |
| テスト S-5: 同一タブ再選択テストの意図が弱い | **対応**(`page=2&sort=…` で変異検出を確認) |
| N-4: `vi.waitFor` の既定 1 秒 | **対応**(4 箇所 3000ms) |
| コード S2: 読み込み中に注記ブロックが消えてタブ切替で跳ねる | **見送り**。画面仕様 8 章は「表の中をスケルトンに」。体験上の指摘のためフェーズ 10 の UI レビューで見る |
| コード S3: `tabpanel` に `tabindex="0"`(空・読み込み中でパネルに到達できない) | **見送り**。実害は小さい。フェーズ 10 の a11y 確認で判断 |
| コード N1: 想定外の応答の文言が原因と合わない | 見送り(診断が補助文字に出るため) |
| コード N2: `onSelectTab` の同一タブ判定が二重 | 見送り(無駄なスクロール判定を避ける効果。等価変異) |
| テスト S-2: FARC-U-2 の確認が tab 切替のみ・固定 sleep | **フェーズ 9** の網羅表点検で対応 |
| テスト S-3: 自動更新なしを時計操作で検証していない | **フェーズ 9**(`page.clock`。`dashboard.spec.ts` に前例) |
| テスト N-1・N-2・N-3・N-5 | 見送り(N-3 の 768px タブ 1 行はフェーズ 9 で検討) |

再レビューは省略。理由: 指摘対応は Suggestion のみで小さく、変異で守りを確認し、メインエージェントが全検証を再実行したため。

## 7. 未対応・申し送り

- **フェーズ 9**: 外部要求 0 件の横断 E2E。テスト S-2・S-3・N-3(上表)。`documents.spec.ts` は 1000 行超(分割は未実施。`jobs.spec.ts` と同様)。
- **フェーズ 10(実機)**: 実 API の EP-11 の `existence`・`tab_counts` の実形、要約未生成タブ(実データ未確認。モックのみ)、`window_limit` 超過の実挙動、コード S2・S3(上表)、`aria-disabled` なしの削除中選択肢、`web-ui-reviewer`(X1 は未実施。実装担当が E2E 中に 1280・1024・768・375px を目視確認したのみ)。S2 の「更新」ボタン・最終更新日時(0014 4 章 3)は引き続きフェーズ 10 まで。
- **設計書追従の申し送り候補(フェーズ 11)**: 上記 3 章の 1・3〜8・9、`VTabs` の自動選択の実現方法、`FilterOption.disabled`・`trailing` スロットの追加、`ListPage.cardTestid`。0017 8 章・0016 8 章の申し送りは引き続き有効。
- バンドルサイズ(FMOD-U-11): JS 825.87KB・CSS 411.01KB 未圧縮(0017: 780.21 / 399.28。JS +45.66KB・CSS +11.73KB)。

## 8. 次のアクション

- ユーザー: 本ブランチの push と PR の作成を指示する(指示を受けるまで行わない)。
- フェーズ 9(横断 E2E・網羅表・品質ゲート通し)。比較基準は本ブランチのコミットの SHA。
