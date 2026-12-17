# 0002 作業プラン: Search View の機能設計・UI デザイン・フロントエンド設計

- タスク名: 20261208_create_search_view_design
- 日付: 2026-12-08
- 作成: planner(報告)/ メインエージェント(保存)
- 前提とする記録: `0000-requirements-definition.md`、`0001-clarify-requirements.md`(確定した要件。Q1〜Q3 の回答と「後続で確認する事項」を含む。要件はこちらを正とする)
- 承認状況: 2026-12-08 ユーザー承認済み(ゲート A。0003 参照)

## 1. 目的とゴール

Search View の機能設計、UI デザイン(仕様書・ワイヤーフレーム・静的 HTML モック)、フロントエンド設計を作る。あわせて FARC-U-17・FMOD-U-7・BAPI-U-4・HO-91 の (2)(3) を解消し、Search View の実装を始められる状態にする。成果物は文書とモックだけとし、PR 1 本にまとめる。

### 受け入れ基準(0000 の完了条件との対応)

| # | 完了条件(0000) | 満たしたことを示すもの |
| --- | --- | --- |
| 1 | 機能(MVP / 将来拡張)が設計書になっている | `ui-search-functions-v0.1.md`。SF-n の全件に MVP / 将来の区分がある。絞り込みは MVP がデータソースのみで、文書形式・更新日は将来とする(Q1) |
| 2 | UI デザイン仕様書とモックがある | `search-view-v0.1.md` と `mockups/search-view-v0.1.html`。通常・ローディング・エラー(JSON / 非 JSON)・0 件・空状態(未入力)の各状態がある。375 / 768 / 1280px で確認済み |
| 3 | フロントエンド設計がある | `ui-search-frontend-v0.1.md`。画面と Search API(SEP-01〜03)の対応表、ディレクトリ・依存規則、テスト方針を含む |
| 4 | 置き場とビルド構成が決まっている | ゲート 1 の承認内容を文書に反映している。FARC-U-17・FMOD-U-7・BAPI-U-4 を各文書の状態欄で「解消(根拠)」にしている |
| 5 | 不整合・未決・申し送りが整理されている | 各文書の確認状況の章(K / P / U・I-n)。A v0.9 の 9 章の HO の追加と状態更新(HO-49・76・85・91・93 ほか)。BAPI-U-3・HO-76 を Issue #12 に持ち越す旨の明記(Q3) |
| 6 | レビューが完了し、指摘が解消されている | document-reviewer・web-ui-reviewer の Critical / Important が解消済み(再レビューで確認)。task-reviewer の確認も済んでいる |

## 2. 確定事項・前提

### 2.1 確定事項(0001 から引き継ぐ。再確認しない)

- 絞り込みは、MVP ではデータソースだけにする。文書形式・更新日は将来拡張とし、Search API への追加は申し送りに書くだけにする(Q1。HO-85・I-141 と整合)。
- 追従改訂の範囲(Q2)
  - Admin のフロントエンド設計: architecture v0.6・module-structure v0.8 の新しい版を作る。
  - デザインシステム: 11 章が確定・変更される場合だけ新しい版を作る。
  - A v0.9: 版を上げずに追記する。
  - PD と Search API の設計書: 改訂しない(必要な変更は申し送りに書く)。
- BAPI-U-3・HO-76 は決めない。Issue #12 へ持ち越すことを申し送りに明記する(Q3)。
- 段階は「機能設計 → UI デザイン → フロントエンド設計 → レビュー」とし、各段階の重要な判断はゲートで承認を取る。PR は 1 本にし、マージはユーザーが行う。
- レビューは Admin の前例に従う。文書は document-reviewer、モックは web-ui-reviewer、最後に task-reviewer。code-reviewer・test-reviewer は省略する。
- E2E は方針の設計までにとどめる。
- Search API の現状の制約を前提にする(`digest` の最大長 300、`offset + limit` ≤ 10,000、`q` ≤ 256 コードポイント、非 JSON のエラー(414・502 など)、次ページの判定規則)。変更が要る場合は申し送りにする。

### 2.2 本プランで置く前提(ゲート A で承認を取る)

**文書の分け方とファイル名**

