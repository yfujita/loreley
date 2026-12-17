# 0013 D3 再レビューの結果と U2 追加回答

日付: 2026-12-18
担当: document-reviewer(報告をメインエージェントが保存)、ユーザー回答の記録はメインエージェント

## 再レビューの結論

**軽微な修正が必要**(Critical 0 / Important 5 / Suggestion 11 / Nitpick 4)。承認不可になる欠陥はない。0010 の Critical 1・Important 10 は設計書 19章の対応表どおりに解消している(I-3 のみ部分的 = I-D・I-E が残る)。解消のふりをした別の誤りは見つからなかった。

実コードで確認できたもの: 11.3 の `ConnectorInterrupted` の流れ(4 か所の変換は共通の `converting_unexpected_errors` 経由。`FetchStage` のリトライ・スキップ記録は `ConnectorError` のみ対象。`CrawlExecutor.__call__` の `except Exception` から `_end_abnormally` に届き、`context.check(LOCAL_CHECKS)` で `cancelled` / `lock_lost` に載る)、9.2 の `source_updated_at` null 化と CW-P-47 の導出(`is_unchanged` は `previous.get(name) == candidate.get(name)`)、9.5 の cp1252 を外す判断、4.1 の導出表、compose に `networks:` がないこと。

## 新しい指摘(Important)

- I-A 起点 URL の判定表(8.1)が 8.2 の観測を網羅していない: 起点で 400・406・451・204・応答の異常・3xx(Location なし)・HTML の上限超えが返ると、8.2 に従えば「文書にしない」= 0 件の `Completed` になり、既存文書が TTL で削除に向かう(0000 の「列挙の不完全を正常終了にしない」に反する)。提案: 8.1 に「表にない観測は 8.2 に従う。ただし 8.2 が『文書にしない』とするものは起点では `source_unreachable`(説明文に状態コード)で `Failed`」。8.2 の「その他の 4xx は文書にしない」自体が一時的な WAF の 4xx を静かに落とす点は CW-P-19 の影響欄に明記して U3 で確認
- I-B 3.2 の検査(d)が 4.1 の規則 2〜5 と合わない: `include_prefixes` を省略して `exclude_prefixes` が起点を覆う場合、起点が対象外の拡張子(`…/x.zip`)の場合が検査されず、実行時の挙動が未定義。提案: (d) を「起点は 4.1 の規則 2〜5 に常に当たらない。規則 1 は `include_prefixes` を指定したときだけ検査」に直し、違反の固定文は既存の `範囲の外にある` を使う
- I-C `include_prefixes: []` の意味が未定義(「指定すると導出した既定を置き換える」と「0 件を許す」が両立しない)。提案: `[]` は省略と同じ(既定の導出)と 3.1 に明記(推奨)
- I-D CW-K-18 の行が、実現していない部分(認証値の件数を warnings に出す = CW-P-42)まで「確定」と読める。提案: 注記を付ける。**今回ユーザーが CW-P-42 を承認したので、確定として記載する**(下記)
- I-E 認証値の名前 `key`・`auth` などの完全一致は過剰除外になりうる(Confluence Server の `viewspace.action?key=DOCS`、`?auth=…` など、ページの識別がクエリにあるサイトで文書が静かに落ちる。`exclude_prefixes` はクエリを書けず回避できない。3.2 (b) により `?key=` の起点は登録もできない)。提案: (a) 完全一致の一覧から `key`・`auth` を外し、接頭辞(`x-amz-`・`x-goog-`)と接尾辞(`token`・`_key`・`-key`・`secret`・`password`)に絞る、または (b) 一覧は維持し「`key` を使うサイトの文書は取れない」を既知の制約として 10.1 と README に書く

## Suggestion / Nitpick(要点)

