# 0032 P1-8・P1-9 の実装と、接続先の拒否についてのユーザー回答

日付: 2026-12-18
担当: code-implementer。メインが検証・コミット

## 実装

- **P1-8**(720df9b): 列挙(`enumeration.py`)・取得(`fetch.py`)・Connector(`connector.py`)・リダイレクトの検査(`redirect.py`。設計 12.1 にないファイル)、`web` の登録。全単体テスト 5672 passed・3 skipped(メインが再実行)
  - 設計にない判断: 使えない `<base href>` はページの URL を基準にする(文書を落とさない側)。列挙が一度失敗・中断したら同じ例外を送り直し `Completed` に到達させない。処理済みの URL の応答は本文を読まない。robots 拒否の転送の連鎖の途中の URL は `processed` に入れない
  - 既存テストの変更: `test_registry.py`・`main/test_assembly.py` の登録名の期待値、`test_connector_contract.py`(Web を追加)
- **P1-9**(3b3a698): compose の固定サブネット `10.231.47.0/24`(IT は 10.231.48.0/24)、テスト用 HTTP サーバ、IT ケース 1〜19。crawler 40 passed・indexer 40 passed・api 142 passed(19 skip は任意の負荷テスト)・admin-real-backend 8 passed(実施者の実行。CI で再確認される)。手元の所要時間は CI の上限 45 分に余裕がある
  - CW-U-26: `up` だけでは古いネットワークが使われ、エラーなしで拒否が効かなくなる。`docker compose down` が必要
  - ユーザーの停止中の開発スタック(`compose-*`)は古いネットワークのまま(触っていない)

## 見つかった問題と、ユーザーの回答(2026-12-18。AskUserQuestion)

1. Docker Desktop では `host.docker.internal`(192.168.65.x)経由で、Web のソースからホストの OpenSearch に接続でき、索引一覧が検索索引に入った(実施者の実測)。→ 回答: **README に制約として書くだけ**(メインの推奨は起動時の解決と拒否だった)。データソースを登録できる人(認証のない Admin API に届く人)は信頼する前提。コードは変えない
2. ネットワークの作り直し忘れで拒否が黙って効かなくなる → 回答: **起動時に検知して止める**
   - メインの実装方針: 常に有効にすると、同梱の compose を使わず `denied_networks` を別の目的で設定する環境が起動できなくなるので、同梱の compose が `LORELEY_CRAWLER_WEB_REQUIRE_SELF_IN_DENIED_NETWORKS=true` で有効にする(既定は無効)。有効なとき、Crawler の自分のアドレスが 1 つも `denied_networks` に入らなければ起動しない

## 次

- 上の 2 の実装と P1-10(README・CI の確認)を code-implementer、P1-11(設計書の追補)を system-designer で並列に実施
