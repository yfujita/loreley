# 0002 作業プラン(Web Connector)

日付: 2026-12-17
担当: planner(報告をメインエージェントが保存)
状態: ユーザー承認待ち(U0)。全体の承認はここで取る。実装フェーズは設計確定後に見直して、再承認を取る(G2)。

## 1. 目的とゴール

HTTP/HTTPS でアクセスできる社内サイトを Web Connector でクロールし、既存の Crawler・Indexer の仕組みで索引化して検索できるようにする。Admin View からデータソースの登録・編集・クロール実行・状態確認ができるようにする。

### 受け入れ基準(0000 の完了条件と 0001 の追加分)
- [ ] Web Connector の詳細設計書があり、設計書 PR がマージされている(マージを設計の承認とみなす)
- [ ] CW-U-1〜20 のそれぞれについて、対応方針または見送る理由が設計書に記録されている。I-40・I-44 の判断も記録されている
- [ ] PD、system-design(Crawler・Indexer・Admin API・Admin View)、UI デザイン仕様が実装と整合している
- [ ] Web Connector を使うデータソースを登録・編集できる(Admin View から)
- [ ] 指定した範囲のサイトをクロールし、文書を検索できる
- [ ] 再クロールで、文書の更新と削除が既存の仕様どおりに行われる
- [ ] 列挙中の通信障害などで列挙が不完全に終わったとき、既存文書が削除されないことを IT で確認している
- [ ] 範囲外への通信の防止と機密情報の伏字が設計どおりに働くことを、テストで確認している
- [ ] 追加・変更した単体テスト・IT・Web のテストがすべて成功している。FS を含む回帰テストも成功している
- [ ] README と関連ドキュメントが更新されている
- [ ] 実装 PR の CI(`ci-result`)が成功している

## 2. 確定事項・前提

### 確定事項(0001 から引き継ぐ)
- 認証: 対応するのは認証なしのサイトだけ。Basic・Bearer・Cookie・フォームログインはどれも実装しない。設計書には方針と、将来拡張に回す理由だけを書く(CW-U-6、CI-U-7)。401・403・200 で返るログイン画面の扱いは設計で決める(CW-U-9・18)
- PR の段取り: まず設計書だけの PR を作り、ユーザーがマージした時点を設計の承認とする。実装は main から新しいブランチを切って別 PR にする。大きければ「Crawler(+Indexer)」と「Admin API・Admin View」に分けてよい
- 作業プラン: 先に全体の承認を取る。設計確定後に実装フェーズを見直し、再承認を取る
- 改訂する文書: system-design に加えて、PD と Admin View の UI デザイン仕様(`docs/v0.x/ui-design/admin/sources-*` とモック `docs/v0.x/ui-design/mockups/admin-sources*`)も改訂する。UI デザイン仕様の担当は web-ui-designer
- 共通インタフェース・architecture の方針を変えるとき(I-40 の (a)〜(c) など)は、理由と影響を整理してユーザーの承認を得る
- 既存設計から引き継ぐ: 0 件列挙時の削除の保留は CA-U-19 の (a) 現状維持。長い URL による `invalid_external_id` は警告のみ(CI-U-4・CA-U-7)
- CW-P-1〜6 は承認済みの案。変えるときはユーザーの判断が要る。CW-U は1件も解消していない(承認済みとして扱わない)

### 前提(planner が置いたもの)
- 規模: 1 データソースあたり数千ページ。取得は直列で、毎回全件を更新する
- Search API・Search View は変更しない。変更が要ると分かったら、改めてユーザーに確認する
- IT は、テスト用 HTTP サーバのコンテナを `tests/integration/crawler/compose.test.yaml` に追加して行う。外部サイトには依存しない
- 詳細設計書の置き場所: `docs/v0.x/system-design/crawler/connector/`。connector-web の版を上げて詳細設計にするか(例: `connector-web-v0.4.md`)、別の文書を立てるかは、FS Connector の文書の構成に合わせて system-designer が決める
- 設計書 PR に入れるのは `docs/` の変更だけ。`agent_tasks/` の扱いはこれまでの慣行に従う(過去のタスクでは、タスク文書を別のコミット・PR で追加している)
- 新しいライブラリの追加は R5 の選定結果に従う。設計書に明記してから実装で追加する

## 3. 影響範囲

