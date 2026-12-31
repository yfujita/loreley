# Connector 共通インタフェース設計書 v0.8(v0.4〜v0.7 への追補: `mime_type` の語彙の正本)

- 版: v0.8
- 更新日: 2026-12-31
- 前版: `connector-interface-v0.7.md`(変更しない。v0.4〜v0.6 への追補)。v0.4〜v0.6 も変更しない
- 本書の形: **追補**(v0.7 と同じ形)。共通インタフェースの設計は **v0.4〜v0.7 と本書の 5 つを組で読む**。食い違うところは、新しい版を優先する。本書にない節は、それを持つ最も新しい版のまま。見出しの番号は v0.4 の節番号を指す。
- 出典: タスク `20261231_office_csv_extraction`(GitHub Issue #178)の要件定義 `agent_tasks/20261231_office_csv_extraction/0000-requirements-definition.md`。
- v0.8 の改訂の要点: Indexer が抽出できる MIME の一覧を本書に持たず、Indexer の設計書を参照する。
- **変えないもの**: 型、契約、`mime_type` の扱い(対応外の MIME を理由に文書を拒否しない。CI-P-16)。新しい ID はない。
- 変更した節: 4章(`mime_type` の語彙の注記)。

---

## 4章の改め(`mime_type` の語彙)

v0.4 の 4章の注記「`mime_type` の語彙」のうち、対応する基準 MIME の列挙を、次に置き換える。

- Indexer が抽出できる基準 MIME の**一覧の正本は、`indexer/indexer-architecture-v0.14.md` の 4.5.1** とする。本書には一覧を書かない(形式が増えるたびに食い違うため)。
- 拡張子・`Content-Type` との対応表の正本は、FS が `connector-file-system-v0.7.md` の 5.2、Web が `connector-web-v0.9.md` の 9.4。Connector は別名を正式な値にそろえてから渡す。

同じ注記のほかの部分(パラメータを除き小文字にして比べること、一覧にない MIME は `unsupported_mime_type` の `extract_failed` になること)は変えない。
