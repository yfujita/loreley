# Crawler と Web UI の実装(I2・I3)

担当: code-implementer。設計どおりで逸脱なし。

- Crawler: FS の既定拡張子・MIME、Web の Content-Type(CSV 別名含む)・補正・UTF-8 変換(csv/tsv)・size_hint・Accept、単体テスト、README
- Web: 既定の拡張子 11 件。二重定義を `fileSystem.ts` の配列に一本化

検証: Crawler pytest 6108 passed / 3 skipped(コメント修正後は web・architecture の 2697 件と ruff を再実行)。Web Vitest 4948 passed、lint・typecheck・format 成功。E2E `admin/sources/` 131/132。

未解決: `sourceDetail.spec.ts:210`(削除再実行の 409)が 1 回失敗。`--repeat-each=5` は全成功。原因は未確認(今回の変更と無関係と推定)。CI で失敗したら調べる。

残り: README の `connector-file-system-v0.3.md` 参照は以前から古い(対象外)。
