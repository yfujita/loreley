# 調査結果の確認(G1)

根拠ファイル: `research/extraction-libraries.md`(確度: 版・ライセンス・パーサー設定・ZIP 偽装は高、推奨と上限値は中)

ユーザー確認の条件(ライセンス問題、コンテナ構成の大きな変更、公開 API の変更)には当たらない。

## メインエージェントの決定

- docx・pptx は既存依存の lxml で XML を直接読む。python-docx・python-pptx はテスト用の dev 依存のみ(理由: API では挿入・コンテンツコントロール・テキストボックス・ルビが欠落する。python-pptx の Pillow を本番に入れない)
- xlsx は openpyxl(read_only・data_only・keep_links=False、`reset_dimensions()`)。csv/tsv は標準 `csv`、`csv.Error` は復号済み文字列を本文にする
- ZIP ガードを共通の前段に置く(実読み取り量の上限、DTD 拒否、無圧縮 ZIP への詰め直し)。暗号化 OLE は署名で判別。`lxml>=6.2.1,<7`
- 走査上限に達した場合は途中までを `truncated` で登録(部分的でも検索できる方が有用)
- ヘッダー・フッター・脚注・発表者ノートは対象外、`~$*` は既定で除外しない(README に明記。要件にない)
- 上限値は調査の案を起点に設計で確定し、実装後に実測で確認する

## 未確認

openpyxl の処理速度、大きい xlsx が多い場合の 300 秒制約(G2 で実測)。Word・PowerPoint の実ファイルでの確認はこの環境で作れるかを実装時に確認する。
