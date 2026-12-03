# 0006 フェーズ 2(続き): フロントエンド設計書 2 文書と UI 仕様への承認反映

実施日: 2026-12-03

## 1. UI 仕様への承認反映(web-ui-designer)

- `docs/v0.x/ui-design/admin/opensearch-v0.2.md`: 冒頭の版の行、0.1(「承認済み」の定義に (a) Q1〜Q3 と (b) 0.3 の 6 点を併記)、0.2 決定一覧、0.3(「ユーザー承認を取った点」に改題、6 項目を承認済みに)、1.4・1.5・1.6・2.5.1・2.6・7 章・8 章の区分表記を更新。承認済み: 40-2・40-4・40-6・40-7、40-13(タグ色分けと「リクエスト」行のみ)、40-17(「再試行」を置かないことのみ)。
- `docs/v0.x/ui-design/admin-view-v0.2.md`: 10.1 の #40 を承認済みと案のままに分けて書き直し。
- 本文・モックの内容は変えていない。案のまま残したもの: フォーム幅、配置、HEAD 時の本文欄、実行中の詳細、空状態文言、結果の `<pre>`、ラベル・ヘルプ・400 の文言、503 のエラー文言、`data-testid`、切り詰め・4xx 以上の補足文(40-16。「OpenSearch が返した応答です…」は承認の質問文面に含まれていなかったため案のまま)、未知の `tab` の正規化と `q`・`state` の両タブ維持(40-5)。
- DS 4.14 に「件数の数字ボックスは省略可」を足す件は次回の DS 改版時(範囲外)。

## 2. フロントエンド設計 2 文書(document-writer)

v0.3 を全文コピーして差分改訂(v0.4 単独で読める)。旧版・`apps/`・`ui-design/`・`agent_tasks/` は変更していない。
- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.4.md`(E。1345 行)
- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.4.md`(F。986 行)

### E v0.4 の主な内容
- 冒頭の改訂記録で「ユーザー回答 2026-12-03」「要件(0001 の 6 章)」「案/実装で決めた内容」を区分。新しい `-K-` と `I-n` は作らない(E の `I-n` 予約範囲 I-80〜89・I-120〜129 は使い切り)。
- 5.2: EP-15 を EP 対応表に追加(生成名 `sendOpensearchRequest` は「見込み」)。5.3: POST なので `WRITE_TIMEOUT_MS`(90 秒)が自動適用(現行 `client.ts` の `timeoutFor` で確認)、専用値なし。
- 5.4・5.8: EP-15 は `useMutation`・`retry: 0`・key なし・invalidate なし。`INVALIDATION_TABLE`・`WriteOperation` には加えない。最後の結果は mutation の `data` に頼らず自前の状態に置く。
- 5.5・8 章: クラスタ状態はクラスタ状態タブの表示時に取得(`?tab=request` で開いたときは取得せず、往復しても再取得しない)。タブの中身は `v-if` で描画から外し、保持する状態はページ composable に置く。Query の `enabled` は「一度表示したら true のまま」(ラッチ)。
- 5.6: O1 の URL 表。`tab` は `request` のときだけ付け既定は付けない。未知の値は `replace` で除く。切替は `push`、`q`・`state` は `replace`。入力と結果は URL にもストレージにも入れない。5.7: O1 を 2 行に分割。
- 6.8(新設): 400 は入力欄、503・`network`・`timeout`・`invalid_response` は結果カード内のエラーブロック(「再試行」なし)、OpenSearch の 4xx・5xx は通常の結果。POST でも「結果不明」文言は出さない(6.5 に対象外と追記)。`describeError` の文脈は EP-15 用に別の種類を足す。
- 7.8(新設): 画面側検証はパスのみ(サーバーが正)。HEAD と空白だけの本文は `null`。整形は `JSON.parse` で妥当性判定のみ・トークン単位の再インデント(2^53 超の精度)。切り詰めた本文と非 JSON はそのまま。`v-html` 不使用。
- 4.4・9.1・10.1〜10.3・11.1(`vue/no-v-html` 案)・12 章も更新。新規 ID: FARC-P-48〜52、FARC-U-27〜29。関連文書の表の版参照を新版に更新。

