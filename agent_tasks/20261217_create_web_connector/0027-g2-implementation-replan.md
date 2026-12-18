# 0027 実装の再プラン(G2)

日付: 2026-12-18
担当: planner(報告をメインエージェントが保存)
状態: **ユーザー承認済み(U5。2026-12-18)**。回答: プランは「承認して G0・R7 へ進む」、Q1 は「ゲートにする」(CW-U-28 を G0 に含める。不合格なら実装を止めてユーザーに確認する)。0002・0003 の実装フェーズ(I1〜I5・V1・V2・T1)をこのプランで置き換える。0002・0003 の調査・設計フェーズの記述と、0003 のロールバックと PR 分割の流れの考え方は変えない。

## 1. 目的と受け入れ基準

確定した設計書(`connector-web-v0.4.md` ほか、PR #122 でマージ済み)のとおりに Web Connector を実装する。Admin View から登録・編集・クロール実行・状態確認ができる状態にする。

受け入れ基準(0000 の完了条件のうち実装の分。0002 1章を引き継ぐ):

- [ ] ゲート G0(CW-U-21・22)を通過し、結果が research に記録されている。Q1 で「ゲートにする」と答えた場合は CW-U-28 も含める
- [ ] Web のデータソースを Admin View から登録・編集できる。固定文を照合したエラー表示が出る
- [ ] 指定した範囲のサイトをクロールし、文書を検索できる(IT のケース 1)
- [ ] 再クロールで文書が更新・変更なし・削除になる。動きは既存の仕様どおり(IT のケース 2〜4)
- [ ] 列挙が不完全に終わったとき(一時的な障害、範囲外への転送、上限への到達)に既存の文書が削除されない(IT のケース 6・9・14)
- [ ] 範囲外に通信しないこと、接続先の拒否、秘密情報の扱い(設定値・索引・ジョブ記録・ログ)が設計どおりに働く(単体テストと IT のケース 8・11・12・16)
- [ ] URL の表記違いは「RFC 3986 の正規化で同じになる URL」と「リダイレクトでまとまる URL」だけが 1 件になる(IT のケース 13。0003 I3 の条件をユーザー承認で限定したもの。CW-K-19)
- [ ] 単体テスト・契約テスト・IT(crawler・indexer・api)・web の単体テスト・lint・型検査・ビルド・関係する Playwright がすべて成功する。FS の回帰テストも成功する
- [ ] README・compose・設計書(実装で確かめた CW-U の結果)が更新されている
- [ ] PR-1・PR-2 の CI(`ci-result`)が成功している
- [ ] T1(task-reviewer)で「指摘なし」になるか、Critical / Important が解消している

## 2. 確定事項・前提

### 確定事項(設計書・作業記録から引き継ぐもの。プランでは変えない)

- 設計の正本は `connector-web-v0.4.md`。ほかに `crawler-design-decisions-v0.6.md` の 5章(決めてはいけないもの (a)〜(j))、interface v0.4、architecture v0.7、module v0.8、indexer-api v0.11、indexer-architecture v0.12、admin-api v0.7、ui-admin-functions v0.5、フロントエンド設計 v0.8・v0.10、UI 仕様 `sources-v0.4`・`documents-v0.3`・`jobs-v0.3` を使う
- CW-U-21・22 は必須のゲート。不合格なら実装を止め、ユーザーと設計判断に戻る。逃げ道(11.3 の代わりの形、受信を 1 秒に刻む形)は承認に含まれないので、自動では切り替えない
- ゲートの通過条件(仮値。PR #122 のマージで承認済み): 各ケースが期限 + 1 秒以内に戻る。10 回続けて成功する。HTTP と HTTPS の両方で確かめる。スパイクでは期限を 5 秒程度に短くしてよい
- 0003 の I3 のテスト条件(URL の表記違い)は、「RFC 3986 の正規化で同じになる URL と、リダイレクトでまとまる URL」に限定済み(CW-K-19)。リダイレクトのない `/docs` と `/docs/` が別の文書になることも確かめる
- I-49(登録されていない種類の PUT が 500 になる)は直さず、別 Issue にする(CW-K-20)
- PR を分けてよい(0001)。分けたときの流れは 0003 の改訂 3 のとおり(PR-1 のマージ後に main から PR-2 を切り、T1 は PR-2 の CI 成功後・マージ前に行う)

### このプランで決めたこと(根拠つき。U5 で承認を得る)

1. **PR は 2 つに分ける**: PR-1 は Crawler と Indexer(共通インタフェース、`source_updated_at` を null 可にする、Web Connector、IT、compose、README、設計書への結果の記録)。PR-2 は Admin API のテストと Admin View。
2. **Admin API の本体コードは変えない(テストだけ追加する)**。コードで確かめた根拠:
   - `admin/schemas/sources.py:86` は `connector_config: dict[str, Any]` を中身を見ずに中継する
   - `admin/services/source_commands.py:4` は `connector_type` を検証しない
   - `admin/schemas/documents.py:34,55` と `derivation/document_view.py:90,113` では、`source_updated_at` は `str | None` で、値がなければ `None` になる
   - admin-api v0.7 の改訂履歴(11行目)にも「本版で変更は要らない」とある
   - OpenAPI(`openapi/admin-v1.json`)も変わらない
3. **依存の版は Crawler だけ上げる**: urllib3 `>=2.8.1,<3`、lxml `>=6.2.1,<7`、protego `>=0.7,<0.8`。Indexer(lxml 6.1.3・urllib3 2.8.0)と api(urllib3 2.8.0)の lock は変えず、別 Issue を提案する。
   - 根拠: CW-P-49 の推奨案は「Crawler だけ上げ、Indexer・api は別 Issue」で、PR #122 のマージで承認済み。0000 のスコープ外「Web Connector に直接関係しない既存機能の改善」にも当たる。アプリは別々のコンテナなので、版がずれても実行時に衝突しない
   - 改めてのユーザー確認は不要と判断(U5 のプラン承認に含める)。完了報告で版のずれを伝える
4. **`.github/scripts/ci_changes.py` とルート README の CI の表は、原則として変えない**。テスト用サーバを `tests/integration/crawler/` 配下に置けば、既存の規則で足りる(`apps/crawler/**`、`apps/indexer/**`、`tests/integration/crawler/**`、`deploy/compose/**`、`scripts/run-crawler-integration-test.sh`)。P1-10 で、実際の変更ファイルを `classify_path` で確かめる。規則にない場所へ置いた場合だけ、`ci_changes.py` と README の表を一緒に直す
5. **HTTP 通信は早い段階で独立させ、途中で一度レビューする**(V1a)。URL 正規化と HTTP 通信がそろった時点で、code-reviewer と test-reviewer に見せる。範囲外への通信の防止(SSRF)と期限の保証という安全上重要な部分を、上に積む前に固めるため
6. **デプロイの順序**: PR-1 は Indexer と Crawler を同時に含む。初回のデプロイでは同時に更新して問題ない
   - 理由: FS は必ず `source_updated_at`(mtime)を送る。新しい Crawler が値を省くのは Web のページだけで、Web のソースがまだない時点では古い Indexer に拒否されるバッチが生じない
   - 一般の手順(Indexer を先に、戻すときは Crawler を先に)は README に書く(設計書 15章)
   - PR のマージ順(PR-1 → PR-2)は、デプロイの順序とは独立。PR-2 を入れる前の Admin View では、更新日の「読み取れません」と、警告の「未知の警告」が出る(表示だけの問題。設計書 15.1)

### 前提

- PR-1 は今のブランチ `feat/web-connector`(main の 21ad3c3 から作成)で作る。PR-2 は、PR-1 のマージ後に main から `feat/web-connector-admin` を切る
- 実装フェーズを始める時点の HEAD の SHA を、メインが作業記録に残す。PR-1 のレビューの比較基準にする。PR-2 の基準は、PR-2 を切った時点の SHA
- 各フェーズは、終わるたびにコミットする(フェーズ単位で revert できるようにするため)
- 各サブエージェントへの依頼には次を必ず書く: タスク名、読むファイル(STATUS.md と該当するプラン)、作業範囲、禁止事項(作業記録・STATUS.md・`agent_tasks` 配下を書かない、要件にない機能を足さない、設計とのずれに気づいたら実装を止めて報告する)、報告の形式。rm・cp は対話式のエイリアスなので、`/bin/rm -f`・`/bin/cp -f` を使うよう指示し、完了後にプロセスが止まったことを確かめさせる
- IT のポートは 9200・8000・8001 で固定。別プロジェクトの Fess などが 9200 を使っていても、他のコンテナは止めない
- test-reviewer が変異確認をしている間は、IT・E2E を実行しない

## 3. 影響範囲(主なもの)

### PR-1

- Crawler の共通部分
  - `connectors/interface/models.py:27-34,44-49`(`source_updated_at` を `datetime | None` に、`Completed.secret_url_excluded_count`)
  - `connectors/interface/errors.py:116-129`(`ConnectorInterrupted` を通す)
  - `connectors/interface/connector.py`(`create(..., interrupt=None)`)
  - `connectors/registry.py`(保護ラッパが `interrupt` を中に渡す。`WEB` の登録と `create_connector_registry(web_settings, web_net)`)
  - `documents/enumeration.py:138-146`(`_check_shape`)
  - `crawl/start.py:114-115`、`crawl/executor.py:157-174`(`_end_abnormally`)、`crawl/run.py:421`、`crawl/warning_log.py`、`crawl/batch_registration.py:58`
  - `infrastructure/indexer_client/models.py:37`・`payloads.py:191-197`
  - FS Connector(`interrupt` を受け取って使わない。件数 0)
  - `config.py`・`main.py`(`WebSettings`)
- Crawler の新規: `connectors/web/`(設計書 12.1 の 18 ファイル)、`tests/connectors/web/`
- 依存: `apps/crawler/pyproject.toml`・`uv.lock`、`tests/architecture/dependency_rules.py`
- Indexer
  - `api/schemas.py:159`、`documents/requests.py:32`、`api/batch.py:69`、`documents/search_document.py:62`
  - テスト: `tests/api/test_validation.py`、`documents/extraction` の回帰テスト
- IT: `tests/integration/crawler/`(compose.test.yaml、テスト用 HTTP サーバ、テストケース、README)、`scripts/run-crawler-integration-test.sh`(`IT_SERVICES`)
- compose・文書: `deploy/compose/compose.yaml`(固定のサブネット)、`deploy/compose/README.md`、`apps/crawler/README.md`、ルート `README.md`
- 設計書: `connector-web` の次の版、または追補(実装で確かめた CW-U の記録)

### PR-2

- `apps/web/src/admin/features/sources/form/`: `connectors/web.ts` を新規作成。種別から項目定義への対応を 1 か所にまとめる。`fromSettings.ts`・`toRequest.ts`・`serverErrors.ts`・`fieldMap.ts`・`rules.ts`
- `apps/web/src/admin/lib/expectedFields.ts:73,89`
- `apps/web/src/admin/features/jobs/catalogs/warningCatalog.ts`・`failureReasons.ts`(JOB-P-2)
- `documents` の表示(DOC-P-1)
- Playwright: `tests/e2e/admin/sources|documents|jobs/`、`tests/real-backend/admin/sources.spec.ts`
- `apps/api/tests/admin/`(テストだけ)

## 4. フェーズ一覧

```
[U5] → G0(ゲートのスパイク) ∥ R7(原文の再確認) → GG(ゲートの判定。不合格ならユーザーへ)
 → P1-1(Crawler の共通部分) ∥ P1-2(Indexer)
 → P1-3(依存・設定・骨組み)
 → P1-4(URL) ∥ P1-5(HTTP 通信) ∥ P1-6a(文字コード・内容・HTML)
 → V1a(URL と HTTP の中間レビュー) ∥ P1-6b(robots・判定表) ∥ P1-7(設定の検証)
 → P1-8(列挙・取得・Connector・登録)
 → P1-9(compose と IT)
 → P1-10(README・CI の確認)∥ P1-11(設計書への結果の記録)
 → V1(PR-1 のレビュー)→ V2(PR-1 の CI)→ ユーザーが PR-1 をマージ
 → P2-1(Admin View)→ P2-2(Admin API のテスト・Playwright)
 → V1(PR-2 のレビュー)→ V2(PR-2 の CI)→ T1 → ユーザーが PR-2 をマージ
```

| ID | 内容 | 担当 | 依存 | 並列 | PR |
|---|---|---|---|---|---|
| G0 | CW-U-21・22(Q1 によっては CW-U-28 も)の使い捨てスパイク | code-implementer(リポジトリの外) | U5 | R7 と並列 | — |
| R7 | CW-U-30 の原文の再確認 | web-researcher | U5 | G0 と並列 | — |
| GG | ゲートの判定と、プランの見直し | メイン(必要ならユーザー) | G0・R7 | — | — |
| P1-1 | Crawler の共通部分の変更 | code-implementer | GG | P1-2 と並列 | 1 |
| P1-2 | Indexer で `source_updated_at` を任意にし、回帰テストを足す | code-implementer | GG | P1-1 と並列 | 1 |
| P1-3 | 依存・`WebSettings`・設定・依存ルール | code-implementer | P1-1 | — | 1 |
| P1-4 | URL の正規化・範囲・名前の分類・伏字 | code-implementer | P1-3 | P1-5・P1-6a と並列 | 1 |
| P1-5 | HTTP 通信モジュール | code-implementer | P1-3、R7 の値 | P1-4・P1-6a と並列 | 1 |
| P1-6a | 文字コード・内容・HTML の抽出・保持領域 | code-implementer | P1-3、G0(CW-U-28) | P1-4・P1-5 と並列 | 1 |
| V1a | URL と HTTP 通信の中間レビュー | code-reviewer ∥ test-reviewer | P1-4・P1-5 | P1-6b・P1-7 と並列 | 1 |
| P1-6b | robots と判定表 | code-implementer | P1-5 | P1-7 と並列 | 1 |
| P1-7 | `validate_config` | code-implementer | P1-4 | P1-6b と並列 | 1 |
| P1-8 | 列挙・取得・Connector・登録・契約テスト | code-implementer | P1-6a・P1-6b・P1-7、V1a の指摘の解消 | — | 1 |
| P1-9 | 同梱の compose と IT | code-implementer | P1-8・P1-2 | — | 1 |
| P1-10 | README と CI の確認 | code-implementer(軽ければメイン) | P1-9 | P1-11 と並列 | 1 |
| P1-11 | 設計書に CW-U の結果を記録 | system-designer → document-reviewer | P1-9 | P1-10 と並列 | 1 |
| V1(PR-1) | PR-1 全体のレビュー | code-reviewer ∥ test-reviewer | P1-10・P1-11 | — | 1 |
| V2(PR-1) | PR-1 の CI | メイン | V1 | — | 1 |
| P2-1 | Admin View | code-implementer | PR-1 のマージ | — | 2 |
| P2-2 | Admin API のテストと Playwright | code-implementer | P2-1 | — | 2 |
| V1(PR-2) | PR-2 のレビュー | code-reviewer ∥ test-reviewer ∥ web-ui-reviewer | P2-2 | — | 2 |
| V2(PR-2) | PR-2 の CI | メイン | V1 | — | 2 |
| T1 | タスク全体のレビュー | task-reviewer | V2(PR-2) | — | — |

並列の欄のフェーズを同時に進めるときは、触るファイルが重ならないように依頼で範囲を指定する。同じ作業ツリーで並列に動かす場合は、コミットを分ける。

## 5. 調査とゲート

### G0: 期限の保証のスパイク(必須のゲート)

- 目的: 1 要求の期限の保証(7.4・11.3)が成り立つかを、ほかの実装より先に確かめる(設計書 18.4)
- 入力: 設計書 7.4・11.3・18.4、decisions 5章、`research/feasibility-poc.md`・`feasibility-poc-followup.md`(B1〜B5。R6b の `server.py`・`guard.py` の形)
- 担当: code-implementer。コードはリポジトリの外(スクラッチ領域)に置き、本実装には入れない
- 実行の条件
  - Linux のコンテナで行う。基盤イメージは Crawler と同じ `python:3.12.16-slim-bookworm@sha256:935c3c5b…`(`apps/crawler/Dockerfile:15`)で、ホストの Docker を使う
  - 依存は使い捨ての仮想環境に入れる。urllib3 2.8.1 以上(本実装の版)を使い、Q1 で CW-U-28 を含める場合は lxml 6.2.1 以上も入れる。自己署名の証明書が要る場合は、使い捨ての依存として入れてよい
  - 相手は、同じコンテナの中で立てる HTTP・HTTPS のサーバだけ。IT の compose には依存せず、外部のサイトには接続しない
- 確かめる項目(期限は 5 秒程度に短くしてよい)
  - CW-U-21 (1): urllib3 の `HTTPSConnection` で、ソケットの生成を差し替えられるか(`_new_conn` に相当する部分の上書き)。TCP 接続の前に `DeadlineGuard` に登録でき、検査済みの IP へ接続できるか。SNI と証明書の検証は元のホスト名で行われるか。依存する内部 API の名前と、版の範囲も記録する
  - CW-U-21 (2): TLS ハンドシェイクのバイトを 1 バイトずつ遅く送るサーバに対して、呼び出しが期限 + 1 秒以内に戻るか
  - CW-U-22: 次の 3 つの遅い応答について、別スレッドの `shutdown(SHUT_RDWR)` で受信待ちが戻り、期限 + 1 秒以内に終わるか。HTTP と HTTPS の両方で確かめる
    - ヘッダを 1 バイトずつ送る応答
    - 本文を 1 バイトずつ送る応答
    - gzip の本文を 1 バイトずつ送る応答(`read1(amt, decode_content=True)`)
  - 各ケースを 10 回続けて実行し、すべてが条件を満たすこと
  - (Q1 で「ゲートにする」と答えた場合)CW-U-28: lxml の HTML パーサ(`huge_tree` は無効)で、巨大なテキストノード・深い入れ子による解析の打ち切りを、エラーログの種類・水準から検知できるか。通常の壊れた HTML(閉じタグの欠落など)を失敗と誤って判定しないか。木の根が得られない場合も確かめる。合格の条件は「検知の条件が 1 つに決まり、打ち切りの全ケースで検知でき、通常の壊れた HTML の全ケースで誤検知しない」
- 成果物: スパイクの報告。メインエージェントが `agent_tasks/20261217_create_web_connector/research/gate-deadline-spike.md` に保存する。ケースごとの結果・所要時間・再現手順・使った版を含め、CW-U-28 を含めた場合はその条件も書く
- ロールバック: リポジトリは変えないので不要。スクラッチの片付けと、コンテナが止まったことの確認だけ行う
- ゲートの実行はスパイクに限る。ここではレビューは置かない(本実装に入らない使い捨てのコードのため)。判定は GG で行う

### R7: CW-U-30 の原文の再確認(調査)

- 目的: 設計書 4.2・5.2 の値を、コードに書く前に原文で確かめる(設計書 18.4 の CW-U-30 にそう求められている)
- 担当: web-researcher。出力先: `agent_tasks/20261217_create_web_connector/research/cw-u-30-source-recheck.md`
- 論点
  1. IANA の特別用途のアドレスの表で、`192.0.0.0/24` の列の値(Forwardable・Globally Reachable と、例外の `192.0.0.9/32`・`192.0.0.10/32`)
  2. Azure の `168.63.129.16`、GCP の `fd20:ce::254`、OCI の `fd00:c1::a9fe:a9fe` の一次情報
  3. AWS の `fd00:ec2::253`・`fd00:ec2::123`(EC2 User Guide の「Link-local addresses」)
  4. WHATWG URL(`url.bs`)の query state・fragment state での `\` の扱い
- 完了条件: 論点ごとに原文の出典と結論があり、確かめられなかった点が明記されている
- 結果を使うフェーズ: P1-5(`address_guard` の固定の拒否範囲)、P1-4(`\` の扱いのテスト)。G0 と並列に実行できる

### GG: ゲートの判定(メインエージェント)

- CW-U-21・22 がすべての通過条件を満たしていれば、P1 へ進む
- **1 つでも満たさなければ、実装を止める。** 状況と、設計書 18.4 の逃げ道を含む選択肢をまとめてユーザーに確認し、STATUS を `blocked` にする。逃げ道を採るときは、設計書の改訂(system-designer → document-reviewer)とユーザーの承認を経てから再開する
- CW-U-28 の扱い
  - Q1 で「ゲートにする」と答えた場合: 不合格(条件が決まらない)なら、同じく止めてユーザーに確認する。選択肢は「逃げ道の受け入れ」「解析の上限を変える」など
  - 「冒頭の確認」と答えた場合: P1-6a で実測し、決まらなければ設計書 18.4 の逃げ道(根が得られないときだけを失敗にする)で作る。そのときは残るリスクを作業記録と完了報告に書く
- R7 の結果の扱い
  - 確定した値(CW-K-29)と原文が食い違う場合は、ユーザーに確認する
  - AWS の 2 つのアドレスの用途を確かめられた場合、加えるかどうかはユーザーの判断。決めてはいけないもの (c) に当たるため、P1-5 の前に確認する。確認できなければ加えない(設計書 4.2)
- 作業記録: メインエージェントが、判定の結果と、どのファイルを根拠にしたかを残す

## 6. 実装フェーズ(PR-1。ブランチ `feat/web-connector`)

すべてのフェーズに共通する受け入れ基準: `apps/crawler`(または `apps/indexer`)で `uv run pytest`、`uv run ruff check`、`uv run ruff format --check` が通ること。共通部分に触れるフェーズでは、FS の既存テストもすべて通ること。設計書の「決めてはいけないもの」(decisions 5章 (a)〜(j))を変えていないこと。

### P1-1: Crawler の共通部分

- 入力: 設計書 9.2・10.1・11.2〜11.5・13.1(共通部分)・13.3・16章の interface・architecture・FS の行。interface v0.4 3.2・3.3・4章。architecture v0.7 4.6・4.7・6.3・3.3.1。FS 文書 v0.4
- 作業
  - interface: `DocumentMetadata.source_updated_at` を `datetime | None` にする(値があるときだけタイムゾーンを検査)。`Completed.secret_url_excluded_count: int = 0` を追加。`ConnectorInterrupted` を追加(`Exception` の子で、`ConnectorError` の子にしない)。`create` にキーワード専用の `interrupt` を追加。`converting_unexpected_errors` が `ConnectorInterrupted` を変換せずに通す
  - 保護ラッパが `interrupt` を中に渡す
  - `_check_shape` で件数を検査する(0 以上の整数でなければ `connector_internal_error`)
  - `crawl`: `start.py` で中断の問い合わせ関数を作って渡す(`JobContext.check(LOCAL_CHECKS)` を包む)。`_end_abnormally` で `ConnectorInterrupted` を確認点に変える(`cancelled`・`lock_lost`・`internal_error`)。`Completed` の件数が 1 以上なら、`WarningLog` に `secret_urls_excluded`(`count`)を記録する
  - 登録の受け渡しの型を `datetime | None` にし、値がなければ項目を送らない(`indexer_client` の models・payloads)
  - FS は `interrupt` を受け取って使わない。件数は 0
- テスト: 設計書 13.1 の「共通部分」の 5 項目、13.3 のうち FS の分(`interrupt` を無視すること、件数 0)、`indexer_client` の項目の省略
- 受け入れ基準: Crawler の全単体テストと契約テストが通ること。FS の挙動が変わっていないこと(既存テストが無修正で通ること。`source_updated_at` のある FS の検査は変えない)
- 並列・依存: GG の後。P1-2 と並列にできる。ロールバック: コミットを revert

### P1-2: Indexer

- 入力: 設計書 9.2・9.5(欠点 4)・13.5・16章の Indexer の行。indexer-api v0.11 4.3、indexer-architecture v0.12
- 作業
  - `DocumentBody.source_updated_at` を `Timestamp | None = None` にする(省略と null を同じ「なし」として受ける)
  - `DocumentInput`・`api/batch.py:69` の詰め替えで `None` を通す
  - `search_document.py` で、値がなければ項目を書かない
  - `is_unchanged` の式は変えない
- 既存テストの変更
  - `apps/indexer/tests/api/test_validation.py:277-293`: `source_updated_at` を「欠落は 400」の並びから外し、欠落を受け付けるテストに置き換える。271・272 行の `no-tz`・`int` は 400 のまま
  - 同じファイルに null を 400 とするケースがあるかを Grep で確かめ、あれば同じく直す
- 追加テスト(13.5)
  - UTF-8 の本文に `<meta charset="shift_jis">` が残る HTML から、本文が正しく抽出されること
  - 私用領域のガードのテストベクタ(境界の U+E000・U+F8FF を含む)。Crawler の `charset` のテストと同じベクタを置き、両方に「片方を変えたらもう片方も変える」と書く
  - 省略と null の受け付け。検索インデックスに項目を書かないこと。なし → なしは `unchanged`、あり → なし・なし → ありは `updated`
- 受け入れ基準: Indexer の全単体テストが通ること。値があるときの既存の挙動(タイムゾーンなしは 400 など)が変わっていないこと
- 任意: `tests/integration/api/support.py:1056` のコメント「Indexer は必ず書く」が事実と合わなくなるので、直すかを判断する(コメントのみ。直すと api の IT が CI の対象になる)
- 並列・依存: P1-1 と並列にできる。ロールバック: revert

### P1-3: 依存・設定・骨組み

- 入力: 設計書 3.3・12.1〜12.4、module v0.8
- 作業
  - `pyproject.toml` の依存を変える(urllib3 `>=2.8.1,<3`、lxml `>=6.2.1,<7`、protego `>=0.7,<0.8`)。`uv lock` で更新し、`uv lock --check` が通ることを確かめる
  - `connectors/web/settings.py`(`WebSettings`。3.3 の全項目と範囲)を作る
  - `config.py` で `LORELEY_CRAWLER_WEB_*` を読む(既存の `fs_*` と同じ `_pick` の形)。起動時に範囲と `ca_bundle_path` の読み取りを検査し、違反は `ConfigError` にする
  - `main.py` で `max_body_bytes` に `max_raw_bytes` を渡す
  - `dependency_rules.py` の `_SUB_MODULES`・`ALLOWED`・`EXTERNAL_LIBRARY_OWNERS` を変える(urllib3 の所有者に `connectors.web` を加え、lxml・protego の所有者は `connectors.web` だけにする)
  - `connectors/web/__init__.py` などの空の骨組みを作る。**レジストリへの登録はまだしない**(P1-8 で行う)
- テスト: `WebSettings` と環境変数の読み取り(既定値、範囲の違反、CA を読めない場合)、依存ルールの検査
- 受け入れ基準: urllib3 2.8.1 の lock で、Crawler の既存テストがすべて通ること(`infrastructure.indexer_client` を含む。設計書 18.1 の未確認事項の解消)。Docker イメージのビルドが通ること(lxml のホイールが入ること)
- ロールバック: revert(lock も一緒に戻る)

### P1-4: URL(`urls.py`・`redaction.py`)

- 入力: 設計書 4.1・5章全体・6.2・6.5(形の規則)・10.1・10.2・13.1 の `urls`・`redaction`。R7(`\` の扱い)
- 作業
  - 規則 1〜9 を実装する(`\` の置き換え、規則 6 の (1)〜(4) の順序、規則 7)。`URL_RULE_VERSION = 1`
  - 正規化の関数は、セッション ID を除いたかどうかを返す
  - パラメータの抽出は正規化と共有し、設定値の検査用の入力(3.2 手順 3 の定義)も同じ処理で返せるようにする
  - 名前の分類の関数を 1 つにする(セッション ID の完全一致 → 認証値の規則 → 通常)
  - その他: 範囲の判定、既定の接頭辞の導出、形の規則、対象外の拡張子、防御の重ね、URL の表示形
- テスト: 設計書 13.1 の `urls`・`redaction` の行の全項目。`urlsplit` に `\` を含む URL を渡したときの挙動の確認(CW-U-30 の残り)も含める。ゴールデンテストはデータの表(JSON など)にしてもよい
- 受け入れ基準: 13.1 の全観点のテストが通ること。冪等性(`normalize(normalize(u)) == normalize(u)`)がゴールデンの全入力で成り立つこと
- 並列: P1-5・P1-6a と並列にできる(触るファイルが別)。ロールバック: revert

### P1-5: HTTP 通信(独立したモジュール。`address_guard.py`・`deadline.py`・`transport.py`・`pacing.py`・`retry.py`)

- 入力: 設計書 4.2・7章全体・8章(通信の結果の分類に要る範囲)・11.3・11.4・13.1 の `address_guard`・`deadline`・`retry`・`pacing`・13.2。G0 の結果(`research/gate-deadline-spike.md`)。R7
- 作業
  - 名前解決: デーモンスレッドで行い、期限をつける。残るスレッドはプロセス全体の計数器で上限を管理する(計数器は注入できる形にする)
  - 全アドレスの検査: 固定の拒否範囲(CW-K-17・29、R7 で確かめた値)、IPv6 に埋め込まれた IPv4、`denied_networks`
  - 返った順にアドレスを試し、接続の待ちは全アドレスの合計で管理する
  - `DeadlineGuard`: G0 で合格した方式でソケットを差し替え、作った直後に登録する
  - IP を固定した接続で、SNI と証明書の検証は元のホスト名で行う。`ca_bundle_path` はシステムの信頼ストアに追加する
  - 固定のヘッダを送り、接続は再利用しない
  - `preload_content=False` と `read1` で読み、展開後の大きさの上限を守る
  - 途中切断と応答の異常を区別する(7.5 の表。urllib3 と `http.client` の例外を、実装の中で確かめて対応させる)
  - リダイレクトは 1 段ずつ辿る。各段の範囲・robots・接続先の検査は、呼び出し側が注入する関数で行う。`transport` は `urls` を import せず、P1-8 でつなぐ
  - ループの検出は、1 回の要求の連鎖の中だけで行う
  - ペーシング: ホストごとに次の時刻を持ち、待ちは 1 秒刻みで中断できる(`interrupt`)
  - 列挙中のリトライ (a): 対象・回数・バックオフ・`Retry-After`・列挙全体の上限
- 実装時に確かめる CW-U
  - CW-U-23: 実装と単体テストで確かめる。確認の結果によらず、デーモンスレッドの形で作る
  - CW-U-25: ローカルのサーバで `read1` の早すぎる `b""` を再現し、扱いを途中切断(リトライの対象)にする
- テスト
  - 13.1 の `address_guard`・`deadline`・`retry`・`pacing` の全観点
  - 13.2 の全観点(テストのプロセスの中に 127.0.0.1 のサーバを立て、`web_net` の注入でループバックを許可する): ヘッダ・TLS ハンドシェイク・gzip が遅い応答が期限で止まること(HTTP・HTTPS)、圧縮爆弾、6 層の `DecodeError`、途中切断の各事象、接続を再利用しないこと、`Referer`・`Cookie` を送らないこと、CA を追加すると通り追加しないと失敗すること、IP を固定しても SNI と検証が元のホスト名で行われること、Cookie を付けて同じ URL へ転送するとループになること
  - CI の Python のジョブは Linux(ubuntu)で動くので、期限のテストは Linux での回帰テストを兼ねる。時間の余裕は短い期限 + 許容幅で取り、不安定にならないようにする
- 受け入れ基準: 上のテストが Mac のローカルで通ること。不安定な時間依存のテストがないこと(3 回続けて実行して確かめる)
- 並列: P1-4・P1-6a と並列にできる。ロールバック: revert

### P1-6a: 文字コード・内容・HTML・保持領域(`charset.py`・`content.py`・`html_links.py`・`cache.py`)

- 入力: 設計書 6.1(リンクの抽出・解析の失敗)・6.3(meta robots)・6.6・9章全体・13.1 の `charset`・`content`・`html_links`・`cache`。G0 の CW-U-28 の結果(Q1 による)
- 作業
  - 9.5 の決定の順序、ラベルの表、prescan、私用領域のガード、変換
  - `mime_type` と拡張子による補正
  - `source_updated_at` の解釈と妥当性の検査(CW-P-54)
  - `title` と `size_hint`、変換後の大きさでの `oversize`
  - lxml でのリンク・`base`・meta refresh・meta robots・`title` の抽出と、解析の失敗の検知(CW-U-28 で決めた条件、または逃げ道)
  - 入る余地があるときだけ入れる保持領域
- 実装時に確かめる CW-U
  - CW-U-24: Indexer のコードで `title` の上限を確かめ、上限があれば同じ長さで切り詰める
  - CW-U-28: Q1 で「冒頭の確認」と答えた場合は、ここで実測する
- テスト: 13.1 の該当行の全観点。私用領域のテストベクタは P1-2 と同じにする
- 並列: P1-4・P1-5 と並列にできる。ロールバック: revert

### V1a: URL と HTTP 通信の中間レビュー

P1-4・P1-5 が終わった時点で行う(8章)。Critical・Important の指摘が残っている間は、P1-8 に進まない。

### P1-6b: robots と判定表(`robots.py`・`classify.py`)

- 入力: 設計書 6.3・7.5(表)・8.1〜8.5・13.1 の `robots`・`classify`
- 作業
  - protego の包み。ホスト(オリジン)ごとに 1 回取得して保持する。取得の結果ごとの扱い(同じオリジンの 3xx だけを 5 回まで辿る、など)を実装する
  - 製品トークン `Loreley-Crawler` で照合する
  - 判定表の 8.1〜8.3 の全行を `ConnectorError` に写像する。説明文の形(8.5。`format_display_text` を通し、URL は表示形)も実装する
- テスト: 13.1 の `robots`・`classify` の行の全観点(CW-K-25 の起点の行、7.5 の表の全行、`fetch` の分類を含む)
- 依存: P1-5。P1-7 と並列にできる。ロールバック: revert

### P1-7: `validate_config`(`config.py`)

- 入力: 設計書 3.1・3.2(手順 1〜4、固定文の表)・4.1・10.1・13.1 の `config`。UI 仕様 `sources-v0.4.md` 2.3.4(固定文の完全一致)
- 作業
  - 3.2 の検査の順序と、最初の 1 件だけを報告する契約を実装する。固定文の文字列は表と完全に一致させ、FS と共通の文言は FS の定数を使う
  - 認証値の検査の入力は、正規化で何かを除く前の値(P1-4 の共有の抽出を使う)
  - セッション ID は「正規化で除いたか」で判定する
  - 名前の分類は P1-4 の関数と同じものを使う
  - I/O(名前解決を含む)は行わない
- テスト: 13.1 の `config` の行の全観点。特に `/docs/a;token=x/../index.html`、符号化された `..`、符号化された名前、`cftoken` がセッション ID として分類されること、`/a;\token=x` は認証値にならないこと、`key`・`auth` が受け付けられること、空白の扱い、固定文の表の全行
- 依存: P1-4。P1-6b と並列にできる。ロールバック: revert

### P1-8: 列挙・取得・Connector・登録(`enumeration.py`・`fetch.py`・`connector.py`、レジストリ)

- 入力: 設計書 6.1・6.5・6.6・7.6・8.3・9.1・9.6・11章・12.4・12.5・13.1 の `enumeration`・中断・13.3
- 作業
  - 幅優先の列挙。URL の状態(`discovered`・`processed`・`emitted`)と規則 (1)〜(5) に従う
  - 起点の表(8.1)は、要求した URL で選ぶ
  - 上限(`max_pages`、発見した URL の数)に達したら `Failed` にする
  - 形の規則で範囲外にした件数をログに出す(CW-P-61)
  - 認証値で範囲外にした件数を `Completed` に載せる
  - `fetch`(保持領域から返すか、取り直して判定表で分類する)
  - 中断の問い合わせを入れる位置: 要求の前、リダイレクトの各段の前、待ちの途中
  - `close()` を実装する
  - リダイレクトの各段の検査関数(範囲・robots・接続先)を `transport` につなぐ
  - INFO・WARNING のログ(12.5。URL は表示形だけ、例外は型名だけ)
  - `registry.py` に `WEB = "web"` を登録し、`create_connector_registry(..., web_settings, web_net)` にする。`main.py` で `WebSettings` を渡す
- 既存テストの変更: `apps/crawler/tests/connectors/test_registry.py:23-30`(`web` が未登録であることを確かめるテスト)を、`{"file_system", "web"}` が登録されていることを確かめるテストに直す
- テスト
  - 13.1 の `enumeration` の全ケース(page-a → page-b → page-c、逆順、起点どうしの転送、ループ、`max_pages` の数え方、CW-P-61 の件数)と中断
  - 13.3 の契約テスト(`test_connector_contract.py` に Web を加える。`source_updated_at` が `None` の文書を許すように分岐させ、#8 のストリーミングの観点も含める)
- 受け入れ基準: Crawler の全テストと依存ルールの検査が通ること。FS の回帰テストも通ること
- 依存: P1-6a・P1-6b・P1-7 と、V1a の Critical・Important の解消。ロールバック: revert(登録を外せば Web は使えなくなる)

### P1-9: 同梱の compose と Crawler の IT

- 入力: 設計書 4.3・13.4・15章・16章の compose・IT の行。`tests/integration/crawler/README.md`。`scripts/run-crawler-integration-test.sh`
- 作業
  - `deploy/compose/compose.yaml` の既定のネットワークに固定のサブネットを定義し、同じ変数(例: `LORELEY_COMPOSE_SUBNET`)を `LORELEY_CRAWLER_WEB_DENIED_NETWORKS` に渡す
  - CW-U-26: 既定のサブネットの値は、社内のネットワークと重なりにくい範囲から選ぶ。既存の環境でネットワークを作り直す必要があるかを Docker で確かめ、README に書く
  - テスト用の HTTP サーバのコンテナを作る(Python の標準ライブラリ。基盤イメージは Crawler と同じ。置き場所は `tests/integration/crawler/` 配下、例 `web-site/`)。静的なサンプルサイトと、障害を注入するエンドポイント(503 を 1 回、`Content-Length` に満たない切断を 1 回、429 と `Retry-After`、遅い応答、ループ、範囲外への転送、セッション ID を付けるサイト、Shift_JIS・EUC-JP、`Last-Modified` のないページ、アクセスログ)を持たせる。サーバは OpenSearch・Indexer と別のネットワークに置き、Crawler を両方につなぐ
  - `compose.test.yaml` の変更: `LORELEY_CRAWLER_WEB_*` を IT 用の短い値にする(期限 10 秒、バックオフの初期値 0.1 秒など)。`DENIED_NETWORKS` には OpenSearch・Indexer のネットワークを入れる
  - `run-crawler-integration-test.sh` の `IT_SERVICES`・`IT_WAIT_CHECKS` にサーバを加える。`scripts/lib/it-common.sh` の変更が要るかも確かめる
  - テストケース: 設計書 13.4 のケース 1〜19。ケース 13 は承認済みの限定条件どおり(`%7E` と `~`、ホストの大文字、既定のポート、`/docs` → `/docs/` のリダイレクト、リダイレクトのない `/docs` と `/docs/` は別の文書)。ケース 18 は G0 の後の回帰として扱い、止まらなければ逃げ道に自動で切り替えず、実装を止めてユーザーに確認する
  - サンプルの元データとケースの説明を `tests/integration/crawler/README.md` に書く
- 受け入れ基準: `scripts/run-crawler-integration-test.sh` で、新しいケースと既存のケース(FS のケース 19 を含む)がすべて通ること。indexer と api の IT も通ること(compose と Indexer を変えたため)。実行時間を作業記録に残す。CI の IT のジョブの `timeout-minutes: 45` に十分な余裕があること
- 注意: 実行時間が長すぎる場合は、間隔・期限を IT 用に縮めて調整する(`request_interval_seconds` の下限は 0.5 で、設定の契約は変えない)。それでも足りなければ、`ci.yml` の上限を上げるかをメインがユーザーに確認する
- ロールバック: revert(compose のネットワークの変更は、IT の環境だけで確かめてからコミットする)

### P1-10: README と CI の確認

- 入力: 設計書 16章の README・CI の行(既知の制約の一覧)、ルート README の「CI」、`.github/scripts/ci_changes.py`
- 作業
  - `apps/crawler/README.md`: Web Connector の設定例、範囲の指定、環境変数 `LORELEY_CRAWLER_WEB_*`、社内 CA の指定、`denied_networks`、デプロイの順序(Indexer を先に、戻すときは Crawler を先に)、定期起動の間隔と TTL の目安、ロールバックの手順、起点の変更の注意、既知の制約(16章の README の行のすべて)
  - `deploy/compose/README.md`: サブネットの変数とその変え方、ネットワークの作り直し、同梱の compose を使わない環境での設定
  - ルート `README.md`: 必要な範囲で更新する
  - `tests/integration/crawler/README.md`: P1-9 で更新済みであることを確かめる
  - CI の確認: PR-1 の変更ファイルを `classify_path` に当て(ローカルで Python を実行してよい)、期待する IT が選ばれることを確かめる。規則の変更が要らなければ、その結論を作業記録に残す。要る場合は `ci_changes.py`・そのテスト・README の表を一緒に直す
- 受け入れ基準: 設計書と README の記載が一致していること。P1-11 と並列にできる

### P1-11: 設計書への結果の記録

- 入力: G0・R7・P1-5・P1-6a・P1-9 の結果(CW-U-21〜26・28・30)。担当: system-designer(起草)→ document-reviewer
- 作業: decisions 5章の「結果は設計書の改版で記録する」に従い、`connector-web` の次の版(または追補)に記録する。CW-U の結果(依存する urllib3 の内部 API の名前、既定のサブネットの値、lxml の検知の条件または逃げ道の採用、Indexer の `title` の上限、`read1` の扱い、R7 の確認結果)と、16章の「未了」の行の状態。判断の内容を変える記述は入れない。変更が要るとわかったら、メインに返してユーザーに確認する
- 受け入れ基準: document-reviewer の指摘が「指摘なし」になるか、Critical・Important が解消していること

## 7. 実装フェーズ(PR-2。PR-1 のマージ後に main から `feat/web-connector-admin` を切る)

### P2-1: Admin View

- 入力: 設計書 3.1・3.2(固定文の表)・4.1・9.2・10.1・13.6・16章の Admin View・UI 仕様の行。`ui-admin-functions-v0.5.md`、フロントエンド設計 v0.8・v0.10。UI 仕様 `sources-v0.4.md`(WU-P-1〜11・2.3.4)、`documents-v0.3.md`(DOC-P-1)、`jobs-v0.3.md`(JOB-P-1・2)、モック `mockups/admin-sources-detail-v0.4.html`
- 作業
  - `connectors/web.ts` で 7 項目を定義する(数値は既定値を入れた状態から始め、7 項目を常に送る。`include_prefixes: []`)
  - `connector_type` から項目定義への対応を 1 か所にまとめ、`file_system` 固定の分岐をなくす(F 3.9)
  - 種別の選択肢に「Web サイト」を加える。「詳細な取得設定」の折りたたみ、robots をオフにしたときの警告、運用上の注意、URL の前後の空白の除去(WU-P-6)を実装する
  - `serverErrors.ts` で固定文を照合する(2.3.4 と完全一致)
  - 設定値の表示に Web を加える
  - `expectedFields.ts:73,89` から `source_updated_at` を外し、null のときは「なし」(補助色)と表示する
  - `warningCatalog.ts` の `KNOWN_WARNINGS` に `secret_urls_excluded` を加える(JOB-P-1 の文言)
  - `failureReasons.ts`・`warningCatalog.ts` の文言を、種類に依らない文にする(JOB-P-2。FS の既存の文言も変わる)
- 既存テストの変更(実装時に Grep で全件を確定する): `apps/web/src/admin/features/sources/form/fromSettings.test.ts:256`(`'web'` を未対応とするケース。Web を読めるケースに直し、未対応の例には別の種類の名前を使う)、`failureReasons.test.ts`・`warningCatalog.test.ts`(JOB-P-2 の文言。「共有のマウント」の除去)、`documentRows.test.ts` と、`expectedFields` に関係するテスト
- テスト: Vitest で、web.ts、対応の 1 か所、往復(設定 → 入力 → 要求)、固定文の照合、null の表示、警告を確かめる
- 受け入れ基準: `npm run test`・lint・型検査・ビルドが通ること

### P2-2: Admin API のテストと Playwright

- 作業
  - Admin API(`apps/api/tests/admin/`。テストだけ): `connector_type: "web"` と Web の `connector_config` の登録・更新が中身を変えずに中継されること。EP-11(抽出失敗・要約未生成)で、`source_updated_at` のない文書が null で返り、`unavailable` にキーが付かないこと
  - モックの E2E: `tests/e2e/admin/sources/`(種別の選択、7 項目の入力、登録、編集画面での復元、固定文のエラー表示、robots の警告)、`documents/`(null が「なし」と表示されること)、`jobs/`(`secret_urls_excluded` の表示と、JOB-P-2 の文言)。既存の spec の文言を変えた場合は、その spec も直す
  - 実バックエンドのスモーク(`tests/real-backend/admin/sources.spec.ts`): Web のソースの登録と、編集画面での復元(`create`・`validate` は通信しないので、テスト用のサイトは不要)。クロールから検索までは Crawler の IT と重なるので入れない(0003 の改訂 5)
- E2E の実行範囲(`.claude/rules/e2e-testing.md`): 変えた機能(`admin/sources/`・`admin/documents/`・`admin/jobs/`)と `admin/cross-cutting/` を `--list` で件数を確かめてから実行する。全件の実行は CI に任せる
- 受け入れ基準: api の単体テスト・選んだ範囲の E2E・実バックエンドのスモーク(`scripts/run-admin-real-backend-test.sh`)が通ること

## 8. レビューフェーズ

共通の依頼事項:

- レビュー対象のファイルの一覧、比較基準の SHA、参照する文書(0000、0002・0003・このプラン、確定した設計書の該当する節、該当する作業記録、G0・R7 の research)を渡す
- 指摘への対応: Critical・Important は code-implementer が直し、同じレビュアーに再レビューを頼む。Suggestion・Nitpick は対応するかを判断し、作業記録に残す。「指摘なし」か、Critical・Important が解消するまで完了にしない
- 実装担当(code-implementer)とレビュー担当は分ける
- test-reviewer の変異確認の間は、IT・E2E を実行しない

| ID | 対象 | レビュアー | 比較基準 | 理由 |
|---|---|---|---|---|
| V1a | P1-4・P1-5 の変更(`urls.py`・`redaction.py`・`address_guard.py`・`deadline.py`・`transport.py`・`pacing.py`・`retry.py` とそのテスト)。P1-1・P1-3 の変更も含める | code-reviewer ∥ test-reviewer | 実装開始時点の SHA | SSRF・期限・秘密情報に直結し、`code-reviewer` は省略できない。上に積む前に固める |
| V1(PR-1) | PR-1 の全差分。V1a で見た範囲は、V1a 以降の差分と、つなぎ目(P1-8 のリダイレクトの検査関数の注入)を重点にする | code-reviewer ∥ test-reviewer | 実装開始時点の SHA(V1a の時点の SHA も渡す) | 設定値の秘密の検査、削除の安全性(判定表・上限・列挙の完全性)、共通部分の変更があるため |
| P1-11 のレビュー | 設計書の改訂の差分 | document-reviewer | 改訂前の版 | 文書だけの変更 |
| V1(PR-2) | PR-2 の全差分 | code-reviewer ∥ test-reviewer ∥ web-ui-reviewer | PR-2 を切った時点の SHA | 画面の変更を含むため |

web-ui-reviewer の準備(メインエージェントが行う):

- 実バックエンドの環境(`tests/integration/admin-real-backend` の上書き、または `deploy/compose`)と Admin View を起動する
- IT のテスト用サイトのコンテナを、Crawler から届き、拒否するサブネットの外になるように起動する
- 依頼には次を書く: 対象 URL(データソースの一覧・登録・編集・詳細、クロールの実行、ジョブ詳細(警告)、文書一覧(更新日の「なし」))、変更操作の可否(独立したテスト環境に限り、登録・クロールの実行・削除をしてよい。テスト用のソースだけを対象にする)

## 9. CI の確認(V2)

PR-1・PR-2 のそれぞれで、`ci-result` が成功していることを確かめる。失敗したら、README の「CI」の手順でログと成果物を調べて直す。PR のマージはユーザーが行う。

## 10. タスクレビュー(T1)

- 必要な理由: 実装フェーズが複数あり、複数のセッションと 2 つの PR にまたがる。範囲外への通信の防止、秘密情報、削除の安全性という高リスクの変更を含む
- 時期: PR-2 の V2 が成功し、作業記録を作った後、PR-2 のマージの前
- 担当: task-reviewer(タスク名 `agent_tasks/20261217_create_web_connector/` 配下のすべてを文脈として渡す)
- 観点: 要件・設計・プラン・作業記録・実際の変更(PR-1 と PR-2)が整合しているか。コードやテスト単体のレビューは、V1 と重ねない
- 指摘への対応: PR-2 の範囲は PR-2 のブランチで直し、CI を再実行し、影響のあったレビュアーで再レビューする。PR-1 の範囲は main から修正用のブランチを切って別の PR にし、ユーザーがマージした後、PR-2 を main に追従させる。どちらも、直した後に task-reviewer で再確認する。Suggestion・Nitpick は判断して作業記録に残す

## 11. テスト方針(まとめ)

- 単体: 設計書 13.1 の全行。外部のサイトには接続しない
- 通信を含む結合: 13.2。テストのプロセスの中の 127.0.0.1 のサーバと `web_net` の注入で行い、HTTP・HTTPS の両方を確かめる
- 契約: 13.3(FS と Web)
- Indexer の回帰: 13.5
- Crawler の IT: 13.4 のケース 1〜19。ローカルのテスト用サーバのコンテナを使い、外部のサイトには依存しない。ポートは 9200・8000・8001 で固定
- 回帰: Crawler・Indexer・api の単体テストと IT、FS の既存の IT、web の単体テスト・lint・型検査・ビルド、選んだ範囲の E2E、実バックエンドのスモーク
- ゲート: G0 はスパイクで判定する。13.2 と IT のケース 18 は通過後の回帰

## 12. CW-U-21〜30 をどこで確かめるか

| ID | 置き場所 | 不合格・未確定のとき |
|---|---|---|
| CW-U-21・22 | G0(ゲート)。回帰は P1-5(13.2)と IT のケース 18 | 実装を止めてユーザーに確認する |
| CW-U-23 | P1-5(実装と単体テスト) | デーモンスレッドの形で作る(設計どおり) |
| CW-U-24 | P1-6a(Indexer のコードで確かめる) | 9.3 の 512 文字のまま |
| CW-U-25 | P1-5(ローカルのサーバで再現) | 途中切断としてリトライする(設計の安全側) |
| CW-U-26 | P1-9(Docker で確かめる) | IT だけで固定のサブネットを使って確かめる |
| CW-U-28 | Q1 による: G0(推奨)、または P1-6a | ゲートなら止めて確認する。冒頭の確認なら逃げ道で作り、残るリスクを報告する |
| CW-U-30 | R7(原文)、P1-4(`urlsplit` の挙動) | AWS の 2 つは加えない |

## 13. リスクと対策

| リスク | 対策 |
|---|---|
| G0 が不合格になる(Linux では `shutdown` で戻らない、ソケットの生成を差し替えられない) | 実装の前に止めて、ユーザーと設計判断に戻る。共通部分の実装より前に置いているので、手戻りがない |
| urllib3 の内部 API(`_new_conn` に相当する部分)への依存が、版の更新で壊れる | 上限を `<3` にし、13.2 の期限のテストが CI で壊れたことを検知できるようにする。依存する内部 API の名前を P1-11 で設計書に記録する |
| 期限のテストが時間に依存して不安定になる | 短い期限と許容幅を使う。3 回続けて実行して確かめる。test-reviewer に不安定さの観点も見てもらう |
| PR-1 が大きく、レビューが重い | V1a で安全上重要な部分を先にレビューする。フェーズ単位でコミットする |
| Crawler の IT が長くなり、CI の上限(45 分)に近づく | IT 用に短い間隔・期限を設定する。P1-9 で実行時間を測る。上限を上げる場合はユーザーに確認する |
| compose の固定のサブネットが、利用者の環境のネットワークと重なる | 変数で変えられるようにし、README に変え方と作り直しの手順を書く(CW-U-26) |
| 版のずれ(Crawler の urllib3 2.8.1・lxml 6.2.x と、Indexer・api の 2.8.0・6.1.3) | 実行時の衝突はない(別のコンテナ)。完了報告で伝え、別 Issue を提案する |
| PR-1 のマージ後、PR-2 までの間の Admin View の表示(「読み取れません」「未知の警告」、Web のソースの設定を読めない) | 表示だけの問題(設計書 15.1)。PR-1 の説明に書く |
| 設計とのずれが実装中に見つかる | 実装を止めてメインに報告し、ユーザーの判断を得てから、設計書の追補で直す(decisions 5章の「判断に迷うとき」) |

ロールバック: フェーズ単位はコミットの revert。PR 単位は設計書 15章の手順どおり(定期起動を止める → Crawler を戻す → 必要なら Indexer)。ゲートで止まった場合は、実装のコミットがまだないので戻す作業は要らない。

## 14. 完了報告で伝えること

- lock の版のずれ: Crawler は urllib3 `>=2.8.1`・lxml `>=6.2.1`・protego `>=0.7`。Indexer・api は urllib3 2.8.0、Indexer は lxml 6.1.3 のまま。上げる場合は別 Issue にすることを提案する
- I-49(登録されていない種類の PUT が 500)は別 Issue の候補(CW-K-20)
- 変更した既存テスト: `apps/indexer/tests/api/test_validation.py:277-293`、`apps/crawler/tests/connectors/test_registry.py:23-30`、`apps/crawler/tests/connectors/test_connector_contract.py`(`source_updated_at` の検査に分岐を追加)、`apps/crawler/tests/architecture/dependency_rules.py`、`apps/web/src/admin/features/sources/form/fromSettings.test.ts:256`、`failureReasons.test.ts`・`warningCatalog.test.ts`・`documentRows.test.ts` ほか(P2-1 で確定したもの)、Playwright の spec(文言を変えた場合)
- ゲートと未検証の事項の結果: CW-U-21・22、lxml の打ち切りの検知(CW-U-28)、Linux での `shutdown`、AWS の `fd00:ec2::253`・`::123`(R7)、urllib3・`http.client` の例外の対応(「その他のヘッダの不正」)、`read1` の早すぎる `b""`、Indexer の `title` の上限、compose の既定のサブネット
- デプロイの順序: Indexer を先に、戻すときは Crawler を先に。初回は同時でも安全(理由は 2章 6)
- README・compose・CI の変更: `LORELEY_CRAWLER_WEB_*`、社内 CA、`denied_networks` と `LORELEY_COMPOSE_SUBNET`(仮の名前)、既知の制約、CI の規則を変えたかどうか
- 変えなかったもの: Admin API の本体コード(テストだけ追加)、Search API・Search View

## 15. 未解決事項・ユーザーへの質問

- **Q1(U5 で確認): CW-U-28(lxml の解析の打ち切りを検知する条件)を、CW-U-21・22 と同じゲートにするか**
  1. ゲートにする(推奨)。G0 のスパイクで一緒に確かめ、検知の条件が決まらなければ実装を止めて確認する。打ち切りを検知できないと、リンクの探索が不完全なまま列挙が `Completed` になり、打ち切られた先の文書が期限で削除されうる(0000 の「列挙の不完全な終了を正常終了として扱わない」に関わる)。G0 と同じコンテナで確かめられるので、追加の手間は小さい
  2. 冒頭の確認にとどめる(設計書 18.4 のまま)。P1-6a で実測し、決まらなければ逃げ道(根が得られないときだけを失敗にする)で作って、残るリスクを報告する。PR #122 のマージでは、この形が承認された扱い
- AWS の 2 つのアドレス(R7 の結果しだいでユーザーの判断)
- CI の IT の実行時間(P1-9 で測る)

## 確認していないこと(planner の報告)

- ui-admin の機能設計・フロントエンド設計・UI 仕様(`sources-v0.4`・`documents-v0.3`・`jobs-v0.3`)の本文の細部(P2-1 の担当が読む)
- interface v0.4・architecture v0.7・module v0.8 の本文(設計書 16章の要約に頼った)
- `scripts/lib/it-common.sh` が追加のサービスに対応しているか。Crawler の IT の今の所要時間
- Playwright の spec が JOB-P-2 の文言を直接確かめているか(P2-1・P2-2 で Grep する)
- Crawler の設定のテスト(環境変数の一覧を固定しているテスト)があるか
- Indexer のテストで、`source_updated_at` が null のときに 400 になるケースがほかにあるか(P1-2 で Grep する)
- `research/feasibility-poc.md` の本文と、R6b のスパイクのコードの所在(スクラッチ領域にまだ残っているか)
