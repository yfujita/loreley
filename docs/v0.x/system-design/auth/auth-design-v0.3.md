# 認証・認可 設計書 v0.3(v0.1・v0.2 への追補: コンテナ間の信頼境界の分離)

- 版: v0.3
- 更新日: 2026-12-30
- 前版: `auth-design-v0.2.md`(変更しない)
- 本書の形: **追補**。**v0.1・v0.2 と本書を組で読む**。食い違うところは本書を正とし、本書にない節は v0.2、そこにもなければ v0.1 のまま。見出しの番号は v0.1 の章番号を指す(6.5・9.6〜9.8・10.3 は新設)
- 状態: 実装済み。タスク `20261230_separate_container_trust_boundary`(GitHub Issue #171)
- 改訂の要点:
  1. compose のネットワークを 2 つに分け、`chat`・`mcp`・`web` から OpenSearch・Indexer・Crawler に届かないようにする。
  2. `chat`・`mcp` には、セッションの代わりに、検索にだけ使える短命の**代理トークン**を渡す。v0.1 の D18 と v0.2 の D29 を置き換える。
  3. OpenSearch の Security Plugin は有効にしない。再検討の条件を定める。
- 変更した節: 0、2、5.3、5.4、5.7、6.5(新設)、9.3、9.4、9.6〜9.8、10.3(新設)、13〜19。画面(11 章)と Search API の認可(12 章)は変えない

## 0. 凡例への追加

| 区分 | 意味 |
| --- | --- |
| 確定(#171) | 同タスクの `0000`(Issue #171 の本文)にある事項 |
| プランで決定(Dn) | 同タスクの `0001` と、設計レビューへの対応(`0003`)で決めた判断。ユーザーの包括指示(承認不要)により採用したもので、**個別の内容はユーザーが確認していない**。一覧は 16 章 |

「事実」「導出」「未決」は v0.1 と同じ。**区分を書いていない記述は「プランで決定」**。

| 用語 | 意味 |
| --- | --- |
| 代理トークン | `api` が発行する、Search API でだけ使える短命のトークン。セッションか guest に結び付く(13.1)。v0.2 の「代理資格情報」を含み、置き換える |
| 元 | 代理トークンが結び付いている資格情報(セッション)または guest |

## 2. 全体構成(v0.1・v0.2 の図の置き換え)

```
              ┌──────────────── frontend ────────────────┐ ┌────────── backend ──────────┐
ブラウザ ──── web(nginx)                                 │ │                             │
 (Cookie)    │ ├ View ─ auth_request ─────────────▶ api ◀┼─┼▶ api ─▶ opensearch          │
             │ ├ /api/{auth,admin,search}/ (Cookie)▶ api │ │   ├──▶ crawler ─▶ indexer   │
             │ └ /api/chat/                              │ │   └──▶ indexer              │
             │    (1) auth_request(Cookie)─ AU-10 ─▶ api │ │  crawler・indexer           │
             │    (2) 代理トークンに差し替え ─▶ chat     │ │        └──▶ opensearch      │
             │         (3) chat ─ AU-11 ───────────▶ api │ └─────────────────────────────┘
             │         (4) chat ─▶ mcp ─ Search API ▶ api│
MCP クライアント ─(API トークン)─▶ mcp ─────────────▶ api│
             └───────────────────────────────────────────┘
(2)〜(4) で運ぶのは代理トークンだけ。chat は LLM(外部)にも接続する
```

- 両方のネットワークに入るのは `api` だけ。判定者が `api` であることは変えない。
- `web` は、資格情報が有効かを自分で判断しない。`api` が返した値を `chat` に渡すだけである。

## 5. 認証への追記

### 5.3 資格情報の検証手順(Search API の Bearer。D44)

Search API が受ける Bearer を、**API トークンと代理トークンだけ**にする。セッショントークンの Bearer は 401 にする(API 仕様の変更)。使っていたのは `chat`(`mcp` 経由)だけで、本書で代理トークンに替わる(事実。`auth/guard.py` の `BEARER_KINDS`)。

| Search API に送られたもの | 結果 |
| --- | --- |
| API トークンの Bearer | v0.1 のまま |
| 代理トークンの Bearer | 元を読み直し、元の利用者(guest なら guest)の権限で処理。期限切れ・元が無効なら 401、要変更なら 403、読み取りの失敗は 503 |
| セッショントークンの Bearer | 401 |
| Bearer なし | v0.2 5.3 のまま(Cookie、または guest) |

- Bearer があるときは、代理トークンが無効でも Cookie・guest に落とさない(v0.1 と同じ)。
- 代理トークンを Cookie に載せても、`loreley-sessions` に文書がないので使えない(導出)。認証が要る API では 401 になり、AU-10 は代理トークンを発行しない(204・ヘッダーなし。6.5)。
- 元の読み直しは、セッションなら v0.1 5.3 の手順 3〜5(`loreley-sessions` と `loreley-users` の GET)、guest なら v0.2 5.3 の手順 2・3。結果はキャッシュしない。

### 5.4 経路ごとの結果への追記

| 経路 | 代理トークン | セッション(Cookie) | API トークン |
| --- | --- | --- | --- |
| Search API | 使える(Bearer) | 使える | 使える(Bearer) |
| Auth・Admin API | 401 | v0.1 のまま | 401 |
| AU-10(6.5) | 発行しない | 発行する | 発行しない |
| AU-11(6.5) | 204 | 401 | 401 |

guest を認める経路は、v0.2 5.4 の Search API・AU-03・AU-08(`view=user`)に、AU-10 を加えたものになる。AU-09 はなくなる。

### 5.7 失効と反映(v0.1・v0.2 への追記)

代理トークンは「誰の代わりか」だけを表し、権限を含まない。使うたびに元を読むので、次のとおり反映される。

| 出来事 | 代理トークンへの反映 |
| --- | --- |
| ログアウト、セッションの期限切れ | 次の Tool の呼び出しから 401。残りの期間は関係しない |
| 利用者の無効化、パスワードの変更・再設定 | 同上(`auth_version` が合わなくなる) |
| ロール・閲覧範囲の変更、guest の無効化 | 次の Tool の呼び出しから新しい状態 |
| `api` の再起動 | **発行済みの代理トークンはすべて消える**。回答中なら、次の Tool の呼び出しから失敗する。次の質問では AU-10 が新しい値を出すので、ログインし直しは要らない |

`api` の再起動で回答が途切れることは、ログイン済みの利用者には**新しい制約**になる(v0.2 までは guest だけ)。セッションは OpenSearch にあるので消えない。

## 6. Auth API への追記

### 6.5 内部 API(`/internal/auth/v1`。新設。D41〜D43・D45)

v0.2 13.1 の AU-09 `POST /guest-credential` は廃止する(番号は再利用しない)。このサブアプリの EP は次の 2 つだけにする。guard・OpenAPI は付けず、応答は `Cache-Control: no-store`。応答の本文は、エラーのとき以外はない。

**AU-10 `GET /chat-credential`**: nginx の `auth_request` 用。

| 要求 | 応答 |
| --- | --- |
| 有効なセッションの Cookie がある(Bearer を併せて送っても同じ。要変更の利用者も含む) | 204 + `X-Loreley-Chat-Authorization: Bearer <43 文字>` |
| 資格情報が「なし」(v0.2 5.3。`Basic` などは無視)で、guest が有効 | 同上(guest の代理トークン) |
| guest が無効、Cookie が「不正」、Cookie なしで Bearer がある | 204(**ヘッダーなし**) |
| セットアップ未完了、保存先の失敗 | 503 |
| 未知のクエリ | 400 `invalid_request` |

- 認証できないときに 401 を返さないのは、`chat` の検査の順(Host・Origin → 認証)と、`chat` の JSON のエラーを保つため。ヘッダーがなければ `chat` が 401 を返す。
- 要変更の利用者にも発行するのは、`chat` が 403 `password_change_required` を返せるようにするため(AU-11)。

**AU-11 `GET /delegated-credential`**: `chat` 用。Bearer の代理トークンが使えるかを答える。

| 要求 | 応答 |
| --- | --- |
| 有効な代理トークン | 204 |
| なし・形違い・期限切れ・未発行・元が無効、セッショントークン、API トークン | 401 `unauthenticated` |
| 元の利用者が要変更 | 403 `password_change_required` |
| セットアップ未完了、保存先の失敗 | 503 |
| 未知のクエリ | 400 `invalid_request` |

どちらにも認証は足さない。`frontend` の中からは誰でも呼べるが、AU-10 で得られるのは、送った Cookie の持ち主か guest の検索の権限だけで、AU-11 で分かるのは、送ったトークンが有効かだけである。どちらも、同じ資格情報で Search API を呼べば得られる範囲を超えない。

## 9. 設定・公開範囲・迂回経路への追記

### 9.2 ホストへの公開

変えない。ホストに出すのは `web` と `mcp` だけ。

### 9.3 迂回経路(v0.1 の「compose の内部ネットワーク」の行の置き換え)

v0.1 9.3 の「compose の内部ネットワークは信頼境界の内側」は、次に改める。**`backend` の中だけを信頼境界の内側とし、`frontend` のコンテナは侵害されうるものとして扱う**。

| 経路 | 状態 |
| --- | --- |
| `chat`・`mcp`・`web` → OpenSearch・Indexer・Crawler | 同じネットワークにいないので、名前でも IP でも届かない(9.6) |
| `chat`・`mcp` → Admin・Auth API | `api:8080` には接続できるが、`chat`・`mcp` を通る代理トークンと API トークンは 401(5.4)。**通常の経路では**、セッションは `chat`・`mcp` を通らない。例外は次の行 |
| ブラウザ → 公開している `mcp`(8003)に直接 | Cookie はポートを区別しないので、`web` と同じホスト名で `mcp` を開くと、**セッションの Cookie が `mcp` に届きうる**。`mcp` は Cookie を使わないが、侵害されていれば読める。公開構成は 9.4 の条件で防ぎ、ローカル構成では残るリスクとする(9.8) |
| `chat` の応答 → ブラウザ | 同じオリジンで返るので、Cookie の上書き・スクリプトの実行・内部転送に使われないよう、nginx で制限する(10.3) |
| ブラウザ → `/internal/` | nginx は中継しない。サブリクエスト用の location は `internal` で、外からは 404(10.3) |
| `backend` の中 | 認証なしのまま。`opensearch` に届くのは `indexer`・`crawler`・`api` と、起動時の `opensearch-init` だけ |
| Crawler の Web Connector → 両方のネットワーク | 拒否範囲に両方のサブネットを入れて防ぐ(9.6) |

### 9.4 外部公開の条件(v0.1 の条件 3 の置き換え。D50)

`mcp` の公開方式(127.0.0.1:8003 に直接 publish)は変えない。外部から MCP を使うときは、次のどちらかにする。README に書く。

| 構成 | 条件 |
| --- | --- |
| **MCP を別のホスト名で公開する(推奨)**。例: 画面は `loreley.example.com`、MCP は `loreley-mcp.example.com` | 公開構成の Cookie は `__Host-` 付きで、発行したホスト名にしか送られない(v0.1 5.2)ので、`mcp` には届かない |
| 画面と同じホスト名の `/mcp` で公開する | プロキシの `/mcp` で、要求の `Cookie` を落とし、応答の `Set-Cookie` を隠し、エラーを含むすべての応答に `Content-Security-Policy: sandbox` を付ける(nginx は `add_header … always`)。10.3 で `chat` に対して隠すほかの応答ヘッダーも隠し、nginx なら `X-Accel-Redirect` を無視する。前の 3 つのどれかを欠くと、侵害された `mcp` が、セッションを読む、Cookie を上書きする、画面と同じオリジンでスクリプトを動かす、のいずれかができる |

どちらでも、`127.0.0.1:8003` に中継し、`MCP_ALLOWED_HOSTS` に公開するホスト名と `mcp:8003` を設定する(v0.1 のまま)。

### 9.6 ネットワークの分離(新設。D39・D40・D49)

| ネットワーク | サービス | サブネット(環境変数) | 既定 | 結合テスト |
| --- | --- | --- | --- | --- |
| `backend` | `opensearch`・`opensearch-init`・`indexer`・`crawler`・`api` | `LORELEY_COMPOSE_SUBNET` | 10.231.47.0/24 | 10.231.48.0/24 |
| `frontend` | `web`・`api`・`chat`・`mcp` | `LORELEY_COMPOSE_FRONTEND_SUBNET`(新設) | 10.231.49.0/24 | 10.231.50.0/24 |

- 全サービスに `networks` を明示し、`default` は使わない。書き忘れたサービスは、どちらのネットワークにも入らない。所属は静的テストで完全一致を確かめる(14.3)。
- どちらも `enable_ipv6: false`。`internal: true` は付けない。`chat`・`indexer` は外部の LLM に、`crawler` は社内サイトに接続するため。
- `LORELEY_CRAWLER_WEB_DENIED_NETWORKS` には、両方のサブネットをカンマ区切りで渡す。
- Crawler の起動時の自己検査(`REQUIRE_SELF_IN_DENIED_NETWORKS`)が確かめるのは、Crawler 自身がいる `backend` の範囲だけである。`frontend` の範囲のずれは検知しない。ただし Crawler は `frontend` にいないので、ずれても直接は届かない(導出)。
- **`chat` と `mcp` の権限の制限**(D49): compose で `cap_drop: [NET_RAW]` と `security_opt: ["no-new-privileges:true"]` を付ける。生のパケットを送れなくし、`frontend` の中で ARP を偽ってほかのコンテナの通信に割り込むことを防ぐ。どちらも非 root で動く(事実。`apps/chat/Dockerfile`・`apps/mcp/Dockerfile` の `USER`)ので、`no-new-privileges` は、実行ファイルを通じて権限を取り戻すことを防ぐために付ける。
- **既存環境の更新**: 古い版の `default` が同じサブネットを使っているので、古い版のまま `docker compose down` してから取り込む(`-v` は付けない)。`up` だけでは範囲が重なり、`backend` を作れずに失敗する(最小の compose で確認。Loreley 全体の更新は未確認。手順は `deploy/compose/README.md`)。
- テスト用の `compose.test.yaml`: `llm-stub` は `frontend`、Crawler の結合テストの `crawler` は `backend` と `web-site`。

採らなかった案:

| 案 | 理由 |
| --- | --- |
| `chat`・`mcp`・`web` を 1 つずつのネットワークに分ける | 互いに呼び合う(`web` → `chat` → `mcp`)ので、分けても届く先はほとんど減らない |
| `internal: true` で外への通信も止める | LLM と巡回先に届かなくなる。外への通信の制限は要件にない |
| 上の 2 つ以外のコンテナの権限の制限(全サービスの `cap_drop: [ALL]`、読み取り専用のファイルシステムなど) | 要件外(D48) |

### 9.7 OpenSearch の Security Plugin(新設。D46)

**有効にしない**(要否の検討は確定(#171) の「やること」)。分離の後に OpenSearch に届くのは、読み書きが必要な 3 つのサービス(と初期化用の `opensearch-init`)だけである。認証を足しても、これらは資格情報を持つので、侵害されたときの影響は索引ごとに権限を分けない限り変わらない。証明書・資格情報の配布と更新、起動とテストの手順が増えるのに見合わない。

次のどれかに当たるときに再検討する。

- OpenSearch を別のホスト、またはマネージドサービスに移す
- OpenSearch を複数ノードにする
- `backend` に、利用者の要求を直接受けるサービスを足す
- 索引ごとに書き込みの権限を分ける必要が出る(例: `crawler`・`indexer` に利用者とセッションの索引を触らせない)
- 社内規程が、保存先の認証を求める

### 9.8 残るリスク(新設)

v0.1 13.1 の「受け入れるリスク」は、次に置き換える。

| 侵害・条件 | 影響 |
| --- | --- |
| `web` | Cookie とパスワードが通るので、侵害の間に使った利用者の権限(管理者を含む)を得られる |
| `api` | 全体(OpenSearch の読み書き、全 API) |
| `crawler`・`indexer` | OpenSearch の全索引(利用者・セッションを含む)を読み書きできる。どちらも巡回した文書を解析するので、外部の入力に触れる。ホストには公開していない |
| `chat`・`mcp` | 通った代理トークンで、その利用者の閲覧範囲を検索できる(発行から最長 60 分、または元の失効まで)。質問・回答の閲覧と改ざん。`mcp` では外部クライアントの API トークンも読まれる(期限か削除まで)。`api` の全 EP に接続できるので、ログインの試行もできる(v0.1 5.6 の制限の中)。外部への送信は止めない |
| `mcp` の侵害 + ローカル構成のブラウザ | 画面と `mcp` が同じ `127.0.0.1`(ポート違い)なので、ログイン中のブラウザで `mcp` の URL を開くと、セッションの Cookie が `mcp` に届く。侵害された `mcp` は、その利用者の権限(管理者なら管理操作を含む)を期限かログアウトまで得られ、応答で Cookie を上書きすることもできる。侵害された `chat` が、回答にその URL を載せて開かせることもありうる(導出)。README に、`mcp` の URL をブラウザで開かないよう書く。公開構成は 9.4 で防ぐ |
| `frontend` の中の中間者攻撃 | コンテナ間は平文の HTTP で、相手の認証もない。侵害されたコンテナが ARP を偽って `web` と `api` の間に割り込むと、Cookie とパスワードを読み、書き換えられる。`chat`・`mcp` は `NET_RAW` を外して防ぐ(9.6)。**防ぐのは、この 2 つのコンテナの中から生のパケットを送る方法だけ**である。カーネルやコンテナの実行環境の脆弱性で権限を得た場合と、`web`・`api` からの攻撃(どちらも侵害された時点で同じ情報が通る)は対象外 |
| Docker Desktop の `host.docker.internal` | ホストに publish したポートには、`frontend` のコンテナからも届く。本番用の compose は OpenSearch・Indexer を publish しないが、結合テストの構成はするので、分離の確認はコンテナの名前と IP に限る |
| Docker のファイアウォール | ネットワーク間の遮断は、Docker が作るホストのファイアウォール規則に依存する。規則を無効にした環境では成り立たない(導出) |
| `api` の再起動 | 回答中の Tool の呼び出しが失敗する(5.7) |
| 30 分を超える回答 | 途中で代理トークンの期限が切れ、Tool が失敗しうる(13.1) |

社内公開の前の対応(Issue #171)は、9.6 と 13 章がそろって満たされる。どちらか一方だけでは、`chat` の侵害から管理操作または OpenSearch に届くため、1 つの PR にする(D47)。

## 10. nginx への追記

### 10.3 `/api/chat/`(新設。D41)

`location = /internal/auth/chat`(`internal`。ほかの `/internal/auth/*` と同じ書き方)を足し、AU-10 を呼ぶ。`/api/chat/` には次を足す。既存の設定(`proxy_buffering off`、時間切れなど)は変えない。

| 設定 | 目的 |
| --- | --- |
| `auth_request /internal/auth/chat;` と `auth_request_set $chat_authorization $upstream_http_x_loreley_chat_authorization;` | 代理トークンを受け取る |
| `proxy_set_header Authorization $chat_authorization;` | 代理トークンを渡す。空なら送られず、クライアントの値も消える |
| `proxy_set_header Cookie "";` | セッションを `chat` に渡さない |
| `proxy_ignore_headers X-Accel-Redirect;` | `chat` の応答で、nginx の内部の location を開かせない |
| `proxy_hide_header` を `Set-Cookie`・`Clear-Site-Data`・`Location`・`Refresh` のそれぞれに | `chat` の応答で、Cookie の上書きと消去(利用者がログアウトさせられる)、別サイトへの移動をさせない |
| `proxy_hide_header` を `NEL`・`Report-To`・`Reporting-Endpoints`・`Strict-Transport-Security` のそれぞれに | パスではなくオリジン・ホストの単位で効く設定(要求の報告先、HTTPS の強制)を `chat` にさせない |
| `add_header Content-Security-Policy "default-src 'none'; frame-ancestors 'none'; sandbox" always;` | `chat` が HTML を返しても、同じオリジンのページとして動かさない |
| `add_header X-Content-Type-Options "nosniff" always;` | 応答を別の種類として解釈させない |
| `error_page 500 = @chat_unavailable;` | `auth_request` の失敗(AU-10 の 503・400、`api` の停止)を 503 の JSON にする |

- `@chat_unavailable` は、`apps/chat` の `contract.py` の `unavailable` と同じ本文の 503 を返す。`default_type application/json;` と `add_header Cache-Control "no-store" always;` を書く(`always` がないと、503 にはヘッダーが付かない)。
- `proxy_intercept_errors` は使わない。`chat` 自身の 500 を置き換えないため。
- 代理トークンはサブリクエストの応答ヘッダーなので、ブラウザには返らない(導出)。

**検査の順の変化**: AU-10 が 503 のときは、`chat` の Host・Origin の検査より先に nginx が 503 を返す。`api` が止まっている間は、許可外の Origin の要求も 403 ではなく 503 になる。止まっている間に回答は作られないので、安全性は変わらない(導出)。

v0.2 10 章の「nginx が `api` に中継する要求は `/api/` の下だけ」は、「ブラウザの要求を中継するのは `/api/` の下だけ。サブリクエストだけが `/internal/auth/v1/chat-credential` を呼ぶ」に改める。

## 13. Chat と MCP への伝播

### 13.1 代理トークン(v0.1 13.1 の D18、v0.2 13.1 の D29 の置き換え。D41〜D43)

guest かどうかによらず、Chat の質問で `chat` と `mcp` を通る資格情報は、代理トークンだけにする。

| 項目 | 内容 |
| --- | --- |
| 発行 | AU-10 だけ。Chat の経路でブラウザの Cookie を見るのは、`web` と `api` だけになる |
| 形 | `secrets.token_urlsafe(32)`(43 文字)。`mcp` の形の検査をそのまま通る |
| 結び付け | セッションの文書 ID、または guest |
| 保存先 | `api` のメモリだけ。照合には値の SHA-256 を使う。同じ値を返すため、最新の生の値も元ごとに持つ。生の値はログに出さない |
| 期限 | 発行から 60 分。残りが 30 分以上なら、同じ元には**同じ値**を返す。30 分を切ったら新しい値を作る。古い値も期限までは有効 |
| 掃除 | 期限切れは、新しい値を作るときに捨てる。発行・照合・掃除は 1 つのロックで守る |
| 使える先 | Search API の Bearer と AU-11 だけ |

- 同じ値を返すのは、`mcp` の回数制限がトークンごとだから。質問のたびに変えると、制限が効かなくなる。
- 回答の開始時の残りは 30 分以上あるので、30 分までの回答は期限切れにならない(導出)。
- 新しい発行は、v0.2 14.1 と同じく INFO で 1 行出す(値は出さない)。

採らなかった案:

| 案 | 理由 |
| --- | --- |
| `chat` が Cookie を `api` に渡して交換する | `chat` がセッションを見るので、侵害されたときの影響が変わらない |
| 保存先を `loreley-sessions` にする | `api` は単一プロセスなので共有する相手がいない。利点は再起動をまたげることだけ(v0.2 13.1 と同じ判断) |
| 権限を含む署名付きトークン | 失効と権限の変更が期限まで効かない |

### 13.2 `mcp`

アプリの動作・設定と公開方式は変えない(compose の権限の制限は 9.6、外部公開の条件は 9.4)。Bearer の有無と形だけを確かめ、値をそのまま Search API に送る。

- トークンごとの回数制限は、これまで 1 つのセッションに 1 つの枠だった。代理トークンも、同じセッションの間は同じ値なので枠は 1 つのまま。値の切り替わりの間だけ、2 つになりうる(導出)。
- guest は、v0.2 13.2 のまま全体で 1 つの枠を共有する。
- ログイン済みの利用者のセッショントークンを Bearer にして外部から `mcp` を使うことは、Search API が 401 にするのでできなくなる(5.3)。外部のクライアントは API トークンを使う(変更なし)。

### 13.3 `chat`(v0.1・v0.2 の認証の段の置き換え。D45)

検査の順(Host・Origin → 認証 → 有効か → 要求の形 → 送り先)と、`source_ids` の範囲の強制は変えない。認証の段だけを次にする。CEP-01・CEP-02 とも同じ。

| `Authorization` | 動作 |
| --- | --- |
| `Bearer` でない、ない、形(`[A-Za-z0-9_-]{43}`)が違う | 401 `unauthenticated`。`api` を呼ばない |
| 形が合う | AU-11 を呼ぶ。204 → 続ける(CEP-01 は同じ値を `mcp` に渡す)。401 → 401 `unauthenticated`。403 → 403 `password_change_required`。それ以外と通信の失敗 → 503 `unavailable` |

- Cookie の処理、`me` の呼び出し、guest の判定、AU-09 の呼び出しはなくす。`PUBLIC_ORIGIN` は Host・Origin の検査にだけ使う。
- AU-11 で確かめるのは、LLM を使う前に断るため。`frontend` から直接呼ばれても、使える代理トークンがなければ LLM の料金は発生しない。
- 時間切れ・再試行・リダイレクト・プロキシの扱いは、`me` を呼んでいたとき(v0.1 13.3)と同じ。

## 14. 構成とテスト

### 14.1 変更する場所

| 場所 | 変更 |
| --- | --- |
| `apps/api` の `identity` | `guest_credentials.py` を `delegated_credentials.py` に置き換える(`issue(session_id \| None)`、`find(token) -> Delegation \| None`)。`Authenticator` から、文書 ID で検証する部分を切り出す |
| `apps/api` の `auth` | AU-10・AU-11、Search API の guard(5.3) |
| `apps/chat` | 認証の段(13.3) |
| `apps/mcp` | 動作は変えない。`bearer.py` の「セッション(`chat` が渡す)」のコメントだけを直す |
| `apps/web` | `nginx/default.conf`(10.3)。画面は変えない |
| `deploy/compose`、`tests/integration/*/compose.test.yaml`、`scripts/lib/it-common.sh` | 9.6 |

`apps/web` の開発サーバーの `/api/chat` は、既定で compose の `web` に転送する(事実。`apps/web/README.md`)ので影響はない。`chat` に直接向けると、代理トークンが付かないので 401 になる。

### 14.3 足すテスト

| 観点 | 種類 | 確かめること |
| --- | --- | --- |
| 分離 | 静的(`.github/scripts/test_compose.py`) | 全サービスの所属が 9.6 の表と完全に一致する。トップレベルの `networks` は 2 つ。Crawler の拒否範囲が両方のサブネットと一致する。`chat`・`mcp` に `cap_drop: [NET_RAW]` と `no-new-privileges:true` がある |
| 分離 | 結合(`chat`) | `chat`・`mcp`・`web` から `opensearch` へ、名前では解決に失敗し、IP では時間切れか到達不能になる(「接続拒否」は届いているので不合格)。対照として、同じコンテナから `api` へ、`api` から `opensearch` の同じ IP へはつながる |
| 分離 | 結合(`api`) | `web` から `indexer`・`crawler` に届かない |
| 内部 API | 単体 | 6.5 の 2 つの表の全行。内部のルートは 2 つだけ |
| 代理トークン | 単体 | 期限、同じ値を返す期間、同時の発行、掃除、ログに値が出ない。5.7 の全行が次の呼び出しから効く |
| 使える先 | 単体 | 管理者の代理トークンが、Admin API と、Auth API の認証が要る EP で、Bearer でも Cookie でも 401。代理トークンを Cookie にして AU-10 を呼んでも発行されない。セッションの Bearer は Search API で 401 |
| nginx | 結合(`chat`) | `chat` を偽物に差し替え、Cookie とクライアントの `Authorization` が届かないこと、`Set-Cookie`・`Clear-Site-Data`・`Location`・`Refresh`・`NEL`・`Report-To`・`Reporting-Endpoints`・`Strict-Transport-Security` がブラウザに届かず、`X-Accel-Redirect` が効かないこと、CSP と `nosniff` が付くこと、届いた代理トークンで Admin API が 401 になること |
| nginx | 結合(`chat`) | POST の本文があっても `auth_request` が働くこと(これまでは GET の View だけで使っていた)、`api` の停止で 503 の JSON になり、`Content-Type: application/json` と `Cache-Control: no-store` が付くこと、逐次配信が続くこと |
| 発行口 | 結合(`api`) | v0.2 14.3 の「発行口」のパスを、AU-10・AU-11 に置き換えて、外から届かないこと |
| 回答中の失効 | 結合(`chat`) | ログアウト・無効化・閲覧範囲の変更が、次の Tool の呼び出しから効く |

既存のテストで変わるもの: AU-09 と「セッションの Bearer が Search API で使える」ことを確かめているもの(`tests/integration/api` の `test_75_auth.py`・`test_77_guest.py`、`tests/integration/chat` の `support.py`・`test_20_failures.py`・`test_45_guest.py`、`apps/api/tests` の guard・guest・ルート一覧)。

## 15. 既存設計との差分

既存の版は書き換えず、次にその文書を改訂するときに追従する(v0.1 と同じ方針)。

| 文書 | 既存の記述 | 本書での扱い |
| --- | --- | --- |
| auth-design v0.1 5.2・5.3 | セッションは Search API の Bearer でも使える | 使えない(5.3) |
| 同 9.3 | compose の内部ネットワークは信頼境界の内側 | `backend` だけが内側(9.3) |
| 同 9.4 の条件 3 | 外部の MCP は、プロキシの `/mcp` で中継する | 別のホスト名を推奨し、同じホスト名なら Cookie などをプロキシで制限する(9.4)。同じホスト名を例にしている `deploy/compose/README.md` も直す |
| 同 13.1(D18)・13.3 | セッションをそのまま `mcp` に渡す。`chat` は `me` で確かめる | 代理トークン。`chat` は AU-11 で確かめる(13 章) |
| auth-design v0.2 10・13.1(D29)・13.3 | AU-09 で guest の代理資格情報を発行。nginx の設定は変えない | AU-10 に統合。nginx が受け取る |
| chat-api v0.1 3.1・v0.2 | 開始前の失敗は `chat` が返す | `auth_request` の失敗の 503 は nginx が返す。形は同じで、`code` は `unavailable`(10.3)。CEP-01・02 の契約のほかの部分は変えない |
| chat-api-architecture v0.1 6.3 | `/api/chat/` の `proxy_set_header` は `/api/` と同じ | `Authorization`・`Cookie` を書き換え、応答のヘッダーを制限する(10.3) |
| 同 6.2・7.2 | 1 つの内部ネットワーク。Admin API に届かない構成 | `frontend` に置く。Admin API には接続できるが、使える資格情報を持たない(9.3) |
| chat-api-module-structure v0.1 2 章 | 認証のモジュールの記載なし | `auth.py` は AU-11 の呼び出しだけ(13.3) |
| mcp-server-architecture v0.3 1.3 | コンテナ間のネットワークの分離は要検討 | 9.6 で解決 |
| 同 5.2 の「残るリスク」 | `mcp` が乗っ取られると、内部ネットワークの全サービスに届く | `frontend` の中だけ(9.8) |
| 同 7.3 | `mcp` も固定サブネットの中なので、Crawler から守られる | `frontend` のサブネットも拒否範囲に入れて保つ(9.6) |
| search-api v0.2〜v0.4 | 認証は auth-design が正本(v0.1 15 章) | Bearer の種類を改める(5.3)。パラメータと応答は変えない |
| connector-web v0.5 4.3 | compose のネットワークは 1 つ。拒否範囲はその 1 つ | 2 つにする。自己検査の範囲は `backend` だけ(9.6) |
| `CLAUDE_PROJECT.md`、ルート・`deploy/compose`・`apps/api`・`apps/chat`・`apps/web`・`tests/integration/*` の README、`.env.example` | 1 つのネットワーク、AU-09、資格情報の経路 | 実装フェーズで直す |

## 16. 本書の判断一覧

D18・D29 は D41〜D43 に置き換える。ほかの D2〜D17・D19〜D28・D30〜D38 は変えない。「出典」は、`0001` のプランの番号か、`0003`(設計レビューへの対応)。**すべてプランで決定(ユーザーの個別確認なし)**。

| ID | 判断 | 出典 | 理由 |
| --- | --- | --- | --- |
| D39 | ネットワークは `backend`・`frontend` の 2 つ。`default` は使わない(9.6) | P1 | 付け忘れた新しいサービスが、どちらにも入らない |
| D40 | `internal: true` は付けない(9.6) | P2 | 外部の LLM・社内サイトへの接続がある |
| D41 | 代理トークンは `web`(nginx)が `auth_request` で受け取り、Cookie と差し替えて `chat` に渡す(6.5・10.3) | P3 | `chat` で交換すると、`chat` がセッションを見る |
| D42 | 代理トークンは `api` のメモリに持ち、セッションか guest に結び付け、使うたびに元を読み直す(13.1) | P4 | 失効・権限の変更がすぐ効く |
| D43 | 期限 60 分。残り 30 分以上なら同じ値(13.1) | P5 | `mcp` の回数制限がトークンごと |
| D44 | Search API の Bearer は、API トークンと代理トークンだけ(5.3) | P6 | セッションの Bearer を使う側がなくなる。API 仕様の変更 |
| D45 | `chat` は、代理トークンを `api` に確かめてから LLM を使う(13.3) | P7 | 直接の呼び出しで料金を発生させない |
| D46 | OpenSearch の Security Plugin は有効にしない。再検討の条件を定める(9.7) | P8 | 届くのは正当なサービスだけ。証明書・資格情報の運用に見合わない |
| D47 | 1 つの PR にまとめる(9.8) | P9 | 脅威は、分離と代理トークンの両方がそろって塞がる |
| D48 | D49 を除き、コンテナの権限の制限は入れない(9.6) | P10 | 要件外 |
| D49 | `chat`・`mcp` に `cap_drop: [NET_RAW]` と `no-new-privileges:true` を付ける(9.6) | `0003` | 分離しても、同じ `frontend` の `web` と `api` の通信に割り込まれると、管理者のセッションを読まれる |
| D50 | 外部の MCP は別のホスト名での公開を推奨し、同じホスト名ならプロキシで Cookie などを制限する。`mcp` の公開方式は変えない(9.4) | `0003` | Cookie はポートもパスも区別せず `mcp` に届く。公開方式の変更はアーキテクチャの変更になる |

## 17. 未決・提案への追加

v0.2 17 章の提案「全利用者への代理資格情報の適用、コンテナ間の分離」は、本書で扱う。

| 種類 | 内容 | 確認方法・扱い |
| --- | --- | --- |
| 確認済み | nginx の `auth_request` は、本文のある POST と逐次配信で期待どおり動く | `chat` の結合テスト(14.3) |
| 未決 | 既存環境の更新の手順(9.6)が Loreley 全体で通るか | ネットワークとボリュームだけの最小の compose では確認済み |
| 未決 | ネットワーク間の接続の失敗の現れ方が、CI の Linux と Docker Desktop で同じか | 分離の結合テスト。違えば、許す失敗の種類を両方に合わせる(「接続拒否」は加えない) |
| 提案 | ローカル構成でも `mcp` に Cookie が届かない公開方式にする(9.8) | 別 Issue。本書では公開方式を変えない |

## 18. 実装フェーズ

1 つの PR にまとめる(D47)。順序は、`api` → `chat` → compose・nginx・静的テスト → 結合テスト → README。詳細は、タスクの `0001`。途中の段は単独では動かない(`chat` は nginx が渡す代理トークンに依存する)。

## 19. 要件との対応

| 要件(`0000`) | 章 |
| --- | --- |
| compose のネットワークの分離 | 9.3、9.6 |
| `chat`・`mcp` への検索専用の代理トークンの検討 | 5.3、6.5、10.3、13 |
| Security Plugin の要否の検討 | 9.7 |
| `chat`・`mcp`・`web` から OpenSearch へ接続できないことの確認 | 14.3 |
| 設計書・README の更新 | 本書、15 |
