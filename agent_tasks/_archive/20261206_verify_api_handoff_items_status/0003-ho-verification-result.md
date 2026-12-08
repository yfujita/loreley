# 0003 HO-1〜HO-72 の照合結果(フェーズ 1)

作成: 2026-12-06 / 基準: main 0808ca2eb387c1f547fadfa8a2200deb1653c961 のブランチ `docs/issue-80-verify-api-handoff-status` / 照合の基にした版: `api-base-design-v0.7.md`
実施: 調査用サブエージェント 5 体(G1〜G5。読むだけ)の報告を、メインエージェントが集約。変更と判定した行と緊急度が「高」の行の根拠のうち、下の「メインの再確認」の項目は自分で開いて確かめた。

## 1. 結果の要約

- 72 件を照合した(G1=15、G2=11、G3=16、G4=20、G5=10。重複・漏れなし)。**一致 59、変更 13、確認不能 0**。
- **状態の語が変わる(6 件)**: HO-9(未対応→一部対応)、HO-36・37・38(未対応→対応済み)、HO-42(未対応→一部対応)、HO-52(未対応→対応済み。必須の 2 点が完了。任意の 2 点は未実施と明記)。
- **語は同じで記述を更新する(7 件)**: HO-40・41(「対応済み(`api` について。`web` への適用が残る)」→「対応済み」。`api`・`web` の両方)、HO-45・46・54・58(末尾の古い一文の差し替え)、HO-71(別 Issue の状態の追記)。
- 状態を変えない主な HO: HO-2〜4(SD v0.10 でも未反映)、HO-6(一部対応のまま)、HO-12(判断が分かれたが未対応のまま)、HO-21・27(境界例だが対象の文書が未更新で未対応のまま)、HO-47・48(実装時確認の一覧に未確認が残る)、HO-50(ユーザー判断待ち)、HO-60(一部対応のまま。`ComponentId` の説明文が未更新)。

## 2. 版の表(照合時の最新版)

`/private/tmp/claude-501/s/232969074937/scratchpad/latest-versions.md` のとおり(PD v0.21、SD v0.10、A v0.7、B v0.6、C v0.6、D v0.4、E v0.6、F v0.7、機能設計 v0.4、admin-view v0.3、DS v0.2、画面仕様=dashboard v0.2・documents v0.2・jobs v0.2・opensearch v0.3・sources v0.3、crawler-api v0.6、crawler-architecture v0.6、crawler-module-structure v0.7、indexer-api v0.10、indexer-architecture v0.11、search-index v0.10 ほか)。

## 3. 照合結果(72 行)

区分の略: 「実」=実装・ファイルを読んで確かめた事実(ユーザーの確認ではない)、「文」=文書を読んで確認(ユーザーの確認ではない)、「決」=ユーザー決定(状態欄に日付・出典あり)。確認日はすべて 2026-12-06。行番号・節は照合時のもの。