| 種類 | パス | 方針 |
| --- | --- | --- |
| 機能設計 | `docs/v0.x/system-design/ui-search/ui-search-functions-v0.1.md` | Admin の `ui-admin/ui-admin-functions-v0.x.md` と対称にする |
| UI デザイン仕様 | `docs/v0.x/ui-design/search-view-v0.1.md` | 1 本にまとめる。画面は「検索・結果」と「本文プレビュー」程度の少数なので、Admin のような索引と `admin/` 配下の分割は行わない |
| モック | `docs/v0.x/ui-design/mockups/search-view-v0.1.html` | 自己完結した 1 ファイル。先頭に状態一覧(アンカー)を置き、`#state-*` で直接開けるようにする。画面を分けるほど大きくなる場合に限り、designer の判断で `search-preview-v0.1.html` を足してよい(報告で理由を示す) |
| フロントエンド設計 | `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md` | architecture と module-structure を 1 本にまとめる(章で「アーキテクチャ」と「モジュール構成」を分ける)。技術スタック・データ取得・エラー処理・a11y・テスト基盤の多くは Admin E・F をそのまま適用でき、Search 固有の差分は少ないため。共通部分は「E x.y に従う」と参照し、差分だけを書く。代替案は Admin と同じく 2 本 |
| デザインシステム | `docs/v0.x/ui-design/design-system-v0.3.md`(条件付き) | 11 章「Search View での流用方針」が確定・変更される場合だけ作る。v0.2 と同じく差分版にする |
| Admin フロントエンド | `ui-admin-frontend-architecture-v0.7.md`・`ui-admin-frontend-module-structure-v0.9.md` | 既存の慣例どおり、前版の全文を引き継ぐ差分改訂にする。変えるのは FARC-U-17・FMOD-U-7 の解消、1.3「Search View との境界」、ビルド・配信・`shared/` に関わる節だけ |
| API 共通設計 | `docs/v0.x/system-design/api/api-base-design-v0.9.md` に追記 | 版は上げない。対象は冒頭の改訂履歴、0 章の HO の範囲、2.2(`/` と Search View の行。BAPI-U-4 の解消)、9.1、9.2(HO の追加と状態更新)、10.4(BAPI-U-4 の状態) |

**ID の採番**(既存の docs で未使用であることを planner が Grep で確認済み)

- 機能設計: 機能は `SF-n`、確定・案・未決は `SF-K-n` / `SF-P-n` / `SF-U-n`(Admin の `AF-*` に対応)。
- UI デザイン仕様の画面 ID: Admin の S / J / X / O / D と重ならない文字を designer が選ぶ(例: `Q1` 検索・結果、`Q2` プレビュー)。
- フロントエンド設計: `SFE-K-n` / `SFE-P-n` / `SFE-U-n`。2 本に分ける場合は `SFARC-*` / `SFMOD-*`。
- 既存設計との不整合 `I-n`: 現在の最大は I-164。機能設計に I-165〜169、フロントエンド設計に I-170〜179 を予約する。Admin E・F の新版では新しい I-n を作らない。
- 申し送り: A 9 章の `HO-94` 以降。
- 本タスクのゲートの確認事項と回答: `VG1-n`〜`VG4-n`。
- 既存 ID は番号を変えない。解消した U は削除せず、状態欄に「解消(版。根拠 VGn-m)」と書く。

**作業の前提**