### F v0.4 の主な内容
- 改訂記録・版参照。2.1・3.3 に `api/responseShapes.ts` を追記(実装にあるが v0.3 までの F に未記載。EP-15 の項目(案: `status`・`body`・`truncated`)の置き場)。
- 3.4: `useOpenSearchClusterQuery` に `enabled`、`queries/mutations/sendOpensearchRequest.ts`(案)。3.5・3.6: O1 のタブ定義と HTTP ステータス区分。`CountTabs` の扱いは選択肢として記載(`count` を省略可にして再利用 / 素の `VTabs`)。
- 3.9 の O1(案): `opensearchTabs.ts`、`useOpenSearchRequest.ts`、`models/requestForm.ts`、`models/responseBody.ts`、`components/OpenSearchRequestPanel.vue`、`opensearchParams.ts` を `push` にし `q`・`state` の更新だけ `replace: true`。
- 4.1〜4.3・5.6 に EP-15 とシナリオ、8.9 に生成・実装順序。依存規則 R1〜R17 は変更なし。新規 ID: FMOD-P-37〜39、FMOD-U-14・15。

### 0002・UI 仕様から外れた点・解釈した点
1. mutation のファイル名: 0002 の `queries/mutations/opensearch.ts` ではなく `mutations/sendOpensearchRequest.ts`(hook `useSendOpensearchRequestMutation`)。既存 `mutations/` が操作名(`startCrawl.ts` など)のため。operationId 確定後に直す(FMOD-U-14)。
2. 「503 等」の範囲に `network`・`timeout`・`invalid_response` と想定外 code(`internal_error` など)も含めた(エラーブロック+診断)。案と明記。
3. E 6.3 は「`details` なしの `invalid_request` は想定外」だが、EP-15 は 1 MiB 超で `details` なしの 400 になる。UI 仕様 2.3 に従い要約表示とし、6.8 に例外として記載。
4. UI 仕様 40-5(未知 `tab` の正規化・`q`/`state` 両タブ維持)は承認済み 6 点に含まれないため案として記載。
5. `enabled` のラッチと、mutation が再実行時に `data` を捨てることは、TanStack Query の挙動を未確認の推測(FARC-U-27)。

### 既存文書との不整合・気づき(直していない)
- A v0.2 の HO-69 の状態が「未対応(E・F は後続フェーズ)」のまま。E・F v0.4 反映後(レビュー後)に更新が必要。
- `features/opensearch/models/clusterNotices.ts` は実装にあるが F に記載がない(F 8.1 に注記のみ)。
- E の `I-n` 予約範囲を使い切っている。今後 E に不整合を足す場合は番号の割り当て直しが必要。
- document-writer は、opensearch-v0.2.md 冒頭 3 行目が「案はユーザー承認待ち」のままと報告したが、その後の web-ui-designer の反映で冒頭の版の行は更新済み(フェーズ 3 で確認する)。

### 未確認
- コードは実行していない(`apps/web` は読んだだけ)。EP-15 は OpenAPI・生成物にまだない(生成名・スキーマ名・`responseShapes` の項目は見込み。FARC-U-28)。NDJSON・`GET _flush` はフェーズ 6 で実機確認。Vuetify 4.3.4 の挙動は UI 仕様 3 章の「要実機確認」(FARC-U-29)。

## 3. 次のアクション

- フェーズ 3: document-reviewer(設計書の全新版)。
- レビュー後に A v0.2 の HO-69 の状態を更新。
- フェーズ 7 で、実装後の operationId・ファイル名・実機結果(NDJSON、`_flush`、`enabled` の挙動)を E・F・B・C・D に反映。
