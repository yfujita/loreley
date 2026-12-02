# 0001 要件確認

作成日: 2026-12-02

## 実施内容

`requirements-clarifier` で要件定義(0000)の不明点を洗い出し、Q1〜Q3 をユーザーに確認した。ユーザーはすべて推奨案を選択した。

## 調査で確認した現状(事実)

- MCP Server・Search View は未実装(Admin View のみ実装済み)。設計上の MCP Tool は `search_documents` / `get_document` / `list_sources`(SD v0.8 §5.3)
- データソースに表示名は持たせない(CAPI-U-4)。説明は表示名とは別項目
- `loreley-sources` に書き込むのは Crawler のみ。Admin API の登録(EP-03)・更新(EP-04)は Crawler に中継。更新は全置換(省略した項目は null)
- `infra/opensearch/schema/sources.json` は `dynamic: strict` のため項目追加が必要。既存環境へは `init-indices.sh` の `extend_mapping`(`loreley-jobs` と同じ方法)で反映できる
- `parse_stored_source` は必須項目欠落を Malformed とする。説明の欠落は null として正常に読む必要がある
- SD §5.3 `list_sources` の「名前」は CAPI-U-4 と食い違う既存の不整合がある

## ユーザー回答(確定)

| # | 質問 | 回答 |
|---|------|------|
| Q1 | 説明の必須/任意と上限 | 任意・上限 1,000 文字・改行可。前後空白は除去し、空は null(未設定) |
| Q2 | MCP への対応範囲 | 保存+設計書追記まで。MCP は実装しない。`list_sources`(と `GET /api/sources`)の返却項目に `description` を追記し、SD §5.3 の「名前」は `source_id` に直す |
| Q3 | Admin View の表示箇所 | S2(詳細)の設定値カードと S3(登録)・S4(編集)のフォームのみ。S1(一覧)と EP-01 は変えない |

## 確定した要件

- データソース設定に説明(`description`)を任意項目として追加する
- 変更対象: Store(`loreley-sources` のマッピング)、Crawler の設定 API とレコード、Admin API(EP-02・03・04 と `SourceSettings`)、OpenAPI の型、Admin View(S2・S3・S4)、関連設計書
- MCP Server・Search View は実装しない(設計書への追記のみ。Search View の UI 設計には触れない)
- スコープ外: 説明文の自動生成

## 前提として置く事項(clarifier 提案。推奨案が採用されたため有効)

- 更新(PUT)は全置換の規則に従い、説明を省略すると null になる
- 登録の冪等判定(同内容なら 200、違えば 409)の比較対象に説明も含める
- 説明はクロール・削除判断に使わず、Indexer への開始通知のスナップショットにも含めない(Indexer は変更しない)
- 既存レコードで説明が欠けている場合は null として正常に読む
- 既存環境への反映は `extend_mapping` を `loreley-sources` にも適用する
- 説明は検索・絞り込みの対象にしない(マッピングは `index: false` 相当。細部は planner が決める)
- 表示は改行を保ち、HTML として解釈しない
- 設計書は既存の慣例どおり新しい版のファイルを作って更新する(対象・版は planner が決める)
- 入力検証(上限長・型)の分担は既存項目に倣って planner が決める

## 未対応事項

- 要件確認の再呼び出しは省略した(残る確認事項は「必須を選んだ場合」「S1 にも表示する場合」の条件付きのみで、いずれも非採用のため)
- 次工程: planner でプラン作成 → ユーザー承認
