# システム設計（v0.15。v0.12〜v0.14への追補）

| 項目 | 内容 |
| --- | --- |
| 版 | v0.15（ドラフト。GA時にv1.0とする） |
| 前版 | [system-design-v0.14.md](system-design-v0.14.md)（変更していない） |
| 更新日 | 2026-12-31 |
| 本書の形 | **追補**。システム設計は**v0.12〜v0.14と本書を組で読む**。食い違うところは本書を正とする。本書にない節・行はv0.14、v0.13、v0.12の順に、それを持つ最も新しい版のまま。節の番号とテストのID（S-N）はv0.12の番号を指す |
| 対応するプロダクトデザイン | [product-design-v0.29.md](../product-design/product-design-v0.29.md)。本書v0.15の範囲は、本文を抽出する文書形式に関わる箇所だけである |
| 出典 | タスク`20261231_office_csv_extraction`（GitHub Issue #178）の要件定義0000と、作業プラン0001、調査結果の確認0002 |
| 正本 | 抽出の仕様は`indexer/indexer-architecture-v0.14.md`の4.5、Connectorの対応表は`crawler/connector/connector-file-system-v0.7.md`の5.2と`crawler/connector/connector-web-v0.9.md`の9.4を正とする。本書は、v0.12の古くなった記述を改めるだけである |
| 改訂した節 | §3冒頭の「Indexerの登録処理」、§7.5、§11（S-7）、§12.1（#10） |

## 改訂履歴

- **v0.15**（2026-12-31）：Word（docx）・Excel（xlsx）・PowerPoint（pptx）・CSV・TSVの本文を抽出し、検索と要約の対象にする（要件は**確定**。設計判断は、ユーザーの指示（承認は不要）により採用した案）。コンテナの構成、ポート、設定、コンポーネント間のAPIの契約、検索インデックスのスキーマは変えていない。

---

## §3冒頭「Indexerの登録処理」の改め

1つ目の箇条を、次に置き換える。

- 文書形式に応じてテキストを抽出し、正規化する。対応形式はtxt・Markdown・HTML・PDF・Word（docx）・Excel（xlsx）・PowerPoint（pptx）・CSV・TSV。テキスト系の文字コードは、UTF-8のほかShift_JIS/CP932にも対応する。Office文書は、展開後の大きさなどに上限を置いて読み、超えたもの・破損・暗号化は抽出失敗にする。

文書形式は、ConnectorがMIME Typeとして決め、IndexerはMIME Typeだけで抽出の方法を選ぶ。この分担は変えていない。

## §7.5の改め（技術スタック）

「Pythonライブラリ」の箇条を、次に置き換える。

- **Pythonライブラリ**：抽出は、HTMLがbeautifulsoup4（lxml）、PDFがpypdf、Word・Excel・PowerPointがlxml、CSV・TSVが標準ライブラリ。文字コードは判定ライブラリを使わず、UTF-8、CP932の順に試す。

## §11の改め（S-7）

S-7の期待結果の形式に、Word・Excel・PowerPoint・CSV・TSVを加える。詳しい観点は、Indexerの設計書（v0.14 16.2）のS-7c〜S-7iを正とする。

## §12.1の改め（未決定事項）

#10（各文書形式の抽出ライブラリと、文字コード判定の方法）は、上の§7.5のとおり解消した。
