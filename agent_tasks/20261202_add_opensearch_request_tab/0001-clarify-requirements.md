# 0001 要件確認(requirements-clarifier)

実施日: 2026-12-03 / 結果: REQUIREMENTS_READY(2 回目)

## 経緯

- 1 回目: 既存設計との矛盾を検出(O1・Admin API は読み取り専用で確定済み。AAPI-K-1、AF-28、Admin API アーキテクチャ 2.3・R8)。ユーザーに Q1〜Q3 を確認。
- ユーザー回答(2026-12-03): Q1=GET/HEAD のみ / Q2=O1 を 2 タブ化 / Q3=ステータス+整形本文(いずれも推奨案)。
- 2 回目: 後続の確認事項はユーザー判断不要と整理され、REQUIREMENTS_READY。

## 確定した要件

### 1. 目的
- 管理者が Admin View の OpenSearch 画面(O1)から OpenSearch に読み取りのリクエスト(メソッド・パス・ボディ)を送り、結果(ステータス・本文)を確認できるようにする(GitHub Issue #36)。
- OpenSearch Dashboards(任意のコンテナ。AF-20)がない環境でも Admin View だけで調査できるようにする。AF-20 の導線(Dev Tools への外部リンク)は変えない。

### 2. 送信できる範囲(Q1)
- メソッドは **GET と HEAD のみ**。パスは任意。ボディは GET のときだけ付けられる。確認ダイアログは置かない。
- AAPI-K-1(Admin API は何にも書かない)、AF-28(書き込み系は将来拡張)、O1 は読み取り専用という位置づけは変えない。
- 改訂するのは Admin API アーキテクチャ 2.3 の保証方式(許可リスト・R8)のみ。

### 3. 経路
- ブラウザ → web(`/api/` 中継)→ Admin API の新しい中継 EP → OpenSearch。ブラウザから OpenSearch へ直接は呼ばない(compose.yaml:30-34、PD §6.2)。
- 送り先は api に設定済みの OpenSearch のみ。

### 4. 中継 EP の仕様(EP 名・項目名はプランで決める。以下は案)
- 案: `POST /opensearch/request`(タグ `opensearch`、EP-15 案)。EP 自体を POST にするのは本文でメソッド・パス・ボディを渡すため。OpenSearch へ送るのは GET/HEAD のみ。
- リクエスト本文: `method`(GET/HEAD)、`path`(文字列)、`body`(文字列 or null)
- 検証(違反は 400 `invalid_request`、既存 2.12 の形式):
  - method が GET・HEAD 以外は拒否
  - path は `/` で始まる相対パス(クエリ文字列可)。スキーム・ホストを含むもの、`//` 始まり、制御文字を含むものは拒否
  - HEAD にボディを付けたら 400
  - リクエスト全体の上限は既存の本文上限 1 MiB
- ボディ: JSON 検証なし、文字列をそのまま送る。`Content-Type: application/json` 固定。NDJSON(`_msearch` 等)もそのまま送れる(実機確認は実装時)。
- 応答(200): `status`(OpenSearch の HTTP ステータス)、`content_type`、`body`(文字列。HEAD は空)、`truncated`(bool)
- OpenSearch の 4xx・5xx は中継の失敗にせず、200 応答の `status` に入れる。
- 応答本文の上限 1 MiB。超過分は切り詰めて `truncated=true`。画面は「先頭 1 MiB だけを表示しています」と出す。
- 接続不可・タイムアウトは既存の読み取りと同じ 503 `unavailable`。タイムアウトは既存の OpenSearch の値(10 秒)。再試行しない。
- Crawler・Indexer に依存しない。

### 5. 読み取り専用の保証の改訂(アーキテクチャ 2.3・モジュール構成 R8)
- 既存の 7 つの許可リストのラッパーと Reader は変えない。
- `infrastructure.opensearch` に専用の小さなクライアント(層)を 1 つ足す。メソッドを GET/HEAD に固定(Admin API の検証との二重)。汎用の `request(method, path)` を他の層に公開しない。
- R8: 生の送信(`perform_request` 相当)を許す場所をこの 1 ファイルに限り、送るメソッドが GET/HEAD のみであることを機械検査する。偽の OpenSearch を使うテストで GET/HEAD 以外の送信が失敗することを確認する。
- 2.3(1)の「`indices.*`(`refresh` 含む)・`scroll`・PIT は呼ばない」は既存 Reader の規定として残す。中継の層は「GET/HEAD のみ・パス任意」の別規定とし、前提 P1 の副作用の許容を明記する。

### 6. 画面仕様(Q2・Q3)
- O1 を「クラスタ状態」「リクエスト送信」の 2 タブ(`VTabs`)にする。選択タブは `?tab=request` で URL に反映(クラスタ状態が既定で `tab` なし)。既存の `q`・`state` はクラスタ状態タブで使う。
- 「クラスタ状態」タブの中身は既存カードのまま。ページ見出し右の「最終更新・更新」はクラスタ状態タブのときだけ表示。
- 「リクエスト送信」タブ: メソッド(GET/HEAD、既定 GET)、パス(`/` 始まり、プレースホルダー例)、ボディ(等幅の複数行、任意、HEAD のとき無効)、「実行」ボタン。実行中はボタン無効+読み込み表示。
- 結果表示: HTTP ステータスと本文。JSON として読める本文は 2 スペースで整形、非 JSON(`_cat` のテキスト、切り詰めた本文)はそのまま。等幅スクロール領域のプレーンテキスト。ハイライト・コピー・所要時間・ヘッダー表示なし。
- エラー: 400 は入力欄のエラー、503 等は既存のエラー表示(DS 4.5)、OpenSearch の 4xx・5xx は通常の結果として表示。
- 入力と最後の結果は保存しない。同一画面にいる間はタブ切替でも保持、画面を離れたら消える。

### 7. 更新する設計書(既存は書き換えず改版)
- `docs/v0.x/ui-design/admin/opensearch-v0.2.md` と `mockups/admin-opensearch-v0.2.html`(タブ構成、#22 の構成改訂、リクエスト送信タブ、状態、`data-testid`)
- 必要に応じて `ui-design/admin-view` の索引(route のクエリ `tab`)と DS
- `system-design/ui-admin/ui-admin-functions-v0.3.md`(AF-17 の範囲に「読み取りのリクエスト送信(GET/HEAD)」を追記。AF-28 は将来拡張のまま)
- `system-design/api/admin/admin-api-v0.3.md`(新 EP・エラー・AF との対応)
- `admin-api-architecture-v0.3.md`(2.3、5 章)
- `admin-api-module-structure`(中継の層・R8)
- `ui-admin/frontend/` のモジュール構成(必要な範囲)
- PD への追従改訂は AF-U-2 と同様に別タスク(申し送りに記載)

### 8. 完了条件
- 「リクエスト送信」タブから GET/HEAD を送り、ステータスと本文を確認できる。
- GET/HEAD 以外は画面で選べず、API でも 400 で拒否される。
- R8 検査を含め、検証(api の pytest・リント、web のユニット・E2E・ビルド・リント)が通る。
- 上記 7 の設計書を更新している。

### 9. スコープ外
- 認証・権限(Issue #12)
- 履歴・お気に入り・コピー・ハイライト・所要時間やヘッダー表示
- GET/HEAD 以外のメソッド(AF-28)、確認ダイアログ
- PD の改訂(別タスク)

## 前提

- **P1**: GET/HEAD のみでも、データを変えない副作用のある GET は送れる(`GET /_refresh`、`GET /{index}/_refresh`(公式ドキュメントで確認)、`GET _search?scroll=` によるスクロールコンテキスト作成)。`_flush` の GET は未確認。「パスは任意」の回答どおり許容し、2.3 の改訂文に明記する。PIT 作成は POST のため送れない。
- 認証なし・localhost の信頼環境という前提は変えない(PD §6.1)。web に到達できる人は `loreley-*` を含む全インデックスを読める(既存の O1・検索と同じ)。
- EP 名・応答項目名・`data-testid` の具体値はプランと設計書で決める。

## 未対応事項・次のアクション

- NDJSON ボディを `application/json` で送ったときの OpenSearch 3.9 の挙動は実装時に実機確認する。
- 次: planner でプラン作成(0002-work-plan.md)→ ユーザー承認。