### 設計書(設計書 PR)
- `docs/v0.x/system-design/crawler/connector/connector-web-v0.3.md`(詳細化。新しい版を作る)
- `docs/v0.x/system-design/crawler/connector/connector-interface-v0.3.md`(I-40/CI-U-11、9章の結論、CI-U-5・7・8・9・10 の Web 分、CI-P-16 と範囲絞りの関係)
- `docs/v0.x/system-design/crawler/crawler-architecture-v0.6.md`(6.2。I-40 の結論で変わりうる。13.8 の横断一覧)
- `crawler-design-decisions-v0.5.md`、`crawler-module-structure-v0.7.md`(`connectors/web/` の構成)、`crawler-api-v0.6.md`(必要な場合のみ)
- `docs/v0.x/system-design/indexer/indexer-architecture-v0.11.md`・`indexer-api-v0.10.md`・`indexer-module-structure-v0.4.md`(I-44 で Indexer 側の対応にした場合)
- `docs/v0.x/system-design/system-design-v0.10.md`(PD から参照される横断設計。Connector の一覧などに追従する)
- `docs/v0.x/system-design/api/admin/` の最新版、`api/api-base-design-v0.x.md` の申し送り章(必要な場合のみ。AAPI-K-5 により、変更は小さい見込み)
- `docs/v0.x/system-design/ui-admin/ui-admin-functions-v0.4.md`、`ui-admin/frontend/` の最新版(architecture v0.7、module-structure v0.9)
- `docs/v0.x/product-design/product-design-v0.22.md`(211行目「MVP の Connector はローカルディレクトリ/ファイル共有のみ」と366行目付近、受け入れ基準)
- `docs/v0.x/ui-design/admin/sources-v0.3.md`、`docs/v0.x/ui-design/mockups/admin-sources-v0.1.html`・`admin-sources-detail-v0.2.html`

### 実装(実装 PR。G2 で確定する)
- `apps/crawler/src/loreley_crawler/connectors/web/`(新規)、`connectors/registry.py`、`apps/crawler/pyproject.toml`(依存の追加)、`connectors/interface/`(I-40 で変更が承認された場合のみ)、共通処理の列挙(architecture 6.2 を変える場合のみ)
- `apps/indexer/src/loreley_indexer/documents/extraction/decoding.py` ほか(I-44 で Indexer 側の対応にした場合のみ)
- `apps/api/`(必要な場合のみ。`admin/services/source_commands.py` は種別を検証しないため、変更は要らない見込み)
- `apps/web/src/admin/features/sources/form/connectors/`(`web.ts` を新規作成)、`serverErrors.ts`(`config_invalid` の文言の照合)、`fromSettings.test.ts`(今は `connector_type: 'web'` を未対応とするテストがある)
- `tests/integration/crawler/`(compose.test.yaml、テスト用サーバ、テストケース、samples、README)
- `.github/scripts/ci_changes.py`・ルート `README.md` の CI の表(新しいパスで依存関係が変わる場合のみ)
- `apps/crawler/README.md`、`apps/web/README.md`、`tests/integration/crawler/README.md`、ルート `README.md`

## 4. フェーズ一覧と依存関係

```
R1〜R4(並列) → R5 → G1 → D1 →[U1] → D2 → D3 →[U2] → D4a〜D4d(一部並列。D4d →[U3]) → D5 → D6(設計書PR)→[U4 マージ]
 → G2(実装フェーズの見直し)→[U5 再承認] → I1 → I2 → I3 → I4 → I5 → V1(レビュー)→ V2(CI)→ T1(タスクレビュー)→ 完了
```
[Un] はユーザー承認のポイント。

## 5. 調査フェーズ

R1〜R4 は互いに独立しているので、並列で実行する。R5 は R1〜R4 の後に行う。対象は、現行の Python のバージョン(`apps/crawler/pyproject.toml` の `requires-python`)と、調査時点の各ライブラリの最新安定版。

