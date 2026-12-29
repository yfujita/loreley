# 認証・認可 設計書 v0.1

- 版: v0.1
- 更新日: 2026-12-30(PR #170 のレビューを受けて、再登録と閲覧権限の方式を 3.3 に改めた)
- 前版: なし(新規)
- 状態: 実装済み(17 章の「未決」のうち、nginx の 302・503 と `action.auto_create_index` は結合テストで確認した)。タスク `20261229_add_auth_foundation`(GitHub Issue #166)
- 位置づけ: 認証・認可の契約(API・保存形式・設定・nginx・画面の機能)と処理方式の正本。既存の設計書と食い違うところは、15 章の表のとおり本書を正とする
- 要点: 全 View・全 API でログインを必須にする。ブラウザは Cookie + Session、MCP クライアントは利用者ごとの API トークン。閲覧権限は利用者に直接付け、Search API が毎回サーバー側でフィルターする

## 0. 凡例と用語

| 区分 | 意味 |
| --- | --- |
| 確定 | Issue #166 から作った要件定義(同タスクの `0000`)にある事項 |
| 採用(Dn) | 本書で決めた判断。ユーザーの包括指示(承認不要)により採用したもので、個別の内容はユーザーが確認していない。一覧は 16 章 |
| 事実 | コード・設定で確かめたこと。出典を付ける |
| 導出 | 確定・事実からの導出。実機では未確認 |
| 未決 | 実装時に確かめること。17 章 |

区分を書いていない記述は「採用」。

| 用語 | 意味 |
| --- | --- |
| 資格情報 | セッションまたは API トークン。どちらも `loreley-sessions` に 1 文書ずつ置く |
| 閲覧範囲 | 利用者が検索・取得できるデータソース。`all`(全部)か `selected`(列挙) |
| 要変更 | `password_change_required=true` の状態。パスワード変更とログアウト以外はできない |
| ローカル構成 / 公開構成 | `PUBLIC_ORIGIN` が空 / 設定済みの構成(9.1) |

## 1. 範囲

- 対象: ログイン、セッション、API トークン、ユーザー管理、ロール、データソース単位の閲覧権限、nginx の View 制御、Chat・MCP への伝播、公開範囲の見直し。
- 作らないもの: 匿名利用の設定(D1)、グループ(D3)、外部 IdP、パスワードの自己リセット(メール)、ユーザーの物理削除、監査ログの画面。

## 2. 全体構成

```
ブラウザ ─(Cookie)─ web(nginx)
   │  /account/            静的配信(認証なし)
   │  /search/ /chat/ /admin/  auth_request → api /api/auth/v1/verify
   │  /api/{auth,admin,search}/ → api(api が自分で認証・認可)
   └  /api/chat/ → chat ─(Cookie)→ api /api/auth/v1/me   … LLM を使う前の確認
                     └─(Bearer)→ mcp ─(同じ Bearer)→ api /api/search/v1
MCP クライアント ─(Bearer: API トークン)→ mcp(127.0.0.1:8003)
api ── OpenSearch: loreley-users, loreley-sessions, loreley-sources …
```

| 層 | 責務 |
| --- | --- |
| `api` の入口(guard) | **認証・認可の唯一の判定者**。サブアプリ単位で、資格情報・ロール・要変更・Origin を検査する |
| Search API | 閲覧範囲によるフィルターの唯一の実施者(確定。Search API への集約) |
| `web`(nginx) | View の HTML と Admin のアセットの配信可否。判定は `api` に問い合わせる。API の認可は代行しない |
| `chat` | LLM を使う前に `me` で確認し、同じ資格情報を `mcp` に渡す。権限の判定はしない |
| `mcp` | Bearer の有無だけを確かめ、Search API に渡す。権限の判定はしない |

## 3. 認可モデル

### 3.1 ロール(D2)

| 値 | できること |
| --- | --- |
| `admin` | Admin View・Admin API(OpenSearch への GET・HEAD の中継を含む)。Search・Chat・MCP は閲覧範囲に従う |
| `user` | Search View・Chat View・MCP。閲覧範囲に従う |

- **ロールは閲覧範囲を広げない**(確定。ロールと閲覧権限の分離)。ADMIN の通常検索も、本人の閲覧範囲に従う(D4)。初期管理者は `all` で作るので、既存環境の検索結果は変わらない。
- 管理目的の参照(Admin API の文書一覧・OpenSearch の中継)は閲覧範囲に従わない(確定)。

### 3.2 閲覧範囲(D3)

利用者の文書に、`source_access_mode` と `source_grants`(`source_id` と、付与した時点の `registration_id` の組。3.3)を持つ。

| `mode` | 意味 |
| --- | --- |
| `all` | 全データソース。あとから登録されたものも含む |
| `selected` | `source_grants` のうち有効なもの(3.3)だけ。空なら何も見えない |

- 新規ユーザーの既定は `selected` + 空(確定。権限なしを全件許可にしない)。どの利用者にも付いていないデータソースは、`all` の利用者だけに見える。
- **保存先を利用者側にする理由**: 認証で利用者の文書を必ずリアルタイム GET するので、追加の読み取りなしに、refresh を待たず最新の権限で判定できる。Issue の第一候補(`loreley-sources` への追加)は採らない。(a) 利用者から見える一覧を得るには検索が要り、refresh 待ちに依存する。(b) `loreley-sources` に書くのは Crawler だけで、更新は全置換である(事実。`apps/crawler/src/loreley_crawler/sources/records.py` の `build_body`)ため、権限が設定更新で消える。
- **グループを作らない理由**: 「全員に見せる」は `all`、「一部だけ」は列挙で表せ、完了条件の「異なる閲覧権限を持つユーザー間の出し分け」を満たす。人数が増えて列挙が負担になったら、利用者に `group_ids` を足し、閲覧範囲を求める 1 か所(5.3 の手順 6)で和集合を取れば拡張できる。

### 3.3 データソースの削除と再登録(D21)

同じ `source_id` を削除して登録し直しても、削除前の権限は効かない。権限を `source_id` だけでなく、データソースの 1 回の登録を表す値にも結び付ける。

| 項目 | 内容 |
| --- | --- |
| `registration_id` | `loreley-sources` の文書に持つ乱数(16 バイトの 16 進)。**Crawler が新規に登録するたびに作る**。同じ内容の再送(200)・更新・`deleting` への変更では変えない |
| 導入前のデータソース | `registration_id` を持たない。固定の空値として扱う。更新しても足さない。削除して登録し直すと必ず非空になるので、空値に付けた権限は引き継がれない |
| 権限の保存 | 利用者の文書の `source_grants`。`{source_id, registration_id}` の列挙 |
| 有効な権限 | データソースが存在し、現在の `registration_id` が付与時の値と一致するもの。読めない値(文字列でない)はどれにも一致しない |
| 判定 | 要求のたびに `loreley-sources` を ID で読む(`mget`。refresh を待たない)。1 件でも読めなければ 503 `unavailable`(許可にしない) |
| 使う場所 | Search API の全経路(12 章)と、EP-16〜20 の応答と `version`(7.2) |

- データソースの登録(EP-03)は、利用者の文書に触らない。効かなくなった組は利用者の文書に残るが、害はなく、その利用者を次に EP-19 で保存すると消える。
- 採らなかった案: 登録の前に、利用者の閲覧範囲からその ID を取り除く。状態の確認・除去・登録が不可分でないため、(a) 登録済みと読んだ後に削除が完了すると、権限が残ったまま同じ ID が新規に登録される。(b) 削除中に管理者が付け直した権限が、再登録の後も残る。

**編集画面を開いた後の登録し直し**: 保存(EP-19)は、保存時点の `registration_id` に結び付ける(クライアントからは受けない)。そのままだと、画面を開いた後に登録し直されたデータソースに権限が付くので、`version` に応答時点の有効な権限の要約を含め、EP-19 で現在の値から計算し直して、違えば 409 `version_conflict` にする(7.2)。EP-19 は、結び付ける値を読んだ後に照合するので、2 つの読み取りの間の登録し直しも拒否する。

**残る制約**: 上の照合が捉えるのは、画面を開いた時点で利用者が持っていた権限の変化だけである。**画面で新しく選び足した ID** が、データソースの一覧(EP-01)を読んだ後に登録し直されていた場合は防げず、権限は新しいデータソースに付く。同じ ID を別の内容に使い回すときは、登録し直した後で利用者の閲覧範囲を確かめる。

## 4. 保存形式(OpenSearch)

`infra/opensearch/schema/users.json`・`sessions.json` を足し、`init-indices.sh` が `create_index_if_absent` で作る(D5)。シャード・レプリカは既存と同じ(1・0)、`dynamic: strict`。既存環境でも、次の `docker compose up` の `opensearch-init` で作られる。書くのは `api` だけ。

### 4.1 `loreley-users`(`_id` = ユーザー名)

| 項目 | 型 | 内容 |
| --- | --- | --- |
| `username` | keyword | `_id` と同じ。変更できない |
| `password_hash` | keyword(`index: false`, `doc_values: false`) | Argon2id の PHC 文字列(ソルトとパラメーターを含む) |
| `role` | keyword | `admin` / `user` |
| `enabled` | boolean | 無効なら、ログインも既存の資格情報も使えない |
| `password_change_required` | boolean | 要変更 |
| `source_access_mode` | keyword | `all` / `selected` |
| `source_grants` | `source_id`(keyword)と `registration_id`(keyword)の組の配列 | `selected` のときの権限(3.3)。`all` なら空配列 |
| `auth_version` | keyword | 乱数 16 バイトの 16 進。変えると、その利用者の全資格情報が無効になる |
| `created_at` / `updated_at` | date | UTC。形式は既存の `common/timestamps.py` に従う |

- 一意性は、`_id` と `op_type=create` で保証する(確定)。
- ユーザー名は `[a-z0-9][a-z0-9._-]{0,63}`。大文字は受けない(表記ゆれで別人を作らないため)。`new` は予約し、登録できない(登録画面のパス `/admin/users/new` と重なるため)。
- **形を確かめていないユーザー名を `_doc/{id}` に渡さない**(`..` などでパスが変わるのを防ぐ)。`identity` に、形を確かめてから作る `Username` 型を 1 つ置き、`auth_store` の利用者の読み書きはこの型だけを受ける。`auth_store` 側でも ID を URL 符号化する。セッションの ID は 16 進 64 文字だけを受ける。
- 物理削除は提供しない(無効化で足りる)。`admin` の文書の存在を、初期セットアップ済みの判定に使う(8 章)。

### 4.2 `loreley-sessions`(`_id` = 生のトークンの SHA-256。16 進 64 文字)

| 項目 | 型 | 内容 |
| --- | --- | --- |
| `kind` | keyword | `session`(ブラウザ)/ `api_token`(MCP クライアント) |
| `username` | keyword | 持ち主 |
| `auth_version` | keyword | 発行時の利用者の値。現在の値と違えば無効 |
| `created_at` / `expires_at` | date | |
| `token_id` | keyword | `api_token` だけ。UUID。画面と削除の API が使う(ハッシュを応答に出さないため) |
| `name` | keyword | `api_token` だけ。利用者が付けた名前 |

2 種類を 1 つの索引に置き、照合・期限・失効・掃除の処理を共通にする(D6)。

### 4.3 読み書きの規則

| 操作 | 規則 |
| --- | --- |
| 認証・権限の判定 | `GET {index}/_doc/{id}`(リアルタイム)だけ。検索を使わない(確定) |
| 利用者の作成 | `op_type=create`。409 は `username_taken` |
| 利用者の更新 | 読んだ `_seq_no`・`_primary_term` を条件にする。書き込み後は `refresh=true`(一覧にすぐ出すため) |
| 資格情報の作成・削除 | `op_type=create` / ID 指定の削除。`api_token` は `refresh=true`、`session` は refresh しない |
| 一覧(利用者・トークン) | 検索でよい。利用者は 10,000 件で打ち切らず、超えたら 503(既存の `MAX_SOURCES` と同じ扱い) |
| 期限切れの掃除 | 10 分ごとに `_delete_by_query`(`expires_at` が現在以前。`conflicts=proceed`)。失敗は WARNING を出し次回に任せる |
| 索引がない(起動時) | 両方の索引の存在を確かめるまで、何も書かない(8.1 の手順 1) |
| 索引がない(実行中に消えた) | 自動作成させない。マッピングの合わない索引ができるため。compose の `opensearch` に `action.auto_create_index: "-{利用者の索引名},-{セッションの索引名},+*"` を設定する。書き込みは 404 になり、503 `unavailable` にする |
| GET の 404 | 応答の本文で区別する。`found: false` は文書なし(未認証)、`index_not_found_exception` は索引なし(503 `unavailable` と ERROR)。どちらとも読めなければ 503 |
| 形の異常(必須項目の欠落・型違い) | 許可しない。503 `unavailable` にして ERROR を出す |

- 自動作成を全部は禁止しない。既存の結合テスト(AIT-75)が、POST の未到達を自動作成の有無で検出しているため(事実。`tests/integration/api/test_70_opensearch_request.py`)。
- 実行中に索引が消えたときの復旧は、`docker compose up -d`(`opensearch-init` が索引を作る)と `docker compose restart api`(`admin` を作り直す)。README に書く。

接続は、既存の読み取り専用クライアントと分け、`infrastructure/auth_store` に専用のものを作る(タイムアウト 3 秒、読み取りの再試行 1 回、書き込みは再試行しない)。既存の `ReadOnlyOpenSearch` の制約(R8)は変えない。

- `infrastructure` のモジュールは互いに import できない(R6。事実。`dependency_rules.py`)。`auth_store` は `infrastructure.opensearch` を使わず、自分の設定型 `AuthStoreConfig`(URL・認証・証明書の検証・CA のパス・2 つの索引名)を持つ。値は `config.py` が詰め、CA のパスは既存の `resolve_ca_certs` の結果を `main.py` が渡す。
- 通信の例外は `auth_store` の中で固定の失敗に変え、外に漏らさない。

### 4.4 `loreley-sources` に足す項目

`registration_id`(keyword。3.3)を足す。書くのは今までどおり Crawler だけで、`api` は読むだけである。既存の索引には、`opensearch-init` が `extend_mapping` で項目を足す。

## 5. 認証

### 5.1 パスワード(D7)

| 項目 | 値 |
| --- | --- |
| 方式 | Argon2id(確定)。`argon2-cffi` の `PasswordHasher` に値を明示する |
| パラメーター | `time_cost=3`・`memory_cost=65536`(64 MiB)・`parallelism=4`・`hash_len=32`・`salt_len=16` |
| 規則 | 12〜128 文字(コードポイント数)、制御文字なし、ユーザー名と同じでない。文字種の強制はしない。入力は加工しない |
| 同時計算 | 2 件まで(`BlockingRunner` に区分 `password_hash` を足す)。メモリの使いすぎを防ぐ |
| 存在しない・無効・形の合わない利用者 | 固定のダミーのハッシュを照合し、応答時間で存在を判別しにくくする |

### 5.2 トークンと Cookie(D8)

| 項目 | セッション | API トークン |
| --- | --- | --- |
| 生成 | `secrets.token_urlsafe(32)`(43 文字) | `lrly_` + `secrets.token_urlsafe(32)` |
| 有効期限 | 発行から 12 時間の固定。延長しない | 発行時に 1〜365 日で指定。画面の初期値は 90 日 |
| 運び方 | Cookie(名前は下の表) | `Authorization: Bearer` |
| 使える先 | Auth・Admin・Search・Chat API、View | Search API(と、それを呼ぶ `mcp`)だけ |

| 構成 | Cookie の名前 | 属性 |
| --- | --- | --- |
| ローカル | `loreley_session` | `HttpOnly`・`SameSite=Lax`・`Path=/`・`Max-Age=43200` |
| 公開 | `__Host-loreley_session` | 上に `Secure` を足す |

- `Domain` は付けない。`__Host-` は、同じ親ドメインの別ホストからの Cookie の上書きを防ぐ。`Secure` が必須なので、HTTP のローカル構成では使わない。
- 名前は `PUBLIC_ORIGIN` の有無だけで決まり、`api` と `chat` が同じ規則で求める。もう一方の構成の名前は読まない。削除するときも同じ名前・属性にし、`Max-Age=0` だけを変える。nginx は `Cookie` ヘッダーをそのまま渡し、名前を設定に書かない。
- `Strict` にしない理由: 社内の文書やチャットのリンクから開いたときに Cookie が送られず、ログイン済みでもログイン画面に移るため。書き込みは 5.5 で守る。
- トークンを受け取ったら、形(`(lrly_)?[A-Za-z0-9_-]{43}`)を確かめてからハッシュにする。合わなければ未認証。
- 生のトークンは、発行の応答(と `Set-Cookie`)以外に出さない。ログにも出さない(確定)。

### 5.3 資格情報の検証手順

1. 初期セットアップが未完了なら `setup_incomplete`(8 章)。
2. トークンを得る。Search API は `Authorization: Bearer` があればそれだけを使い(Cookie に落とさない)、なければ Cookie を使う。Auth・Admin API は Cookie だけを使う。`Bearer` 以外の方式の `Authorization` は無視する。
3. `loreley-sessions` を GET。なければ未認証。期限切れも未認証(掃除を待たない。確定)。
4. Cookie で `kind=api_token`、または Admin・Auth API で `kind=session` 以外なら未認証。
5. `loreley-users` を GET。なし・`enabled=false`・`auth_version` 不一致は未認証。
6. 利用者の文書から `Principal` を作り、`scope["state"]["principal"]` に置く。ハンドラは `request.state.principal` で読む。

3・5 の読み取りが失敗したら 503。**失敗を許可に倒す経路を作らない**(確定)。結果はキャッシュしない。

`Principal` は変更できない値で、次の項目だけを持つ。`common/access.py` に置く(`common` はどのモジュールからも import できるので、`search` の依存を増やさない)。state のキー名の定数も同じ場所に置く。

| 項目 | 型 |
| --- | --- |
| `username` | 文字列 |
| `role` | 列挙 `Role`(`admin`・`user`) |
| `password_change_required` | 真偽値 |
| `source_access` | `AllSources`(項目なし)か `GrantedSources`(保存された `source_id`・`registration_id` の組)。`None` は使わない。絞り込みに使う `SelectedSources`(有効な `source_ids`)には、Search API が現在の値と照合して変える(12.1) |

トークン・そのハッシュ・`auth_version` は `Principal` に入れない。それらが要る Auth API(AU-02・04〜07)は、`Principal` とセッションの文書 ID を組にした別の型を、Auth API の中だけで使う。

### 5.4 入口の検査(guard)と結果

サブアプリ全体を包む ASGI の層にする。ルートの追加漏れ・未定義のパス・OpenAPI JSON にも自動で効く(D9)。

| 順 | 条件 | Admin API | Search API | 応答 |
| --- | --- | --- | --- | --- |
| 1 | 書き込みメソッドで Origin が不正(5.5) | 検査する | Cookie のときだけ | 403 `origin_not_allowed` |
| 2 | セットアップ未完了 | ○ | ○ | 503 `setup_incomplete`(`retryable: false`) |
| 3 | OpenSearch の失敗 | ○ | ○ | 503 `unavailable`(`retryable: true`) |
| 4 | 未認証 | ○ | ○ | 401 `unauthenticated` |
| 5 | 要変更 | ○ | ○ | 403 `password_change_required` |
| 6 | `role != admin` | ○ | — | 403 `forbidden` |

- 応答の形は既存の共通エラー(A 5.2)。401 には `WWW-Authenticate` を付けない(ブラウザの認証ダイアログを出さないため)。
- Auth API はログイン前後で条件が違うので、EP ごとに検査する(6.1)。Origin の検査だけは全 EP に掛ける。
- `Principal` のない要求が Search API のハンドラに届いたら、500 にする(guard の付け忘れを全件許可にしない)。
- 401・403・503 は全操作に共通なので、各操作の OpenAPI の `responses` には書かない(500 と同じ扱い)。

### 5.5 CSRF(D10)

`POST`・`PUT`・`PATCH`・`DELETE` は、`Origin` ヘッダーを必須にし、次を満たさなければ 403 にする。ログイン・ログアウトも対象(確定)。

| 構成 | 許可する Origin |
| --- | --- |
| ローカル | `http://{Host ヘッダー}` と等しく、ホストが `127.0.0.1`・`localhost`・`[::1]`(ポートは任意) |
| 公開 | `PUBLIC_ORIGIN` と完全一致 |

- 既存の Chat API の検査(事実。`apps/chat/src/loreley_chat/request_guard.py`)と同じ考え方。`SameSite=Lax` と重ねる。トークン方式は、同じ効果で画面と API の両方に処理が増えるので採らない。
- ローカル構成のままループバック以外の名前で公開すると、ブラウザからのログインは 403 になり、設定漏れに気づける。**ただし防御ではない**。ブラウザ以外は `Host` と `Origin` を自由に付けられるので、`PUBLIC_ORIGIN` を設定せずに公開すると、既知の初期パスワードを試される。`api` からはこの状態を検出できないため、9.4 の条件を README に明記する。
- `curl` などから Cookie で書き込むときは、`Origin` を付ける。GET は状態を変えない(`POST /opensearch/request` は POST なので対象)。

### 5.6 ログイン試行の制限(D11)

- ユーザー名ごとに、直近 15 分の連続失敗が 5 回に達したら 60 秒間拒否する(429 `too_many_attempts`、`Retry-After`)。拒否の間は照合しない。明けたら数え直す。
- **照合の前に 1 回分を予約する**。結果が出てから数えると、同時に送られた要求が全部、上限の確認を通ってしまうため。予約と確認は 1 つのロックの中で行い、待っている要求も数に入れる。

| 結果 | 予約の扱い |
| --- | --- |
| パスワード違い・利用者がない・無効 | そのまま 1 回の失敗になる |
| 成功 | そのユーザー名の数を 0 に戻す |
| 照合に至らない(503、取り消し) | 予約を返す(0 より小さくしない) |

- 60 秒は、5 回目を予約した時刻から数える。
- `PUT /password` の現在のパスワードの照合も、同じ数に入れる。存在しないユーザー名も同じく数える。
- 状態は `api` のメモリに持つ(単一プロセス。事実。`main.py`)。最大 10,000 名で、超えたら最も古いものから捨てる。再起動で消えることは許容する。
- ハッシュの計算を含む操作(AU-01・04、EP-17・20)は、`password_hash` の枠の空きを待てる数を 20 件までにする。超えたら照合せずに 503 `unavailable`(`retryable: true`)。ユーザー名を変えながらの大量のログインで、待ちが積み上がらないようにするため。
- 接続元 IP では制限しない。`web` や前段のプロキシ越しでは信頼できる値が得られないため。第三者が `admin` のログインを断続的に妨げうるが、遮断は 60 秒単位で、既存のセッションには影響しない。

### 5.7 失効と反映

| 出来事 | 処理 | 反映 |
| --- | --- | --- |
| ログアウト | 資格情報の文書を削除し、Cookie を消す | 次の要求から |
| 本人のパスワード変更 | ハッシュと `auth_version` を更新し、この画面用に新しいセッションを発行する | ほかのセッションと**全 API トークン**が次の要求から無効 |
| 管理者によるパスワード再設定・無効化 | `auth_version` を更新する | 同上。再有効化しても古い資格情報は戻らない |
| ロール・閲覧範囲の変更 | 利用者の文書を更新する | 次の要求から。再ログイン・再索引は不要(確定) |
| API トークンの削除 | 文書を削除する | 次の要求から |

資格情報に書く `auth_version` は、**照合・検証に使った利用者の文書の値**にする(AU-01 はパスワードを照合した文書、AU-04 は自分が書いた値、AU-06 はセッションを検証した文書)。発行の直前に読み直した値は使わない。その間に管理者が再設定・無効化していれば、発行した資格情報は最初から無効になる。

処理中の要求は、始まったときの権限で終わる。Chat の回答中は、次の Tool の呼び出しから新しい状態になる(Search API が毎回検証するため)。

## 6. Auth API(`/api/auth/v1`)

`api` に 3 つ目のサブアプリとして足す(確定の第一候補)。本文のある EP は JSON(`Content-Type: application/json` 必須、未知の項目は 400)。`api` の既存の処理により、全応答に `Cache-Control: no-store` が付く。

### 6.1 一覧

| ID | メソッド・パス | 必要な状態 | 成功 |
| --- | --- | --- | --- |
| AU-01 | `POST /login` | なし | 200 `Me` + `Set-Cookie` |
| AU-02 | `POST /logout` | なし(冪等) | 204 + Cookie の削除 |
| AU-03 | `GET /me` | セッション(要変更でも可) | 200 `Me` |
| AU-04 | `PUT /password` | セッション(要変更でも可) | 200 `Me` + 新しい `Set-Cookie` |
| AU-05 | `GET /tokens` | セッション(要変更は不可) | 200 |
| AU-06 | `POST /tokens` | 同上 | 201 |
| AU-07 | `DELETE /tokens/{token_id}` | 同上 | 204 |
| AU-08 | `GET /verify?view=user` / `view=admin` | nginx 用 | 204 |

### 6.2 要求と応答

```jsonc
// Me
{ "username": "tanaka", "role": "user", "password_change_required": false }
// AU-01 要求
{ "username": "tanaka", "password": "..." }
// AU-04 要求
{ "current_password": "...", "new_password": "..." }
// AU-05 応答(作成日時の降順。自分の有効なものだけ)
{ "items": [ { "token_id": "…", "name": "Claude Code", "created_at": "…", "expires_at": "…" } ] }
// AU-06 要求 → 応答(`token` を返すのはこの 1 回だけ)
{ "name": "Claude Code", "expires_in_days": 90 }
{ "token": "lrly_…", "token_id": "…", "name": "Claude Code", "created_at": "…", "expires_at": "…" }
```

- 1 人が持てる API トークンは 20 個まで。**一覧(AU-05)と上限(AU-06)の対象は、有効なものだけ**(期限内で、`auth_version` が利用者の現在の値と一致)。パスワード変更で無効になったものが、掃除されるまで一覧に残ったり、枠を使い続けたりするのを防ぐ。
- 同時に発行すると上限をわずかに超えうるが、許容する。
- AU-04 の更新が競合したときの扱いは 7.4、セッションに書く `auth_version` は 5.7。
- AU-04 は、利用者の更新に成功した後でセッションを発行する。発行に失敗したら 503 `unavailable` で Cookie を消す。このときパスワードは変わっているので、画面は「変更は完了している可能性があります。新しいパスワードでログインしてください」と案内する。
- AU-01 は、要求に有効なセッションの Cookie があれば、その文書を削除してから新しいトークンを発行する(固定化の防止)。
- AU-02 は、セッションがなくても 204。OpenSearch の失敗でセッションを消せないときは 503 で、**Cookie を残す**(サーバー側で有効なまま、ログアウトできたように見せないため)。
- AU-08 は、未認証と**要変更**を 401、`view=admin` で `admin` でないときを 403、失敗を 503 にする。要変更を 401 にするのは、nginx がログイン画面へ移し、画面が `me` を見て変更画面を出せるため(10.2)。

### 6.3 エラー(共通のもの以外)

| HTTP | `code` | EP | 条件 |
| --- | --- | --- | --- |
| 401 | `invalid_credentials` | 01 | 利用者がない・無効・パスワード違い。区別しない |
| 429 | `too_many_attempts` | 01・04 | 5.6。`retryable: true` |
| 400 | `current_password_incorrect` | 04 | 401 にしない(画面の「未認証ならログイン画面へ」と混ざるため) |
| 400 | `invalid_request` | 全部 | 6.4 |
| 409 | `token_limit_reached` | 06 | 有効なものが 20 個ある |
| 404 | `token_not_found` | 07 | ない、または他人のもの |

### 6.4 400 `invalid_request` の `field` と `reason`

Auth API と EP-16〜20 で共通。違反はすべて集めて `details.errors` に載せ、値は載せない(A 5.2)。全 EP で、欠落は `required`、型違いは `type`、定義にない項目・クエリは `unknown_field`。JSON として読めない本文は `details` なし。

| `field` | EP | 条件 | `reason` |
| --- | --- | --- | --- |
| `username` | AU-01 | 128 文字を超える。128 文字以内で 4.1 の形でないものは 400 にせず、OpenSearch を読まずにダミーのハッシュを照合して 401 `invalid_credentials`(試行制限にも数える) | `range` |
| `username` | EP-17 | 4.1 の形でない / 予約名の `new` | `format` / `unsupported` |
| `username`(パス) | EP-18〜20 | 4.1 の形でない | `format` |
| `password`・`current_password` | AU-01・04 | 128 文字を超える。12 文字未満は通す(初期値 `admin` があるため) | `range` |
| `new_password`・`password` | AU-04、EP-17・20 | 12〜128 文字でない | `range` |
| 同上 | 同上 | 制御文字を含む | `format` |
| 同上 | 同上 | ユーザー名と同じ。AU-04 では現在と同じ値も | `unsupported` |
| `name` | AU-06 | 1〜100 文字でない / 制御文字を含む | `range` / `format` |
| `expires_in_days` | AU-06 | 1〜365 でない | `range` |
| `token_id`(パス) | AU-07 | UUID でない | `format` |
| `view` | AU-08 | `user`・`admin` 以外 | `unsupported` |
| `role` | EP-17・19 | `admin`・`user` 以外 | `unsupported` |
| `source_access.mode` | EP-17・19 | `all`・`selected` 以外 | `unsupported` |
| `source_access.source_ids` | EP-17・19 | 1,000 件を超える / `mode=all` で空でない | `range` / `exclusive` |
| `source_access.source_ids[n]` | EP-17・19 | 既存の `SOURCE_ID_PATTERN` に合わない / 重複・存在しない | `format` / `unsupported` |
| `version` | EP-19 | 応答の `version` の形(7.2)でない | `format` |

## 7. ユーザー管理 API(Admin API への追加)

Admin API の guard(`admin` だけ)の下に置く。Admin の OpenAPI と型生成に含める。

### 7.1 一覧

| ID | メソッド・パス | 成功 | 内容 |
| --- | --- | --- | --- |
| EP-16 | `GET /users` | 200 | 全件。`username` の昇順。ページ送りなし |
| EP-17 | `POST /users` | 201 `User` | 登録。要変更で作る |
| EP-18 | `GET /users/{username}` | 200 `User` | |
| EP-19 | `PUT /users/{username}` | 200 `User` | ロール・有効・閲覧範囲の全置換 |
| EP-20 | `PUT /users/{username}/password` | 200 `User` | 仮パスワードの設定。要変更にする |

204 を使わないのは、Admin View の API クライアントが 204 を契約違反として扱うため(事実。`apps/web/src/admin/api/client.ts` の `validateSuccessResponse`)。

### 7.2 形

```jsonc
// User(ハッシュ・auth_version は含めない。確定)
{ "username": "tanaka", "role": "user", "enabled": true, "password_change_required": true,
  "source_access": { "mode": "selected", "source_ids": ["hr-docs"] },
  "created_at": "…", "updated_at": "…", "version": "12.1.<64 桁の 16 進>" }
// EP-16: { "items": [User, …] }
// EP-17 要求
{ "username": "tanaka", "password": "…", "role": "user",
  "source_access": { "mode": "selected", "source_ids": [] } }
// EP-19 要求(全項目が必須)
{ "role": "user", "enabled": true, "source_access": { … }, "version": "12.1.<64 桁の 16 進>" }
// EP-20 要求
{ "password": "…" }
```

- `version` は `{_seq_no}.{_primary_term}.{権限の要約}`。要約は、応答時点の有効な権限(`source_id` と `registration_id` の組を `source_id` の順に並べた JSON)の SHA-256。クライアントは中身を解釈しない。データソースの削除・登録し直しは利用者の文書の版を変えないので、版だけでは捉えられない(3.3)。
- `source_access.source_ids` は、応答では**有効な権限だけ**(3.3)。削除された、または登録し直されたデータソースは現れない。保存(EP-17・19)では、サーバーが現在の `registration_id` を読んで結び付ける。API の形に `registration_id` は出ない。
- このため、EP-16・18・20 も `loreley-sources` を読み、失敗は 503 になる。EP-20 は、利用者と `loreley-sources` を**書き込みの前に**読み、書き込みの後には読まない(パスワードは変わったのに 503 になるのを避ける)。
- 入力の違反は 6.4。データソースの存在は、`loreley-sources` を ID で読んで確かめる。

### 7.3 エラー

| HTTP | `code` | 条件 |
| --- | --- | --- |
| 404 | `user_not_found` | |
| 409 | `username_taken` | EP-17 |
| 409 | `version_conflict` | EP-19。`version` を返した後に、利用者の文書が更新されたか、有効な権限が変わった。画面は読み直しを促す |
| 409 | `cannot_modify_self` | EP-19 で自分の `role` か `enabled` を変える、または EP-20 を自分に使う |

`cannot_modify_self` により、1 人の操作で有効な管理者が 0 人になることはない。2 人の管理者が同時に互いを降格する場合は防がない。その復旧は 8.3。

### 7.4 更新の方法

すべて、読んだ `_seq_no`・`_primary_term` を条件に書く。

| 操作 | 競合したとき |
| --- | --- |
| EP-19 | 再試行しない。409 `version_conflict` |
| EP-20 | 読み直して書き直す(管理者の再設定を優先する) |
| AU-04 | 読み直し、**`auth_version` が現在のパスワードの照合に使った文書の値と違うか、`enabled=false` なら、書かずに中止して 401 `unauthenticated`**。同じなら(ロール・閲覧範囲だけの変更)、読み直した文書にハッシュ・`auth_version`・要変更だけを反映して書き直す |

再試行は最大 5 回で、解けなければ 503。AU-04 の中止は、照合の後に入った管理者の再設定・無効化を、古いパスワードを知る人の変更で上書きしないため。

## 8. 初期管理者

### 8.1 作成

`api` の起動後、背景のスレッド 1 本が次を行う。終わるまで 5 秒ごとに繰り返す。`api` は OpenSearch が落ちていても起動する、という既存の方針(事実。`connection.py` の docstring)を保つ。

1. 2 つの索引の存在を確かめる。
2. `loreley-users/_doc/admin` を GET する。
3. なければ、`admin`(`role=admin`・`enabled`・要変更・`all`)を `op_type=create` で作る。409 は作成済みとして扱う。
4. あれば何も書かない。再起動でパスワード・ロール・状態を上書きしない(確定)。
5. 完了を記録し、以後は 4.3 の掃除を受け持つ。

完了までは、Auth・Admin・Search API のすべての要求(ログインを含む)を 503 `setup_incomplete` にする。`/healthz` は 200 のまま。

### 8.2 初期パスワード(D12)

compose の `LORELEY_INITIAL_ADMIN_PASSWORD` → `api` の `LORELEY_API_INITIAL_ADMIN_PASSWORD`。

| 値 | ローカル構成 | 公開構成 |
| --- | --- | --- |
| 空、または `admin` | `admin` を使う(確定) | 下の条件で拒否 |
| 5.1 の規則を満たす | それを使う | それを使う |
| それ以外 | 起動時の設定エラー(`ConfigError`) | 同左 |

公開構成では、次のどちらかなら作成も完了もせず、理由と対処を ERROR に出し続ける(全体が 503 のまま)。

- `admin` がなく、初期パスワードが空か `admin`。
- `admin` があり、要変更で、保存されたハッシュが `admin` と一致する(ローカルで作ったまま公開構成に切り替えた)。

`admin` が作成・変更済みなら、この変数は使わない。環境変数で指定した値でも、初回ログイン時の変更は必須(確定)。

### 8.3 管理者がログインできなくなったとき

ほかに有効な管理者がいれば、その人が EP-20 で再設定する。いなければ、ホストで次を順に行う。`auth_version` は乱数なので、古いセッションは戻らない。ほかの利用者には影響しない。手順は README に書く。

1. 公開構成なら、`.env` の `LORELEY_INITIAL_ADMIN_PASSWORD` に、12 文字以上(5.1 の規則)の新しい値を設定する。空のままだと 8.2 の条件で 503 が続く。
2. `docker compose stop api`
3. `docker compose exec opensearch curl -X DELETE http://localhost:9200/loreley-users/_doc/admin`(索引名を変えているときはその名前)
4. `docker compose up -d api`。`restart` は `.env` の変更を反映しないので使わない。8.1 が `admin` を作り直す。
5. 初期パスワードでログインし、変更する。

## 9. 設定・公開範囲・迂回経路

### 9.1 環境変数

| `.env`(compose) | 渡す先 | 既定 | 内容 |
| --- | --- | --- | --- |
| `LORELEY_PUBLIC_ORIGIN` | `api` の `LORELEY_API_PUBLIC_ORIGIN`、`chat` の `LORELEY_CHAT_PUBLIC_ORIGIN` | 空 | 利用者がブラウザで開く Origin。`https://ホスト[:ポート]` だけを受ける(`http`・パスつきは設定エラー) |
| `LORELEY_INITIAL_ADMIN_PASSWORD` | `api` | 空 | 8.2 |
| `LORELEY_USERS_INDEX_NAME` | `opensearch-init`・`api` | `loreley-users` | |
| `LORELEY_SESSIONS_INDEX_NAME` | `opensearch-init`・`api` | `loreley-sessions` | 既存の 4 索引と合わせて、重複を設定エラーにする |
| (固定) | `chat` の `LORELEY_CHAT_AUTH_API_URL` | `http://api:8080` | 必須。`http://ホスト[:ポート]` だけ(`mcp` の `SEARCH_API_URL` と同じ検査) |

`PUBLIC_ORIGIN` は、ブラウザが送る `Origin` と文字列で比べられるよう、`api` と `chat` が起動時に同じ規則で正規化する。2 つは別のパッケージなので実装は複製し、同じ入力と期待値の表を両方の単体テストに置く。

| 入力 | 扱い |
| --- | --- |
| 空文字 | ローカル構成 |
| スキーム・ホストの大文字 | 小文字にする(`https://Loreley.Example.com` → `https://loreley.example.com`) |
| 末尾の `/` 1 つ | 取り除く |
| 既定のポート `:443` | 取り除く(ブラウザの `Origin` に付かないため)。ほかのポートは残す |
| `https` 以外、ホストなし、パス・クエリ・フラグメント・認証情報・空白・制御文字・`*`・範囲外のポート | 設定エラー |
| ASCII 以外のホスト | 設定エラー(ブラウザは Punycode で送るので、`xn--…` で書く) |

要求の `Origin` は正規化せず、完全一致で比べる。

公開構成かどうかは、バインド先ではなく `PUBLIC_ORIGIN` で決める(D13)。外部公開は同じホストの TLS プロキシを前に置く形になり、`web` のバインド先は 127.0.0.1 のままなので、バインド先からは判定できないため。設定せずに公開した場合は検出できない(5.5)。

### 9.2 ホストへの公開

| サービス | 変更前 | 変更後 | 理由 |
| --- | --- | --- | --- |
| `web` | 127.0.0.1:8090 | 同じ | 入口 |
| `mcp` | 127.0.0.1:8003 | 同じ | API トークンが必須になる |
| `opensearch` | 127.0.0.1:9203 | **公開しない** | 認証がなく、利用者・セッションを書き換えられる(D14) |
| `indexer` | 127.0.0.1:8000 | **公開しない** | 認証がなく、文書の全削除まで呼べる(D14) |
| `api`・`chat`・`crawler` | 公開なし | 同じ | |

- `OPENSEARCH_HOST_PORT`・`INDEXER_HOST_PORT` は `compose.yaml` と `.env.example` から除き、結合テストの上書きファイル(`tests/integration/*/compose.test.yaml`)の `ports` でだけ使う。
- 手元での確認は `docker compose exec opensearch curl …` で行う(README を直す)。`apps/indexer`・`apps/crawler`・`apps/api` を単体で起動する手順は、OpenSearch を別に publish する例に改める。

### 9.3 迂回経路の整理

| 経路 | 状態 |
| --- | --- |
| ホストから OpenSearch・Indexer・Crawler・`api` に直接 | 公開しないので届かない。Docker を操作できる人は対象外(ホストの管理者として信頼する) |
| ブラウザから `/api/admin/` | `api` の guard。nginx に依存しない |
| `mcp` 経由で Admin API | `mcp` の Search API クライアントは固定の GET 3 本だけ(事実。`search_api.py`)。加えて Admin API は Bearer を受けない(BAPI-U-3 の解決)。`mcp`・`chat` 自体が侵害された場合は防げない(13.1 の受け入れるリスク) |
| Admin API の OpenSearch 中継 | `admin` だけ。GET・HEAD のまま(確定)。ハッシュは読めるが、元のパスワード・トークンは得られない |
| OpenAPI JSON | 既定は無効のまま。有効にしても各サブアプリの guard の下なので、Admin は `admin`、Search はログインが要る。Auth API の OpenAPI は作らない(D15) |
| compose の内部ネットワーク | 信頼境界の内側。コンテナ間に認証は足さない。Crawler の Web Connector からの接続は、既存のサブネットの拒否が防ぐ |
| Docker Desktop の `host.docker.internal` から 9203・8000 | 9.2 により届かなくなる(既知の制約の縮小。導出) |

### 9.4 外部公開の条件(README に書く)

認証を入れただけでは外部公開を許可しない(確定)。既定は 127.0.0.1 のまま変えない。公開するときは、次をすべて満たす。

1. 同じホストの TLS 終端プロキシだけを外に出し、`127.0.0.1:8090` に中継する。compose の `ports` は変えない。
2. `LORELEY_PUBLIC_ORIGIN` と `LORELEY_INITIAL_ADMIN_PASSWORD` を設定する。
3. 外部から MCP を使うなら、プロキシで `/mcp` を `127.0.0.1:8003` に中継し、`MCP_ALLOWED_HOSTS` に公開ホスト名と `mcp:8003` を設定する。
4. ホストにログインできる人と、`.env` を読める人を限る。

「TLS プロキシを含む構成は、このリポジトリでは実機で検証していない」と明記する。

### 9.5 バックアップと復旧

専用の仕組みは今もない(事実。README・compose に手順がない)ので、足さない。README には、利用者と権限も `opensearch-data` ボリュームにあること、`down -v` で消えて `admin` から作り直しになること、復元後は古いセッションが期限まで有効になりうるので `loreley-sessions` の文書を全部消すことを書く。

## 10. nginx と View

### 10.1 location

| location | 認証 | 401 | 403 | 備考 |
| --- | --- | --- | --- | --- |
| `= /healthz` | なし | — | — | `200 ok`。アクセスログなし。コンテナの HEALTHCHECK と Dashboard(EP-13)の `web` の判定をここに変える |
| `/account/`、`/account/assets/` | なし | — | — | 新しい画面(11 章)。型は `/search/` と同じ |
| `/search/`、`/chat/` | `view=user` | ログイン画面へ 302 | — | |
| `/search/assets/`、`/chat/assets/` | なし | — | — | 画面のコードだけで、データも設定も含まない(D16) |
| `/admin/` | `view=admin` | ログイン画面へ 302 | 静的な 403 ページ | |
| `/admin/assets/` | `view=admin` | 401 のまま | 403 のまま | 302 にすると HTML が JS として読まれる。`Cache-Control` は `private, max-age=31536000, immutable` にする |
| `/api/`、`/api/chat/` | nginx ではしない | — | — | 変更なし。`Cookie`・`Origin`・`Authorization`・`Set-Cookie` は既定で通る |
| `= /`・`/search`・`/chat`・`/admin` | なし | — | — | リダイレクトだけ。変更なし |

- 内部用の location を 2 つ(`view=user` と `view=admin`)置く。`internal`、`proxy_pass_request_body off`、`Content-Length ""`、名前解決は既存と同じ実行時の `resolver` + 変数、`proxy_connect_timeout 5s`・`proxy_read_timeout 15s`。
- `auth_request` は、サブリクエストが 2xx・401・403 以外なら 500 にする。View では `error_page 500 =503` で、「認証を確認できない」という静的ページを返す(`api`・OpenSearch の停止時)。`/admin/assets/` は 500 のままでよい。
- 403・503 の静的ページは `apps/web/nginx/errors/` に置き、`internal` にする。スクリプトを使わず、検索画面とログイン画面へのリンクだけを出す。
- ログイン画面への 302 には `Cache-Control: no-store` を付ける。View の HTML は既存の `no-cache` のままで、再表示のたびに判定される。
- `/account/`・`/admin/`・`/search/` の HTML に `Content-Security-Policy: frame-ancestors 'none'` を付け、ほかのサイトの枠の中に表示させない(クリックの乗っ取りの防止)。`/chat/` は既存の CSP に含む(事実。`apps/web/nginx/default.conf`)。`add_header` は location ごとに書く。
- `try_files` の内部リダイレクトで、判定が 1 画面あたり 2 回走りうる(導出)。許容する。

### 10.2 ログイン画面への遷移(D17)

- 遷移先は `/account/login?next={元の URI}`。nginx は `$request_uri` を**符号化せずに**置く(nginx に符号化の機能がないため)。画面は `?next=` より後ろの全部を 1 つの値として読む。画面の側から移るときも同じ形にする。
- 画面は、`next` を自分の Origin で URL として解決し、Origin が同じで、**解決後の**パスが次のどれかのときだけ使う。違えば `/search/`。移動には、受け取った文字列ではなく解決後の URL を使う(検査した値と移動先を一致させるため)。
  - `/search/`・`/chat/`・`/admin/` で始まる
  - `/account/tokens`・`/account/password` と一致する(`/account/login` は含めない)
- ログイン画面から変更画面へ移るとき(要変更)は、`next` を `/account/password?next=…` に引き継ぐ。`next` 自体が `/account/password` なら、二重にせずその URL へそのまま移る。変更に成功したら `next` へ移る。
- ループしないこと: `/account/` は認証なし。要変更は `me` で判別して変更画面へ。権限不足は 403 ページで止まり、ログイン画面へ戻さない。ログイン後に再び 401 になっても、画面は入力を待つだけで、自動では送信しない。

## 11. 画面

見た目・配置・文言・状態ごとの表示は、画面仕様 `docs/v0.x/ui-design/auth-views-v0.1.md` を正本とする。本章は、機能・パス・API との対応を定める。

既存のデザインシステムと `shared/ui` の部品を使う。新しい Vite アプリ `src/account/`(base `/account/`、出力 `dist-account/`、開発ポート 5176)を足す。設定・Dockerfile・ESLint のゾーン・E2E のプロジェクトは、Chat と同じ型で足す。

| 画面 | パス | 内容 |
| --- | --- | --- |
| ログイン | `/account/login` | 開いたら `me` を読む。ログイン済みなら `next` へ、要変更なら変更画面へ。失敗の文言は「ユーザー名またはパスワードが違います」に統一。429 は待ち時間、503 は接続できない旨、`setup_incomplete` は管理者にログの確認を促す文言 |
| パスワード変更 | `/account/password` | 現在・新しい・確認の 3 欄。要変更のときは理由を示し、ほかへの導線はログアウトだけ。「ほかの端末と API トークンは無効になります」と書く。成功したら `next` へ |
| API トークン | `/account/tokens` | 一覧・発行・削除(確認あり)。発行直後だけトークンと Claude Code の登録コマンドを表示し、コピーできる。閉じると二度と出ない |
| ユーザー一覧(U1) | `/admin/users` | ナビの新しいグループ「管理」。ユーザー名・ロール・状態(有効・無効・初回変更待ち)・閲覧範囲(「すべて」か件数)・更新日時 |
| ユーザー登録(U2) | `/admin/users/new` | ユーザー名・仮パスワード・ロール・閲覧範囲 |
| ユーザー編集(U3) | `/admin/users/{username}` | ロール・有効・閲覧範囲。閲覧範囲はデータソースの一覧(EP-01)から選ぶ。一覧にない保存済みの ID は、保存時に外れることを示す(API は有効な権限だけを返すので、削除されたデータソースは通常ここに現れない。7.2)。仮パスワードの設定は別のダイアログ。自分のロール・有効・仮パスワードは操作できない。`version_conflict` は読み直しを促す |

共通:

- **利用者メニュー**(`shared/ui/UserMenu.vue`): 3 つの View と、`/account/` の通常の画面(ログインと要変更のときを除く)に置く。ユーザー名、管理画面(**`admin` のときだけ**。確定)、検索画面(Admin View だけ)、API トークン、パスワード変更、ログアウト。`shared/api/currentUser.ts` が `me` を読む。Auth API のクライアントは、`shared/api/chatStatus.ts` と同じ形の手書きにする。
- ログアウトは、成功したらページごと `/account/login` に移り、メモリ上の検索結果と会話を消す。503 なら画面に残って失敗を示す。
- 4 つのアプリ(`App.vue`)は、起動時に 1 回、「戻る」で画面がメモリごと復元(bfcache)されたら読み直す登録をする(`shared/lib/pageNavigation.ts`)。ログアウトの後に、別の画面の履歴から前の利用者の内容が現れないようにするため。
- **別のタブで利用者が替わったとき**(`shared/api/tabUser.ts`・`currentUser.ts`): Cookie は全タブで共通なので、前の利用者の会話・検索結果が残ったまま、新しい利用者の要求が出ることを防ぐ。ログイン画面を除く全画面が対象。
  - 各タブは、最初に読めた利用者名を持つ。ログイン・パスワード変更・ログアウトに成功したタブは、`BroadcastChannel`(`loreley-session`)で同じ Origin の全タブに知らせる。ログアウトか、別の利用者名(利用者が未確定なら全部)のログインを受けたタブは、画面を捨てる。同じ利用者の再ログインでは何もしない。
  - 持ち主を覚えた後に、`me` が別の利用者を返したら(読む経路によらず)、画面を捨てる。
  - 通知は取りこぼすことがある(ログインの応答が途中で失われた場合など)ので、タブが再び表示されたときに `me` を読み直して比べる(401・要変更は、下の既存の遷移)。
  - Chat は、履歴の有無によらず、送信の直前にも `me` で確かめる。違えば送らずに画面を捨て、確かめられなければ送らずに失敗にする。
  - 起動時の `me` が失敗して持ち主が未確定のときは、上の 2 つの確認で読めた利用者を持ち主にする(同じ利用者の会話・入力を消さないため)。起動時の失敗の間に利用者が替わり、通知も取りこぼした場合は、前の内容が残る。
  - **受け入れる隙間**: `me` の確認と回答の要求の送信は不可分でない。この間に別のタブで利用者が替わると、前の利用者の質問と履歴が、新しい利用者の要求として送られる。なくすには、要求に利用者を含めてサーバーで照合する必要がある。同じブラウザで、確認の直後の短い時間に別の利用者がログインし直さないと起きないので、足さない。
  - 画面を捨てるときは、本文を隠し、**クエリを落とした同じパス**に `location.replace` で移る(前の利用者の検索語を引き継がない)。「戻る」で bfcache から復元した画面は、クエリを残して読み直す。履歴の URL をたどる通常の操作と同じで、同じ利用者が検索の結果に戻れる必要があるため。401 でログイン画面へ移るときの `next` も、期限切れの後で元の場所に戻れるよう、クエリを含むままにする(10.2)。
- **API の 401・403 の扱い**(`shared/api/authRedirect.ts`。Admin・Search・Chat と、手書きの Auth API の各クライアントから呼ぶ。**例外はログイン画面の `me` だけ**で、401 ならフォームを出す。変更画面とトークン画面の `me` は移る): 401 `unauthenticated` は `/account/login?next=…`、403 `password_change_required` は `/account/password?next=…` へページごと移る。それ以外の 403 は通常のエラーとして表示する。Admin の書き込み中も同じ(401 は処理の前に返るので、結果不明にはならない)。
- Search・Chat の「データソースなし」の文言は、「閲覧できるデータソースがありません。必要なら管理者に依頼してください」に変える。データソースが未登録の場合と区別しない。

## 12. Search API の認可

### 12.1 規則

有効な対象 = 閲覧範囲 ∩ 要求の `source_ids`(省略時は閲覧範囲の全体)。確定(積集合)。

`selected` の閲覧範囲は、保存された権限のうち現在の `registration_id` に一致するもの(3.3)。要求ごとに `loreley-sources` を `mget` で読んで求め、判定が要る ID(SEP-01 は要求の `source_ids`、SEP-02 は文書の `source_id`)だけを読む。読めなければ 503。`all` は読まない。

| 閲覧範囲 | 要求 | フィルター |
| --- | --- | --- |
| `all` | なし | なし(現状と同じ) |
| `all` | あり | 要求の値 |
| `selected` | なし | 許可した全 ID |
| `selected` | あり | 積集合 |
| 上の結果が空 | — | **OpenSearch に問い合わせず**、`items: []`・`total: 0` を返す |

- 許可外の ID を指定してもエラーにしない。存在しない ID と同じ扱い(0 件)で、存在を知らせない。
- `selected` を「フィルターなし」に落とさないよう、閲覧範囲は `None` や空集合で表さず、`all` と `selected` を別の型にする。クエリの組み立ては閲覧範囲を必須の引数で受ける。
- `source_ids` の要求側の上限(50 件)は変えない。許可側は 1,000 件まで(OpenSearch の `terms` の既定の上限 65,536 より小さい)。

### 12.2 全経路(事実。`apps/api/src/loreley_api/search/routers/`)

| 経路 | 対応 |
| --- | --- |
| SEP-01 `GET /documents` | 上のフィルターを `bool.filter` に入れる。`total`・ハイライト・ページ送りも対象の中だけになる |
| SEP-02 `GET /documents/{document_id}` | 取得後、本文を整形する前に `source_id` と `registration_id` を確かめる(文書を読んだ後に照合するので、間に登録し直されても古い権限では返さない)。範囲外は 404 `document_not_found`(存在しない場合と同じ応答) |
| SEP-03 `GET /sources` | 設定の一覧を読んだ直後に絞る(一覧は検索なので、照合は別に `mget` で行う)。件数とジョブは、残ったものだけを読む |
| OpenAPI JSON・未定義のパス | guard の下(ログイン必須) |

**SEP-01 は、照合が検索の前にある**ことを受け入れる。照合と検索の間にデータソースが登録し直されると、古い権限の `source_id` で新しい文書が検索されうる。ただし、そのためには 1 回の要求の間に、削除ジョブの完了(文書を全部消して `_count` が 0 になるまで設定は残る)、再登録、クロール、索引への登録と refresh がすべて終わる必要があり、現実には起きない。検索の後に照合して行を除くと、`total` とページ送りが崩れる。SEP-02 は 1 件を読んだ後に照合でき、この隙間がない。

ほかに検索・件数・候補を返す経路はない。Admin API の文書一覧(EP-11)などは `admin` だけが使う。

**`score` は、閲覧範囲が `selected` の利用者には常に `null` を返す**(D20)。値が索引全体の語の統計から計算され、語を変えて比べると、許可外の文書にその語があるかを推測できるため。`all` の利用者には今のまま返す。項目はもともと `null` を許す(事実。`search/schemas/documents.py`)ので、契約の型は変わらない。Search View は検索結果にスコアを表示しているが、`null` なら表示しない作りがすでにある(事実。`ResultRow.vue`・`ResultHeader.vue`)ので、`selected` の利用者の画面からはスコアが消えるだけで、画面の変更は要らない。`mcp`・`chat` は `score` を使っていない(事実)。並び順にも同じ統計がわずかに影響するが、許可された文書どうしの順序しか見えないので許容する。

## 13. Chat と MCP への伝播

### 13.1 方式(D18)

- **利用者の資格情報をそのまま渡す**。`chat` は Cookie のセッショントークンを `Authorization: Bearer` に載せて `mcp` を呼び、`mcp` は受け取った値を Search API にそのまま送る。判定は Search API の 1 か所で行われ、失効・権限変更が回答の途中でも効く。
- 採らなかった案: (a) 共有のサービス用の鍵 + 利用者名のヘッダー。鍵を持つ側が誰にでもなれる。(b) 短命の代理トークンの発行。Auth API と失効の管理が増える。`chat` と `mcp` は同じ運用者の内部コンテナなので、下のリスクを受け入れて単純さを取る。
- セッショントークンが `chat`・`mcp` のメモリを通る。ログ・例外・LLM への入力に載せない。
- **受け入れるリスク**: 管理者が Chat を使うと、管理操作のできる資格情報が `chat` と `mcp` を通る。Admin API は Bearer を受けないが、これは通常の経路での取り違えを防ぐだけである。`chat` か `mcp` が侵害されると、受け取った値を `Cookie` に載せ、`Origin` を偽って、`api` の Admin API を直接呼べる。Admin API を通した影響は、侵害の間に Chat を使った利用者の権限で、セッションの期限(12 時間)かログアウトまで。**ただし影響の全体はこれに限らない**。compose は全コンテナが同じネットワークで、OpenSearch の Security Plugin は無効なので、`chat`・`mcp`・`web` のどれが侵害されても、利用者の資格情報なしで OpenSearch を直接読み書きできる(利用者とセッションの索引を含む)。ネットワーク分離と検索専用の代理トークンは Issue #171 で扱う。社内公開の前に対応する。気になる運用では、管理者が Chat 用に `user` の利用者を別に持つ。外部の MCP クライアントの API トークンは、Admin API では Cookie に載せても使えない(5.3 の手順 4)ので、このリスクに当たらない。

### 13.2 `mcp`

| 項目 | 内容 |
| --- | --- |
| 入口 | **パスが `/healthz` と完全に一致する要求以外は、すべて** `Authorization: Bearer <トークンの形>` を必須にする(未定義のパスも含む。`/mcp/` などの表記ゆれで抜けないように)。なければ 401 + `WWW-Authenticate: Bearer` |
| 検査の順 | アクセスログ → Bearer → SDK の Host・Origin の検査(変更なし)→ Tool。Bearer の検査は SDK のアプリを外から包む ASGI の層にする。Bearer も Host も不正な要求は 401 になる |
| 有効性 | `mcp` では確かめない。Tool の一覧は秘密ではなく、データは Search API が守る |
| 伝播 | Tool は要求のヘッダー(SDK の `ctx.headers`。事実。`mcp` 2.x の `mcpserver/context.py`)から取り、Search API クライアントの各メソッドに引数で渡す。共有のクライアントの既定ヘッダーには入れない(利用者の混線を防ぐ) |
| 失敗 | Search API の 401・403 を、新しい分類 `unauthenticated` の Tool エラーにする。文は「The credential is missing, expired, or revoked. Do not retry; tell the user to sign in again or issue a new API token.」(`chat` 経由ではセッションの失効もここに来るので、API トークンに限った文にしない) |
| Claude Code の登録 | `claude mcp add --transport http loreley http://127.0.0.1:8003/mcp --header "Authorization: Bearer lrly_…"` |

**回数の制限**(D19)。今の制限は全体で 1 つの枠(事実。`apps/mcp/src/loreley_mcp/limits.py`)なので、1 人の連続呼び出しがほかの利用者の検索と Chat を止める。次のように分ける。

| 制限 | 値 | 変更 |
| --- | --- | --- |
| トークンごとの回数 | 毎秒 2 回・連続 10 回 | 今の値を、トークンの SHA-256 ごとに持つ |
| 全体の回数 | 毎秒 10 回・連続 30 回 | 新設。でたらめなトークンを変えながら送られたときの上限。仮の値 |
| 同時数 | 全体で 4 件 | 変えない。Search API と OpenSearch の負荷の上限はこれが決める |

- トークンごと → 全体の順に確かめ、前者で拒否した呼び出しは全体の枠を使わない。どちらの拒否も今と同じ `rate_limited`。
- トークンごとの枠はメモリに持ち、満タンに戻ったもの(最長 5 秒で戻る)は捨てる。全体で拒否したときは新しい枠を作らない。このため数は増え続けない。生のトークンは持たない。
- 1 人がセッションと複数の API トークンを使えば、枠も複数になる。利用者を知るには `mcp` で検証が要るので、許容する。

### 13.3 `chat`

| 項目 | 内容 |
| --- | --- |
| 検査の順 | Host・Origin → **認証** → 有効か → 要求の形 → 送り先 |
| 認証 | セッションの Cookie(名前は 5.2)の値の形を確かめ、それだけを同じ名前で付けて `GET {AUTH_API_URL}/api/auth/v1/me` を呼ぶ(接続 3 秒・応答 15 秒、再試行・リダイレクト・環境のプロキシなし)。LLM と MCP を使う前に行う |
| 結果 | 401 → 401 `unauthenticated`。要変更 → 403 `password_change_required`。それ以外の失敗 → 503 `unavailable`(`retryable: true`) |
| 対象 | CEP-01(回答)と CEP-02(状態。LLM の接続先を返すため)。`/healthz` は認証なし |
| Host・Origin | ローカル構成は今のまま。公開構成では Host の検査をやめ、CEP-01 の Origin を `PUBLIC_ORIGIN` と比べる |
| 伝播 | 質問ごとに開く MCP の接続に、その質問のトークンだけを付ける |
| 絞り込み(#168) | 変更なし。`chat` の範囲の強制と、Search API の閲覧範囲の両方が効き、積集合になる(導出) |
| 会話の履歴 | クライアントが送る。権限を失った後でも、本人がすでに見た質問・回答・出典の題名は LLM に渡る。本文は Search API から取り直すので渡らない |

## 14. `api` の構成とテスト

### 14.1 モジュール

| 場所 | 内容 | 依存 |
| --- | --- | --- |
| `common/access.py`(新) | `Principal`・`Role`・閲覧範囲の型、state のキー名(5.3) | なし |
| `identity/`(新) | HTTP に依存しない業務: パスワード、トークン、資格情報の検証、試行制限、利用者の更新、初期管理者と掃除 | `common`、`infrastructure.auth_store` の Protocol |
| `infrastructure/auth_store/`(新) | 2 つの索引の読み書き。`opensearchpy` を使う。書き込みができる唯一の場所で、対象は 2 つの索引だけ | `common` |
| `auth/`(新。機能パッケージ) | Auth API のサブアプリと guard の ASGI の層 | `identity`・`common` |
| `admin/` | EP-16〜20(権限と `registration_id` の結び付けを含む。7.2) | 加えて `identity` |
| `search/` | 閲覧範囲の受け取りとフィルター | 変更なし(型は `common`) |
| `server/` | `SubAppMount` に任意の `guard` を足す。共通の middleware の内側に置く(503 などにも `no-store` とアクセスログが付く) | 変更なし(`auth` を知らない) |
| `main.py` | 組み立て、背景のスレッドの開始と停止 | |

- 機能パッケージどうしは import しない規則(事実。`tests/architecture/dependency_rules.py`)を保つため、共有する業務を `identity` に置く。
- アーキテクチャの検査(`apps/api/tests/architecture/`)は、次を足す。既存の規則は緩めない。
  - `dependency_rules.py`: `INFRASTRUCTURE_MODULES` に `infrastructure.auth_store`、`FEATURE_PACKAGES` に `auth`、新しい行 `identity`(import してよいのは `infrastructure.auth_store` だけ)。`auth`・`admin` の直下・`admin.routers`・`admin.services`・`main` に `identity` を許す。`opensearchpy` の所有者に `infrastructure.auth_store`、`argon2` の所有者に `identity` を足す。`identity` は HTTP の枠組みを import しない側に入れる。
  - `test_read_only_rules.py`: `opensearchpy` を import してよい場所の検査に `infrastructure/auth_store/` を足す。(a)〜(c) の対象は `infrastructure/opensearch` のままにする。
  - 新しい検査: `auth_store` の書き込みの呼び出しは 1 ファイルに集め、使える API(`create`・`index`・`delete`・`delete_by_query`・`indices.refresh`)と、索引が設定の 2 つだけであることを固定する。
- `BlockingRunner` の区分に `auth`(16)と `password_hash`(2)を足す。
- ログ: 成功・失敗・拒否・利用者の変更を INFO で 1 行出す。ユーザー名は、存在する利用者のときだけ出す(入力欄の取り違えでパスワードが残るのを防ぐ)。

### 14.2 既存のテストへの影響

| 種類 | 変わること |
| --- | --- |
| `api` の単体 | サブアプリを直接作るテストは、`Principal` を置くテスト用の層を `conftest` で足す(既定は `admin`・`all`)。`main` の全体のテストは 401 を期待するものに直す |
| `mcp`・`chat` の単体 | 要求に Bearer・Cookie を付ける。`chat` は `me` の呼び出しを差し替える |
| 結合(全部) | `compose.test.yaml` に `opensearch`(と使うものは `indexer`)の `ports` を足す |
| 結合(`api`) | セッション開始時に、`admin` / `admin` でログイン → 変更 → 以後その Cookie と `Origin` で呼ぶ。`setup_incomplete` の 503 は 30 秒まで待つ。`--keep` の再実行のため、先に変更後のパスワードを試す |
| 結合(`mcp`・`chat`) | 合成データと同じ方法で、`loreley-users` と `loreley-sessions` に利用者とトークン(SHA-256)を直接書く。`mcp` の構成には `web` がなく、`api` も公開しないため。書いた後、`setup_incomplete` が解けるまで 1 秒間隔で最大 30 秒待つ。`mcp` は Tool の呼び出しが成功するまで、`chat` は CEP-02 が 200 になるまで(どちらも書いた資格情報を使う) |
| 結合・スモークのスクリプト(`scripts/run-*-test.sh`) | `LORELEY_PUBLIC_ORIGIN` と `LORELEY_INITIAL_ADMIN_PASSWORD` を空に、`LORELEY_USERS_INDEX_NAME`・`LORELEY_SESSIONS_INDEX_NAME` を既定値に固定して `export` する。手元の `.env` やシェルの値で、Cookie 名・Origin・初期パスワードが変わらないようにするため(既存の索引名の固定と同じ理由) |
| モック E2E | 共通の `e2eTest.ts` が `me` を既定でモックする(`admin`)。`account` のプロジェクトを足す |
| 実バックエンドのスモーク | Playwright の準備で 1 回ログインと変更を行い、`storageState` を全 spec と `adminApi` で使う。`adminApi` は `Origin` を付ける |
| CI | `apps/api` の変更で `mcp`・`chat` の結合テストがすでに走る(事実)。`ci_changes.py` は、compose の静的テストのため `deploy/compose/**` でも `ci-scripts` が走るように変えた |

### 14.3 足すテスト

| 観点 | 種類 | 確かめること |
| --- | --- | --- |
| 初期管理者 | 単体 | 作成、既存を上書きしない、409、索引なし・OpenSearch 停止からの回復、公開構成での 2 つの拒否、変更済みなら公開構成でも通る |
| 初期管理者 | 結合(`api`) | 要変更の間は Admin・Search が 403、View が 302。変更後に `api` を再起動してもパスワードが保たれる |
| 保存内容 | 結合(`api`) | 2 つの索引に、生のパスワード・トークンがない。`admin` は中継で両索引を読め、`user` は 403。EP-16・18 にハッシュがない |
| guard | 単体 | 5.4 の表の全行。**Admin・Search の全ルートを列挙し**、資格情報なしで 401 になること(追加漏れの検出) |
| Origin | 単体 | 5.5 の表、`Origin` なし、別ポート、`null`。ログイン・ログアウトを含む |
| 失効 | 単体 + 結合 | 5.7 の表の全行が、refresh を待たずに次の要求で効く。期限切れは文書が残っていても拒否 |
| 試行制限 | 単体 | 5 回・60 秒・リセット(時計を差し替える)。同時に 10 件送っても、照合は 5 件まで。503 で予約が戻る |
| API トークン | 単体 + 結合 | 期限切れと `auth_version` の違うものが、一覧にも上限にも数えられない |
| 入力の違反 | 単体 | 6.4 の表の全行。`PUBLIC_ORIGIN` の表(9.1)は `api` と `chat` の両方 |
| Search の認可 | 単体 + 結合 | 12.1 の全行、SEP-02 の範囲外が 404、SEP-03 の絞り込み。`selected` が空のとき検索を呼ばない。`score` が `selected` で `null`、`all` で数値。権限変更が再索引なしで反映 |
| Bearer と Admin | 単体 + 結合(`api`) | `admin` のセッション・API トークンを Bearer で送っても、Admin API が 401。API トークンを Cookie に載せても 401 |
| 更新の競合 | 単体 | AU-04 の照合の後に EP-20・無効化が入ると、401 で、管理者の設定が残る。EP-19 が入ったときは両方の変更が残る。AU-01 の照合の後に EP-20 が入ると、発行されたセッションは無効 |
| 索引と ID | 単体 + 結合(`api`) | 文書なしは 401、索引なしは 503。実行中に索引を消しても自動作成されない(最後に実行し、索引を戻す)。`..`・`a/b`・大文字のユーザー名で OpenSearch を呼ばない |
| Cookie | 単体 | 2 つの構成の名前と属性、削除時の一致。`api` と `chat` の両方 |
| 再登録 | 単体 + 結合(`api`・`crawler`) | 削除して同じ ID で登録し直すと、以前の権限が戻らない。3.3 の (a)・(b) の順序でも戻らない。編集画面を開いた後の登録し直しは EP-19 が 409。`registration_id` は再送・更新で変わらず、新規の登録で変わる。読めないときは 503 |
| MCP | 結合(`mcp`) | Bearer なしは 401。2 人の利用者を同時に呼んでも結果が混ざらない。`/mcp/` と未定義のパスも Bearer なしは 401 で、`/healthz` だけ 200。無効なトークンは Tool エラー。1 人が上限に達しても別のトークンは成功する。負荷の実測(`test_80_load.py`)を、複数のトークンでもやり直す |
| Chat | 結合(`chat`) | 未ログインは 401 で、LLM のスタブに要求が届かない。範囲外の文書が回答・出典・LLM への入力に出ない。回答の途中の失効。逐次配信が続くこと |
| nginx | 結合(`api`) | 10.1 の表の全行(`web` は起動済み)。`/healthz`。4 つの View の HTML に `frame-ancestors 'none'`。`api` 停止時に View が 503 で、HTML もアセットも返さない。`next` に `?`・`&` を含む URL |
| 画面 | 単体・モック E2E | 11 章の各画面、`next` の検証(外部 URL・`//`・`\`・別スキーム・`/search/../api/`・`/account/login`)と、要変更での引き継ぎ、`user` に管理画面のリンクが出ない |
| 一連の流れ | スモーク | 管理者が利用者を作る → その利用者が初回変更 → 検索で範囲だけが見える → `/admin/` が 403 |

## 15. 既存設計との差分

既存の版は書き換えない。追従改訂は、次に各文書を改訂するときに行う。

| 文書 | 既存の記述 | 本書での扱い |
| --- | --- | --- |
| api-base-design v0.11 2.3(BAPI-K-4) | Admin API・Search API は認証なし | 5・7・12 章に置き換える |
| 同 BAPI-U-3・BAPI-U-8・HO-41 | Search と同居する Admin の公開範囲、ブラウザ経由の書き込みへの保護なし(受け入れたリスク) | 5.4・5.5・9.3 で解決 |
| 同 2.3 | OpenSearch・Indexer を 127.0.0.1 に公開 | 9.2(公開しない) |
| 同 5.2 | 共通のエラー `code` | `unauthenticated`・`forbidden`・`password_change_required`・`origin_not_allowed`・`setup_incomplete` を足す |
| admin-api v0.7 / v0.8 EP-13 | `web` は `/admin/` の 200 で判定 | `/healthz` に変える |
| 同 EP-03・EP-15 | 登録は中継だけ。中継は到達できる人が使える | EP-03 は中継だけのまま。どちらも `admin` だけ |
| crawler-architecture v0.6 3.1・3.2 | `loreley-sources` の項目 | `registration_id` を足す(3.3・4.4)。Crawler の API の応答には含めない |
| search-api v0.2 1 章(範囲外)、SAPI-K-17 | 認証・認可は範囲外 | 12 章を足す。応答の形は変えないが、`selected` の利用者の `score` は `null` になる |
| mcp-server-architecture v0.3 4.3(MCP-P-26。確定(G1)) | 回数はプロセス全体で毎秒 2 回・連続 10 回。`chat` と外部のエージェントで共有。認証を入れるときに見直す | 13.2。値はトークンごとに移し、全体の上限を別に置く。同時 4 件は変えない |
| mcp-server v0.2 MCP-K-4、mcp-server-architecture v0.3 5.3 | 認証しない。Search API への受け渡しは未決 | 13.2 |
| chat-api v0.1・chat-api-architecture v0.1 6.1 | 認証なし。Host はループバックだけ | 13.3 |
| ui-admin-functions v0.4 AF-23、frontend-architecture v0.8 | 認証・権限は将来。ガードなし | 10・11 章 |
| 各 View のフロントエンド設計・Admin の nginx | location の型 | 10.1 |
| compose・web の README と Dockerfile のコメント | 認証がないので公開しない、という説明 | 9 章に合わせて書き直す(実装の範囲) |

OpenSearch の停止中は、guard が資格情報を確かめられないため、EP-13・14 を含む Admin API の全体が 503 になる。Dashboard で「OpenSearch 異常」は表示できない(admin-api の EP-13 の記述との差分)。

## 16. 本書で決めた主な判断

| ID | 判断 | 理由 |
| --- | --- | --- |
| D1 | すべての View・API でログイン必須。匿名利用の設定は作らない | 要件になく、許可漏れの経路が増える |
| D2 | ロールは `admin`・`user` の 2 つ | 管理操作を細かく分ける要件がない |
| D3 | 閲覧権限は利用者に直接付ける(`all` / 列挙)。グループは作らない | 1 回の GET で最新の権限が分かる。完了条件を満たす最小の形 |
| D4 | ADMIN の通常検索も本人の閲覧範囲に従う。初期管理者は `all` | ロールと閲覧権限の分離 |
| D5 | 索引は `opensearch-init` が作り、文書は `api` だけが書く | 既存の初期化の仕組みに合わせる |
| D6 | セッションと API トークンを `loreley-sessions` に置く | 検証・失効・掃除を 1 つにする |
| D7 | Argon2id は 64 MiB・3 回・並列 4。パスワードは 12 文字以上 | RFC 9106 の省メモリ向けの推奨値。文字種の強制より長さを優先 |
| D8 | セッションは 12 時間固定、`SameSite=Lax`。外部 MCP は利用者ごとの API トークン | 要求ごとの書き込みをなくす。MCP クライアントは固定ヘッダーで使える |
| D9 | 認証・認可は、サブアプリを包む入口で行う | ルートの付け忘れで公開されない |
| D10 | CSRF は Origin の検査 + `SameSite`。トークンは使わない | 既存の Chat と同じ方式で、画面の処理が増えない |
| D11 | 試行制限はユーザー名ごと、メモリ上、60 秒 | 単一プロセスで足り、長いロックによる妨害を避ける |
| D12 | 公開構成で既知の初期パスワードなら、起動はするが全機能を 503 にする | 既存環境からの切り替えも検出できる。安全側に倒す |
| D13 | 公開構成の判定は `LORELEY_PUBLIC_ORIGIN` | バインド先では、TLS プロキシ越しの公開を判定できない |
| D14 | OpenSearch と Indexer のホストへの公開をやめる | 認証の情報を書き換えられる迂回経路になる |
| D15 | OpenAPI は既定で無効のまま。有効時も guard の下 | 公開の判断を増やさない |
| D16 | Search・Chat のアセットは認証しない。Admin のアセットはする | 前者は秘密を含まない。後者は確定要件 |
| D17 | ログイン後の戻り先は `next`。符号化せず末尾に置く | nginx の標準機能だけで実現できる |
| D18 | Chat → MCP → Search は、利用者の資格情報をそのまま渡す | 判定を 1 か所にし、失効がすぐ効く |
| D19 | `mcp` の回数制限をトークンごとにし、全体の上限を別に置く | 1 人の連続呼び出しで、ほかの利用者を止めない |
| D20 | `selected` の利用者には `score` を返さない(`null`) | 許可外の文書の語の有無を推測させない |
| D21 | 閲覧権限を `source_id` と `registration_id` の組で持ち、判定のたびに照合する。EP-19 の `version` にも、応答時点の有効な権限の要約を含める | 保存済みの権限は、削除・再登録がどの順で重なっても、新しいデータソースに効かない。排他の仕組みを足さずに済む。画面で新しく選び足した ID が、一覧を読んだ後に登録し直された場合は防げない(3.3) |

本人のパスワード変更で API トークンも無効になること(5.7)、ユーザー名 `new` の予約(4.1)、2 つの索引の自動作成の禁止(4.3)、`chat`・`mcp` の侵害時のリスクの受け入れ(13.1)も、本書で決めた。

## 17. 未決・提案

| 種類 | 内容 | 確認方法・扱い |
| --- | --- | --- |
| 事実(2026-12-29。メインエージェントが確認) | `nginx:1.30.8-alpine` は `--with-http_auth_request_module` を含む | 解決済み |
| 事実(同上) | `argon2-cffi` 25.1.0 は、`api` と同じ `python:3.12.16-slim-bookworm` に入る。5.1 の値で 1 回約 0.15 秒(arm64) | 解決済み |
| 未決 | amd64 での `argon2-cffi` の導入と所要時間 | CI のイメージのビルドと結合テストで確かめる。1 秒を超えるなら値を見直す |
| 未決 | `mcp` の全体の上限(毎秒 10 回)で OpenSearch の 429 が出ないか | 14.3 の負荷の実測。出るなら全体の値を下げる |
| 未決 | Claude Code が、固定の `Authorization` ヘッダーで仕様 2026-07-28 の要求を送れるか、401 をどう表示するか | 実機で 1 回確かめ、README に書く |
| 提案 | グループ、監査ログの画面 | 別 Issue |
| 提案 | Chat から渡す資格情報を、Search API だけで使える短命のものにする(13.1 のリスクの解消) | 別 Issue |

## 18. 実装フェーズ

1 つの PR にまとめる。同じ段の作業は並行できる。

| 段 | 作業 | 触る場所 | 前提 |
| --- | --- | --- | --- |
| 1 | 土台: スキーマと init、`auth_store`、`identity`、設定、依存ルール | `infra/opensearch`、`apps/api`(`identity`・`infrastructure/auth_store`・`config.py`・`common/concurrency.py`) | — |
| 2a | Auth API と guard、`server`・`main` の組み立て、背景のスレッド | `apps/api`(`auth`・`server`・`main.py`) | 1 |
| 2b | Search の認可 | `apps/api/src/loreley_api/search` | 1 |
| 2c | EP-16〜20、EP-13 の確認先、OpenAPI の書き出しと型生成 | `apps/api/src/loreley_api/admin`、`apps/web/openapi`・生成物 | 1 |
| 2d | `mcp` と `chat` の伝播と認証 | `apps/mcp`・`apps/chat` | なし(6・13 章の契約だけ) |
| 2e | nginx、Dockerfile、エラーページ、`account` アプリ、利用者メニュー、401 の扱い | `apps/web`(`src/admin/features` を除く) | なし(6・10・11 章の契約だけ) |
| 3a | Admin のユーザー画面 | `apps/web/src/admin` | 2c・2e |
| 3b | compose、`.env.example`、結合テストの準備と追加 | `deploy/compose`・`tests/integration`・`scripts` | 2a〜2e |
| 4 | スモーク、README・運用手順 | `apps/web/tests/real-backend`・各 README | 3 |

2a と 2b・2c は `main.py` で合流するので、`main.py` の変更は 2a の担当がまとめる。2b・2c は、`Principal` の受け取り口と、組み立て関数の引数を足すところまでを行う。
