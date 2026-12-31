# Indexer の抽出の実装(I1)と実測(G2)

担当: code-implementer。変更は apps/indexer のみ(抽出モジュール `documents/extraction/`(`office/` 新設)、依存 `lxml>=6.2.1,<7`、dev に openpyxl・python-docx・python-pptx、テスト、README)。

検証: pytest 2691 passed、ruff、ruff format、uv lock --check、docker build 成功。

## G2 実測(Linux コンテナ、合成データ、1 件ずつ)

- 通常の内容: 最大約 23 秒・355 MiB。原本 32 MiB のバッチは 100 秒前後と見込む(バッチとしては未計測)
- 攻撃例: 最大約 30 秒。属性だけの 29 MiB の部品を持つ docx は約 1.1 GiB
- 走査量の上限は下げない。細工ファイルが 1 バッチに並ぶと 300 秒を超えうる(残るリスク。README に記載)

## 設計との差異(安全側の追加。設計書に反映する)

逐次に読む部品のルート要素の確認、XML 宣言 1024 バイト超は破損、書式・共有文字列番号は 10 桁まで、`join_cell_paragraphs` を `text_lines.py` に配置。

## 未対応

Word・Excel・PowerPoint で保存した実ファイルでの確認はしていない。属性数の上限などでのメモリ削減は行わない。
