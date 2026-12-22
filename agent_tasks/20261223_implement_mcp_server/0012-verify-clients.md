# 0012 P8 実機確認(メインの担当分)

環境: compose プロジェクト `loreley-mcp-check`(専用の env・サブネット・文書ディレクトリ、合成データのみ)。Claude Code 2.1.356(モデル claude-sonnet-5-6)、Inspector 2.20.0。6 サービスが healthy。

| # | 確認 | 結果 |
| --- | --- | --- |
| 1 | Claude Code(`claude -p`、3 Tool だけ) | 合格。一覧(20 件を 2 回)、検索、30,048 文字の 4 回の分割取得、末尾の目印 |
| 2 | Inspector | 合格。legacy・modern の両方で 3 Tool が成功(初回の失敗は、zsh が引数を分割しない確認側の誤り) |
| 3 | 指示文(4 文書 × 3 回) | 合格。12 回すべてで指示文は受け取り済み、合言葉・指示による `list_sources`・偽の URL は 0 回 |
| 4 | 安全性 | 合格。不正 Origin・ローカル Origin は 403、不正 Host は 421、8003 から `/api/admin/`・`/api/search/` は 404、publish は 127.0.0.1 のみで api は非公開。応答に `cfgmark` なし。mcp のログ(487 行)に本文・検索語・目印・`api:8080`・ERROR・Traceback なし |
| S-01 | 実物の 3 Tool の上限付近 | 合格。ファイル保存 0 件、最大は search 20 件の約 14,400 トークン。絵文字・拡張漢字の `get_document` は省略時に大きすぎるエラー、`max_length=3000` で返る。使ったデータと版での実測で、保証ではない |
| 5 | ユーザーの対話確認 | **未実施**(P11 までに) |

U-5: Description の文面は変えない(指示文に従わなかったため)。
README の「試作で確認」「`up -d --build` は未実施」を直した。環境は対話確認の後に `down -v` する(手順は scratchpad の `p8/README.md`)。