| ID | 担当 | 論点 | 出力先 | 完了条件 | 使う後続 |
|---|---|---|---|---|---|
| R1 | web-researcher | HTTP クライアント(httpx を中心に、比較候補を含める): リダイレクトの手動制御、ストリーミング読み取り中のサイズ上限での中断、`Content-Encoding` の展開後のサイズの測り方、プロキシ・社内 CA の指定、接続・読み取り・全体のタイムアウト、同期 API。HTML のリンク抽出(lxml / selectolax / BeautifulSoup): `<base href>`、`rel=canonical`、`<meta robots>`、壊れた HTML への耐性、速度、メンテナンス状況 | `agent_tasks/20261217_create_web_connector/research/http-client-and-html-parsing.md` | 各論点に出典つきの回答があり、未確認の点が明記されている | R5、D2(CW-U-2・3・13・19) |
| R2 | web-researcher | robots.txt のパーサ(`urllib.robotparser` と protego の違い。RFC 9309 への準拠、取得失敗・4xx・5xx 時の扱い)。サイトマップ(sitemaps.org。索引ファイル、gzip、件数上限)。URL 正規化(RFC 3986 の 6章、WHATWG URL、w3lib・url-normalize などのライブラリ。IDN、パーセントエンコード)。429・`Retry-After`(RFC 9110)、クローラの User-Agent・ペーシングの慣行 | `agent_tasks/20261217_create_web_connector/research/robots-sitemap-url-rate-limit.md` | 同上 | R5、D1(429)、D2(CW-U-1・4・5・7) |
| R3 | web-researcher | 文字コードの判定: HTTP の `Content-Type` の charset、BOM、`<meta charset>` の優先順位(WHATWG Encoding・HTML の sniffing の規則)。charset-normalizer など判定ライブラリの精度と制約。日本語の文字コード(Shift_JIS・CP932・EUC-JP・ISO-2022-JP)の扱い | `agent_tasks/20261217_create_web_connector/research/charset-detection.md` | 同上 | D1(I-44)、D2(CW-U-12) |
| R4 | web-researcher | 範囲外への通信の防止(SSRF 対策の定石): 名前解決後の IP の検証、DNS rebinding、リダイレクトごとの再検証、プロキシ経由時の制約、httpx で接続先 IP を固定・検証する方法。社内サイトが対象なので、プライベート IP を一律に拒否できない前提での設計例 | `agent_tasks/20261217_create_web_connector/research/ssrf-prevention.md` | 同上 | R5、D2(CW-U-3・19) |
| R5 | tech-advisor | R1〜R4 を読んだうえで、このプロジェクト(同期の Crawler、直列取得、数千ページ規模、既存の依存、ライセンス)に合うライブラリを推奨する: HTTP クライアント、HTML パーサ、robots パーサ、URL 正規化、文字コード判定。あわせて、IT のテスト用 HTTP サーバの方式(静的配信+障害注入用のエンドポイント。例: 小さな Python サーバのコンテナ)も推奨する | `agent_tasks/20261217_create_web_connector/research/library-selection.md` | 項目ごとに推奨と代替案、理由、リスクがある | D1、D2、I1、I3 |

- G1(調査結果の確認ゲート。メインエージェントが行う): R1〜R5 の結果がそれぞれの完了条件を満たしているかを確認する。`RESEARCH_PARTIAL` や未解決事項があれば、D1・D2 への影響を評価して、追加調査(`{調査内容}-followup.md`)をするか、影響しない理由を作業記録に残す。選定結果でプランの前提が変わる場合はプランを見直す。

## 6. 設計フェーズ

### D1: I-40・I-44 の判断材料を作る(system-designer)→ U1
- 作業: 次の2点について、選択肢・推奨案・既存機能(FS)への影響・変わる文書を整理し、「案」として報告する。設計書はまだ書き換えない
  - I-40/CI-U-11(列挙中の一時失敗): (a) 列挙中の取得に限り、Connector 内で上限付きのリトライを許す、(b) 再開の契約、(c) 列挙全体の再実行、(d) 現状維持。429・`Retry-After`(CW-U-7・8)もあわせて決める。(a)〜(c) は interface 3.1(CI-P-5)または architecture 6.2 の方針の変更に当たる
  - I-44(文字コード): Indexer の対応を広げるか、Connector が UTF-8 に変換して送るか(原本・`content_hash` の意味との関係を含む)(CW-U-12)
- 入力: connector-web-v0.3、connector-interface-v0.3、crawler-architecture-v0.6、indexer-architecture-v0.11、R2・R3・R5
- 成果物: system-designer の報告(メインエージェントが作業記録に保存する)
- U1: メインエージェントがユーザーに判断を仰ぐ。共通インタフェース・architecture を変える場合は、ユーザーの承認が必須。回答は「確定済みの回答」として D2 に渡す
- 完了条件: I-40・I-44 の方式が確定している

