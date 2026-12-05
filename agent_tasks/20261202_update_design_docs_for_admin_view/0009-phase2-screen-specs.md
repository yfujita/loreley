# 0009 フェーズ 2: 画面仕様とモック

作成: 2026-12-05 / 工程: 実施(フェーズ 2)。入力: 0001〜0008、0030 B・C・D 章・0031〜0033、個別の作業記録。担当: `web-ui-designer` 2 人を並行(2-A=sources・jobs、2-B=documents・dashboard・opensearch とモック)。

## 1. 成果物(新規 6 ファイル。旧版は未変更)

- 2-A: `docs/v0.x/ui-design/admin/sources-v0.3.md`(163 行)、`jobs-v0.2.md`(188 行)
- 2-B: `admin/documents-v0.2.md`、`admin/dashboard-v0.2.md`、`admin/opensearch-v0.3.md`(v0.1→v0.2→v0.3 の順に読む差分版)、`mockups/admin-documents-v0.2.html`(v0.1 を `/bin/cp -f` でコピー。空状態の更新ボタンとアイコン、幅 839px 以下の積み表示の値の右揃えだけ。diff 25 行)

## 2. 対応表の行の結果

- 2-A: 全行反映(見送り・要確認なし)。C3-SRC-01〜06・IN-03(sources は照合のみ)・IN-06・IN-07・IN-09、HO28・29・30・31、HO67 (1)〜(4)、HO70-3a・HO70-4、DEC-2(sources)、C3-JOB-01〜04・IN-04・IN-10・IN-11、HO66 (2)、DEC-3。モックの変更は全行見送り(理由は両ファイルに記載)。
- 2-B: 反映 — C3-DOC-01〜03・IN-05・HO29(documents)、C3-MK-01・05、C3-DB-01、C3-OS-01・02、HO29(opensearch の `truncated`)。見送り — C3-MK-02(dashboard の `d1-error`・`d1-loading`、opensearch の `o1-error`)(仕様書本文には実装の挙動を書いた)。C3-MK-03・04 は 2-A 側(モック全体を見送り)。

## 3. 0030・対応表・依頼文と実装・記録の食い違い(実装・記録を正とした)