| HO | 対象 | 照合先 | 旧状態 | 判定 | 新状態 | 根拠(要約) | 区分 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| HO-1 | SD §7.3 | SD v0.10 §7.1・§7.3・§12.5 | 対応済み | 一致 | 対応済み | v0.7 の根拠が今も成り立つ(「反映していない点」も同じ) | 文 |
| HO-2 | SD §7.2 | SD v0.10 §7.2・§7.1 末尾 | 未対応 | 一致 | 未対応 | `web` が独立コンテナ(Nginx)であることが SD に未反映(§7.2 は「APIと同居してもよい」のまま)。A・B・C・D 側は対応済み(HO-59・60・65) | 文 |
| HO-3 | SD §7.5・§12.1 #5 | SD v0.10 | 未対応 | 一致 | 未対応 | Web UI の技術スタックが未決定のまま | 文 |
| HO-4 | SD §14.4 | SD v0.10 §14.4 の 3 | 未対応 | 一致 | 未対応 | 「通常は成功として扱う」のまま(§14.4 の 6 だけ変更) | 文 |
| HO-5 | SD §14.2 | SD v0.10 §14.2・§14.4 の 6 | 対応済み | 一致 | 対応済み | 6 経路の行・§14.4 の 6 が反映済み。「反映していない点」(§3.6・突合ジョブの行)も同じ | 文 |
| HO-6 | PD §4.6 ほか | PD v0.21 §4.6・改訂履歴・§9.1・§9.2 #13 | 一部対応 | 一致 | 一部対応 | AF-17 は反映済み。AF-18・AF-3 の `rewrite_mode` は PD が「別の改訂」と明記 | 文 |
| HO-7 | PD §3・§4 | PD v0.21 §2・§3・§4・§6.1 | 対応済み | 一致 | 対応済み | v0.7 の根拠が今も成り立つ | 文 |
| HO-8 | crawler-api §4.7 | crawler-api v0.6 §4.7・CAPI-P-19 | 未対応 | 一致 | 未対応 | 「Admin API が 2xx だけ読む」が未反映 | 文 |
| HO-9 | crawler-api CAPI-U-1・3・5・6・10 | crawler-api v0.6 §5.4・冒頭 | 未対応 | **変更** | **一部対応** | U-10 は v0.6 で解消(ユーザー承認 2026-12-05)。U-1・3・5・6 は未決のまま | 文・決(U-10) |
| HO-10 | crawler-api 4.4.3 | crawler-api v0.6 §4.4.3・CAPI-P-20 | 未対応 | 一致 | 未対応 | 「順序の帰結」の文言が v0.4〜v0.6 で同一 | 文 |
| HO-11 | crawler-api 3.3・4.4、connector-file-system | crawler-api v0.6・connector-file-system v0.3 §2.2 | 未対応 | 一致 | 未対応 | `message` の照合方式の注意書きが未反映 | 文 |
| HO-12 | crawler-api 4.1 | crawler-api v0.6 §4.1・CAPI-P-26 | 未対応 | 一致 | 未対応 | 番兵値の記述は HO 作成前からあるが、「契約として維持する」は未反映。(1) だけ数えれば一部対応とも読めるが、HO の追記の中身は (3) と読み未対応のまま | 文 |
| HO-13 | crawler-architecture 11 章・crawler-api 4.3 | 同 v0.6、実装 `config.py:213`・`compose.yaml:182` | 未対応 | 一致 | 未対応 | 環境変数名が設計書に未記載(実装・README にはある) | 実・文 |
| HO-14 | indexer-api §1・K67 | indexer-api v0.10 §1 | 未対応 | 一致 | 未対応 | 「Admin API が 2xx だけ読む」が未反映 | 文 |
| HO-15 | indexer-architecture U-30 | indexer-architecture v0.11 K53・U-30 | 未対応 | 一致 | 未対応 | U-30 が未決のまま | 文 |
| HO-16 | search-index 4.1 | search-index v0.10 §4.1、`init-indices.sh` | 未対応 | 一致 | 未対応 | 「エイリアス名・実インデックス名は未決」が残る(実装の値は確定済み) | 実・文 |
| HO-17 | 機能設計 AF-17 | 機能設計 v0.4 §3.7 | 未対応 | 一致 | 未対応 | 絞り込みの追記なし | 文 |
| HO-18 | 機能設計 AF-U | 機能設計 v0.4 §7 | 未対応 | 一致 | 未対応 | AF-U-1・3・5・6・7・9・10・13 の解消が未反映 | 文 |
| HO-19 | 機能設計 AF-5 | 機能設計 v0.4 §3.2 | 未対応 | 一致 | 未対応 | 読み替えが未反映 | 文 |
| HO-20 | 機能設計 AF-18・20 | 機能設計 v0.4 §3.8・§4 | 未対応 | 一致 | 未対応 | 出典の追記なし | 文 |
| HO-21 | admin-view 10.4 | admin-view v0.1〜v0.3 の 10.4、sources v0.3 2.4 | 未対応 | 一致 | 未対応 | 境界例。対象の admin-view 10.4 は案(a)(b)併記のまま。事実の一部は sources v0.3 に別途ある | 文 |
| HO-22 | admin-view 4.2 | admin-view v0.1〜v0.3 | 未対応 | 一致 | 未対応 | `/admin/` からの相対の注記なし | 文 |
| HO-23 | DS 10.1 | DS v0.1 L664(v0.2 は変更なし) | 未対応 | 一致 | 未対応 | `vue-tsc` の記述が未更新 | 文 |
| HO-24 | DS 10.1 | DS v0.1・v0.2 | 未対応 | 一致 | 未対応 | Hey API・Router の「案」「別タスク」が残る。実装は Hey API 採用済み | 文・実 |
| HO-25 | DS 5.3 | DS v0.2 5.3 | 未対応 | 一致 | 未対応 | DS に `meta.title` の記述なし(E・F・実装には反映済み) | 文・実 |
| HO-26 | DS 5.3 | DS v0.2 5.3、F v0.7 3.5、E v0.6 | 対応済み | 一致 | 対応済み | 根拠が今も成り立つ | 文・実 |
| HO-27 | DS 4・6 章 | DS v0.2 4.7・4.8・4.15・6.3 | 未対応 | 一致 | 未対応 | 境界例。`PageHeader`・`ConfirmCheck`・`ShardMatrix` などの部品が未記載 | 文 |
| HO-28 | sources 2.4 | sources v0.3 2.4 | 対応済み | 一致 | 対応済み | `range`・`exclusive`・`config_invalid` の行がある | 文・実 |
| HO-29 | 画面仕様の状態追記 | opensearch v0.3 4.2、documents v0.2 8.2、sources v0.3、jobs v0.2 | 対応済み(実機未確認あり) | 一致 | 対応済み | 6 項目反映済み。実機未確認の注記も今も正しい | 文 |
| HO-30 | jobs 2.3 ほか | jobs v0.2、sources v0.3 | 対応済み | 一致 | 対応済み | 反映済み | 文 |
| HO-31 | admin-view 7.7 ほか | admin-view v0.3 7.7、sources v0.3 1.5 | 対応済み(実機未確認あり) | 一致 | 対応済み | 反映済み。注記も正しい | 文・実 |
| HO-32 | dashboard 3.3 | dashboard v0.2 3.3 | 対応済み | 一致 | 対応済み | 取り下げ決定(2026-12-05)が反映済み | 文・決 |
| HO-33 | DS 4.9・14 章 | DS v0.2 | 対応済み | 一致 | 対応済み | 決定で解消済み | 文・決 |
| HO-34 | compose の `api` | `compose.yaml:220-250` | 対応済み | 一致 | 対応済み | `ports` なし(HO-54 で外し済み)。事実は成り立つ | 実 |
| HO-35 | compose の環境変数 | `compose.yaml:181-182・231-238`、`config.py` | 対応済み | 一致 | 対応済み | 反映済み | 実 |
| HO-36 | `apps/web/Dockerfile`(読み替え) | `apps/web/Dockerfile`、`apps/api/Dockerfile` | 未対応 | **変更** | **対応済み** | HO-53 を満たす(Node ビルドステージ・ダイジェスト固定・`npm ci`・`dist/` を Nginx へ)。`/app/web`・`WEB_DIST_DIR` は 0 件 | 実 |
| HO-37 | ビルドコンテキスト(読み替え) | `compose.yaml:221・253`、E v0.6 FARC-U-11 | 未対応 | **変更** | **対応済み** | `web` は `build: ../../apps/web`。FARC-U-11 は E v0.6 で解消 | 実・文 |
| HO-38 | CI の OpenAPI 再生成検査 | `ci.yml` の `openapi` ジョブ、`gen-api-check.sh`、`generated/`(7 ファイル直下)、E 11.2 | 未対応 | **変更** | **対応済み** | コミット方針(FARC-P-6)・CI の差分検査・docstring(HO-52)が反映済み | 実・文 |
| HO-39 | `urllib3` の所有者 | `dependency_rules.py:76-97` ほか | 対応済み | 一致 | 対応済み | 反映済み(テストは再実行していない) | 実 |
| HO-40 | README(破壊的操作) | `deploy/compose/README.md:21-22・140` | 対応済み(`api` について。`web` への適用が残る) | **変更(記述)** | 対応済み | 5 種の操作・`web` が入口・`root` の注意が README にある(内容列に足りる) | 実 |
| HO-41 | README(ブラウザ書き込み) | `deploy/compose/README.md:141` | 同上 | **変更(記述)** | 対応済み | 注意書きの全項目がある | 実 |
| HO-42 | `apps/web` の README | `apps/web/README.md`、`.nvmrc`・`package.json`・`.npmrc` | 未対応 | **変更** | **一部対応** | Node の版・型生成は反映済み。「OpenAPI の実行時公開は既定で無効」は `apps/web/README.md` に 0 件(`apps/api/README.md` にはある) | 実 |
| HO-43 | cron タイムゾーン | `compose.yaml:181・237`、README L60 | 対応済み | 一致 | 対応済み | 反映済み | 実 |
| HO-44 | 受付猶予 | `compose.yaml:182・238`、README L61 | 対応済み | 一致 | 対応済み | 反映済み | 実 |
| HO-45 | 起動直後の見え方 | README L118-120、`compose.yaml:13`、PR #73 | 一部対応 | **変更(記述)** | 一部対応 | 「README の実測での更新は同タスクの別の作業」は PR #73 で実施済み。実機未確認の範囲は README が明記 | 実 |
| HO-46 | crawler-api 3.3 の実機確認 | E v0.6 12.4 FARC-U-18・21、`test_jobs.py:429-433` | 一部確認 | **変更(記述)** | 一部確認 | 事実は成り立つ(Crawler の実 uvicorn の確認記録なし)。末尾の「本版では変えていない」を差し替える | 文 |
| HO-47 | E・F の実装時確認の一覧 | E v0.6 12.4、F v0.7 8.4 | 実装時確認 | 一致 | 実装時確認 | 未解消の項目が残る(U-6・7・14・15・17・18・24・26 ほか) | 文 |
| HO-48 | A・B・C・D の実装時確認の一覧 | A 10.4、B 11.4、C 12.4、D 8.4 | 実装時確認 | 一致 | 実装時確認 | 未解決の項目が多く残る | 文 |
| HO-49 | Search API・MCP の再検討(将来課題) | `search-api/` は空、A 10.4 BAPI-U-3・4、Issue #12 は未着手 | 未対応 | 一致 | 未対応 | 決定も実装もない | 文 |
| HO-50 | 要件 0000 のパス記載 | アーカイブ済みの 0000・STATUS | 未対応(ユーザー判断) | 一致 | 未対応(ユーザー判断) | ユーザーの決定の記録なし。変えない | 文 |
| HO-51 | D・A 7 章の追従(admin 実装前) | D v0.4 4.12、`health/` | 対応済み | 一致 | 対応済み | 反映済み | 実・文 |
| HO-52 | OpenAPI の型 | `schemas/sources.py:65-89`、`admin-v1.json`、`openapi_export.py:11` | 未対応 | **変更** | **対応済み**(必須の 2 点。任意の 2 点は未実施と明記) | `ttl_*` は任意かつ非 null、docstring は FARC-P-6。`sort` の列挙化・`warnings[].code` の型は任意項目で未実施 | 実 |
| HO-53 | `web` コンテナの追加 | `apps/web/Dockerfile`、`nginx/default.conf`、`compose.yaml:252-265` | 対応済み | 一致 | 対応済み | 根拠の行番号がすべて今も合う | 実 |
| HO-54 | `api` の公開範囲の一本化 | `compose.yaml`、`.env.example`、READMEs、`compose.test.yaml` | 対応済み | **変更(記述)** | 対応済み | 末尾の「HO-40・41 の `web` への適用は本版の更新範囲外」を、v0.8 で確認した旨に差し替える | 実 |
| HO-55 | EP-13 の `web` 判定(`apps/api`) | `config.py`、`dashboard.py`、`probes/`、`codes.py:68-76` | 対応済み(実装部分) | 一致 | 対応済み(実装部分) | `WEB_DIST` 系 0 件。`ComponentId` の説明文は HO-60 に移管のまま | 実 |
| HO-56 | 結合テストの追従 | `compose.test.yaml`、`support.py`、`test_01`・`test_90` | 対応済み | 一致 | 対応済み | 反映済み | 実 |
| HO-57 | `vite.config.ts` の転送先 | `vite.config.ts`、`apps/web/README.md:181-186` | 対応済み | 一致 | 対応済み | 反映済み | 実 |
| HO-58 | Nginx の実装時確認 | `nginx/default.conf`、E v0.6 3.3・12.4、作業記録(`20261126_add_web_container_nginx`) | 実装時確認 | **変更(記述)** | 実装時確認 | 数値・設定は確定、`%2F`・`%2E` は確認済み。`Host`・CSP・404 の `Cache-Control` は実機確認の記録なし。語は変えない | 実 |
| HO-59 | A の本文の配信担当 | A v0.7 本文、`pyproject.toml`、`compose.yaml` | 対応済み | 一致 | 対応済み | 反映済み | 実・文 |
| HO-60 | B の `web` 判定と `ComponentId` | B v0.6、`codes.py:68-76`、`admin-v1.json:117` | 一部対応 | 一致 | 一部対応 | 説明文が未更新のまま | 実 |
| HO-61 | B 1.4・2.11・3.1・6・7.1 | B v0.6、E v0.6 I-127 | 未対応 | 一致 | 未対応 | B に直した跡がない(5 項目すべて未反映) | 文・実 |
| HO-62 | B 2.2・8.1・8.2 | B v0.6、E v0.6 I-128 | 未対応 | 一致 | 未対応 | 未反映 | 文 |
| HO-63 | B 2.4・2.12 | B v0.6、E v0.6 I-129 | 未対応 | 一致 | 未対応 | 未反映 | 文 |
| HO-64 | B EP-10 の `deletion` | B v0.6 5.2 | 未対応 | 一致 | 未対応 | 未反映 | 文 |
| HO-65 | C・D の配信担当への追従 | C v0.6、D v0.4、`apps/api` | 対応済み | 一致 | 対応済み | 根拠が今も成り立つ。`WEB_DIST` 系 0 件 | 実・文 |
| HO-66 | admin-view 7.8、jobs 1.5 | admin-view v0.3、jobs v0.2 | 対応済み | 一致 | 対応済み | 反映済み | 文・実 |
| HO-67 | 画面仕様の状態追記 | admin-view v0.3、jobs v0.2、E v0.6 | 対応済み(実機未確認あり) | 一致 | 対応済み | 反映済み。注記も正しい | 文・実 |
| HO-68 | DS 10.1 | DS v0.2、`package.json` | 未対応 | 一致 | 未対応 | DS に未反映(実装の事実は HO のとおり) | 文・実 |
| HO-69 | PD・SD の EP-15 追従 | PD v0.21、SD v0.10、E・F、画面仕様 | 対応済み | 一致 | 対応済み | 根拠が今も成り立つ | 文 |
| HO-70 | 削除の再実行の検証への追従 | C・D・E・F・画面仕様・機能設計 | 対応済み | 一致 | 対応済み | 反映済み。実装ファイルも実在 | 文・実 |
| HO-71 | Issue #13 の結果への追従 | crawler 系・indexer-architecture・E・D・B・C、README・compose、Issue #70〜72 | 一部対応 | **変更(記述)** | 一部対応 | (6) の README・compose が実測で更新済み。#70・#71・#72 は GitHub で OPEN(着手の有無は未確認) | 文・実 |
| HO-72 | 応答検証の診断の項目パス(将来課題) | `responseShapes.ts`、`toApiError.ts`、E v0.6 5.3 | 未対応 | 一致 | 未対応 | 決定・実装による解消なし | 実 |

