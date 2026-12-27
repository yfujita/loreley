# PR #167 のレビューコメント対応

3件とも妥当と判断して対応した。
- [P1] Web: 判定済みの最終 URL でも今回の応答の状態を判定する。エラーは起点なら失敗、それ以外はスキップ(最終 URL は記録しない)。旧規則(処理済みの応答はすべて捨てる)の改め。
- [P2] FS: 連続件数は、エントリの判定(リンク解決と stat)がすべて成功した後に 0 に戻す。
- [P2] DNS 解決の MemoryError を資源不足に分類。
- 独立レビュー(code-reviewer)の指摘(設計書2か所、その他4xx の警告ログ、テスト、コメント)も反映。
- 変更: web/{enumeration,address_guard}.py、filesystem/enumeration.py、対応テスト、connector-web-v0.8、connector-file-system-v0.6。
- 検証: ruff 通過、pytest 6045 passed, 3 skipped。3件の修正を外すと追加テストが失敗することを確認。結合テストは exit 0(実行後の小変更は警告ログの共通化・テスト・文書。最終版は CI で確認)。

## 未対応事項
- 0005 と同じ。`fess-opensearch` はこの回の結合テストでも実行後に消えた。スクリプトの削除対象は loreley-it のみで、原因は不明。
- PR のコメントへの返信はしていない。
