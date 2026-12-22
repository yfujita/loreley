# 要件確認

## 実施内容

requirements-clarifier で要件定義の不明点・矛盾・不足を洗い出し、ユーザーに 3 問を確認した(2026-12-22)。

## 確定した回答(ユーザー)

1. 対象 MCP クライアント: Claude Code を必須。MCP Inspector は動作確認用。他のクライアントは仕様準拠にとどめ、動作は保証しない。
2. 配置: 既存方針(PD 4.5・SD 5.3)どおり Search API と同じ `api` コンテナに置く。
3. システム設計 v0.10 の改訂範囲: MCP・Search API に関わる箇所のみ(5章、6.1〜6.3・6.5、7.2・7.3、11章・12章の該当行)。HO-73 は 5 章分を解消し、他の古い記述は持ち越し一覧に載せる。

## 前提として置く事項

- MVP の利用は同じホストからの localhost 接続に限る。社内ネットワーク公開は設計対象外で、広げるときの注意点と #12 との関係だけを書く。
- 引数・上限は現行の Search API に合わせる(`q` 100 字、`limit` 既定 10・最大 100、`offset + limit` 10,000 以下、`max_length` 既定 10,000・最大 100,000)。MCP 側で小さくするかは設計で提案する。
- 分割取得の途中で本文が変わった場合は保証しない(SAPI-K-4)。
- 後方互換・移行手順は考慮しない(リリース前)。
- #111 は Search API の文書に `url`・`path` を足すだけなので、本タスクの改訂に含める方向で提案する。
- #12・#98・#131 は対応の要否と時期の整理まで。#131 は MCP の実装前か同時の対応を軸に提案する。

## 設計の中で提案する事項

- サービス層の直接利用か HTTP か、エンドポイントのパス、`web` 経由か直接 publish か
- Origin 許可リストの書式・設定名、Host ヘッダー検証の要否(SD 6.2 の既定 `http://localhost:*` の是非を含む)
- `query` を必須にするか(SD の Tool 案は必須、Search API の `q` は任意)
- 応答の形、Tool Description、エラーの写し方、ログ、ヘルスチェック

## 調査事項

1. MCP 最新仕様(Streamable HTTP のセッション・SSE、Origin 検証、Tool の結果形式、エラーの使い分け)
2. Python SDK(安定版と仕様の版、Python 3.12・FastAPI・anyio・pydantic との互換、既存 ASGI への組み込みと lifespan、ステートレス動作、Origin・Host 検証)
3. Claude Code(出力上限、構造化出力、Origin 送信、タイムアウト、localhost HTTP への接続)
4. 非信頼文書を返す Tool のプロンプトインジェクション対策

## 事実の補足(設計の入力)

- OpenSearch(9203)と Indexer(8000)もループバックに publish されている(`deploy/compose/compose.yaml`)。SD 6.3・7.3 の記述と異なる。
- `web` は `/api/` 配下をすべて `api` に中継する。`/mcp` は現状 404(`apps/web/nginx/default.conf`)。`api` を直接 publish すると Admin API も同じ口に出る。
- PD 4.4 にも未実装の絞り込み(文書形式・更新日)の記述がある。
- 追加の必読: `search-api-architecture-v0.2.md` 2.4(v0.3 は差分)、`search-api-module-structure-v0.2.md` 6・9 章(依存規則の許可表)、`api-base-design-v0.9.md` の HO-73・76・81、Search API v0.2 の SAPI-U-8・15・16・18。
- マウントしたサブアプリの lifespan は実行されない(`apps/api/src/loreley_api/server/app.py`)。共通 middleware は JSON 応答前提で、`Mount` 配下のアクセスログは経路が `-` になる(`common/http/middleware.py`)。Nginx の読み取り待ちは 90 秒。
- 確認の限界: `gh` が使えず、Issue は公開ページの要約で確認した。

## 次にやること

planner で作業プランを作る。
