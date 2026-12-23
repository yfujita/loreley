# 作業プラン: MCP Server の設計書作成

状態: ユーザーの承認待ち(planner の案を保存)

## 1. ゴール

MCP Server を実装できる設計書をそろえ、レビューと承認を済ませる。コードは変更しない。受け入れ基準は 0000 の完了条件 5 件。確定事項・前提の正本は 0001。

前提: 新規設計書は `docs/v0.x/system-design/api/mcp/` に 3 本構成で置く。既存の版は書き換えず新しい版を作る。PD は system-designer が書けないため、G1 の決定を document-writer が反映する。SDK の導入・試作はせず、文献で確定できない点は「実装時に確認」とし確認方法を書く。

## 2. 成果物

新規(`docs/v0.x/system-design/api/mcp/`):

- `mcp-server-v0.1.md`: 3 Tool の引数・返却項目・Description・Search API との対応、入力検証、ページング、分割取得、応答サイズ、エラーの写し方、接続先パス
- `mcp-server-architecture-v0.1.md`: SDK、Streamable HTTP の方式、サービス層との接続、lifespan、公開経路、Origin・Host 検証、Admin API への影響、認証との境界、タイムアウト・再試行・同時実行、設定項目、ログ・ヘルスチェック、Compose、テスト方針、持ち越し一覧
- `mcp-server-module-structure-v0.1.md`: パッケージ構成、依存規則の許可表に足す行、組み立て、テストの配置

改訂(見込み。P2 で確定):

- `system-design-v0.11.md`: 5 章、6.1〜6.3・6.5、7.2・7.3、11・12 章の該当行のみ(system-designer)。冒頭に改訂した節と古い記述が残る節を明記
- `api-base-design-v0.10.md`: 2.2 の URL 表、申し送り(HO-73 の 5 章分、HO-81、HO-76・78、新規)(system-designer)
- `search-api-v0.4.md`(差分版): 非信頼テキストに `url`・`path`(#111)、MCP との対応、SAPI-U-8・15・16・18(system-designer)
- `product-design-v0.25.md`: 4.4、4.5、9.1 の「同居」、G1 で決まった箇所(document-writer)
- Search API のアーキテクチャ・モジュール構成は原則改訂しない(食い違いが出たときだけ)
- `CLAUDE.md` の「参照先」に MCP 設計書の行を 1 行追加(メイン)

## 3. フェーズ

各フェーズの終わりに、メインが作業記録(0003 以降)と STATUS.md を更新する。

### P1: 準備と外部調査

メイン: ブランチ `feature/design-mcp-server` を `main` から作り、比較基準の SHA を記録する。調査は並列。

- R1(web-researcher → `research/mcp-spec-and-clients.md`): Streamable HTTP のセッション・SSE・GET、Origin・Host 検証の要求、Tool の結果形式・構造化出力・`isError` とプロトコルエラー・annotations、Claude Code の出力上限・構造化出力・Origin 送信・タイムアウト・再試行・localhost 接続、プロンプトインジェクション対策
- R2(tech-advisor → `research/python-sdk-integration.md`): SDK の候補と仕様の版、Python 3.12・FastAPI・anyio・pydantic との互換、既存 ASGI へのマウントと lifespan、ステートレス・JSON 応答、組み込みの Origin・Host 検証、共通 middleware との相性、同期サービス層の呼び方

完了条件: 全論点に出典・対象版・確度つきの答えがある(出ない点は「実装時に確認」と理由)。
ゲート(メイン): 0001 と矛盾しないか確認。重要な未解決は `-followup` で追加調査。同一プロセスに組み込めない場合は同じコンテナ内の別プロセスを P2 で比較。同じコンテナに置けない場合だけユーザーに確認。

### P2: 新規設計書の起草と改訂要否の整理(system-designer)

3 本を起草。0001「設計の中で提案する事項」すべてに比較・推奨・理由を書く。持ち越し一覧はアーキテクチャ設計書の 1 章に「実装時に決める」「別 Issue に持ち越す」に分ける(#12・#98・#111・#131 は要否・時期・理由、範囲外の SD の古い記述も)。既存設計書の改訂案は、ファイルに書かず報告する(改訂しない文書と理由も)。
完了条件: 3 本がそろい、0000 の全項目と節の対応表があり、各判断に区分(確定・案・未決)がある。

### P3: レビュー(document-reviewer)

対象: 新規 3 本と改訂案。重点: 要件漏れ、Search API 仕様・実コード・調査との整合、実装に使える具体さ、安全性(Admin API の公開範囲、Origin・Host 検証の抜け、非信頼テキスト)。Critical / Important は system-designer が直して再レビュー。Suggestion / Nitpick は対応可否を記録。

### G1: 設計判断のユーザー承認(メイン)

想定: (1) サービス層直接か HTTP か (2) 公開経路とパス (3) Origin・Host 検証と既定値 (4) `query` の必須・任意、件数・本文長の MCP 側の値 (5) 応答の形とエラー (6) #131 の時期と #111 の扱い (7) 既存設計書の改訂範囲。回答は作業記録に残す。

### P4: 反映と既存設計書の改訂

system-designer が新規 3 本に回答を反映し(v0.1 のまま)、SD v0.11・api-base v0.10・Search API v0.4 を作る → document-writer が PD v0.25 → メインが `CLAUDE.md`。
完了条件: 改訂が済み、旧版と範囲外の節が不変、版・節・ID の参照が合う。

### P5: 改訂分のレビューと最終承認

document-reviewer(改訂版の差分、新規 3 本の P3 以降の変更、CLAUDE.md。重点: 範囲逸脱、文書間の矛盾、G1 の反映漏れ、持ち越し漏れ)→ メインがユーザーの承認を得る。

### P6: タスクレビューと PR

task-reviewer がタスク全体を確認 → 指摘対応 → コミット・push・PR 作成 → `ci-result` の成功を確認。

## 4. レビューの要否

document-reviewer(P3・P5)と task-reviewer(P6)を実施。code / test / web-ui レビューは、コード・テスト・画面を変更しないため省略。

## 5. コミットと PR

`main` へ直接 push しない。ブランチ・PR は 1 つ。コミットは P5 の承認と task-reviewer の後。設計書、CLAUDE.md、本タスクの記録(`audit/` 除く)を含め、Issue #135 を参照。`gh` が使えなければ本文案を用意してユーザーに依頼。マージはユーザー。STATUS はマージ後に `done`。関連 Issue への書き込み・新規作成は文案を示して了承後。

## 6. 検証

テストは実行しない。要件との対応表、旧版・`apps/`・`deploy/` に差分がないこと、差分が決めた範囲内であること、参照先の実在、Tool の引数・上限が仕様と実コードに合うことを確認する。

## 7. リスク

- 仕様・SDK の変化: 版と出典を記録し、実装開始時の再確認項目を持ち越しに載せる
- `api` の publish で Admin API も出る: 経路を比較し、P3・G1 で確認
- SDK の lifespan・middleware の不整合: R2 で確認し、合わなければ別プロセスを比較
- SD 改訂の範囲拡大: 対象節を固定し P5 で差分確認

ロールバック: マージ前はブランチ破棄、マージ後は PR の revert。