- 作業ブランチ: `feature/create-search-view-design` を `main` の HEAD(プラン作成時点は `c778976`)から切る。P0 で記録した SHA をレビューの比較基準にする。未追跡の `agent_tasks/20261208_create_search_view_design/` もこのブランチでコミットする。
- 「案」と「承認済み」を区別して書く。サブエージェントは自分で「承認済み」にしない。未回答の判断は承認扱いにしない。
- モックは JS を最小にする。ダイアログやドロワーは「開いた状態」を状態一覧に並べて示し、フォーカス管理などの挙動は仕様書に書く。
- 外部 CDN に依存しない(モックも同様)。
- `apps/`・`deploy/`・PD・Search API の設計書(S / SC / SD')・Admin の機能設計・Admin の UI デザイン・0000 は変更しない。

## 3. 影響範囲

| ファイル | 変更 | 担当フェーズ |
| --- | --- | --- |
| `docs/v0.x/system-design/ui-search/ui-search-functions-v0.1.md` | 新規 | P1 |
| `docs/v0.x/ui-design/search-view-v0.1.md` | 新規 | P2 |
| `docs/v0.x/ui-design/mockups/search-view-v0.1.html`(必要なら `search-preview-v0.1.html`) | 新規 | P2 |
| `docs/v0.x/ui-design/design-system-v0.3.md` | 新規(条件付き) | P2 |
| `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md` | 新規 | P3 |
| `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.7.md` | 新規(v0.6 の差分改訂) | P4 |
| `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.9.md` | 新規(v0.8 の差分改訂) | P4 |
| `docs/v0.x/system-design/api/api-base-design-v0.9.md` | 追記(版は上げない) | P4 |
| `agent_tasks/20261208_create_search_view_design/` | 作業記録・STATUS.md・research/ | メイン(research/ は調査担当) |

参照する主な既存文書(いずれも変更しない):

- PD(`docs/v0.x/product-design/` の最新。4.4・4.6)
- `docs/v0.x/system-design/api/search/search-api-v0.2.md`、`search-api-architecture-v0.2.md`、`search-api-module-structure-v0.2.md`
- `docs/v0.x/system-design/ui-admin/ui-admin-functions-v0.4.md`
- `docs/v0.x/ui-design/design-system-v0.1.md`(11 章)、`design-system-v0.2.md`、`admin-view-v0.3.md`
- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.6.md`(1.3、FARC-U-17)、`ui-admin-frontend-module-structure-v0.8.md`(FMOD-U-7、Search View の扱い)
- `docs/v0.x/system-design/api/api-base-design-v0.9.md`(2.2、HO-49・76・85・91・93、BAPI-U-4)
- `apps/web/`: `nginx/default.conf`、`vite.config.ts`、`openapi-ts.config.ts`、`scripts/gen-api*.sh`、`openapi/admin-v1.json`、`src/shared/`、`src/admin/`
- `agent_tasks/_archive/20261207_implement_search_api/STATUS.md`

## 4. フェーズの流れ

```text
P0 準備 ─┬─ R1(tech-advisor: ビルド構成・型生成)──────────────┐
         ├─ R2(web-researcher: Nginx のアクセスログ)──────────┤
         └─ P1 機能設計(system-designer)→ P1R(document-reviewer)┴─【ゲート1】
   → P2 UI デザイン(web-ui-designer)─【ゲート2】
   → P3 フロントエンド設計(system-designer)─【ゲート3】
   → P4 追従改訂(document-writer。E v0.7 ∥ F v0.9 → A 追記)
   → P5 レビュー(document-reviewer ×2 ∥ web-ui-reviewer)
   → P6 指摘対応・再レビュー ─【ゲート4(条件付き)】
   → P7 タスクレビュー(task-reviewer)→ P8 PR 作成・CI 確認
```

共通ルール:

- 各フェーズとゲートが終わるたびに、メインエージェントが作業記録を 1 本作り、同時に STATUS.md を更新する。ゲートの回答待ちの間は STATUS.md を `blocked` にし、質問を「ユーザー判断待ち」に記録する。作業記録の番号は保存時に「最大番号 + 1」で採る(以下の番号は目安)。
- サブエージェントへの依頼文には、タスク名・読むファイル(STATUS.md を含む)・作業範囲・禁止事項・報告形式を含める。禁止事項は「作業記録・STATUS.md・指定外のファイルを書かない」「`apps/`・PD・S / SC / SD'・Admin の機能設計・UI デザインを変更しない」。
- 同じファイルを 2 つのエージェントに同時に書かせない。

### P0 準備(メインエージェント)

- ブランチ `feature/create-search-view-design` を作り、基準 SHA を記録する。
- R1・R2 と P1 を並列に起動する。
- 完了条件: ブランチと基準 SHA が STATUS.md にある。
- 作業記録: `0003-approve-plan-and-prepare.md`(ゲート A の承認内容を含める)。

### R1 調査: ビルド構成と型生成(`tech-advisor`。P1 と並列)

- 目的: 置き場とビルド構成(FARC-U-17・BAPI-U-4)と HO-91 の (2)(3) を、根拠をもって選べるようにする。
- 論点(`apps/web/package.json` の固定版が対象):
  1. 同じビルドに Admin(`base: '/admin/'`)と Search View を同居させる方式の選択肢と制約。(a) 1 SPA・1 ルーター(`base` を変え、Admin を `/admin/` 配下の route にする)、(b) Vite のマルチページで 2 エントリー(`base` が 1 つしかない影響も)、(c) 別の Vite 設定・別ビルド。各方式について、`dist/` の構成、Nginx の location・SPA フォールバック、Vuetify・テーマの共有、コード分割、E2E・CI への影響、Admin 側の実装変更量を比べる。
  2. Hey API で 2 つ目の OpenAPI(Search)から生成する方法。既存の `gen:api` / `gen:api:check` への載せ方と、生成物のコミット・CI の差分検査の方式。
- 出力先: `agent_tasks/20261208_create_search_view_design/research/search-view-build-and-codegen.md`
- 完了条件: 1 の (a)〜(c) の比較表(出典つき)と推奨、2 の実現方法(出典つき)がある。未確認の点に「未確認」と明記してある。リポジトリのファイルは変更しない。
- 結果を使うフェーズ: P1 の置き場の方針案、ゲート 1、P3、P4。

### R2 調査: Nginx のアクセスログと検索語(`web-researcher`。P1 と並列)

- 目的: 検索条件を URL に反映した場合のリスク(HO-93)を、ゲート 1 で判断できるようにする。
- 論点: 公式 nginx イメージの既定の `log_format`・`access_log`(リクエスト行にクエリ文字列が含まれるか、出力先)。ブラウザの履歴に URL が残る挙動(History API の `replaceState` / `pushState` の違い)。
- 出力先: `agent_tasks/20261208_create_search_view_design/research/nginx-access-log-query.md`
- 完了条件: HO-93 の「推測」を、事実(出典つき)または未確認のどちらかに確定できる。

結果を受け取ったら、メインエージェントが完了条件を満たしているか確認する。`RESEARCH_PARTIAL` の場合は、ゲート 1 への影響を評価して作業記録に残す。作業記録: `0004-research-build-and-logging.md`。

### P1 機能設計(`system-designer`)

- 入力: 0000・0001・STATUS.md、PD 4.4・4.6、S v0.2、SC・SD' の該当章、A v0.9 の HO-49・73〜93、Admin 機能設計 v0.4(書式の前例)、DS v0.1 の 11 章。R1・R2 の結果が届いていれば、そのパス。
- 成果物: `ui-search-functions-v0.1.md`。
  - 機能一覧 SF-n(MVP / 将来拡張)。キーワード検索、件数、ページング、データソースによる絞り込み、結果の表示、本文プレビュー、URL への反映。将来拡張には、文書形式・更新日の絞り込み(Search API への追加は申し送り)、Chat View との関係(対象外の明記)など。
  - SEP-01〜03 の項目と表示項目の対応表(タイトル・`digest`・関連箇所・出典(表示のみで遷移しない)・スコア・更新日など)。
  - 状態ごとの振る舞い: 未入力・0 件・範囲外・エラー(JSON の code ごと、非 JSON の 414・502 など)・`extract_failed` の文書。
  - Search API の制約の扱い。
  - 申し送り案(Search API への要望。HO 番号はまだ振らない)。
  - 確認状況の章(SF-K / P / U、I-165〜169)。
- 報告に含めるもの(ゲート 1 の材料): ゲート 1 の論点ごとの推奨案・選択肢・理由。特に置き場とビルド構成の方針案(R1 を根拠にする)と `/` の 302 の扱い。
- 作業記録: `0005-draft-search-functions.md`

### P1R 機能設計のレビュー(`document-reviewer`)

- 対象: `ui-search-functions-v0.1.md`
- 観点: PD 4.6・S v0.2 との整合、要件 Q1 の反映、MVP / 将来の区分、「案」と確定の区別、要件にない機能の混入。
- 指摘への対応: Critical / Important は system-designer に戻して直し、再レビューで解消を確認する。Suggestion / Nitpick はメインエージェントが対応可否を判断し、理由を記録する。
- 作業記録: `0006-review-search-functions.md`

### ゲート 1(ユーザー承認): 機能と置き場

論点は `AskUserQuestion` で、1 回 3 問までに分けて、推奨案つきで聞く。

1. 結果に出す項目とスコアの表示有無
2. 本文プレビューを MVP に入れるか(入れる場合は、範囲指定での取得の粒度)
3. ページングの方式
4. 検索条件を URL に反映するか(HO-93・Issue #99 の検索語の記録を R2 の結果と合わせて同時に判断)
5. 置き場(URL)とビルド構成(FARC-U-17・BAPI-U-4)、`/` の 302 の扱い
6. Admin↔Search の導線(Admin 側への追加はスコープ外のため申し送りにするか。認証なしで利用者画面から Admin への導線を出してよいか)
7. 機能設計の「案」の一括承認

- 回答を受けたら、system-designer が機能設計書に反映する(メインエージェントの小さな修正でもよい)。
- 作業記録: `0007-gate1-approval.md`(VG1-n の表)。

### P2 UI デザイン(`web-ui-designer`)

- 入力: ゲート 1 の結果、機能設計書、DS v0.1・v0.2、`admin-view-v0.3.md` と Admin のモック、`apps/web/src/shared/theme/`・`src/shared/ui/`。
- 成果物:
  - `search-view-v0.1.md`: 画面一覧・遷移、SF → 画面のトレーサビリティ表、ASCII ワイヤーフレーム、シェルの構成、検索フォーム・データソースの絞り込み・結果カード・ページング・プレビューの見せ方、状態(ローディング・エラー(JSON / 非 JSON)・0 件・未入力・範囲外)、レスポンシブ(375 / 768 / 1280)、アクセシビリティ、`data-testid` の方針、「案」の一覧
  - `mockups/search-view-v0.1.html`(全状態)
  - DS 11 章を確定・変更する場合だけ `design-system-v0.3.md`(差分版)
- 自己確認: `playwright-cli` で `file://` からモックを開き、375 / 1280px のスクリーンショットを撮る(`.playwright-cli/`。Git 管理外)。
- 報告: ゲート 2 の判断事項を推奨案つきで列挙する。外部仕様の確認が要る場合は論点として返し、メインエージェントが web-researcher に回す。
- 作業記録: `0008-create-search-view-ui-design.md`

### ゲート 2(ユーザー承認): デザイン

1. シェルの構成とナビ(導線の表示を含む)
2. 検索・結果画面のレイアウトと結果カードの表示項目
3. 本文プレビューの見せ方(ゲート 1 で MVP に入れた場合)
4. 状態表示とレスポンシブ
5. DS 11 章の変更と v0.3 の作成要否
6. 仕様書末尾の「案」の一括承認

変更・保留があれば P2 に戻し、再度ゲート 2 にかける。作業記録: `0009-gate2-approval.md`(VG2-n)。

### P3 フロントエンド設計(`system-designer`)

- 入力: ゲート 1・2 の結果、機能設計書、UI 仕様・モック、R1 の結果、Admin E v0.6・F v0.8、A v0.9、S / SD' の OpenAPI の書き出しの口、`apps/web` の実構成。
- 成果物: `ui-search-frontend-v0.1.md`。
  - アーキテクチャ: 位置づけ、Admin E との共通部分(参照)と差分、置き場・ビルド構成・`base`、Nginx の配信方針(設定の実装は前提タスクとして申し送る)、データ取得(TanStack Vue Query、キャッシュキー、URL と状態の同期、キャンセル)、エラー処理、a11y、テスト方針(E2E は配置と範囲の方針まで)、型生成(HO-91 の (2)(3) の案)。
  - モジュール構成: ディレクトリ、`src/shared/` の範囲の見直し(FMOD-U-7)、依存規則、画面 → route → ページ → composable → SEP の対応表、テストの配置。
  - 確認状況: SFE-K / P / U、I-170〜179、前提タスク一覧。
- 報告: ゲート 3 の判断事項、Admin E・F・A・DS への反映点の一覧(P4 の入力)、申し送り(HO)の案。
- 作業記録: `0010-draft-search-frontend-design.md`

### ゲート 3(ユーザー承認): フロントエンド設計

1. `shared/` の範囲と、Admin のコードを移す範囲
2. HO-91 の (2)(3)
3. Nginx の配信方針の細部と前提タスクの切り方
4. テスト方針
5. Admin E・F・A への反映内容の一覧
6. 「案」の一括承認

作業記録: `0011-gate3-approval.md`(VG3-n)

### P4 追従改訂(`document-writer`。E と F は並列、A はその後)

- 共通の入力: ゲート 1〜3 の記録、P3 の反映点一覧、Search の 3 文書。禁止事項: 決まった内容以外の設計判断をしない、前版を編集しない。
- P4-1: `ui-admin-frontend-architecture-v0.7.md`(v0.6 の差分改訂)。冒頭の版記述・改訂履歴、1.3、ビルド・配信の節、FARC-U-17 の状態、関連文書の版の参照。
- P4-2: `ui-admin-frontend-module-structure-v0.9.md`(v0.8 の差分改訂)。冒頭・改訂履歴、Search View の扱い、`shared/` の範囲、依存規則、FMOD-U-7 の状態。
- P4-3(P4-1・2 の後): A v0.9 への追記。改訂履歴、0 章の HO の範囲、2.2(BAPI-U-4 の解消)、9.1、9.2 に HO-94〜(Search API への要望、前提タスク、Admin 側の導線、BAPI-U-3・HO-76 の Issue #12 への持ち越し)、既存 HO の状態更新(HO-49・76・85・91・93)、10.4 の BAPI-U-4。9 章以外の変更は上記の節に限る。
- メインエージェントの確認: 参照する ID・HO 番号・節番号の実在(Grep)、前版との差分が改訂履歴どおりか(`git diff --no-index`)。
- 完了条件: ゲート 3 の反映点一覧の全行が、どこかの文書に反映されている。
- 作業記録: `0012-update-related-design-docs.md`

## 5. レビューフェーズ(P5)

- 比較基準: P0 で記録した基準 SHA。
- 渡す文脈: 0000・0001・本プラン・ゲートの記録(0007・0009・0011)・research/ の 2 ファイル。
- 並列で実施する。

| レビュー | 担当 | 対象 | 観点 |
| --- | --- | --- | --- |
| R-S | `document-reviewer` | 新規 3 文書と DS v0.3(作った場合) | ①PD 4.6・S v0.2 との整合 ②ゲート 1〜3 の決定の反映と「案」と承認済みの区別 ③SF → 画面 → route → SEP のトレーサビリティ、仕様とモックの一致 ④実装を始められる粒度 ⑤スコープ順守 ⑥ID・相互参照の実在、版情報 |
| R-X | `document-reviewer` | Admin E v0.7・F v0.9(前版との差分)、A v0.9 の追記差分 | ①Search の文書との矛盾がない ②差分改訂の範囲が改訂履歴どおりで既存 ID・決定を壊していない ③HO の追加・状態更新の漏れがない ④A の 9 章以外を変えすぎていない |
| R-UI | `web-ui-reviewer` | `mockups/search-view-v0.1.html`(と追加したモック)、全状態 | 375 / 768 / 1280px での崩れ・横スクロール・タップ領域、コントラスト、キーボード操作・フォーカス表示、見出し・ランドマーク・ラベル、色だけに頼った表現、外部通信がない、コンソールエラー、DS のトークンとの一致、仕様書との一致。API 未接続は指摘しない |

- web-ui-reviewer の準備(メインエージェント): 静的 HTTP サーバーを 9200・8000・8001・15173 以外の空きポート(例: 8765。`lsof` で確認)で `127.0.0.1` に起動する。依頼文に URL・確認する状態の一覧・「静的モックで変更操作なし」を明記する。レビュー後は自分で起動したプロセスだけを止め、`ps` で停止を確認する。
- code-reviewer・test-reviewer は省略する。成果物は設計文書と静的 HTML モックだけで、`apps/` のコード・テストを変更しないため。
- 報告形式: 重大度(Critical / Important / Suggestion / Nitpick)、箇所、根拠、修正案。
- 作業記録: `0013-review.md`

## 6. レビュー指摘への対応(P6)

- Critical / Important: 担当に戻して直す(設計判断は system-designer、記載の修正は document-writer、モックは web-ui-designer、小さな修正はメインエージェント)。指摘したレビュアーに再レビューを依頼し、解消するまで繰り返す。
- 修正がゲート 1〜3 で承認済みの判断を変える場合は、直す前にユーザーの承認を取る(ゲート 4)。
- Suggestion / Nitpick: メインエージェントが対応可否を判断し、対応しないものは理由を作業記録に残す。
- 作業記録: `0014-review-fixes.md`

### ゲート 4(条件付き)

ゲート 3 の後に新しく出た「案」や、承認済み判断の変更がある場合だけ実施する。該当がなければ作業記録に「該当なし」と書く。

## 7. タスクレビューフェーズ(P7)

- `task-reviewer` を実施する(複数ゲート・複数フェーズで、承認と「案」の扱いの誤りを防ぐため)。
- 順序: P6・ゲート 4・作業記録・STATUS.md の更新の後。
- 観点: 0000・0001・本プラン・作業記録・成果物の突き合わせ(受け入れ基準の 6 項目)、0001「後続で確認する事項」がゲートで扱われたか、ゲートの決定の反映漏れ、スコープ外の変更がないか、作業記録と STATUS.md の一致。
- 作業記録: `0015-task-review.md`

## 8. PR の作成(P8)

- `git status` と `git diff --stat <基準 SHA>` で、変更が影響範囲と `agent_tasks/` に限られることを確認する(`.playwright-cli/` などが混ざっていないこと)。
- コミットし、push して `gh pr create` で PR を作る。本文には成果物、ゲートの決定の要約、前提タスク・申し送り、レビュー結果を書く。
- CI の集約ジョブ `ci-result` が成功していることを確認する。
- マージはユーザーが行う。
- 完了後に STATUS.md を `done` にし、残った申し送りを整理する。
- 作業記録: `0016-create-pr.md`

## 9. 検証方針

- トレーサビリティ: SF-n(MVP)→ 画面 → route → SEP の対応が漏れなくつながっている。
- API との整合: 表示項目・パラメーター・エラー code が S v0.2 に実在する。
- モック: 全状態を 375 / 1280px(designer)、375 / 768 / 1280px(R-UI)で確認する。外部通信がないこと、トークン値が DS・`src/shared/theme/tokens.ts` と一致することを確認する。
- 文書の完全性: 参照する ID と節番号の実在、Admin E・F の新版で既存 ID が欠けていないこと。
- スコープ: 完了前に `git diff --stat <基準 SHA>` で確認する。

## 10. リスクと対策

| リスク | 対策 |
| --- | --- |
| 同じビルドにする選択が Admin の `base`・ルーター・E2E・Nginx に大きく波及する | R1 で Admin 側の変更量を比較し、ゲート 1 で影響を示して決める。実装は前提タスクとして HO に書く |
| 機能の判断が後で覆り、手戻りが出る | 機能設計を P1R でレビューし、ゲート 1 で固めてから P2 に進む |
| URL 反映の判断を、ログ・履歴のリスク(HO-93)が未確認のまま下す | R2 で事実を確かめ、ゲート 1 で同時に判断する |
| 導線のために Admin View を変えてしまう | Admin 側の変更は申し送りにとどめる。R-X・task-reviewer で確認する |
| `shared/` の見直しが Admin 実装のリファクタを要する | 移す範囲をゲート 3 で承認し、実装は前提タスクにする |
| フロントエンド設計を 1 本にまとめたため参照が多く読みにくい | 共通部分は節番号で参照し、差分を表で示す。R-S で確認する |
| 「案」を承認済みとして書く | 依頼ごとに区別を明示し、VGn-m と照合する |
| モックが Vuetify の実物とかけ離れる | `src/shared/ui/` と DS の実装値を入力にする |
| 外部通信の混入 | 依頼文で禁止し、Grep とネットワークで確認する |
| ポートの競合や他プロセスの停止 | 9200・8000・8001・15173 を避け、空きを確認する。自分で起動したプロセスだけを止める |
| 差分改訂で Admin E・F の既存の決定を壊す | 変更する節を反映点一覧に限り、前版と差分比較し、R-X で確認する |

ロールバック: 成果物は新規ファイルと A v0.9 への追記だけで、ブランチ上にある。

## 11. 未解決事項(プラン時点)

- ゲート 1〜3 の判断(置き場とビルド構成、`/` の 302、`shared/` の範囲、本文プレビュー、スコア表示、ページング方式、URL 反映(HO-93)、シェルの構成と Admin への導線、HO-91 の (2)(3))。
- DS v0.3 の要否(P2 で判断し、ゲート 2 で承認)。
- 前提タスク(Nginx 設定・Dockerfile・CI・Admin のビルド変更など)の起票は本タスクでは行わず、HO に書くまでにする。
- BAPI-U-3・HO-76 は Issue #12 へ持ち越す。

## ゲート A で確認する点

1. フロントエンド設計を 1 本にまとめるか(代替は Admin と対称の 2 本)
2. UI 仕様とモックをそれぞれ 1 本にするか
3. 置き場とビルド構成の決定をゲート 1 に前倒しするか(導線を置き場と同時に決めるため)
4. ID の採番とブランチ名 `feature/create-search-view-design`