### D2: Web Connector の詳細設計(system-designer)
- 作業: CW-U-1〜20 のそれぞれに、対応方針または見送る理由を書く。認証(CW-U-6)は、方針、将来拡張に回す理由、将来の互換性(`connector_config` をどう広げるか)を書く。401・403・ログイン画面の判定表(CW-U-9・18)、範囲外への通信の防止(CW-U-3・19)、URL の秘密情報の伏字(CW-U-17)、上限・保持量(CW-U-14・15・16。数千ページ規模で見積もり、数値は設定で変えられるようにする)、`connector_config` の項目と検証、ライブラリの選定、モジュール構成、テスト観点(単体・契約・IT)、今回実装する機能と将来拡張の区分を含める
- 入力: D1 の確定済みの回答、R1〜R5、0001
- 成果物: 詳細設計書の新しい版(置き場所は2章の前提のとおり)
- 完了条件: CW-U 全件の状態が書かれている。ユーザー判断が要る「案」が一覧になっている
- 注意: 外部仕様の確認が新たに要るときは、system-designer は論点を報告に書いて返す。メインエージェントが web-researcher に依頼し、結果のパスを渡して再開させる

### D3: 詳細設計のレビュー(document-reviewer)→ U2
- 作業: D2 の設計書を、要件(0000・0001)、interface・architecture、D1 の判断と突き合わせて、設計として妥当かをレビューする
- 指摘への対応: Critical / Important は system-designer が修正し、再レビューする。Suggestion / Nitpick は対応するかを判断して作業記録に残す
- U2: 設計書とレビューに残った「案」(判定表、範囲指定の方式、robots・サイトマップ、上限の既定値など)をユーザーに確認する。回答は system-designer に反映させる。確定済みの判断が変わる場合はユーザーに再確認する
- 完了条件: Critical / Important が解消している。「案」はすべてユーザーの回答を得ている

### D4: 関連文書の改訂(一部並列)
| ID | 担当 | 対象 | 依存 |
|---|---|---|---|
| D4a | system-designer | connector-interface、crawler-architecture・design-decisions・module-structure・crawler-api(必要な分)、Indexer 設計(I-44 で必要な場合)、system-design 本体 | D3 |
| D4b | system-designer | Admin API(`api/admin/`、api-base の申し送り章)、ui-admin の機能設計・フロントエンド設計(Web の設定フォームの追加、`config_invalid` の文言の照合) | D3 |
| D4c | document-writer | PD(Web Connector を MVP の対象に加える。範囲・制約・受け入れ基準。認証なしのみであることを明記)。記載するのは決まった内容だけ。新しい判断が要るときはメインエージェントに返す | D3 |
| D4d | web-ui-designer | `ui-design/admin/sources` の新しい版とモック(Web の設定項目の入力・表示、エラーの文言) | D3、D4b の設定項目 |

- U3: D4d の重要なデザイン判断(設定項目の見せ方、初期値、エラー表示など)を、メインエージェントがユーザーに確認する
- 完了条件: 各文書の新しい版ができていて、改訂履歴に変更点と出典が書かれている

### D5: 文書全体のレビュー(document-reviewer)
- 作業: D2・D4a〜D4d のすべてを、相互の整合(ID・参照・版番号・用語)と要件との整合の観点でレビューする
- 指摘への対応は D3 と同じ。判断が変わる指摘はユーザーに確認する
- 完了条件: 指摘なし、または Critical / Important が解消している

### D6: 設計書 PR(メインエージェント)→ U4
- 作業: main から設計用のブランチを切り(例: `docs/web-connector-design`)、`docs/` の変更だけをコミットして PR を作る。CI の `ci-result` が成功していることを確認する
- U4: ユーザーが PR をマージした時点を設計の承認とする(エージェントはマージしない)。修正の依頼があれば、該当するフェーズ(D2〜D4)に差し戻す
- 完了条件: 設計書 PR がマージされている

## 7. 実装フェーズの見直しゲート G2 → U5

- 作業: 設計の確定後、planner が実装フェーズ(I1〜I5)・レビュー・テスト方針を、確定した設計(I-40・I-44 の結論、ライブラリ、`connector_config` の項目、モジュール構成、テスト観点)に合わせて具体化する。PR を分けるか(Crawler(+Indexer)と、Admin API・Admin View)もここで決める
- U5: 見直したプランを作業記録として保存し、ユーザーの再承認を得る
- 完了条件: 再承認が得られている。得られるまで I1 以降には進まない

## 8. 実装フェーズ(暫定。G2 で確定する)

