# 20261202_update_design_docs_for_admin_view

## 背景・目的

GitHub Issue #39。Admin View の実装では「設計書は改訂せず、実装時確認事項の結果・設計との差異は作業記録に残して追従は別タスクへ申し送る」と決めた(Q2)。実装が完了したので、設計書を実装に追従させる。

## 要件

### 現状(As-Is)

設計書が実装と食い違っている、または実装時に決めたことが追記されていない。申し送りの一覧は作業記録 0030(C 章)にある(優先度: 高=実装と設計の矛盾、中=追記候補、低=任意)。

### あるべき姿(To-Be)

設計書(システム設計・UI 設計・Admin API 文書)が実装と整合している。

### 具体的にやること

- `ui-admin-frontend-architecture-v0.2.md`(E)に追記・改訂する
  - S2 の更新ボタン、interceptor の構成(`parseAs`・`responseValidator`・`responseShapes.ts`)、範囲外 `page` の扱い、`describeError` の拡張・`precheck`、読めない cron の明示選択、テスト・E2E・品質ゲートの構成、12.4 の FARC-U の状態更新、12.5 の I-n 追記
- `ui-admin-frontend-module-structure-v0.2.md`(F)に追記・改訂する
  - interceptor・公開口、S2 の `refresh` 系と `status=null` の操作、`tests/integration/` は作らない決定、外部リンク定義表(`featureFlag` は実装にない)ほか
- UI 設計(`docs/v0.x/ui-design/`)を追従する
  - `design-system-v0.1.md`、`admin-view-v0.1.md`、`admin/sources|jobs|documents|dashboard|opensearch` の各仕様、モック
- Admin API 文書を追従する
  - `api-base-design-v0.1.md` 9章に HO-69〜を追加(削除再実行の可否導出は Issue #38 で扱う)、`admin-api-v0.1.md` L88・L93
- I-n を追記する(E は I-120〜129、F は I-130〜138 まで使用済み。続きの番号を採番)
- 次の項目について決定し、設計書に反映する
  - サイドバー外部リンクがデスクトップ幅(232px)でラベルが 2 行に折り返す件(サイドバー幅・余白・フォントのいずれかを決める)
  - 日時表示とブラウザ・Crawler の TZ の関係(FARC-U-19。DS 4.9)
  - J2 のリース切れ時の自動更新の表示とポーリングの食い違い(現状を仕様どおり受容。`admin/jobs-v0.1.md` 2.12 に挙動を明記)
  - 表見出しの Space キーでの並べ替え(Enter のみで受容。FARC-U-2 の申し送り)

## 対象範囲

- `docs/v0.x/system-design/ui-admin/`、`docs/v0.x/system-design/ui-admin/frontend/`、`docs/v0.x/system-design/api/`、`docs/v0.x/ui-design/`

## スコープ外

- 実装コードの変更
- 削除再実行の可否導出の設計(Issue #38)

## 制約・前提条件

- 設計書は版管理されている(版番号が最大のファイルが最新)。改訂は既存の改訂履歴の流儀に従う
- 作業記録の「決定者:ユーザー」には、ユーザー決定と、ユーザーの指摘へのメインエージェントの対応が混在する(B-40・B-52 ほか。0031 参照)。起票・改訂時は区別して扱う

## 完了条件

- [ ] 0030(C 章)の申し送りが、優先度「高」から順にすべて反映または見送り理由つきで記録されている
- [ ] 「決める必要がある項目」4 件の決定がユーザー承認つきで設計書に反映されている
- [ ] document-reviewer によるレビューが完了している

## 成果物

- 改訂した設計書・UI 設計・モック、作業記録

## 補足・参考情報

- GitHub Issue #39
- 元の作業記録: `agent_tasks/_archive/20261127_implement_admin_view/` の 0030(C・D)・0031・0032・0033
