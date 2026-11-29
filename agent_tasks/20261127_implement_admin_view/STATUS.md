# タスク状態

## 基本情報

- 状態: in_progress(フェーズ 8 完了。PR #31 を作成済み。ユーザーのレビュー待ち)
- 現在工程: 実施(フェーズ 1〜8 完了 → フェーズ 9 開始前)
- 最終更新: 2026-11-30
- 最新作業記録: 0018-phase8-documents-view.md

## 現在の状況

フェーズ 1〜7 は `main` にマージ済み(`aa98260`。PR #30 まで)。**フェーズ 8(X1 文書確認ビュー)が完了**した。作業ブランチ `feature/implement-admin-view-documents`(基準 `aa98260`)。X1 を実装し(4 タブ・URL の kebab↔API の snake・`tab_counts` の保持・タブ単独エラー・`existence`・登録文書数 AF-15・未選択状態・`notfound`)、共通部品(CountTabs・FilterBar の `disabled`/`trailing`・`useListParams` の `replace`・`pagination`・`formatBytes`)を追加した。`code-reviewer`・`test-reviewer` は Critical・Important なし。Suggestion のうち 5 件を対応し、他は見送りまたはフェーズ 9・10 へ(0018 6 章)。検証(`gen:api:check`・`typecheck`・`lint`・`format:check`・`build`・`test` 2806 件・`test:e2e` 428 件)はメインエージェントが再実行して成功。push 済み・PR #31(https://github.com/yfujita/loreley/pull/31)を作成済み。

ユーザー決定(0014 から継続): (1) FARC-U-13 は 9 桁の制限を維持。(2) S2 に手動の「更新」ボタンと最終更新日時を足す設計見直しは**フェーズ 10 まで**(設計書も追従)。

## 次のアクション

1. PR #31 のユーザーのレビュー・マージを待つ
2. フェーズ 9(横断 E2E・テスト網羅表・品質ゲート通し)。比較基準は 0018 のコミットの SHA。0018 6 章のテスト S-2(FARC-U-2 の二重取得の網羅)・S-3(`page.clock` で自動更新なし)・N-3(768px のタブ 1 行)を含める
3. フェーズ 10 までに: S2 の「更新」ボタン・最終更新日時と設計書の追従(0014 4 章 3)。X1 の注記ブロックの読み込み中の扱い・`tabpanel` の `tabindex`(0018 6 章)

## 未解決事項

- 0018 7 章・0016 8 章・0017 8 章の申し送り(フェーズ 9・10・11 の確認項目、`failureReasons` 等の重複、見送り)
- 0014 10 章の申し送り、0004〜0007・0011・0013 の申し送り(フェーズ 9 以降・11 で対応)
- 2^53 を超える TTL・件数の JSON 精度落ち(対象外)
- DLG-1 の狭幅修正は専用環境での実機再確認なし(E2E で代替。0014 7 章)
- X1 は `web-ui-reviewer` 未実施(フェーズ 10 でまとめる)

## ユーザー判断待ち

- なし(PR #31 のレビュー・マージの報告と、フェーズ 9 の開始の指示を待つ)
