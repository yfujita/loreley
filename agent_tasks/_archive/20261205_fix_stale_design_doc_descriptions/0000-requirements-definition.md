# 20261205_fix_stale_design_doc_descriptions

## 背景・目的

Issue #54「設計書に残る古い記述(admin 実装時・静的配信の担当・HO 範囲)を直す」を対応する。

#36 の設計書の改版(新版を作る運用)では、範囲外だった既存の古い記述を直さなかった。実装済みの現状と食い違う記述や、古い数え方が残っている。#48(旧版参照・未改版の文書の整理)と合わせて対応してよい。

## 要件

### 現状(As-Is)

- `docs/v0.x/system-design/api/admin/admin-api-module-structure-v0.2.md` に、v0.1 由来の「admin 実装時」の記述が残っている(admin・infrastructure は実装済み)。
- `docs/v0.x/system-design/api/api-base-design-v0.2.md` に、v0.1 由来の静的配信の担当の記述(HO-59・HO-65)が残っている。実装(web の nginx)と食い違う。
- `docs/v0.x/system-design/api/admin/admin-api-architecture-v0.3.md` の冒頭が「HO-1〜HO-51」のままになっている(現在は HO-1〜HO-69)。
- `ui-admin-frontend-module-structure-v0.4.md` の `withKey.ts` の行など、`\|` を含む表の行の体裁が、新版でも引き継がれている。

### あるべき姿(To-Be)

- 上記の記述が、実装済みの現状と一致している。

### 具体的にやること

- 上記 4 件の古い記述を、現状に合わせて直す(新版ファイルを作る運用に従う)
- 同種の記述が他にないか確認する(要判断)

## 対象範囲

- 上記の設計書(`docs/v0.x/system-design/api/` 配下、`docs/v0.x/system-design/ui-admin/frontend/` 配下)

## スコープ外

- 設計内容そのものの変更
- 旧版参照・未改版の文書の整理(Issue #48。別タスク `20261205_clean_up_old_version_references`)

## 制約・前提条件

- 設計書の改版は、版番号を上げた新版ファイルを作る既存の運用に従う。
- #48 と合わせて対応してよい(要判断)。

## 完了条件

- [ ] 上記 4 件が現状に合う記述になっている
- [ ] document-reviewer のレビューを通っている

## 成果物

- 改版した設計書(新版ファイル)

## 補足・参考情報

- Issue #54
- 作業記録: `agent_tasks/_archive/20261202_add_opensearch_request_tab/`(0014・0015)
- 関連 Issue: #48
