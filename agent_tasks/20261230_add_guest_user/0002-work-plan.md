# 作業プラン: guest ユーザー(Issue #172)

- 状態: ユーザー承認待ち
- 要件の正本: `0000-requirements-definition.md`。確定した回答と前提は `0001-clarify-requirements.md`
- ブランチ: `feature/guest-user`(`main` から作成)。レビューの比較基準: `119f59d`
- 作成: `planner`(静的な読み取りのみ。テスト実行・実機確認はしていない。Search・Chat・MCP の個別設計書は本文未読、`deploy/compose/README.md` は一部のみ)

## 1. 目的とゴール

未ログインの利用者を組み込みの `guest` として扱い、管理者が閲覧範囲と有効・無効を管理できるようにする。受け入れ基準は 0000 の「完了条件」と 0001 の「追加の完了条件」。

## 2. 確定事項・前提

- 公開構成への切り替え: 保存済み設定は書き換えず、管理者が改めて有効にするまで guest は無効扱い
- guest の Chat に追加制限なし。既存の制限と CSRF・Origin 検証は維持
- 既存環境の更新は最小限の安全策のみ。移行ツールなし
- 0001 の「未確認の前提」は本プランの承認時に確認する
- 設計書は認証の2文書だけを新版にし、他の設計書との差分は認証設計書の「既存設計との差分」の表に書く

## 3. 影響範囲

| 領域 | 主な対象 |
| --- | --- |
| 設計 | `docs/v0.x/system-design/auth/auth-design-v0.2.md`、`docs/v0.x/ui-design/auth-views-v0.2.md`(新規。v0.1 は書き換えない) |
| スキーマ | `infra/opensearch/schema/users.json`、`init-indices.sh`(項目を足す場合のみ。`extend_mapping` の呼び出しも必要) |
| api | `identity/`・`infrastructure/auth_store/`・`auth/`・`admin/`・`common/`・`config.py`・`main.py` |
| chat | `auth.py`(Cookie 必須の見直し)・`server.py` |
| mcp | `limits.py`・`bearer.py`(要否は設計で決定) |
| Web | `shared/api/`・`shared/ui/UserMenu.vue`・`account/`・`search/`・`chat/`・`admin/features/users/`・`nginx/default.conf` |
| 契約 | `apps/web/openapi/admin-v1.json` と生成物(`npm run gen:api`) |
| テスト | 各 `apps/*/tests`、`apps/web/tests/`、`tests/integration/{api,mcp,chat}` |
| 文書 | ルート・compose・各アプリの README、`.env.example`、`CLAUDE_PROJECT.md` の「全 View・全 API はログインが必須」 |

`.github/scripts/ci_changes.py` は変更しない見込み。調査フェーズは置かない(使う仕組みは既存。外部仕様の確認が必要になれば `web-researcher`)。

## 4. フェーズ

依存順: F0 → F1 → F2 → F3(承認)→ F4 → F5・F6(並行可)→ F7 → F8 → F9 → F10。各フェーズ完了ごとに作業記録と `STATUS.md` を更新する。

### F0 準備(メイン)
ブランチを作りタスク文書をコミット。完了条件: `main` を直接変更していない。

### F1 認証設計の改訂(`system-designer`)
`auth-design-v0.2.md`。v0.1 の D1 を見直し、0001 の「設計で決める事項」をすべて決める。次は必ず結論を書く。

| 論点 | 決めること・守ること |
| --- | --- |
| 代理資格情報の発行口 | nginx は `/api/` をすべて `api` に中継する(`default.conf:203`)。`web` から届かない場所に置き、値をブラウザに返さない |
| Host の検査 | `chat` → `api` の Host は `api:8080`。ブラウザの Host をどこで検査し `api` がどう判定するか |
| Host 検査の限界 | ブラウザ以外の偽装やプロキシの Host 書き換えですり抜ける条件を設計書と README に明記 |
| 新規か更新かの判定 | 「admin がない」だけでは復旧手順と区別できない。途中失敗・再試行を含め、迷えば無効。`setup_incomplete` の扱いも |
| 「なし」と「不正」 | 空・形の違う Cookie、不正な Bearer、別方式の `Authorization`、他構成の Cookie 名を guest / 401 のどちらにするか表にする |
| 組み込みの識別 | 名前だけで判定しない。パスワードログイン不可、EP-17・19・20 とトークン発行の拒否 |
| `me`・`verify` | ログイン画面で guest を自動遷移させない。`view=admin` の guest はログイン画面へ |
| 失効 Cookie | 401 を維持し、guest に戻る操作を用意(ログアウト API はセッションなしでも Cookie を消せる) |
| `mcp` の回数制限 | 枠はトークンのハッシュごと(`limits.py:71`)で、質問ごと発行だと効かない。guest 共有枠の影響も書く |
| 失効の反映 | guest の無効化・権限変更が発行済み代理資格情報にも次の要求から効く。読み取り失敗は 503 |
| 旧版に戻したとき | 旧版コードが guest 文書を読んでも一覧が壊れず、ログインできない保存形式 |