- **依頼文の誤り(メインエージェント)**: 「sources-v0.2 は S2 の更新ボタンだけの差分版」と書いたが、v0.2 は説明(`description`)の追加の差分版。S2 の更新ボタン(#33)は v0.1 の 2026-12-01 の更新に入っている。sources v0.3 は v0.1→v0.2→v0.3 の順に読む。0002 の 3 章の表の「sources v0.2 → v0.3」は変わらない。
- IN-03 の帰属: v0.1 の 2.2・2.7 はすでに「4 カード・720px」で、食い違いは DS 6.3 の側(フェーズ 1 で解消)。sources は照合のみで変更なし。
- 0005 の C3-DB-01 の根拠欄の誤り: dashboard の D1 の即時再取得の場所は `queries/invalidation.ts:80` ではなく `features/dashboard/composables/useDashboardPage.ts:17-22`(`invalidation.ts:80` は無効化の表で別物)。dashboard v0.2 の末尾に訂正を書いた。
- dashboard: 判定不能のタイルの「最後に確認できた状態」は実装が常に省略(API の `ComponentStatus` に最終成功時刻がない)。「red のアラート」の条件は v0.1 のクラスタ red ではなく、実装は未割り当てのプライマリが 1 つ以上のとき。
- opensearch: E 6.7 の `truncated` の「1,000 件」は暫定値で、実装は応答の `indices.length`(フェーズ 3 の E・F にも使える)。
- documents: v0.1 の「`VTabs` の挙動は実装後に確認」は、矢印キーでフォーカスだけ動くため `:focus-visible` で選択する方式。
- sources・jobs: v0.1 のロック状態カードは 6 種、実装は 9 種(`held-queued`・`unavailable` が足りない。`lib/lockStateView.ts`)。孤児ロックの小さな「承認済み(ゲート C)…」の注記は実装が出していない。jobs 2.2 の図の警告位置は、食い違いは仕様書の図だけでモックはすでに概要の上。

## 4. 決定の区分で注意したもの(0031 の 3 章)

B-38・B-40・B-50 は「ユーザー指摘への対応」。B-49 は混在(J2 で現在の状態を確認する方針=選択肢 ①=ユーザー決定、DLG-4 の再確認=PR #30 Important-2 への対応)。B-41 は方針だけ「確定」(0031 3 章で根拠確認済み)で、文言と配置は「実装で確定」。B-52・B-55・B-57 は「実装で確定」(出典にユーザーの PR レビュー指摘への対応と書く)。B-55 は 0031 が個別に確認した一覧にないため「確定」と書かない。#38 の「案」の表記は変えない(承認は項目と構造だけで文言に及ばない)。

## 5. 行外の追記(各版の冒頭の「改訂の要点」と改訂の記録に載せてある)

sources v0.3: 1.5 の `held-queued`・`unavailable` のカード、孤児ロックの注記が出ていないこと、1.8 の削除中アラートの実装の文言。jobs v0.2: 1.6 の J1 の窓の上限、2.5・2.6 の失敗アラートの次の行動が画面の操作に連動すること(B-50)。documents v0.2: 2.2 のセレクト、5.2 の件数の取得元、8.4 の想定外の応答、8.5 のパネルとデータソース一覧の文言、9 章の古いデータ表示の「更新」、12 章の `data-testid` 3 つ。opensearch v0.3: 3.3 の未知の役割・状態のチップ、4.1 のアラートはクラスタ状態タブだけ、4.3 の状態・件数が `null` のときの「—」。dashboard v0.2: なし。

## 6. 実機未確認・記録なし(文書に明記済み)

HO67 (3)(4)(DLG-5 の `released=false` の実 API の応答、「期限を確認できません(期限切れ)」)、S4 削除中の無効の入力欄の見た目、HO66 の `status=running` の絞り込みでの表示、実 API の 404(documents)・`window_limit` 超過・dashboard の `reason` ごとの表示、opensearch の stale・red・`truncated`・安全網・未知値の見た目、スクリーンリーダーの読み上げ、「表示できるのは先頭 N 件までです」(0030 にも記載なし。コードのみ)、documents の C3-DOC-03 の 0030 が意図した他の項目の有無(記録から不明)、スキップ以外の空状態の説明文・パネルのエラー説明文(実装が新しく書いた文言でユーザー確認の記録なし)。範囲外で反映していない差異: v0.1 2.3 の TTL・しきい値のヘルプ末尾の「(単位: 日)」「(単位: %)」(実装は付けている)。

## 7. メインエージェントの検証

`git status`: 新規 6 ファイルだけ(旧版・他の docs・`apps/`・`agent_tasks` の変更なし)。表の列数の不一致 0(バッククォート内の `|` を除く。6 文書)。実装との照合: documents の空状態の更新ボタン(`DocumentsPage.vue:224-237`)、見つからない状態の文面(`:60-64`)、dashboard の即時再取得(`useDashboardPage.ts:17-22`)、opensearch の `indices.length`(`OpenSearchPage.vue:228-229,251`)、ロック状態カードの種類(`lib/lockStateView.ts`)、「(単位: 日)」(`SourceForm.vue:114-115,534`)。モックは 375px・1280px で撮影・目視済み(2-B。横スクロールなし、積み表示のラベルのずれを修正)。ブラウザ・http.server は終了済み(`ps` で残りなし)。

## 8. 次のアクション

`document-reviewer` でフェーズ 2 をレビュー(新版 5 本とモック。区分の付け方=B-38・B-40・B-41・B-49・B-50、実機未確認の書き方、改訂の記録と本文の対応、DS v0.2・admin-view v0.3 との整合、旧版未変更)→ 指摘対応 → PR-1。