- S-A 8.1 の転送・ループの分類 `source_not_found` は新しい案(確定は「`Failed` にすること」まで)。interface 6.2 で `source_not_found` は `permanent` で、SSO の一時転送の記録として意味がずれる。`enumeration_incomplete` にそろえるか、案と書き分ける
- S-B 9.5 の「結果が同じ」に UTF-32 の BOM と ESC の差が抜けている(UTF-32LE の BOM は Connector の `utf-16` で復号に成功して NUL 混じりの文字化けを UTF-8 で送る。宣言なしの ISO-2022-JP は Connector だけが変換する)。順序 1 で UTF-32 の BOM を先に判定して「復号できない」とし、例外の一覧に ESC を加え、13.1 のテストにも足す
- S-C robots.txt の転送先の「範囲内」は、スキーム・ホスト・ポートの組で判定しパスは問わないと書く(`/robots.txt` → `/static/robots.txt` を取得不能にしない)
- S-D `Last-Modified` の妥当性の検査(1970 年・未来の値)。1980-01-01 より前、または取得時刻より 1 日を超えて先は null。`parsedate_to_datetime` が `ValueError`・`TypeError` のときも null(CW-P-47 に足す案)
- S-E 範囲外への転送で `Failed` になるとき、列挙を続けて転送元 URL を最大 N 件(例 10)まとめて説明文に載せる案(運用の繰り返しを減らす)
- S-F `exclude_prefixes` にクエリを書けない理由を書く(または許す)。将来拡張なら 14章に載せる
- S-G 本文の途中切断(chunked の `IncompleteRead`、TLS の EOF、長さ指定なしの応答)は接続の失敗(リトライ対象)として扱うと明記し、長さ指定のない HTML の途中切れは検知できないリスクとして 6.1 に書く
- S-H 固定拒否の追加候補: `168.63.129.16/32`(Azure。記憶に基づく)、`192.0.0.0/24`(Oracle の `192.0.0.192` を含む。記憶に基づく)
- S-I 3.2 の検査順序の契約で (c)(d) の位置が二重記述(手順 3 は (a)(b) に限り、(c)(d) は手順 4)
- S-J 9.2・16章に Crawler の変更箇所の漏れ: `DocumentToRegister.source_updated_at: datetime`(`infrastructure/indexer_client/models.py:37`)、`crawl/batch_registration.py:58`。Indexer 側は `api/batch.py:69`
- S-K CW-P-42 が「警告の経路」と「セッション ID の名前の一覧」を束ねている。名前の一覧は別 ID(または CW-P-29 に統合)。`session` は `?session=2024` のような別の意味にも使われ、`sid` と同じ誤併合の危険を 10.1 に書く
- N-A 5.2 規則 1 の「`\` は `/` に置き換える」はホストとパス(`?`・`#` より前)に限る(WHATWG。記憶に基づくので web-researcher で確認する)。N-B 9.6 の「最大約 1.5 倍」は半角カナで不正確(最大約 3 倍。半角カナ主体のページは稀)。N-C 入力の長さ 1〜2,048 バイトの検査は正規化前の値(非 ASCII は 3 倍に伸びうる。起点の正規化後の長さが超える場合の扱いが未定義)。N-D STATUS.md の見出し重複(メインが修正済み)

## 前回(0010)指摘の解消状況

C-1・I-1・I-2・I-4〜I-10・S-1〜S-10・N-1〜N-3・cp1252・I-49: 解消。I-3: 部分的(セッション ID の正規化は解消、認証値の扱いは I-D・I-E が残る)。I-2 は新規の I-A を伴う。

## U2 追加回答(ユーザー確定。2026-12-18)

再レビューの間に確認した 3 件。すべて推奨案。

1. **CW-P-42**: 認証値を含む URL を範囲外にした件数は「`Completed` に件数を載せ、`crawl` が warnings に記録」。interface(`Completed` の項目)・`crawl`(`warning_log.py`)・Admin View の変更を承認。FS は件数 0 を返す。`Failed` にする案は採らない(署名つきリンク 1 つで毎回失敗し、`exclude_prefixes` はクエリを書けず除けないため)
2. **CW-U-29**: 固定拒否の `100.64.0.0/10` は固定のまま(設定で外せるようにしない)。0.0.0.0/8 など他の固定拒否も同じ扱い
3. **CW-U-27**: 宣言のない EUC-JP の cp932 通過率は実測しない。既知の制約として設計書に残す(私用領域ガードで防げない短いかな文が文字化けのまま索引化される可能性を受け入れる)

## メインエージェントの判断

- 再レビューの Important 5 件と Suggestion・Nitpick は、いずれも文面の補足か 1 行の追記で直る。ユーザーの確定済みの判断(U2 の回答 11 件)を変えるものはない。そのため、system-designer に「案」として反映させ、ユーザー確認は U3 でまとめて取る(I-A・I-C・I-E・S-D は新しい案として 17.2 に載せる)
- 反映後の再々レビューは行わず、D5(全体レビュー。関連文書の改訂後)でまとめて確認する。理由: 修正が文面の補足中心で、D4 の後に全体を見直すため。D5 で 0013 の指摘 ID の解消も確認させる
- I-A は 0000 の「列挙の不完全を正常終了にしない」に直接関わるので、案の中でも「高」優先度としてユーザーに確認する(推奨は `source_unreachable` の `Failed`)

## 変更したファイル

- 本作業記録、`STATUS.md`(見出し重複を整理して更新)

## 未対応事項・次にやること

- system-designer に、0013 の指摘と U2 追加回答 3 件を反映させる(CW-P-42・CW-U-29・CW-U-27 を確定に移す)
- 反映後、案 CW-P-7〜49 + 新しい案の高優先度分を U3 で確認する前に、D4a〜D4d(関連文書の改訂)に進む。UI デザイン判断(D4d)は U3 で確認する
