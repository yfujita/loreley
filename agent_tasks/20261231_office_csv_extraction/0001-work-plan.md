# 作業プラン: Office 文書・CSV/TSV の本文抽出(Issue #178)

planner の報告を、メインエージェントが要点にまとめて保存した。ユーザーの指示により承認待ちはしない。マージはユーザー。

- ブランチ: `feature/178-office-csv-extraction`(main `41b67b0` から)
- 1 タスク・1 PR(Indexer と Crawler を分けてマージすると `extract_failed` が大量に出る)。コミットは設計書 / Indexer / Crawler / Web / 結合テスト・文書に分ける

## コードから分かったこと

- 拡張子・MIME の対応表は 5 か所: Crawler FS(`filesystem/config.py`・`fetch.py`)、Crawler Web(`web/content.py`。csv/tsv は `_TEXT_MIME_TYPES` にも足す。`size_hint_of`、`transport.py` の Accept も確認)、Indexer(`extraction/extractor.py`)、Web UI(`form/connectors/fileSystem.ts`・`models/settingsView.ts` の二重定義)
- api・mcp・chat・OpenSearch スキーマは変更しない
- 過去の `extract_failed` はハッシュで飛ばされないので、再クロールで更新される(テストで固定する)
- 原本 20 MiB、バッチ 32 MiB、本文 5 MiB の上限は変えない。Crawler の登録タイムアウトは 300 秒
- 抽出器は想定外の例外を含め `ExtractionFailed` に変換する必要がある(`registration.py` は握らない)

## 決定と理由

| 項目 | 決定 |
| --- | --- |
| Word | 段落と表を文書順。行=改行、セル=タブ。結合セルは重複させない |
| Excel | シート名の行+行ごとのタブ区切り。空行・末尾の空セルは省く。数式は保存済みの計算結果(なければ空) |
| PowerPoint | スライド順に図形・グループ内・表のテキスト |
| CSV/TSV | 標準 `csv` で解釈し、タブ区切りで出力。区切りは形式で決める |
| 対象外 | 発表者ノート、コメント、ヘッダー・フッター、変更履歴の削除分、マクロ、埋め込み、画像(要件にない) |
| 失敗 | 破損・暗号化・展開上限超過は `extract_failed`。API 契約は変えない |
| 安全上限 | 固定の定数(環境変数は増やさない) |
| UTF-16 CSV | FS は従来どおり `extract_failed`、Web は Connector が変換 |
| Web の補正 | 既存規則のまま(空・octet-stream・text/plain のときだけ拡張子) |
| `~$*` | 特別扱いせず README で `exclude_patterns` を案内 |

要件どおりだが、既存の FS ソースも次回クロールから新形式を取り込み、要約が有効なら LLM に送られる。README と PR 本文に明記する。

## フェーズ

1. R1 調査(tech-advisor、`research/extraction-libraries.md`)→ G1 見直し
2. D1 設計書の新版(system-designer): indexer-architecture v0.14、indexer-module-structure v0.6、connector-file-system v0.7、connector-web v0.9、system-design v0.15、product-design v0.29、ui-design/admin/sources v0.8。安全対策(エントリ数・展開サイズ・圧縮比、実読み取り量、XML の実体、決定的な出力、ログに本文を出さない)を決める
3. D2 設計レビュー(document-reviewer)と確定
4. I1 Indexer、I2 Crawler(code-implementer)、G2 時間・メモリの実測、I3 Web UI、I4 結合テスト、I5 README・テスト結果文書
5. V1 ローカル検証: Indexer・Crawler の pytest・ruff、Web の Vitest・lint・型検査・`tests/e2e/admin/sources/`、結合テスト(indexer、crawler、api は追加ケース。ポート 9203)。全件は PR の CI
6. レビュー: code-reviewer(信頼できない入力の扱い)、test-reviewer、web-ui-reviewer(閲覧のみ)、document-reviewer
7. task-reviewer → PR(`Closes #178`)→ CI 確認

## テストの要点

- 形式ごとの日本語・順序・区切り・打ち切り・決定性。結合セル、数式、複数シート、グループ図形、CP932・BOM
- 破損、暗号化、上限超過、実体展開、外部参照が `ExtractionFailed` になり、他の文書を妨げない
- 既存テストの修正: `test_extractor.py` の `text/csv`(未対応の例)、crawler の `.docx`(対象外の例)、CIT `test_20_crawl.py` の `.csv`
- 結合テストのサンプルは 64 KiB 未満

## ロールバック

PR を revert する。部分的に戻すなら Crawler を先に戻す。索引の作り直しは不要。
