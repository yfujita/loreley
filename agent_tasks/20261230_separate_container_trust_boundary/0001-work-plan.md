# 0001 作業プラン: コンテナ間の信頼境界の分離(Issue #171)

- 作成: planner の案をメインが保存(要点を整形)。ユーザーの指示(承認不要で PR 作成まで)により承認工程は省く。
- 要件確認は planner が兼ねた(質問なし)。比較基準: `adfd617`。

## 目的と受け入れ基準
1. `chat`・`mcp`・`web` から OpenSearch に名前でも IP でも接続できないことを結合テストで確認(対照: `api` からは接続できる)
2. `web` から `indexer`・`crawler` に接続できない
3. `chat` に届く要求にセッション Cookie がなく、届く Bearer は Admin・Auth API で使えない
4. ログアウト・無効化・権限変更が、回答途中でも次の Tool 呼び出しから効く
5. 既存の Chat・検索・MCP・guest の動作が変わらない
6. 設計書 v0.3 と README の更新(Security Plugin の結論と再検討条件を含む)
7. PR の `ci-result` 成功

## 決定事項
| ID | 決定 | 理由 |
| --- | --- | --- |
| P1 | ネットワークは `backend`・`frontend`。`default` は使わない | 付け忘れた新サービスはどちらにも入らない |
| P2 | `internal: true` は付けない | 外部の LLM・社内サイトへの接続がある |
| P3 | 代理トークンは `web`(nginx)が `auth_request` で受け取り、Cookie と差し替えて `chat` に渡す | `chat` で交換すると `chat` がセッションを見る |
| P4 | 代理トークンは `api` のメモリ。セッション ID か guest に結び付け、使うたびに元を読み直す | 失効・権限変更がすぐ効く |
| P5 | 期限 60 分。残り 30 分以上なら同じ値 | `mcp` の回数制限がトークンごと |
| P6 | Search API の Bearer は API トークンと代理トークンだけ(セッションは外す) | 使う側がなくなる。API 仕様の変更 |
| P7 | `chat` は Bearer を `api` に確かめてから LLM を使う | 直接の呼び出しで料金を発生させない |
| P8 | OpenSearch Security Plugin は有効にしない | 届くのは正当な 3 サービスだけ。証明書・資格情報の運用に見合わない |
| P9 | 1 PR | 脅威は両方そろって塞がる |
| P10 | `cap_drop` などは入れない | 要件外 |

Security Plugin の再検討条件: OpenSearch を別ホスト・マネージドに移す、複数ノード化、`backend` に外部入力を直接受けるサービスを足す、索引単位の書き込み権限分離が必要、社内規程で保存先の認証が必要。

## 固定する契約

### ネットワーク
| ネットワーク | サービス | 既定サブネット | 結合テスト |
| --- | --- | --- | --- |
| `backend` | opensearch, opensearch-init, indexer, crawler, api | `LORELEY_COMPOSE_SUBNET`(10.231.47.0/24) | 10.231.48.0/24 |
| `frontend` | web, api, chat, mcp | `LORELEY_COMPOSE_FRONTEND_SUBNET`(10.231.49.0/24) | 10.231.50.0/24 |

- 両方 `enable_ipv6: false`。`networks:` はブロック形式(`- backend`)。
- `LORELEY_CRAWLER_WEB_DENIED_NETWORKS` は両サブネットのカンマ区切り。
- 上書き compose: `llm-stub`(chat・admin-real-backend)は `frontend`、crawler は `[backend, web-site]`。
- `scripts/lib/it-common.sh` で frontend のテスト用サブネットを固定して export。

### 内部 API(`/internal/auth/v1`。guard なし・OpenAPI なし・no-store)。AU-09 `POST /guest-credential` は廃止
**AU-10 `GET /chat-credential`**(nginx の auth_request 用)
- 有効なセッション Cookie(Bearer 併用も同じ。要変更の利用者も含む)、または資格情報なし(Basic は無視)で guest 有効: 204 + `X-Loreley-Chat-Authorization: Bearer <43 文字>`
- guest 無効・不正な Cookie・Cookie なしの Bearer: 204(ヘッダーなし)
- セットアップ未完了・保存先の失敗: 503。未知のクエリ: 400
- 401 にしないのは、`chat` の検査順(Host・Origin → 認証)と JSON 本文を保つため

**AU-11 `GET /delegated-credential`**(chat 用。Bearer)
- 有効な代理トークン: 204
- なし・形違い・期限切れ・未発行・元が無効・セッショントークン・API トークン: 401 `unauthenticated`
- パスワード要変更: 403 `password_change_required`
- セットアップ未完了・保存先の失敗: 503