実装はすべて main から切った新しいブランチで行う。実装フェーズを始める時点のコミット SHA を作業記録に残し、レビューの比較基準にする。

| ID | 担当 | 内容 | 依存 | 完了条件 |
|---|---|---|---|---|
| I1 | code-implementer | 共通部分の変更。I-40 で interface・architecture 6.2 の変更が承認された場合だけ行う(Connector 内リトライの許可、または共通処理の変更)。I-44 で Indexer 側の対応にした場合は Indexer のデコードを広げる。それぞれ単体テストをつける | U5 | 単体テストが通る。FS の既存テストが通る |
| I2 | code-implementer | Crawler の Web Connector: 設定と `validate_config`、URL 正規化と `external_id`、範囲の判定と接続先の検証、HTTP 通信(ペーシング、タイムアウト、サイズ上限、リダイレクト)、robots(とサイトマップ。採否は D2 による)、列挙・取得、メタデータの生成、エラー分類、秘密情報の伏字、Registry への登録、依存の追加。単体テストと契約テスト(既存の契約テストがあれば Web にも適用する) | I1 | 単体・契約テストが通る。lint・型チェックが通る |
| I3 | code-implementer | Crawler の IT: テスト用 HTTP サーバのコンテナとサンプルサイトを追加する。テストケース: 登録→クロール→検索できる、更新、削除(TTL)、列挙中の障害(5xx・タイムアウト・429)で既存文書が削除されない、範囲外のリンク・リダイレクトに通信しない、URL の秘密情報がログ・索引・ジョブ記録に出ない、上限に達したとき。依存関係が変わる場合は `ci_changes.py` とルート README の CI の表を更新する | I2 | 新規の IT と既存の IT(crawler・indexer・api)がすべて通る |
| I4 | code-implementer | Admin API(必要な場合のみ)と Admin View: `connectors/web.ts` のフォーム定義、入力・表示、`serverErrors.ts` の文言の照合、`fromSettings.test.ts` の更新、既存のクロール実行・状態確認との連携。単体テスト。既存の Playwright のテストに関係する部分があれば、それも更新する | I2(設定項目が決まっていれば並行してよい) | web の単体テスト・lint・型チェック・ビルドが通る |
| I5 | code-implementer(軽微ならメインエージェント) | README の更新: `apps/crawler/README.md`(Web Connector の設定例、範囲の指定、制約: 認証なし・JS なし)、`tests/integration/crawler/README.md`、`apps/web/README.md`(必要な場合のみ)、ルート `README.md` | I2〜I4 | 設計書と README の記載が一致している |

- PR の分け方(G2 で確定する): PR-1 = I1〜I3 + Crawler 関係の I5、PR-2 = I4 + 残りの I5。PR を分けた場合、PR-2 は PR-1 のマージ後に main から切る
- 各フェーズが終わるたびに、メインエージェントが作業記録を残し、STATUS.md を更新する

## 9. レビューフェーズ(V1)

- PR ごとに `code-reviewer` と `test-reviewer` を並列で実行する。範囲外への通信の防止(SSRF)と秘密情報の伏字は安全性に直結するので、`code-reviewer` は省略できない
- Admin View の変更を含む PR では、加えて `web-ui-reviewer` を実行する。メインエージェントが先にアプリを起動し、確認用のデータとテスト用 Web サイト(IT のサーバを使ってよい)を用意する。依頼には、対象 URL(Admin View のデータソース一覧・登録・編集・詳細、クロール実行、状態確認)と、変更操作の可否を明記する(独立したテスト環境に限り、登録・クロール実行・削除を可とする)
- 各レビューの依頼に含めるもの: 対象ファイルの一覧、比較基準(実装を始めた時点のコミット SHA)、参照する文書(0000、0001、このプラン、G2 の再承認版、確定した設計書)
- 指摘への対応: Critical / Important は code-implementer が修正し、同じレビュアーで再レビューする。Suggestion / Nitpick は対応するかを判断し、作業記録に残す。実行したすべてのレビューが「指摘なし」または Critical / Important 解消済みになるまで、V1 を完了としない
- 注意: test-reviewer の変異確認の間は、IT・E2E を実行しない(Docker のビルドと競合するため)

## 10. CI の確認(V2)

- 実装 PR ごとに、CI の集約ジョブ `ci-result` が成功していることを確認する。失敗したら、README の「CI」の手順でログと成果物を調べて直す
- PR のマージはユーザーが行う

## 11. タスクレビューフェーズ(T1)

