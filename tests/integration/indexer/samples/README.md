# 結合テスト用のサンプル文書

`tests/integration/indexer/` のテストが、Crawler 役として Indexer に登録する固定の原本。
期待する抽出結果の要点は次のとおり(テストの期待値と対応する。IT-10・IT-11)。

| ファイル | MIME タイプ | 期待する抽出結果 |
| --- | --- | --- |
| `sample.txt` | `text/plain` | 原文のまま本文になる(UTF-8、LF、行末空白なし、NFC。正規化で変わらないので `content` が原文と完全一致する)。検索用の語は `txtmarkeralpha` |
| `sample.md` | `text/markdown` | Markdown の記法を解釈せず、原文のまま本文になる(`#` や `**` が残る)。検索用の語は `mdmarkerbeta` |
| `sample.html` | `text/html` | タグ、`<script>`、`<style>` が本文に残らない。段落の境界は改行になり、語が連結しない。検索用の語は `htmlmarkergamma`。本文に残ってはいけない語は `scriptleakmarker`・`cssleakmarker` |
| `sample.pdf` | `application/pdf` | pypdf で ASCII テキストを抽出できる 1 ページの最小 PDF。検索用の語は `pdfmarkerdelta`(日本語 PDF の抽出品質は未検証のため、日本語は使わない) |
| `corrupt.pdf` | `application/pdf` | PDF ではないバイト列。抽出に失敗し、`extract_failed: true` で登録される(本文なし) |
| `sample.docx` | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | 見出し・段落・2 行 2 列の表。段落は行、表のセルはタブ区切りになる。検索用の語は `docxmarkerzeta`、日本語は「出張旅費の精算」 |
| `sample.xlsx` | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | 2 シート。シート名の行とタブ区切りの行になり、シートの間に空行が入る。検索用の語は `xlsxmarkereta`、日本語は「在宅勤務の申請」 |
| `sample.pptx` | `application/vnd.openxmlformats-officedocument.presentationml.presentation` | 2 スライド(2 枚目は表)。スライドの順に出て、間に空行が入る。検索用の語は `pptxmarkertheta`、日本語は「情報セキュリティの基本」 |
| `sample.csv` | `text/csv` | UTF-8(BOM あり)・CRLF。引用符の中の区切りを含む。タブ区切りの行になる。検索用の語は `csvmarkeriota`、日本語は「第一会議室の棚」 |
| `sample.tsv` | `text/tab-separated-values` | UTF-8。検索用の語は `tsvmarkerkappa`、日本語は「内線番号は総務部」 |
| `corrupt.docx` | docx と同じ | `sample.docx` を先頭 1,000 バイトで切ったもの(ZIP の中央ディレクトリがない)。`extract_failed: true` |
| `encrypted.xlsx` | xlsx と同じ | `sample.xlsx` をパスワード(`loreley`)で暗号化したもの(OLE の複合ファイル)。`extract_failed: true` |

どのファイルも 64 KiB(テストの原本の上限)未満にする。

## `sample.pdf` の生成方法

標準ライブラリだけで作れる(外部ツール不要)。バイト列を変えたいときは、下のスクリプトを
`python make_pdf.py > sample.pdf` で実行して置き換える。xref のオフセットを正しく計算しているので、
pypdf が警告なしに読める。

```python
"""最小の 1 ページ PDF(Helvetica、ASCII テキスト)を標準ライブラリだけで生成する。"""

import sys

text = "Hello Loreley PDF. This page checks the PDF extraction. pdfmarkerdelta"
stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
objects = [
    b"<< /Type /Catalog /Pages 2 0 R >>",
    b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
    b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
    b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
]
out = bytearray(b"%PDF-1.4\n")
offsets = []
for number, body in enumerate(objects, start=1):
    offsets.append(len(out))
    out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
xref_offset = len(out)
out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
for offset in offsets:
    out += b"%010d 00000 n \n" % offset
out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref_offset)
sys.stdout.buffer.write(out)
```

`corrupt.pdf` は、`printf` などで書いた平文(PDF のヘッダを持たない)でよい。

## Office 文書・CSV・TSV の生成方法

