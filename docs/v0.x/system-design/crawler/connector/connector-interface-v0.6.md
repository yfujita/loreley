# Connector 共通インタフェース設計書 v0.6(v0.4・v0.5 への追補: 文書参照の表示名)

- 版: v0.6
- 更新日: 2026-12-27
- 前版: `connector-interface-v0.5.md`(変更しない。v0.4 への追補)。v0.4 も変更しない
- 本書の形: **追補**(v0.5 と同じ形)。共通インタフェースの設計は **v0.4・v0.5・本書の 3 つを組で読む**。食い違うところは、本書 → v0.5 → v0.4 の順に優先する。本書にない節は v0.5(v0.5 にもなければ v0.4)のまま。見出しの番号は v0.4 の節番号を指す。
- 出典: タスク `20261227_log_crawl_targets`(GitHub Issue #157)の要件定義 `agent_tasks/20261227_log_crawl_targets/0000-requirements-definition.md`(以下「0000」)と、ユーザーが承認した作業プラン `0002-work-plan.md`(以下「プラン」)の D4・D5・8 章の 1。
- v0.6 の改訂の要点: `DocumentRef` に、ログに出してよい表示名 `display_name`(文字列または `null`。既定 `null`)を足す。取得のスキップなどの WARN(`crawler-module-structure-v0.10.md` の 4.5)が、対象を示すために使う。**列挙・取得の契約、`external_id`・`document_id` の規則、エラー分類は変えない**。
- 変更した節: 3.2、6.1(注記)、9章、10章(#17・#18)、11.3(CI-P-23)。

区分の凡例は v0.4 のとおり。本書で足す ID: CI-P-23(承認済みの案。2026-12-27 のプランの承認)。新しい CI-K・CI-U・I-n はない。

---

## 3.2 への追記(`DocumentRef` の項目)

v0.4 の 3.2 の疑似シグネチャの `DocumentRef` に、次の項目を加える(承認済みの案。CI-P-23)。

```
DocumentRef                                    # 列挙の 1 件
  external_id  : string                        # v0.4 のまま
  locator      : opaque                        # v0.4 のまま
  size_hint    : integer?                      # v0.4 のまま
  display_name : string? = null                # v0.6。ログに出してよい、対象の表示形(CI-P-23)
```

- **意味**: 人がログで対象を見分けるための文字列。Connector が、秘密を伏せ、`common` の `format_display_text`(孤立サロゲートの置換・制御文字のエスケープ・切り詰め)を通した値を入れる。値の作り方は各 Connector 文書(FS は `connector-file-system-v0.5.md` の 4.5、Web は `connector-web-v0.7.md` の 9.1)。
- **使ってよい所**: ログだけ。同一性の判定・`fetch` での再解決・索引・ジョブ記録・スキップ記録には使わない。違う文書が同じ値になってよい(クエリだけが違う URL、切り詰められた長いパス)。区別には `document_id` を使う。
- **共通処理の検査**: 列挙の包みの形の検査(v0.4 の 3.3 の 8、v0.5 の 3.3 の 9 と同じ場所)で、`null` か文字列であることを確かめ、違反は `connector_internal_error`(source)にする。中身(伏せ忘れなど)は検査できない。
- **`null` のとき**: ログの対象は `-` にする。`external_id` で代用しない(Web の `external_id` はクエリの値を含み、ログに出せないため。Web 文書 v0.4 の 10.2)。
- **足す理由**: 取得の失敗の説明文(`message`)には対象が入るが、`size_hint` による原本サイズ超過(`documents/fetching.py:47`)と、想定外の例外の変換(6.1 の CI-P-18)の説明文には対象が入らない(実装で確認した事実)。`crawl` は `external_id` を安全に整形する方法を知らない(URL かパスかは Connector ごとに違う)。
- 採らない案: `crawl` が `connector_type` を見て `external_id` を整形する(`crawl` が Connector ごとの規則を持つことになる)。`Connector` に整形の操作を足す(1 件ごとの呼び出しが増え、値を 1 つ持てば足りる)。

## 6.1 への注記(取得の説明文をログに出すこと)

`crawl` は、取得の失敗(`scope=document`)の `message` を WARN に出す(module-structure v0.10 の 4.5)。CI-P-17 の「本文・認証情報を含めない」に加えて、取得の `message` には、データソースのルートの絶対パスと、伏せていない URL のクエリの値も入れない(導出。0000 の制約)。現在の FS・Web の取得の `message` はこれを満たしている(実装で確認した事実: FS は相対パス(`connectors/filesystem/errors.py` の `translating_fetch_errors`)、Web は表示形(`connectors/web/classify.py` の `_describe`))。

`create` と列挙の `message` には、この制限を足さない(FS のルートの失敗は `root` を含む。FS 文書 v0.4 の 7.3)。そのため `crawl` は、`create` の失敗の `message` をログに出さない。

---

## 9章 への追記(FS / Web への適用性)

| インタフェース要素 | FS | Web | 適用 / 論点 |
| --- | --- | --- | --- |
| `DocumentRef.display_name`(3.2) | 整形したルートからの相対パス | URL の表示形(クエリの値を伏せる) | v0.6 で足した(CI-P-23) |

## 10章 への追記(テスト観点)

| # | 観点 | 期待 |
| --- | --- | --- |
| 17(新規。v0.6) | 文書参照の表示名(3.2) | `display_name` の既定は `null`。共通処理は `null` と文字列を受け付け、それ以外を `connector_internal_error`(source)にする。FS・Web の列挙が返す `DocumentRef` は `null` でない値を持つ。改行を含む名前・クエリの値を持つ URL で、`display_name` に生の制御文字・クエリの値が入らない |
| 18(新規。v0.6) | 結果が変わらないこと | `display_name` の有無・値によって、`document_id`、重複除去、衝突の検出、`fetch` の結果、スキップ記録・原本サイズ超過記録が変わらない |

## 11.3 への追記(承認済みの案。2026-12-27 のプランの承認)

| ID | 内容 | 本書 | 影響・代わりの案 |
| --- | --- | --- | --- |
| CI-P-23 | `DocumentRef` に `display_name`(文字列または `null`。既定 `null`)を足す。ログだけに使い、同一性・取得・記録には使わない。共通処理が型を検査する。`null` のときのログの対象は `-` | 3.2、9章、10章 | 契約への項目の追加(既存の呼び出しは変更なしで動く)。代わりの案は 3.2 |
