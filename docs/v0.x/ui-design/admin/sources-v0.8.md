# Admin View 画面仕様: G1 データソース(S2 詳細・S3 登録・S4 編集)v0.8 — 既定の拡張子の追加

- 版: v0.8(**差分版**。v0.1〜v0.7 に対する変更だけを書く。記載のない事項・節・ID・画面構成は、v0.1 → … → v0.7 のとおり。**読む順は v0.1 から v0.8 まで版の順**)
- 更新日: 2026-12-31
- 前版: `sources-v0.7.md`(v0.7。変更しない)
- 改訂の要点: ファイルシステムの取得設定に出す「既定の拡張子」を 6 件から 11 件にする(1.4・2.3.1)。ほかの文言・項目・部品・検証・`data-testid`・S1 は変えない。
- 状態: 採用した案(WU-P-14。「承認は不要」というユーザーの指示により進める。個別の文言をユーザーが確認したものではない)。拡張子の追加そのものは要件による確定。
- 出典: タスク `20261231_office_csv_extraction`(GitHub Issue #178)。`docs/v0.x/system-design/crawler/connector/connector-file-system-v0.7.md` 2.1(既定の拡張子の正本)。
- 対応するモック: なし。表示する件数が増えるだけで、部品・配置は変わらない。モックは変えないので、**既存のモックの既定の拡張子は古い**(文言の正本は本書)。

---

## 既定の拡張子(1.4・2.3.1 への差分)

表示する拡張子と順番は次のとおり。既存の 6 件の順は変えず、後ろに足す。

`.txt` `.md` `.markdown` `.html` `.htm` `.pdf` `.docx` `.xlsx` `.pptx` `.csv` `.tsv`

| 画面 | 箇所 | 表示 |
| --- | --- | --- |
| S2 | 「追加で対象にするパターン」の補足(パターンがないとき) | 「既定の拡張子: .txt .md .markdown .html .htm .pdf .docx .xlsx .pptx .csv .tsv(固定)」 |
| S2 | 同(パターンがあるとき) | 「既定の拡張子(.txt .md .markdown .html .htm .pdf .docx .xlsx .pptx .csv .tsv)に追加で対象にします。」 |
| S3・S4 | 「詳細な取得設定」の先頭の、等幅のチップ | 11 件。幅が足りなければ折り返す |

- 「対応していない形式のファイルも取り込み対象になり、抽出の失敗が大量に出ることがあります。」(「追加で対象にするパターン」の説明)は、今も正しいので変えない。
- Web の取得設定の説明には、対象の形式の記述がないので、変えない(実装で確認した事実: `apps/web/src/admin/features/sources/form/connectors/`)。
- Office の一時ファイル(`~$…`)を除く例は、画面には足さず、Crawler の README に載せる。

---

## 実装への引き継ぎ(`code-implementer` へ)

- `apps/web/src/admin/features/sources/form/connectors/fileSystem.ts`: `DEFAULT_EXTENSIONS` に 5 件を足す。
- `apps/web/src/admin/features/sources/models/settingsView.ts`: 同じ値の二重の定義(文字列の `DEFAULT_EXTENSIONS`)をやめ、上の配列を空白でつないで使う。単体テスト(`settingsView.test.ts`)の期待値を直す。
- `web-ui-reviewer` の確認点: S2・S3・S4 に 11 件が出る。375px で、チップと補足の文が横にはみ出さない。