### nginx `/api/chat/`
- `location = /internal/auth/chat`(internal、他の `/internal/auth/*` と同じ書き方)→ AU-10
- `auth_request` と `auth_request_set $chat_authorization $upstream_http_x_loreley_chat_authorization;`
- `proxy_set_header Authorization $chat_authorization;`(空なら送られずクライアント値も消える)、`proxy_set_header Cookie "";`
- `proxy_ignore_headers X-Accel-Redirect;` `proxy_hide_header Set-Cookie;` `proxy_hide_header Location;`
- `add_header Content-Security-Policy "default-src 'none'; frame-ancestors 'none'; sandbox" always;` `add_header X-Content-Type-Options "nosniff" always;`
- `error_page 500 = @chat_unavailable;` → `Cache-Control: no-store` 付き 503 JSON(`apps/chat` の `contract.py` の `unavailable` と同じ本文)。`proxy_intercept_errors` は使わない

## フェーズ
- **0 設計書**: system-designer が `auth-design-v0.3.md`(追補。v0.1・v0.2 は変えない)を起草 → document-reviewer → 反映。契約が変わればプランを直す
- **1 api**(code-implementer): `identity/guest_credentials.py` を `delegated_credentials.py` に置換(`issue(session_id | None)`、`find(token) -> Delegation | None`。1 つのロック、期限切れを掃除、生トークンをログに出さない)。`Authenticator.authenticate_by_id` を切り出す。`generate_guest_token` → `generate_delegated_token`。`AccessGate.issue_chat_credential`・`authenticate_delegated`・`_check_search_request`(代理トークンは元を読み直す。失敗しても Cookie・guest に落とさない)。AU-10・11。単体テスト(契約の全行、期限・同値期間・同時発行・掃除、失効と権限変更の即時反映、管理者の代理トークンが Admin・Auth API で Bearer/Cookie とも 401、代理トークンを Cookie にして AU-10 で新規発行されない、セッション Bearer は Search API で 401、内部ルートは 2 つだけ)
- **2 chat**: `AuthApiClient.authenticate(headers) -> str` に一本化(Bearer の形は `[A-Za-z0-9_-]{43}`。AU-11 の 204/401/403/他)。Cookie 処理・`me`・guest 処理を削除。検査順は不変。単体テストを追従
- **3 compose・nginx・静的検査**: 上の契約。`test_compose.py` に、全サービスの所属の完全一致、トップレベル networks は 2 つ、Crawler の拒否範囲の一致。`nginx -t` と `docker compose --env-file /dev/null config` で確認
- **4 結合テスト**: `chat/test_50_isolation.py`(chat・mcp・web から opensearch の名前・IP 接続が失敗。失敗の種類を限定。対照の接続あり)、`chat/test_55_untrusted_chat.py`(偽の chat に差し替え、Cookie が届かない・クライアントのヘッダーが通らない・Set-Cookie/Location/X-Accel-Redirect が無効・CSP/nosniff・代理トークンで Admin API が 401)。`api` の結合テストで `web` から indexer・crawler に届かない。既存の結合テストの追従(api の test_75・test_77、chat の support・test_20・test_45)
- **5 README**: ルート、deploy/compose(更新手順は「古い版で `down` してから取り込む」を実機で確認して書く)、api・chat・web の README、tests/integration の README、`.env.example`、CLAUDE_PROJECT.md(1〜2 文)

## 検証
- `apps/api`・`apps/chat`・`apps/mcp`: ruff check / format --check / pytest
- `python3 -m unittest discover -s .github/scripts`
- 結合テスト: chat・api・mcp・crawler を 1 本ずつ。スモーク: `run-admin-real-backend-test.sh tests/real-backend/chat/`
- indexer の IT・モック E2E 全件は CI(画面のコードは変えず、モック E2E は nginx を通らないためローカルでは省く)
- ポートが使用中なら相手を止めずに報告

## レビュー
- code-reviewer と test-reviewer(省略不可)、document-reviewer(README と実装の一致)。web-ui-reviewer は画面を変えないので省略
- 最後に task-reviewer を実施(高リスクかつ承認を省くため)

## 残るリスク(設計書に書く)
`web` の侵害(Cookie・パスワードが通る)、`api` の侵害(全体)、`chat`・`mcp` の侵害(代理トークンで最長 60 分の検索、質問・回答の閲覧と改ざん、`mcp` では API トークンも読まれる、外部送信は止めない)、`frontend` 内は平文、Docker Desktop の `host.docker.internal`(publish した場合)、ネットワーク分離は Docker のファイアウォール規則に依存、`api` 再起動で代理トークンが消える(ログイン利用者にも新しい制約)、30 分を超える回答の期限切れ。
