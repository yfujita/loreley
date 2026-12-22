# 0010 P6 compose・結合テスト・CI

## 実施

- compose に `mcp` を追加し、`scripts/run-mcp-integration-test.sh` と `tests/integration/mcp/` を新規作成し、CI の判定に `mcp` を足した。
- メインで再実行: CI スクリプトのテスト(167 件 OK)、`compose config -q`、MCP の結合テスト(21 passed)。
- api の結合テスト(188 passed・19 skipped)は実装担当の報告。CI でも確かめる。

## 負荷の実測(U-3)

同時 4・10・30 件で、api の最大同時数 4、順番待ちは最大約 1.1 秒、Search API のエラーと OpenSearch の 429 は 0 件、制限解除後の呼び出しは成功。30 件では 20 件を回数制限で拒否。**制限の値は変えない**(U-3)。これより大きい本文や持続する負荷は未測定。

## 判断

- 合成データの書き込みは、api の IT から import せず `tests/integration/mcp/support.py` に持つ(CI の規則を MM 5 章からずらさないため)。接続先の安全確認は持たせた。

## P7 に残るもの

`tests/integration/mcp/README.md`、ルート README の CI の表と「3 種」の記述、`deploy/compose/README.md`(`up` で `mcp` も起動し 8003 を使う)。