- 必要: 実装フェーズが複数あり、複数のセッションにまたがる見込みで、範囲外への通信の防止・秘密情報の扱い・削除の安全性という高リスクの変更を含むため
- 実行順: V1・V2 が終わり、作業記録の作成が済んでから行う
- 担当: `task-reviewer`。渡す文脈はタスク名(`agent_tasks/20261217_create_web_connector/` 配下すべて)。要件・プラン・作業記録・実際の変更を突き合わせる。コード・テスト単体のレビューは V1 と重複させない
- 指摘への対応: Critical / Important は該当する工程に差し戻して修正し、もう一度 task-reviewer でレビューする。Suggestion / Nitpick は対応するかを判断し、作業記録に残す。「指摘なし」または Critical / Important 解消済みになるまで、タスクを完了としない

## 12. テスト方針

- 単体: URL 正規化(規則ごとの表駆動テスト)、範囲の判定、接続先の検証、robots、エラー分類、判定表(`Completed` / `Failed`)、伏字、設定の検証、文字コード。HTTP はモックかローカルのサーバで行い、外部には接続しない
- 契約: Connector 共通インタフェースの契約テストを Web Connector にも適用する
- IT(crawler): 制御できるテスト用 HTTP サーバを使い、受け入れ基準の各項目(更新・削除、不完全な列挙で削除しない、範囲外に通信しない、秘密情報が出ない)を確認する。IT はポート 9200/8000/8001 を使う。別プロジェクトのコンテナが 9200 を使っている場合でも、他のコンテナを勝手に止めない
- 回帰: crawler・indexer・api の単体テストと IT、web の単体テスト・型チェック・lint・ビルド、既存の FS の IT
- Admin View: 単体テスト、web-ui-reviewer によるブラウザでの確認

## 13. ユーザー承認ポイントのまとめ

| ID | 時点 | 内容 |
|---|---|---|
| U0 | 今 | この全体プランの承認 |
| U1 | D1 の後 | I-40(+429)と I-44 の方式。共通インタフェース・architecture を変える場合は必須 |
| U2 | D3 の後 | 詳細設計の「案」 |
| U3 | D4d | Admin View の重要なデザイン判断 |
| U4 | D6 | 設計書 PR のマージ(設計の承認) |
| U5 | G2 | 見直した実装フェーズの再承認 |
| — | V2 の後 | 実装 PR のマージ(ユーザーが行う) |

## 14. リスクと対策

| リスク | 対策 |
|---|---|
| I-40 の結論で、interface・architecture の変更が FS や共通処理に波及する | D1 で影響を整理してから U1 で承認を取る。I1 で FS の回帰テストを先に通す |
| 範囲外の社内ホストへ通信してしまう(リダイレクト、DNS rebinding) | R4 で定石を調べ、D2 で設計に入れる。単体・IT で確認し、code-reviewer は省略しない |
| URL の秘密情報が、ログ・索引・ジョブ記録に漏れる | CW-U-17 で伏字の規則を決め、出力経路ごとにテストする |
| 列挙が不完全なまま `Completed` になり、誤って削除される | CW-P-2 と判定表で `Failed` にする。IT で障害を注入して確認する |
| クロールトラップ・長い所要時間・メモリ | 上限(ページ数・時間・保持量)を設定で変えられるようにする。CW-U-14〜16 で見積もる |
| 文書の改訂範囲が広く、文書どうしが食い違う | D5 で全体の整合をレビューする |
| 設計書 PR の後に設計の変更が見つかる | 実装で設計とのずれが見つかったら、実装を止めてユーザーに確認し、設計書の追補 PR で直す |
| 新しい依存ライブラリの保守性・ライセンス | R5 で評価する |
| IT が環境に依存して不安定になる(ポートの競合、時間) | テスト用サーバをコンテナ内に閉じる。タイムアウト・待機の値をテスト用に短く設定する |

ロールバック: 設計書 PR と実装 PR を分けるので、実装 PR を revert すれば元に戻せる。Web Connector の追加は Registry への登録と新しいモジュールが中心で、FS への影響は I1 の変更に限られる。

## 15. 未解決事項

- I-40・I-44 の方式(D1 → U1)。CW-U-1〜20 の方針(D2 → U2)
- 詳細設計書を版上げにするか別文書にするか(D2 で system-designer が決める)
- PR を分けるか、Admin API の変更の有無(G2 で決める)
- ライブラリの選定とテスト用サーバの方式(R5)
