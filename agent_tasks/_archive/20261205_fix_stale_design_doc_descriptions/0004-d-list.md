# 0004 フェーズ 0: D(admin-api-module-structure v0.2 → v0.3)の箇所一覧

作成: 2026-12-05 / 工程: 実施(フェーズ 0)。事実シートは 0003。行番号は D v0.2(1094 行)。調査エージェント(読み取り専用)の報告を、メインエージェントが整理して保存した。抜き取り検証済み: `ClientDisconnect` の実装、`create_admin_router` の引数、`check(url)`、`WEB_DIST` 系 0 件、「admin 実装時」67 行・和集合 72 行。
扱いの記号は 0003 と同じ(i 実装済み / ii 作らなかった / iii 確認事項 / iv 当時の記録 / v #39 / vi 範囲外)。E 番号は 2 章の実在確認。

## 1. 件数の突き合わせ

| 語 | 行数 |
| --- | --- |
| `admin 実装時` | 67(出現 77) |
| `未実装` | 8 |
| 両方を含む行 | 3(L8・L204・L396) |
| 和集合 | 72 行(67+8−3)。0001 の「73」は再現できず(1 行の差の原因は不明) |
| 7 章の全語の和集合 | 91 行(`作成済み` だけに当たる L28・L29・L30 を含む) |

91 行はすべて下表に入っている。語に当たらない追加行は約 40 行(ツリー・図・4.12・8.3 の項目など)。

## 2. 実在確認(E)

- **E1 `admin/`**: 直下 `app.py`・`dependencies.py`・`settings.py`・`openapi_export.py`、`base/{codes,constants,errors}`、`schemas/` 8、`routers/` 8、`services/` 11、`derivation/` 10、`crawler_mapping/{table,translate}`、`failures/{reasons,unavailable}` は実在。
- **E2 `infrastructure/`**: `opensearch/`(14 ファイル。`request_relay.py` を含む)・`crawler_client/`(8)は実在。`probes/` は `__init__`・`http_probe`・`classification`・`config`・`ports` のみ(**`web_dist.py` なし**)。
- **E3 `server/`**: `__init__.py`・`app.py` のみ(**`static_web.py` なし**)。`health/` は `__init__`・`router.py`。
- **E4 作らなかったもの**: `grep -rnE 'WEB_DIST|WebDistProbe|web_dist|static_web|app\.frontend|frontend\(' apps/api/{src,tests,README.md,pyproject.toml,Dockerfile}` は 0 件。
- **E5 `web` の判定**: `config.py:104,132-135,240`(`web_url` 必須・http のみ)、`admin/services/dashboard.py:35,74`(`{web_url}/admin/`)、`probes/ports.py`(`HttpHealthCheck`)、README:14,58,113、テスト `tests/admin/services/test_dashboard.py:214,269`・`tests/admin/routers/test_dashboard_over_http.py:65-123`。
- **E6 `main` と組み立て**: `build_app(config: ApiConfig)`(main.py:78)、`build_lifespan`(:63)、`close_all`(:51)、`main()`=`load_config()`→`configure_logging`→`build_app`→`uvicorn.run(log_config=None, access_log=False)`。`timeout_graceful_shutdown` は未指定(:6,150)。`load_config` は `config.py:253`。`build_admin_dependencies`(`admin/dependencies.py:74`。引数は `settings`・`clock`・`runner`・`readers`・`crawler`・`probes`・`request_relay`)。`create_admin_app(deps, *, openapi_enabled=False)`(`admin/app.py:155`)。クライアントの生成は `build_app` の中。`main` は `opensearchpy`・`urllib3` を import していない。
- **E7 `common/`**: `clock`・`timestamps`・`results`・`concurrency`・`urls`・`probe_outcome`・`request_path`・`logging_setup`・`http/{__init__,errors,handlers,middleware,body}` が実在。
- **E8 ロガー制限**: `common/logging_setup.py:17-24` の `RESTRICTED_LOGGER_NAMES` は 6 つ(`uvicorn.access`・`opensearch`・`opensearchpy`・`opensearchpy.trace`・`opensearchpy.helpers`・`urllib3`)。
- **E9 自動の検査**: `dependency_rules.py` の `FEATURE_PACKAGES={"health","admin"}`、`EXTERNAL_LIBRARY_OWNERS` は割り当て済み(`requests`・`httpx`・`httpx2`・`aiohttp` だけ空)。`test_dependency_rules.py` R6(:474)・R4(:505)、`test_read_only_rules.py` R8 (a)〜(f)、`test_http_rules.py` R9 の `Depends`(:172,307)・R10、`test_derivation_purity_rules.py` R7(D に記載なし)、`tests/common/test_logging_calls.py` R11。
- **E10 テスト**: `fakes/` 8 ファイル、`contract/test_schema_contract.py`、`common/`・`infrastructure/{opensearch,probes}/`・`admin/{derivation,crawler_mapping,failures,services,routers}`・`server/{test_admin_openapi,test_blocking_isolation,test_mounts,test_app,dummy_features}`、`test_config.py`、`test_main.py`(:117 外部へ接続しない、:501 uvicorn の引数)が実在。`tests/conftest.py` に `fixed_clock`(:33)・`inline_runner`(:38)。**`tmp_path` の `web` ディレクトリ用のフィクスチャはない**。`probes/` のテストは `test_classification`・`test_http_probe` のみ(`web_dist` なし)。
- **E11 `ClientDisconnect`**: 実装あり(`common/http/body.py:7,16,56-58`)。WARNING 1 行+400 `invalid_request`。テスト `tests/common/http/test_body.py:180-`(「D 4.12(c)」のコメントあり)。D L419 の「ERROR・500 と推測(未確認)」は外れていた。
- **E12 `pyproject.toml`**: `anyio>=4.16,<5`・`fastapi>=0.143.2,<1`・`opensearch-py>=3.2,<4`・`urllib3>=2.2,<3`。
- **E13 BAPI-U-2**: 0003 の 8 章のとおり。

## 3. 箇所一覧

### 3.1 冒頭・関連文書

| ID | 行 | 該当 | 扱い | 直し方 | E |
| --- | --- | --- | --- | --- | --- |
| D-01 | 3 | 版の行「…admin・infrastructure は未実装で…(AAM-U)が残る」 | iv | 新版の L3 は v0.3 の行にし、v0.2 の行は「以下は v0.2 の記述」として引用して残す | — |
| D-02 | 5 | 前版 v0.1 | i | 前版を v0.2 に | — |
| D-03 | 6 | 位置づけ B=v0.3、C=v0.3、A=v0.2 | i(P-8) | B v0.5、C v0.5、A v0.5 | — |
| D-04 | 7 | 「HO-1〜HO-51。本書に関わるものは HO-39・48・49・51」 | i(P-9) | 「HO-1〜HO-71」。関わる HO に 65・70・71 を足す(0003 の 6 章) | — |
| D-05 | 8 | 実装との関係「admin 実装後のあるべき構成…未実装の部分は『admin 実装時』と明記」 | i | 「実装(`apps/api`)に追従した構成。実装済み・作らなかったもの・実装上の注意は 4.12」 | E1〜E3 |
| D-06 | 12 | v0.2 履歴「v0.1 の『admin 実装時』の記述…は追従していない」 | iv | 変えない。v0.3 の履歴に「v0.3 で直した」 | — |
| D-07 | 18 | v0.1 履歴(4.12 を新設、8.5 の WEB_DIST_DIR を /app/web に) | iv | 変えない | — |
| D-08〜10 | 28,29,30 | 関連表 A=v0.2、B=v0.3、C=v0.3(作成済み) | i | A v0.5、B v0.5、C v0.5。「作成済み」は正しいので残す | — |
| D-11 | 31 | 関連表 E・F=v0.4、「配信の置き場(`WEB_DIST_DIR`)で E と合わせる」 | i・ii | E=v0.5、F=v0.6。文は「型生成の入力(`openapi_export.py`。AAM-P-16)で E と合わせる。配信は `web`(Nginx)」 | E4 |
| D-12 | 32-33 | crawler-module-structure v0.5、indexer v0.4 | vi | 触らない(crawler の最新は v0.7 で #48 の範囲)。記録のみ | — |
| D-13 | 35 | 関連表 `apps/api/`「実装(API 基盤のみ。PR #16)…admin・infrastructure は未実装」 | i | 「実装(基盤 PR #16 と admin 実装)。名前・署名・配置は実装が正(4.12(a))」 | E1,E2 |

### 3.2 1 章・2 章

| ID | 行 | 該当 | 扱い | 直し方 | E |
| --- | --- | --- | --- | --- | --- |
| D-14 | 41 | 「Web UI は同一オリジンで静的配信する(AAM-K-1)」 | ii | 「Web UI は `web`(Nginx)が `/admin/` を配信し、`/api/` を `api` に中継する。ブラウザから同一オリジン(AAM-K-1)」 | E3,E4 |
| D-15 | 43 | 「Admin API と Web UI の静的配信だけ(基盤は実装済み。4.12)」 | ii | 「Admin API だけ(Web UI の配信は `web`)。実装の範囲は 4.12」 | E3 |
| D-16 | 49 | 1 章表 エントリ「クライアントの生成と停止順は admin 実装時」 | i | 現在形。生成は `build_app`、停止は `build_lifespan`・`close_all` | E6 |
| D-17 | 50 | 1 章表 `server`「Web UI の静的配信(SPA フォールバック。admin 実装時)」 | ii | 項目を消し「静的配信はしない(`web` の Nginx)」 | E3 |
| D-18 | 62 | 1 章表 probes「`web` のファイル確認」 | ii | 「`crawler`・`indexer`・`web`・任意コンポーネントの HTTP の `GET` のプローブ」 | E2,E5 |
| D-19 | 65 | 「実装済みなのはエントリ・server・health・common の一部だけ…他は admin 実装時」 | i | 「すべて実装済み。作らなかったものは 4.12(b)」 | E1〜E3,E7 |
| D-20 | 83 | 2.1 図の server ノード「…静的配信(admin 実装時)」 | ii | ノードの文言から消す | E3 |
| D-21 | 102-128 | 2.1 図の線(`iprobe` は Indexer・Crawler だけ) | i | `web`(Nginx)のノードと `iprobe --> Web` を足す | E5 |
| D-22 | 131 | 2.1 注「`create_admin_app(...)`(admin 実装時)…実装済みなのは main・server・health まで」 | i | 現在形。`main` は admin・infrastructure も組み立てる | E6 |

### 3.3 3 章(ツリーとファイル表)

| ID | 行 | 該当 | 扱い | 直し方 | E |
| --- | --- | --- | --- | --- | --- |
| D-23 | 159 | ツリー README「作成済み。admin 実装時に環境変数を足す」 | i | 「作成済み。環境変数は記載済み」 | README.md の「5. 環境変数」 |
| D-24 | 161 | ツリー tests/「architecture/ は実装済み、fakes/・contract/ は admin 実装時」 | i | すべて実装済み | E10 |
| D-25 | 167 | ツリー `common/http/`「本文の上限は admin 実装時」 | i | `body.py` は実装済み | E7 |
| D-26 | 170 | ツリー `admin/`「(機能パッケージ。admin 実装時)」 | i | 注記を消す | E1 |
| D-27 | 178 | ツリー `infrastructure/`「admin 実装時」 | i | 注記を消す | E2 |
| D-28 | 181 | ツリー probes「/healthz のプローブ・web のファイル確認」 | ii | 「HTTP のプローブ(`crawler`・`indexer`・`web`・任意)」 | E2 |
| D-29 | 188 | 表直下「クライアントの生成と停止順は admin 実装時」「実装済みの設定は HOST・PORT・LOG_LEVEL だけ…」(×2) | i | 実装済み。`Settings` は C 7 章の全環境変数、`load_config()`・`ApiConfig`・`build_config`。`build_app(config)` | E6 |
| D-30 | 189 | 表 common「現在は uvicorn.access だけ」「**admin 実装時に追加**: clock.py…http/body.py」 | i | 「実装済み」に統合。制限対象は 6 つ | E7,E8 |
| D-31 | 190 | 表 server「`static_web.py`(静的配信と SPA フォールバック。admin 実装時)」 | ii | 行から削除(P-5 でも消す対象) | E3,E4 |
| D-32 | 192-201 | 表(他の行) | vi | 表にないファイルは 5 章。直さず一覧のみ(P-5) | E1,E2 |
| D-33 | 202 | 表 probes「`web_dist.py`(`index.html` の確認。C 6.3)」 | ii | 削除 | E2,E4 |
| D-34 | 204 | 3 章注「基盤が実装済み…admin・infrastructure は未実装…`opensearch-py`・`urllib3`・`anyio` は admin 実装時に足す」 | i | 実装済み。3 つとも `pyproject.toml` にある | E12 |
| D-35 | 206 | 3 章注 README「作成済み。…C 7.2 の一覧と既定値は admin 実装時に足す」 | i | 記載済みにする | README.md |

### 3.4 4.1〜4.3

| ID | 行 | 該当 | 扱い | 直し方 | E |
| --- | --- | --- | --- | --- | --- |
| D-36 | 216 | 4.1 `config.py`「実装済みの設定は HOST・PORT・LOG_LEVEL だけ」「**admin 実装時に追加**: C 7.1 の環境変数と起動時検証」 | i | 実装済み。`WEB_URL`(必須・http のみ・パスなし)を含み、`WEB_DIST_DIR` はない | E5,E6 |
| D-37 | 216 | 同「`ApiConfig`…現案のまま admin 実装時に作る」 | i | 実装済み。`load_config()`、設定 dataclass 4 つ | E6 |
| D-38 | 216 | 同「`common/urls.py`(純粋。admin 実装時)」 | i | 実装済み | E7 |
| D-39 | 217 | 4.1 `main.py`「`config.py` は admin 実装時に…参照する(R12)」 | i | 現在形 | E9 |
| D-40 | 217 | 同「実装済みの手順は 1・2・5 の `create_app`・6 で、3・4・`create_admin_app` は admin 実装時」 | i | 手順 1〜6 すべて実装済み。`main()` は `load_config`→`configure_logging`→`build_app(config)`→`uvicorn.run`。手順 3・4 は `build_app` の中 | E6 |
| D-41 | 218 | 手順 1「admin 実装時に `load_cfg…` → `ApiConfig`」 | i | 現在形 | E6 |
| D-42 | 219 | 手順 2「`opensearch`・`opensearchpy`・…を足す」 | i | 足してある | E8 |
| D-43 | 220 | 手順 3「(admin 実装時)各 `infrastructure` の生成関数…」 | i | 実装済み。D の記述(`OpenSearchRequestRelay(config, *, ca_certs=resolve_ca_certs(config))`)は実装と一致 | E6 |
| D-44 | 221 | 手順 4「(admin 実装時)Reader・クライアント…`AdminDependencies`」 | i | 実装済み。`build_admin_dependencies(…)` の引数は E6 | E6 |
| D-45 | 222 | 手順 5「`create_admin_app` のマウントと `lifespan` は admin 実装時」 | i | `mounts=[SubAppMount(ADMIN_API_PREFIX, create_admin_app(deps, openapi_enabled=…))]`、`lifespan=build_lifespan(closers)` | E6 |
| D-46 | 222 | 同「静的配信は admin 実装時(`server/static_web.py`)」 | ii | 文を消す | E3,E4 |
| D-47 | 224 | 停止「基盤は閉じる資源がないので `lifespan` を渡していない」 | i | 現在は `lifespan=build_lifespan(closers)` を渡す | E6 |
| D-48 | 225 | 「…落ちていても起動する(C 8.4。admin 実装時)」 | i | 現在形。`test_main.py:117` | E10 |
| D-49 | 226 | 「生のクライアントは各生成関数が作る(admin 実装時)」 | i | `connection.py`・`http_client.py`・`http_probe.py` に加え `request_relay.py` も。`main` は `opensearchpy`・`urllib3` を import していない | E6 |
| D-50 | 230 | 4.2 `server` (4)「Web UI を `/admin/` で静的配信し…(admin 実装時。`app.frontend()`。BAPI-P-2。BAPI-U-1)」「静的アセットと `/healthz` には付けない」 | ii | (4)を消す。`no-store` の文は `/admin/` に触れず `/api/` の応答にだけ付ける(FX-18) | E3,E4 |
| D-51 | 237 | 4.2「入れ子は未検証。`FastAPI(root_path=…)`(BAPI-U-2)」 | iii | 状態は未決のまま(P-7) | E13 |
| D-52 | 243 | 4.3 入口 `create_admin_router(deps) -> APIRouter` | i | 実装は個別のサービスを受ける(`admin/routers/__init__.py:28`。R4 の循環の回避。`admin/dependencies.py` の docstring)。「実装で確定」として直す | E6 |

### 3.5 4.5〜4.11

| ID | 行 | 該当 | 扱い | 直し方 | E |
| --- | --- | --- | --- | --- | --- |
| D-53 | 282 | 4.5 表 `dashboard`「プローブ(`probe` の枠)、`web_dist`」 | ii | 「プローブ(`probe` の枠。`web` も `{WEB_URL}/admin/` の HTTP 確認)」 | E5 |
| D-54 | 356 | 4.10 責務「…`web` のファイル確認(C 6.3)」 | ii | 「`web` の HTTP 確認(`{WEB_URL}/admin/`。C v0.5 の 6.3)」 | E5 |
| D-55 | 357 | 4.10 入口「`WebDistProbe.check(directory)`…`services.dashboard` が直接呼ぶ(R9 の明示の例外)」。同じ行「`HttpHealthProbe.check(url, timeout)`」 | ii と i | 前半を削除し、`web` は `HttpHealthProbe` を `probe` の枠で使う(リダイレクト非追従、末尾 `/` 必須)。後半は署名を実装の `check(url)` に(タイムアウトは `HttpProbeConfig`) | E3,E5,E6 |
| D-56 | 364 | 4.11 責務「実装済み(基盤)は `logging_setup.py` と `http/`。それ以外は admin 実装時に追加(4.12(b))」 | i | すべて実装済み | E7 |
| D-57 | 370 | 4.11 `logging_setup.py`「基盤の対象は `uvicorn.access` だけで…導入時に足す」 | i | 制限対象は 6 つ | E8 |
| D-58 | 374 | 4.11 `handlers.py`「`body.py` は admin 実装時」 | i | 実装済み | E7 |
| D-59 | 376 | 4.11 `body.py`「(admin 実装時): 本文の読み取りと 1 MiB の上限」 | i | 実装済み(`MAX_REQUEST_BODY_BYTES`)。`ClientDisconnect` の処理もここ(D-85) | E11 |

### 3.6 4.12

| ID | 行 | 該当 | 扱い | 直し方 | E |
| --- | --- | --- | --- | --- | --- |
| D-60 | 379 | 見出し「基盤の実装状況と admin 実装時に追加するもの(HO-51)」 | ii | 見出しだけ変える(「実装状況・作らなかったもの・実装上の注意(HO-51)」)。節番号と (a)(b)(c) の符号は保つ(実装のコメントが「D 4.12(c)」を参照) | — |
| D-61 | 381 | 導入文「本書は admin 実装後のあるべき構成…(b) admin 実装時に追加するもの」「確認は 2026-11-23。`uv run pytest` は 310 passed」 | i と iv | 構成の文は新しい分類に直す。2026-11-23 の確認記録(FastAPI 0.165.0・Starlette 1.10.0・310 passed)は当時の記録として残す | — |
| D-62 | 387 | (a) main「`build_app()`…`create_app(routers=[create_health_router()], …)`」 | i | `build_app(config)`。admin のマウントと `lifespan` も含む | E6 |
| D-63 | 388 | (a) config「`Settings`(HOST・PORT・LOG_LEVEL)・`load_settings()`」 | i | `Settings`(C 7 章の全環境変数)・`load_settings()`・`load_config()`・`ApiConfig`・`build_config` を足す | E6 |
| D-64 | 391 | (a) common「`logging_setup.py`、`http/`」 | i | `clock`・`timestamps`・`results`・`concurrency`・`urls`・`probe_outcome`・`request_path`・`http/body` を足す | E7 |
| D-65 | 392 | (a) tests/「`architecture/`(3 ファイル)、`common/`…」 | i | `test_read_only_rules.py`・`test_derivation_purity_rules.py`・`fakes/`・`contract/`・`infrastructure/`・`admin/`・`server/` の追加ファイル | E9,E10 |
| D-66 | 393 | (a) 自動の検査「R5 の所有者(基盤は所有者なし)」 | i | R4・R6・R7・R8・R9 の `Depends` も実装済み。R5 は割り当て済み | E9 |
| D-67 | 396 | (b) 見出し「admin 実装時に追加するもの(基盤は未実装。D はこれらを含む構成を示している)」 | ii | 「(b) 作らなかったもの・形を変えたもの」に改める | — |
| D-68 | 400 | (b) `admin/` と組み立て(`create_admin_app(deps)`、`SubAppMount`、`FEATURE_PACKAGES`) | i | (a) へ移す | E6,E9 |
| D-69 | 401 | (b) `infrastructure`(R5 の所有者の割り当て) | i | (a) へ移す。割り当て済み | E2,E9 |
| D-70 | 402 | (b) common の残り | i | (a) へ移す | E7 |
| D-71 | 403 | (b) 入力・エラーの規約(厳密 JSON…422 の `exclusive` と Admin 固有の値) | i と iii | (a) へ移す。`exclusive`・`config_invalid` は `admin/base/codes.py:31-40`。個々の入力規約は `request_input.py` とテストの存在までしか見ていない(項目ごとには未精査)。実在した部分だけ「実装済み」と書く | — |
| D-72 | 404 | (b) 設定「C 7 章の環境変数(…`WEB_DIST_DIR`、`OPENAPI_ENABLED` ほか)…実装済みは HOST・PORT・LOG_LEVEL だけ」 | i と ii | `OPENAPI_ENABLED` は `config.py:116` で実装済み。`WEB_DIST_DIR` は作らなかった(`WEB_URL` に置換) | E4,E5 |
| D-73 | 405 | (b) 静的配信「`/admin/` の配信と SPA フォールバック(`server/static_web.py`)、`WEB_DIST_DIR`」 | ii | 「作らなかったもの」に移す。理由は `web` の Nginx(G4-1。HO-59・HO-65) | E3,E4 |
| D-74 | 406 | (b) OpenAPI「`admin/openapi_export.py`、`OPENAPI_ENABLED`」 | i | (a) へ移す | `openapi_export.py`、`config.py:116` |
| D-75 | 407 | (b) ロガーの制限 | i | (a) へ移す | E8 |
| D-76 | 408 | (b) 検査(許可表の行、R4・R6、`test_read_only_rules.py`、R9 の `Depends`、R7 の import) | i | (a) へ移す。全項目に実在あり | E9 |
| D-77 | 409 | (b) テスト | i | (a) へ移す | E10 |
| D-78 | 410 | (b) 依存パッケージ | i | (a) へ移す | E12 |
| D-79 | 412 | (c) 見出し「(admin 実装時の前提)」 | i | 「(実装上の注意)」。符号 (c) は保つ | — |
| D-80 | 414 | (c) サブアプリの lifespan「実行されない」 | i | 現在形のまま(`tests/server/test_mounts.py:388,416`) | E10 |
| D-81 | 415 | (c) OpenAPI の生成元 `create_admin_app(...).openapi()` | i | 実装済み(`openapi_export.py`、`admin/app.py:155,163`) | — |
| D-82 | 416 | (c) 素の `FastAPI(...)` | i | 現状どおり(`test_http_rules.py` が強制) | E9 |
| D-83 | 417 | (c) OpenAPI の 422「400 の共通エラースキーマを宣言し 422 の宣言を除く」 | i | 実装済み(`admin/app.py:100-110` の `_adjust_openapi`)。時制だけ直す。テスト `tests/admin/test_openapi.py` | — |
| D-84 | 418 | (c) 保証の範囲(`StreamingResponse` などの限界) | iii | 変えない | — |
| D-85 | 419 | (c) `ClientDisconnect`「ERROR ログ・500 になると推測(未確認。基盤にコードもテストもない)」 | i(書き換え) | **推測が外れていた**。推測の文を消し、「実装済み: WARNING 1 行+400 `invalid_request`(`common/http/body.py`)。テスト `tests/common/http/test_body.py`」。P-4 の「時制だけ」では足りないが、ファイルで確かめた事実なので「実装済み」と書ける | E11 |
| D-86 | 420 | (c) 孤立サロゲート | iii | 変えない | — |
| D-87 | 421 | (c) ロガー制限・所有者「ライブラリの導入時に足す」 | i | 「足した」に直す | E8,E9 |

### 3.7 5 章・6 章

| ID | 行 | 該当 | 扱い | 直し方 | E |
| --- | --- | --- | --- | --- | --- |
| D-88 | 600 | 5.5 図 `participant web as probes/WebDistProbe` | ii | 参加者を消す | E3 |
| D-89 | 605 | 5.5 図 `par`「crawler・indexer・設定された任意コンポーネント」 | ii | `web` を足す(`http->>check(URL)`) | E5 |
| D-90 | 613 | 5.5 図 `svc->>web: check(WEB_DIST_DIR)(同じ呼び出しの中で)` | ii | 行を消す | E4 |
| D-91 | 726 | 5.9 冒頭「実装済みなのは `load_settings`・…で、infrastructure・admin の手順は admin 実装時」 | i | すべて実装済み | E6 |
| D-92,93 | 734,735 | 5.9 図 `infra`・`admin` の「admin 実装時」 | i | 注記を消す | E6 |
| D-94 | 739-740 | 5.9 図 `load_settings()` / `Settings` | i | `load_config()` / `ApiConfig` | E6 |
| D-95 | 741 | 5.9 図「urllib3 は admin 実装時に足す」 | i | 足してある | E8 |
| D-96 | 751 | 5.9「基盤の `build_app()` は外部に接続しないことをテストで確認している」 | i | 「基盤の」を外す。`test_main.py:117` | E10 |
| D-97 | 752 | 5.9「OpenAPI の書き出し(admin 実装時)は `admin/openapi_export.py`」 | i | 実装済み(`python -m loreley_api.admin.openapi_export <出力パス>`)。AAM-U-7 の状態は変えない | E1 |
| D-98 | 800 | 6 章冒頭「基盤で実装済みの検査は…R5 の所有者の割り当ては admin 実装時」 | i | すべて実装済み | E9 |
| D-99 | 808 | R5「基盤の `EXTERNAL_LIBRARY_OWNERS` はすべて空…admin 実装時に割り当てる」 | i | 割り当て済み。空は `requests`・`httpx`・`httpx2`・`aiohttp` だけ | E9 |
| D-100 | 812 | R9「例外: `WebDistProbe.check`…は `services.dashboard` が直接呼ぶ」「`Depends` の関数は admin 実装時。AAM-U-9」 | ii と i | 例外の文と根拠欄の「6.3」を消す(`web` も `probe` の枠を通る)。`Depends` の検査は実装済み | E9 |
| D-101 | 821 | 許可表 `main`「`admin`(入口。admin 実装時)、`infrastructure.*`(生成の入口。admin 実装時)」 | i | 注記を消す | E9 |
| D-102 | 822 | 許可表 `config`(×2。最後の括弧) | i | 注記を消し、最後の括弧は現状に合わせて削除 | E9 |
| D-103 | 825 | 許可表 `admin` 直下「(…。admin 実装時)」 | i | 注記を消す | E1 |

### 3.8 7 章・8 章

| ID | 行 | 該当 | 扱い | 直し方 | E |
| --- | --- | --- | --- | --- | --- |
| D-104 | 841 | 7 章冒頭「実装済みなのは基盤のテストで、それ以外は admin 実装時」 | i | すべて実装済み | E10 |
| D-105 | 848 | 7.1 `dependency_rules.py`「実装済み: R1〜R3・R12・R5(基盤は空)。admin 実装時に R4・R6…を足す」 | i | R1〜R6・R12・R5(ファイル単位の例外つき)が実装済み | E9 |
| D-106 | 850 | 7.1 `test_read_only_rules.py`「(admin 実装時)R8…(f)(実装済み)」 | i | 注記を消す | E9 |
| D-107 | 851 | 7.1 `test_http_rules.py`「`Depends` の関数の検査は admin 実装時」 | i | 実装済み | E9 |
| D-108 | 852 | 7.1 `fakes/`「(admin 実装時。…`dummy_features.py`…)」 | i | 注記を消す。8 ファイルが実在 | E10 |
| D-109 | 861 | 7.1 `contract/`「(admin 実装時)」 | i | 注記を消す | E10 |
| D-110 | 863 | 7.1 `common/`「実装済み: http…。admin 実装時: timestamps・results・concurrency・urls・http/body」 | i | すべて実装済みに統合 | E10 |
| D-111 | 864 | 7.1 `infrastructure/`「(admin 実装時)」 | i | 注記を消す | E10 |
| D-112 | 867 | 7.1 probes のテスト「…非追従・本文を読まない・web_dist」 | ii | `web_dist` を消す。`web` の確認は `admin/services/`・`admin/routers/` のテスト(`test_dashboard.py`・`test_dashboard_over_http.py`)で確かめる | E5,E10 |
| D-113 | 868 | 7.1 `admin/`「(admin 実装時)」 | i | 注記を消す | E10 |
| D-114 | 875 | 7.1 `server/`「静的配信・`OPENAPI_ENABLED`・枠の分離は admin 実装時」 | ii と i | 静的配信は作らなかった(テストもない)。`OPENAPI_ENABLED` は `test_admin_openapi.py`、枠の分離は `test_blocking_isolation.py` | E10 |
| D-115 | 882 | 7.2 偽物「偽物はすべて admin 実装時に作る」 | i | 作成済み | E10 |
| D-116 | 894 | 7.2 注「…型検査(実装時)で確かめる」 | i | `tests/fakes/protocol_conformance.py`・`test_in_memory_readers_protocols.py` がある。確認済みと書ける | E10 |
| D-117 | 911 | 7.3 の 10「`admin/services/`(`web`・…)」 | iii | 変えない(実装と矛盾しない) | E5 |
| D-118 | 912 | 7.3 の 11「本文なし POST の現状の記録は admin 実装時」 | i | 実装済み(`tests/admin/routers/test_crawl_operations.py:192-209`) | — |
| D-119 | 915 | 7.3 の 14(×2) | i | 実装済み。`tests/common/test_concurrency.py`、`tests/server/test_blocking_isolation.py:90,126` | E10 |
| D-120 | 916 | 7.3 の 15「サブアプリ側は `OPENAPI_ENABLED=true` で JSON だけ。admin 実装時」 | i | 実装済み。`tests/server/test_admin_openapi.py` | E10 |
| D-121 | 922 | 7.4「固定時計・`InlineRunner`・`tmp_path` の `web` ディレクトリは admin 実装時」 | i と ii | 固定時計と `InlineRunner` は `conftest.py` に実装済み。`web` ディレクトリのフィクスチャは作らなかったので消す | E10 |
| D-122 | 923 | 7.4「`admin/routers/`(admin 実装時)」 | i | 注記を消す | E10 |
| D-123 | 936 | 8.1 v0.2 の事実「…EP-15 の中継の層は未実装」 | iv | 変えない | — |
| D-124 | 937 | 8.1 基盤追従の事実「`apps/web/` は存在しない。admin・infrastructure は未実装」 | iv | 変えない(2026-11-23 時点の確認記録) | — |
| D-125 | 939 | 8.1 確認していないこと(1)「`app.frontend()`…(BAPI-U-1)」 | ii | 項目を消す(BAPI-U-1 は消滅。後継 HO-58) | E4 |
| D-126 | 939 | 同(2)「`ClientDisconnect` の挙動(4.12(c))」 | i | 確認済みなので消す(D-85) | E11 |
| D-127 | 939 | 同(3)「admin・infrastructure のテスト(未実装)」 | i | 項目を消す | E10 |
| D-128 | 939 | 同(4)「入れ子・`FastAPI(root_path=…)`・`servers`・`paths`(BAPI-U-2)」「`anyio` の他の版」「AAM-U-3 の網羅」 | iii | 状態は保つ。BAPI-U-2 は `servers`・`paths` 確認済み、入れ子と `root_path` は未検証と書く(P-7。A v0.5 と同じ内容) | E13 |
| D-129 | 947 | 8.2 AAM-K-1「Web UI は同一オリジンで静的配信する(CORS 不要)」 | ii | 「`web` が配信し同一オリジン」に直す。出典に「配信担当の変更はユーザー指示 2026-11-26。0003。HO-2・HO-59」(8.2 は全項目が `-K-`=確定で区分の列がないため出典欄に足す) | — |
| D-130 | 961 | 8.3 AAM-P-3「`server`: …静的配信(admin 実装時)…」(区分欄に「フォールバック: BAPI-P-2」) | ii | 内容から静的配信を外す。区分は変えず、注に「フォールバックは `web` の Nginx に移った(G4-1。HO-59)」 | E3 |
| D-131 | 963 | 8.3 AAM-P-5「`WebDistProbe.check` だけはハンドラから直接呼ぶ(R9 の明示の例外。C 6.3)」 | ii | 例外の文を消し、訂正の注(区分は承認済みの案のまま。P-1。G4-4) | E5 |
| D-132 | 970 | 8.3 AAM-P-12「urllib3 の `/healthz` と `web` は `infrastructure/probes`」 | ii | 「urllib3 の `GET`(`/healthz` と `web` の `/admin/`)は…」 | E5 |
| D-133 | 972 | 8.3 AAM-P-14「`ApiConfig` にする(admin 実装時。基盤は `Settings` を `main` が直接使う)」 | i | 現在形。`load_config()` | E6 |
| D-134 | 986 | 8.3 AAM-P-28「指定するかと値は実装時に決める」 | i | 実装済み: 未指定(`main.py:6,150`)。区分は変えない | E6 |
| D-135 | 996 | 8.4 AAM-U-2「BAPI-U-2 の残りも、admin 実装時に A 10.4 で確認する」 | iii | 状態は変えず、`servers`・`paths` は確認済みと時制を直す(A v0.5 と合わせる) | E13 |
| D-136 | 995,997,998,1001,1002 | 8.4 AAM-U-1・3・4・7・8「決める場所」が「実装時」 | iii | 状態と「決める場所」は変えない(Q2) | — |
| D-137 | 1003 | 8.4 AAM-U-9「実装時(admin 実装時)」。内容「ここで決めるのは `Depends` の検査」 | iii | 状態と列は変えない。内容の文は検査が実装済みになったので時制を直す | E9 |
| D-138 | 1004-1005 | 8.4 AAM-U-10・11(確認済み) | iv | 変えない | — |
| D-139 | 1022 | 8.5 C 7.2 の注「`WEB_DIST_DIR` の既定(`/app/web`。AAA-P-43。G3-16)」「本書は 4.10(`web_dist.py`)で使う」 | ii | 現行の対応表の性格なので、「C 7.2: `WEB_URL`(`web` の確認先。AAA-P-43 は廃止)。本書は 4.10 で使う」に直す(C v0.5 の 7.2 と揃える) | E4 |
| D-140 | 1057 | 8.6 依頼 6「A 4 は『既定 `/app/web`(C 7.2。AAA-P-43)』に更新済み(R4 I-3)」 | iv | 当時の記録として残す。追記するなら「(v0.x 追記: A v0.5 で `WEB_URL` に置換)」 | — |
| D-141 | 1075 | 8.7 AAM-P-5「`web` の確認だけ枠に渡さない例外(R9)」 | iv | ゲート3で確認した点の記録として残し、注に「G4-4 で `web` も枠を通る形に変わった」 | — |

## 4. 4.12 の組み直し案

見出し「4.12 実装状況・作らなかったもの・実装上の注意(HO-51)」。節番号と (a)(b)(c) の符号は保つ(実装のコメント `admin/app.py`・`admin/openapi_export.py`・`tests/admin/test_openapi.py`・`tests/common/http/test_body.py` が「D 4.12(c)」を参照。D 内も L35・L224・L364・L375・L752・L800・L808・L813・L814・L939 から参照している)。

- **導入文**: 「本書は実装(`apps/api`)に追従した構成を示す。(a) 実装済み、(b) 作らなかったもの・形を変えたもの、(c) 実装上の注意に分ける。」2026-11-23 の確認記録(FastAPI 0.165.0・Starlette 1.10.0・310 passed)は当時の記録として残す。
- **(a) 実装済み**(範囲と内容の表): `main`・`config`(D-62・63)/`server`・`health`/`common`(D-64)/`admin`(直下 4 ファイルと 7 つのサブパッケージ。EP-01〜15)/`infrastructure`(`opensearch`(`request_relay.py` を含む)・`crawler_client`・`probes`)/設定・OpenAPI(C 7 章の環境変数、`OPENAPI_ENABLED`、`openapi_export.py`)/ロガーの制限(6 つ)/依存パッケージ(`anyio`・`opensearch-py`・`urllib3`)/`tests/`(D-65)/自動の検査(R1〜R12。R4・R6・R7・R8・R9 の `Depends`・R5 の所有者の割り当てを含む)/そのほか `Dockerfile`・`README.md`・`pyproject.toml`・`uv.lock`。
- **(b) 作らなかったもの・形を変えたもの**(項目・内容・理由): (1) `server/static_web.py` は作らない(配信は `web` の Nginx。G4-1、HO-59・HO-65)。(2) `probes/web_dist.py`・`WebDistProbe`・R9 の「直接呼び出し」の例外は作らない(`web` は `HttpHealthProbe` で `{WEB_URL}/admin/` を `probe` の枠で並行確認。G4-4・HO-55)。(3) `WEB_DIST_DIR`(既定 `/app/web`。AAA-P-43)は作らず、`WEB_URL`(必須。http のみ・パスなし)に置換。(4) `app.frontend()` による配信は作らない(BAPI-U-1 は消滅。後継 HO-58)。(5) 形を変えたもの: `create_admin_router(deps)` は個別のサービスを受ける形(R4 の循環の回避)、`HttpHealthProbe.check(url, timeout)` は `check(url)`(タイムアウトは `HttpProbeConfig`)。
- **(c) 実装上の注意**: 現行 8 項目(L414〜L421)を残し、見出しだけ「実装上の注意」。内容の変更は 4 点: L417(OpenAPI の 422)を「実装済み」/`ClientDisconnect` の項を実装結果に(D-85)/L421(ロガー制限と所有者)を「足した」/L412 の見出しの括弧。

## 5. D 3 章のファイル表のずれ(P-5。直さず #39 に引き継ぐ)

- **表にあるが実在しない**: `server/static_web.py`、`infrastructure/probes/web_dist.py`(HO-65 の対象なので #54 で消す)。
- **実在するが表にない**(`__init__.py` を除く): `admin/schemas/request_bodies.py`、`admin/services/crawler_relay.py`、`admin/services/crawler_responses.py`、`admin/services/job_brief.py`、`admin/derivation/delete_rerun.py`(HO-70=#39)、`admin/derivation/document_view.py`、`infrastructure/opensearch/reading.py`、`infrastructure/opensearch/responses.py`、`infrastructure/probes/ports.py`(0002 の P-5 の 7 件に `request_bodies.py`・`probes/ports.py` が加わる)。
- **7.1 のテストの木にないもの(参考)**: `tests/architecture/test_derivation_purity_rules.py`、`tests/fakes/{fake_request_relay,protocol_conformance,self_signed_certificate}.py` と `test_fake_*_protocol.py`・`test_in_memory_readers_protocols.py`、`tests/server/{test_admin_openapi,test_blocking_isolation}.py`、`tests/admin/{test_app,test_openapi,test_openapi_export,factories,conftest,write_requests}.py` ほか、`tests/{api_config,timing,openapi_structure,secret_assertions}.py`。

## 6. D の冒頭・関連文書の表の参照版(P-8)

| 場所 | v0.2 の現状 | v0.3 で揃える |
| --- | --- | --- |
| L5 前版 | v0.1 | v0.2 |
| L6 | B=v0.3、C=v0.3、A=v0.2 | B=v0.5、C=v0.5、A=v0.5 |
| L28〜30 | A=v0.2、B=v0.3、C=v0.3 | A=v0.5、B=v0.5、C=v0.5 |
| L31 | E・F=v0.4 | E=v0.5、F=v0.6 |
| L32 | crawler-module-structure v0.5 | 触らない(最新は v0.7。#48 の範囲。記録のみ) |
| L33 | indexer-module-structure v0.4 | 触らない(最新で一致) |
| 本文の旧版名 | L1046・L1063・L1064「A v0.2」、L1017・L1029「C v0.3」、L933 の crawler・indexer の版 | 変えない(当時の記録) |

## 7. 本フェーズで決めたこと(プランの前提の範囲内)

1. D-85(`ClientDisconnect`)は推測が外れていたので「実装済み」に書き換える(ファイルで確かめた事実。P-4)。
2. D-52(`create_admin_router` の形)・D-55 後半(`check(url)` の署名)は語に当たらない食い違いだが、「admin 実装時に追加するもの」の実装結果なので 4.3・4.10 を実装に合わせて直す。
3. D-139 は直す(C v0.5 の 7.2 と揃える)。D-140・D-141 は当時の記録として残し、注だけ足す。
4. D-71 は、実在を確かめられた部分だけ「実装済み」と書き、項目ごとの検査はしていないので入力規約の個別の記述は変えない。
5. D-32・P-5 のファイル表のずれは直さない(一覧は 5 章。#39 に引き継ぐ)。

## 8. 未確認

- D の「310 passed」の再確認は未実施(`pytest` を再実行していない。当時の記録として残す)。
- D-71 の入力規約の項目ごとの実装。
- 0001 の「73」と今回の 72 の差(1 行)。