下のスクリプトを `make_office_samples.py` として保存し、次のコマンドで作る(第 1 引数は出力先)。
暗号化に使う `msoffcrypto-tool` は `cryptography` に依存する。バイナリの配布がない環境では
ビルドに失敗するので、Python の版(`--python 3.12`)を指定する。

```sh
uv run --no-project --python 3.12 --with python-docx==1.2.0 --with openpyxl==3.1.5 \
  --with python-pptx==1.0.2 --with msoffcrypto-tool==6.1.2 python make_office_samples.py .
```

Office 文書は作成時刻などを含むので、作り直すとバイト列が変わる(本文は変わらない)。
`tests/integration/crawler/samples/` と `tests/integration/api/samples/` の同名のファイルは、この複製。

```python
"""結合テスト用の docx・xlsx・pptx・csv・tsv と、破損・暗号化のサンプルを作る。

使い方: python make_office_samples.py <出力先ディレクトリ>
"""

import io
import sys
from pathlib import Path

import docx
import msoffcrypto.format.ooxml
import openpyxl
import pptx

CORRUPT_NUM_BYTES = 1_000
PASSWORD = "loreley"


def make_docx(path: Path) -> None:
    document = docx.Document()
    document.add_heading("出張旅費の規程", level=1)
    document.add_paragraph("出張旅費の精算は翌月末までに申請してください。docxmarkerzeta")
    table = document.add_table(rows=2, cols=2)
    for row, values in zip(table.rows, (("項目", "担当"), ("承認者", "経理部長")), strict=True):
        for cell, value in zip(row.cells, values, strict=True):
            cell.text = value
    document.save(path)


def make_xlsx(path: Path) -> None:
    workbook = openpyxl.Workbook()
    first = workbook.active
    first.title = "勤務表"
    first.append(["氏名", "勤務時間"])
    first.append(["山田太郎", 8])
    second = workbook.create_sheet("申請期限")
    second.append(["在宅勤務の申請は前日まで", "xlsxmarkereta"])
    workbook.save(path)


def make_pptx(path: Path) -> None:
    presentation = pptx.Presentation()
    title_slide = presentation.slides.add_slide(presentation.slide_layouts[0])
    title_slide.shapes.title.text = "新入社員研修"
    title_slide.placeholders[1].text = "情報セキュリティの基本を学びます。pptxmarkertheta"
    table_slide = presentation.slides.add_slide(presentation.slide_layouts[5])
    table_slide.shapes.title.text = "持ち出し規則"
    table = table_slide.shapes.add_table(2, 2, 914400, 1828800, 5486400, 914400).table
    for row_index, values in enumerate((("端末", "条件"), ("業務用PC", "上長の承認"))):
        for column_index, value in enumerate(values):
            table.cell(row_index, column_index).text = value
    presentation.save(path)


def main(output_directory: Path) -> None:
    make_docx(output_directory / "sample.docx")
    make_xlsx(output_directory / "sample.xlsx")
    make_pptx(output_directory / "sample.pptx")
    # BOM と CRLF、引用符の中の区切り(Excel が保存する CSV の形)。
    (output_directory / "sample.csv").write_bytes(
        "\ufeff品名,保管場所,備考\r\n"
        '会議用プロジェクター,第一会議室の棚,"返却は当日中, 厳守"\r\n'
        "csvmarkeriota,3\r\n".encode()
    )
    (output_directory / "sample.tsv").write_bytes(
        "担当者\t連絡先\n佐藤花子\t内線番号は総務部に確認\ntsvmarkerkappa\t4\n".encode()
    )
    # 途中で切れた docx(ZIP の中央ディレクトリがない)。
    (output_directory / "corrupt.docx").write_bytes(
        (output_directory / "sample.docx").read_bytes()[:CORRUPT_NUM_BYTES]
    )
    # パスワードで暗号化した xlsx(中身は OLE の複合ファイル)。
    encrypted = io.BytesIO()
    with (output_directory / "sample.xlsx").open("rb") as plain:
        msoffcrypto.format.ooxml.OOXMLFile(plain).encrypt(PASSWORD, encrypted)
    (output_directory / "encrypted.xlsx").write_bytes(encrypted.getvalue())


if __name__ == "__main__":
    main(Path(sys.argv[1]))
```