## 4. 変更する HO の状態欄の文案

各文案は「旧状態の記述の置き換え方」を示す。v0.8 を作る `document-writer` は、v0.7 の当該行の状態欄を読み、v0.6・v0.7 と同じ書き方(確認日・根拠・区分・「ユーザーの確認ではない」)で、次の内容にする。確認日はすべて 2026-12-06。根拠のパス・行番号は、書く前に実物で開いて確かめること。

- **HO-9 → 一部対応**: 反映済み=U-10(crawler-api v0.6 の 5.4。接続 3 秒と競合の読み直しの回数は確定、応答 60 秒は暫定維持(別 Issue #70)として「解消」。ユーザー承認 2026-12-05。追従は HO-71)。**残り**=U-1(5.4 に「Admin API 側で 409 をどう扱うかは未決」・冒頭 L8 の「Admin API の設計書がまだない」)・U-3(単位変換・範囲検証・既定値の担当が未決)・U-5・U-6 は v0.6 でも未決のまま。次の crawler-api の改訂で行う。旧状態の「U-10 は v0.4 で解消」の「v0.4」は A の版を指す(crawler-api が解消したのは v0.6)。
- **HO-36 → 対応済み**: 読み替え後の内容は HO-53 で実施済み。根拠: `apps/web/Dockerfile`(Node 24 のビルドステージ L22、ベースはタグ+ダイジェスト固定 L18-19、`npm ci` L30、型生成はしない L9・L39、`dist/` を Nginx の `/usr/share/nginx/html/admin` へ L47)、`apps/api/Dockerfile` L10(`api` イメージは Web を含まない)。`/app/web`・`LORELEY_API_WEB_DIST_DIR` は `apps/api`・`deploy`・`tests/integration` に残っていない(HO-55)。元の内容(`api` イメージの `/app/web` へコピー)は読み替え(ゲート4・ユーザー指示 0003)により行わない。
- **HO-37 → 対応済み**: 読み替え後の内容は HO-53 で実施済み。根拠: `deploy/compose/compose.yaml`(`web` は `build: ../../apps/web` L253。`api` は `../../apps/api` L221)、`apps/web/Dockerfile` L18-19(ベースはタグ+ダイジェスト固定)、E v0.6 の FARC-U-11(「解消」)。
- **HO-38 → 対応済み**: コミット方針は FARC-P-6 を維持(承認。ゲート4・G4-3)。根拠: `apps/web/openapi/admin-v1.json` と `apps/web/src/admin/api/generated/` をコミット済み。再生成の差分検査は `apps/web/scripts/gen-api-check.sh`(一時ディレクトリへ再生成して `diff -r`)を、CI の `openapi` ジョブ(`.github/workflows/ci.yml` L131 付近から。Node と `uv` を用意して `npm run gen:api:check`)が実行する。静的解析・テストの順は E v0.6 の 11.2 と `web` ジョブ。`openapi_export.py` の docstring は FARC-P-6 に直っている(HO-52 の該当部分)。
- **HO-40・41 → 対応済み(`api` と `web` の両方)**: 根拠(HO-40)`deploy/compose/README.md` の構成表(L21-22)と L140(`api` に認証がないこと、`web` が `/api/` を中継して同じ操作の入口になること、`web` を `127.0.0.1` 以外へ公開すると到達できる全員が 5 種の操作(クロールの起動(強制削除モードを含む)・データソース削除ジョブの起動・取消・ロック解放・設定の登録・更新)を実行できること、`connector_config.root` に任意のパスを指定できること)、`compose.yaml` 冒頭の「公開範囲」(L30-34)。(HO-41)同 L141(ブラウザ経由の書き込み要求への保護がないこと、`127.0.0.1:8090` の `/api/` への本文なしの POST、DNS rebinding ならほかの API も対象、`Origin` 検査などは MVP で入れていないこと、将来の認証の設計で再検討すること。リスクの受け入れは G3-2)。`web` への適用は HO-54 で実施済み(確認 2026-12-05)。**注**: `root` の読める範囲の説明は、README L140 は「Crawler の `:ro` の mount と、コンテナ内で読める範囲」で、HO-40 の内容列の「`:ro` のマウントだけ」より広い(L103 も `/data/documents` 配下に制限されないと書く)。`apps/api/README.md:28` は「`:ro` でマウントしたディレクトリだけ」のままで、食い違う(本版では直さない)。
- **HO-42 → 一部対応**: 反映済み=Node の版(`apps/web/README.md` L7-13。`.nvmrc` 24.15.0・`engines`・`engine-strict=true`)、型生成の手順(同 L49-56)。**残り**: 「OpenAPI の実行時公開は既定で無効(`LORELEY_API_OPENAPI_ENABLED`)で型生成には不要」が `apps/web/README.md` にない(`apps/api/README.md` の 6 章にはある)。
- **HO-45(記述)**: 末尾の「README の実測での更新は同タスクの別の作業」を、「Issue #13(PR #73)で実施済み(`deploy/compose/README.md` L119。約 3 秒で受付を再開、OpenSearch 停滞時は約 93 秒で失敗し約 100 秒周期で再起動。`compose.yaml` L13)。実機未確認の範囲は README が明記している」に差し替える(確認 2026-12-06。ユーザーの確認ではない)。
- **HO-46(記述)**: 末尾の「HO-58・HO-47 の状態の更新は Issue #80(本版では変えていない)」を、「HO-58 の状態欄は v0.8(確認 2026-12-06。Issue #80)で記述を更新した。HO-47 は E 12.4・F 8.4 の一覧を正とし、状態は実装時確認のまま(v0.8 で照合)」に差し替える。
- **HO-52 → 対応済み(必須の 2 点)**: 根拠: `apps/api/src/loreley_api/admin/schemas/sources.py:65-74`(`OptionalTtl`。`ttl_days`・`ttl_seconds` は任意かつ非 null の整数、既定値 `null` も OpenAPI から外す)・`:88-89`、`apps/web/openapi/admin-v1.json` の `RegisterSourceBody`・`UpdateSourceBody`、`admin/openapi_export.py:11`(FARC-P-6)。実装は作業記録 `20261126_fix_admin_openapi_types` の 0001〜0003(PR #24)。**未実施(任意の 2 点)**: jobs の `sort` の列挙化(`/jobs` の `sort` は `type: string`)と `warnings[].code` の型。`ErrorBody.code` は列挙化しない(本項の方針)。
- **HO-54(記述)**: 末尾の「HO-40・41 の `web` への適用は、本版の更新範囲外で状態を変えていない」を、「HO-40・41 の `web` への適用も、v0.8 で `deploy/compose/README.md` L22・140・141 を読んで確認した(確認 2026-12-06。ユーザーの確認ではない)」に差し替える。状態の語・根拠は変えない。
- **HO-58(記述)**: 状態の語は実装時確認のまま。末尾の「Issue #80 で更新」を、v0.8 の確認結果に差し替える: 確認・確定=`apps/web/nginx/default.conf` の `proxy_connect_timeout 5s`・`proxy_send_timeout 30s`・`proxy_read_timeout 90s`(L76-83)、`client_max_body_size 2m`(L17)、gzip は `/admin/assets/` だけ(L52-55)、`Host $http_host`(L71)、`add_header` は `always` なし(404 に `Cache-Control` を付けない)、CSP などは置かない(L3)、`/` は 302(L27-29)、`web` のヘルスチェックは `apps/web/Dockerfile:62-63` の `HEALTHCHECK`。`%2F`・`%2E` の保持は確認済み(`20261126_add_web_container_nginx` の 0009 の 6。E v0.6 FARC-U-21 は解消)。**残り**: `Host`・CSP を置かない決定・404 の `Cache-Control` を付けない決定の実機確認の記録がない(E v0.6 FARC-U-6 と同じ)。
- **HO-71(記述)**: 状態は一部対応のまま。確認 2026-12-06: (6) の `apps/crawler/README.md:110`・`deploy/compose/README.md:92・119`・`deploy/compose/compose.yaml:13`・`apps/indexer/Dockerfile:93-98` が実測で更新済みであることをファイルを読んで確認した。(1)〜(5)・(7)・(8) は、crawler-api v0.6、crawler-architecture v0.6、indexer-architecture v0.11、E v0.6、D v0.4、B v0.6 の 8.1、C v0.6 の 6.3、crawler-module-structure v0.7 を読んで反映を確認した。(9) の #70・#71・#72 は GitHub で OPEN(状態だけ確認。着手の有無は未確認)。残りは #70〜#72。既存の「`apps/crawler/README.md` の『仮値』の記述は同じ PR で更新する」は「更新済み」に、「別 Issue #70・#71・#72(未着手)」は「(open)」に直す。

## 5. 6 章の整合チェック(読み替え元と対応済みの HO)

| 関係 | 結果 |
| --- | --- |
| HO-36・37 → HO-53 | HO-53 は対応済みで、HO-36・37 も読み替え後の内容を満たす。→ 両方「対応済み」にして整合 |
| HO-34 → HO-54 | `api` の `ports` は外し済み。HO-34 の「対応済み」が成り立つ(変更なし) |
| HO-40・41 → HO-54 | `web` への適用は README・compose で確認。→ HO-40・41 を「対応済み」にし、HO-54 の末尾の一文を差し替えて整合 |
| HO-55 → HO-60 | 整合(説明文の未更新は `codes.py:68-76`・`admin-v1.json:117` で今も同じ) |
| HO-46・47 → HO-58 | 事実は食い違わない。HO-46・HO-58 の末尾の一文を v0.8 で更新して整合 |
| HO-38 ↔ HO-52 | HO-52 の docstring の部分が済んだため、HO-38 も対応済みにして整合 |
| HO-23・24 → HO-68 | 3 件とも DS 10.1 で未対応。互いに矛盾しない |
| HO-6・7・69 ↔ HO-5 | v0.7 の判断が最新版と合う |
| HO-2 ↔ HO-59・60・65 | HO-2 は SD v0.10 §7.2 が未反映なので未対応のまま。A・B・C・D 側は対応済み(HO-60 は一部) |

## 6. メインの再確認(自分で開いて確かめたもの)

- HO-36・37: `apps/web/Dockerfile` L9-12・18-22・30・39・47・62-63、`compose.yaml` の `build:`(L133・170・221・253)、`WEB_DIST_DIR`・`/app/web` の grep が `apps`・`deploy`・`tests`・`scripts`・`.github` で 0 件 → 報告どおり。
- HO-38: `ci.yml` の `openapi` ジョブ(`uv sync --locked`・`npm ci`・`npm run gen:api:check`)、`apps/web/scripts/gen-api-check.sh` の存在、`openapi_export.py` の docstring(「リポジトリにコミットする(FARC-P-6)」)→ 報告どおり。なお `generated/` の直下のファイル数は 7(G1・G2 の報告は「17 ファイル」。サブディレクトリを含めた数と思われる。状態欄には「17」を書かず、ディレクトリ名だけを書く)。
- HO-52: `sources.py:65-74・88-89` → 報告どおり。
- HO-40・41・45: `deploy/compose/README.md` の L139-142・L118-120 → 報告どおり(HO-40 の README の `root` の説明が内容列より広い点も確認)。
- HO-42: `OPENAPI_ENABLED` の件数 `apps/web/README.md`=0、`apps/api/README.md`=2 → 報告どおり。
- HO-9: crawler-api v0.6 の 5.4 の CAPI-U-1・3・5・6・10 → 報告どおり(U-10 は「解消」、他は未決)。
- HO-71: `gh issue view` で #70・#71・#72 はいずれも OPEN。
- 「一致」の行の抜き取りは、次の再確認(フェーズ 2 の前)で行う。

## 7. 判断点(ユーザーに確認する)

- **(a) HO-40・41 の README への追記**: 注意書きの中身は内容列に足りる(README の追記は不要)。→ 追記しない(推奨どおり)。食い違い 1 件(`apps/api/README.md:28` の `root` の説明)は別 Issue 候補。
- **(b) HO-52 の扱い**: 任意の 2 点(jobs の `sort` の列挙化、`warnings[].code` の型)が未実施。「対応済み(必須の 2 点。任意は未実施と明記)」にするか「一部対応」にするか。
- **(c) HO-58・HO-47 の扱い**: 状態は「実装時確認」のまま(未確認が残る)。
- **(d) README の「200」の追加分**: Q3 で承認した 4 か所以外に、同じ趣旨の記述が次にある(事実としては「2xx」)。本タスクで直すか。
  - `deploy/compose/compose.yaml:227`(コメント。「api は {URL}/admin/ の 200 で web の死活を判定する(EP-13)」)
  - `deploy/compose/compose.yaml:264`(コメント。HEALTHCHECK の「200」は事実。後半の EP-13 の判定の文)
  - `apps/web/Dockerfile:58-59`(コメント。「同じ確認先を api の Dashboard(EP-13)の web の判定も使うため、ここが 200 でなければ web は異常と見なされる」)
  - `tests/integration/api/test_01_startup.py:77`・`test_90_component_failures.py:652`(docstring)
  - `deploy/compose/README.md:130・182`(「`/admin/` は 200 のまま」。事実の記述で、直さない)
  - `apps/api/README.md:54`・`deploy/compose/README.md:111`(`api` 自身の `/healthz` の 200。事実)
  推奨: Q3 のとおり README の 4 か所だけを直し、コメント・docstring・Dockerfile は別 Issue 候補にする(コード・Dockerfile の変更で CI の対象が広がるため。ユーザー承認の範囲も README)。
- **(e) HO-9・HO-12 の判断**: HO-9 は「一部対応」に変える(U-10 だけ反映済み)。HO-12 は「未対応」のまま。
- **(f) 別 Issue の候補**: 下の 8 章。HO-73 以降は作らない。

## 8. 別 Issue の候補(他文書・実装が未反映で、状態が未対応・一部対応のまま残るもの)

1. **B v0.7 への追従(HO-61〜64)**: B の本文が実装・OpenAPI との差(SourceSettings の 2 種類、null 許容、EP-12 の string、1.4 の S1、2.2 の `unavailable` の対象、EP-13・14 の 400、2.12 の 2 段階の検証、`ttl_days` 固定の `field`、NaN・Infinity、EP-10 の `deletion` の null と `fetched_at`)を直していない。E 12.7・F の I-番号の再照合を含める。
2. **SD の追従(HO-2〜4)**: SD v0.10 の §7.2・§7.5・§12.1 #5・§14.4 の 3。SD は補助文書(廃止予定)のため、直すか後継に任せるかの方針判断が先。
3. **crawler-api・indexer-api の追記(HO-8・9 の U-1・3・5・6・10・11・12・13・14・15)**: healthz を「Admin API が 2xx だけ読む」に、`config_invalid` の `message` の照合方式の注意書き、番兵値の契約化、環境変数名ほか。
4. **search-index §4.1 のエイリアス名の確定(HO-16)**: 実装の値は確定済み。最も簡単。
5. **PD の追従(HO-6 の残り)**: AF-18 のダッシュボードと AF-3 の `rewrite_mode`。機能設計 v0.4 の 6.1・AF-U-2 も別タスク。
6. **UI の文書の追従(HO-17〜25・27・68)**: 機能設計 v0.5(HO-17〜20。HO-19 が緊急度「中」)、admin-view v0.4(HO-21・22)、DS v0.3(HO-23〜25・27・68)。1 本の Issue にまとめられる。
7. **HO-60 の残り**: `ComponentId` の説明文と `ProbeReason` の `missing` の廃止(OpenAPI の更新を伴うコード変更)。
8. **HO-46 の残り**: Crawler の実 uvicorn が `%`・`?`・`#` を含む `job_id` を受けたときの確認(結合テストの追加)。
9. **HO-52 の任意の 2 点**、**HO-42 の残り(`apps/web/README.md` への 1 文)**、**`apps/api/README.md:28` の `root` の説明**: 小さな追記・訂正。
10. **README・compose・Dockerfile・テストのコメントの「200」→「2xx」**(7 章 (d) の追加分)。
11. **README に EP-15 の注意(DNS rebinding で OpenSearch の任意パスの GET・HEAD が読める。A 2.3)がない**(HO-41 の範囲外。新 HO 候補としては弱い)。

## 9. 新しい HO の候補

なし(HO-73 以降は作らない)。HO-5 の「反映していない点」(SD の §3.6 と §14.2 の突合ジョブの行)は v0.7 が既に注記している。

## 10. 参考(P-4 に関わる気づき)

- 9.1 の L329〜L331 付近の「HO-34・36・37・40・41 は Issue #80 で扱うため状態を変えていない」、9.2.11 の冒頭の説明(「HO-52・58・61〜64・68 の状態は変えていない」ほか)は当時の記録として変えない。v0.8 の 9.1 の項目に「節の冒頭の説明と過去の版の項目は当時の記録。現在の状態は各行の状態欄を正とする」と書く(P-4)。
- README・テストが `api-base-design-v0.7.md` を参照している(`apps/api/README.md:3`、`deploy/compose/README.md:110・118`、`tests/integration/api/test_01_startup.py:11`、`test_90_component_failures.py:22`)。v0.7 の該当節(6 章・8 章・9.2 の HO-45・HO-55)は v0.8 でも内容が変わらず、参照は有効なまま。旧版参照の整理は #48 の範囲で、本タスクでは変えない(`deploy/compose/README.md:118` は HO-45 を指すが、HO-45 の状態欄は v0.8 で更新されるので、最新版は v0.8 であることだけを報告に書く)。