実装の段取りとテスト観点の表(v0.1 の 14.3 の形)も含める。完了条件: 上表と 0001 の全項目に結論があり、0000 の全要件が章に対応。「案」は一覧にする。

### F2 画面設計(`web-ui-designer`)
`auth-views-v0.2.md`(既存デザインシステム内、モック不要)。guest のアカウントメニュー、ログイン画面から guest に戻る導線とログアウト後の遷移先、ユーザー一覧・編集の guest 表示(変更不可項目、閲覧範囲が空、公開構成で保存上有効だが実際は無効の状態と有効化操作)、同名ユーザーで匿名利用できないときの表示の要否。完了条件: 0000 の3章と F1 が画面に求める状態をすべて含む。

### F3 設計レビューとユーザー承認
`document-reviewer` が F1・F2 の新版を(v0.1 との差分、文脈は 0000・0001・本プラン)レビュー。Critical / Important は起草担当が修正して再レビュー。主要な判断と「案」をユーザーが承認するまで F4 に進まない。プランが変わる場合は新しい作業記録を残す。

### F4 api(`code-implementer`)
順に、単体テストを付けて進める。(1) 保存形式・スキーマ・init・guest 作成・有効判定 (2) guard・`me`・`verify`・Host 検査・代理資格情報の発行と検証 (3) ユーザー管理 API の制約と公開構成での有効化、OpenAPI と型の生成。
- `apps/chat`・`apps/mcp`・`apps/web/src`(生成物以外)は触らない
- 完了条件: Search API 全ルートに guest の閲覧範囲が適用される。Admin API・本人アカウント API は guest で 401。権限が空なら 0 件、保存先失敗は 503、不正な資格情報は 401 をテストで固定
- 検証: `apps/api` で `uv run pytest`・`uv run ruff check`・`uv run ruff format --check`、`apps/web` で `npm run gen:api:check`

### F5 chat・mcp(`code-implementer`)
資格情報のない質問を代理資格情報で mcp → Search API へ伝える。ログイン利用者の経路は変えない。
- 完了条件: guest 無効なら 401 で LLM に届かない。質問を続けても回数制限が効く。代理資格情報が応答・ログ・LLM 入力に出ない
- 検証: `apps/chat`・`apps/mcp` で F4 と同じ3コマンド

### F6 Web と nginx(`code-implementer`)
(1) `currentUser.ts`・`tabUser.ts`・`UserMenu.vue`、切り替え時の画面破棄 (2) ログイン画面・Search・Chat・nginx (3) Admin ユーザー管理。
- 完了条件: F2 の全状態を実装し、guest とログイン利用者の間で検索結果・会話・権限が残らない(別タブ・「戻る」を含む)
- 検証: `npm run gen:api:check && npm run typecheck && npm run lint && npm run format:check && npm run build && npm run test`。E2E は `admin/`・`infrastructure/`・`search/`・`chat/`・`account/`(全件は CI)

### F7 結合テスト・スモーク・文書(`code-implementer`、文書は `document-writer` 可)
- 結合テストはローカル構成の新規セットアップで guest が有効になる。「資格情報なし → 401・ログイン画面」を期待する既存テストは guest を無効にして残し、期待値を緩めるだけの修正はしない(該当例: `tests/integration/api/test_88_web_auth.py:65`、`tests/integration/chat/test_40_auth.py:31`、`apps/web/tests/real-backend/admin/userAccess.spec.ts:75`)
- README・`.env.example`・`CLAUDE_PROJECT.md` を更新。README には guest の既定と無効化、公開構成での有効化、同名ユーザーの対処、`LORELEY_PUBLIC_ORIGIN` 未設定で公開する危険、LLM 提供者側の利用上限を書く
- 検証(1本ずつ): `scripts/run-api-integration-test.sh`・`run-mcp-integration-test.sh`・`run-chat-integration-test.sh`・`run-admin-real-backend-test.sh`。Indexer・Crawler の結合テストは CI。ポート競合時は相手を止めず報告

