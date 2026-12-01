# 20261202_add_admin_api_auth

## 背景・目的

GitHub Issue #12。MVP の Admin API は認証なしで、`127.0.0.1` のみ公開する前提(`docs/v0.x/system-design/api/api-base-design-v0.1.md` 2.3)。データソース削除・クロール起動・取消・ロック解放といった破壊的操作があるため、Cookie + Session による認証を追加する。

## 要件

### 現状(As-Is)

Admin API・Admin View は認証なし。CSRF 対策も未対応(リスク受容。BAPI-U-8)。

### あるべき姿(To-Be)

ログインしたユーザーだけが Admin API を呼び出せる。

### 具体的にやること

- ログイン(ユーザー名・パスワード)でセッションを発行し、Cookie で保持する
- 未ログインの Admin API 呼び出しは 401 で拒否する
- Admin View にログイン画面を設ける
- 初期ユーザー `admin` / 初期パスワード `admin`(固定)
- ログアウトでセッションを破棄する
- CSRF 対策をあわせて設計・実装する(Cookie 認証では必須)
- 次を設計で決める: セッションの保持先(プロセス内 / OpenSearch など)、有効期限、Cookie 属性(`HttpOnly`・`SameSite`・`Secure`)
- README に運用上の注意を明記する(公開範囲を `127.0.0.1` から広げない、初期パスワードが固定であることなど。HO-41)
- 設計書の更新

## 対象範囲

- Admin API、Admin View(ログイン画面・未認証時の遷移)、README、関連設計書

## スコープ外

- ロール・権限管理、複数ユーザー管理、外部 IdP 連携(必要になった時点で別 Issue)

## 制約・前提条件

- Search API・MCP を同居させた場合の Admin API の扱い(BAPI-U-3)を設計で整理する
- 認証導入後の OpenAPI の公開方針(MVP は既定で無効)を決める
- 設計判断(セッション保持先・有効期限・Cookie 属性)はユーザー承認を取る

## 完了条件

- [ ] 設計(認証方式・CSRF・セッション管理)が設計書に反映され、承認されている
- [ ] 未ログインの Admin API 呼び出しが 401、ログイン・ログアウトが動作する
- [ ] Admin View でログイン・ログアウトできる
- [ ] CSRF 対策が実装されている
- [ ] README に注意書きがある
- [ ] 検証(テスト・ビルド・リント)が通っている

## 成果物

- Admin API・Admin View の実装とテスト、設計書・README の更新、作業記録

## 補足・参考情報

- GitHub Issue #12
- 関連: PR #10、HO-41、BAPI-U-3、BAPI-U-8、プロダクト設計 v0.19 §2(リスク表)