### F8 レビュー
- `code-reviewer`(F4〜F7 のコード・設定・nginx・スクリプト。省略不可)、`test-reviewer`(F4〜F7 のテスト。変異確認中は E2E・結合テストを回さない)
- `web-ui-reviewer`(上の修正後。Search・Chat・ユーザー管理・ログイン・メニュー。メインが専用プロジェクト名の環境と LLM スタブを起動し、変更操作はその環境のテストデータに限る。guest 有効・無効・範囲が空・ログイン済みを確認)
- `document-reviewer`(README と `CLAUDE_PROJECT.md` の差分)
- 対象ファイル一覧、基準 `119f59d`、0000・0001・本プラン・新版設計書を渡す。Critical / Important は修正して再レビューし検証をやり直す。Suggestion / Nitpick は対応可否を記録

### F9 PR と CI(メイン)
PR を作り `ci-result` の成功を確認。マージはユーザー。PR 本文に匿名利用が既定で有効になる条件、残るリスク、承認済みの判断を書く。

### F10 タスクレビュー(`task-reviewer`)
F8・F9 と記録更新の後に実施。Critical / Important は該当フェーズに戻して修正・再レビュー。解消するまで `done` にしない。

## 5. テスト方針

| 観点 | 種類 |
| --- | --- |
| 初期状態5通り(0001)、途中失敗の再試行、`admin` 削除後の作り直し | 単体 |
| 新規セットアップ直後にログインなしで検索でき、再起動で guest 設定が変わらない | 結合(api) |
| 公開構成への切り替えで匿名利用不可、保存値は不変、有効化で使える | 単体+結合(api) |
| 資格情報の「なし」「不正」全パターン、Host 検査 | 単体+結合(api) |
| 検索・件数・一覧・ID 取得への閲覧範囲(all・selected・空)、変更・無効化の即時反映 | 単体+結合(api) |
| ログイン利用者に guest の権限が加わらない | 単体+結合(api) |
| guest が Admin・パスワード変更・トークン発行を使えず、`guest` でログイン不可 | 単体+結合(api) |
| 代理資格情報の発行口に `web` から届かない。外部 MCP は Bearer なしで 401 | 結合(api・mcp) |
| guest の Chat で範囲外文書が回答・出典・LLM 入力に出ない。回数制限、回答中の無効化 | 単体+結合(chat) |
| メニュー、ログイン・ログアウト・切り替え、別タブ、管理画面 | 単体+モック E2E |
| guest で検索 → 範囲限定 → 対象外が見えない → 無効化でログイン画面 | スモーク |

公開構成への切り替えの結合テストには `api` を別の環境変数で作り直す補助が必要(`ComposeControl` は停止と起動のみ。`tests/integration/api/support.py:1487`)。難しければ専用環境で手動確認し、手順と結果を記録する。

## 6. PR の方針

設計・実装・テスト・文書を1つの PR にし、コミットはフェーズごと。guest は api・chat・Web・nginx がそろって正しく動くため、途中の状態は `main` に入れない(分けるなら設計書だけの PR を先行)。

## 7. リスクと対策

| リスク | 対策 |
| --- | --- |
| `LORELEY_PUBLIC_ORIGIN` 未設定の公開で匿名で全文書を読まれる | Host 検査(完全ではない)と README の公開条件 |
| 代理資格情報が漏れ外部 MCP で使われる | 発行口を `web` から届かない場所に。短い期限・検索専用・値を出さないことをテストで固定 |
| guard 変更でログイン必須の経路が匿名に開く | 全ルート列挙の既存テストを guest 有効・無効の両方で実行 |
| guest の利用で LLM 料金が増える | 追加制限なし(確定)。README で提供者側の上限設定を促す |
| F5・F6 の並行で契約がずれる | 承認済み設計書を正本にし F4 完了後に開始 |

ロールバック: PR の revert。`guest` 文書は残るため旧版でも安全な保存形式にする。運用中の停止は管理画面で無効化。

## 8. 未解決事項

- 4章 F1 の表と 0001 の設計事項(F3 で承認)
- コンテナ間の信頼境界(Issue #171)は範囲外
- `.claude/rules/e2e-testing.md` に `account/` の記載がなく `apps/web/README.md` とずれている(本タスクの範囲外)
