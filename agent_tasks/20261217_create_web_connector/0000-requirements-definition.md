# 20261217_create_web_connector

## 背景・目的

現在のLoreleyでは、FileSystem Connectorを利用したファイルシステム上の文書の収集に対応している。

Web Connectorを実装し、社内ポータルやドキュメントサイトなど、HTTP/HTTPSでアクセス可能なWebサイトをデータソースとして扱えるようにする。

## 要件

### 現状(As-Is)

- CrawlerおよびConnectorの共通インタフェースは実装されている。
- ConnectorとしてFileSystem Connectorのみが実装されている。
- Web Connectorの概要設計書は存在するが、詳細設計および実装は行われていない。
- Web Connectorの概要設計書には、詳細設計時に検討すべき未決事項が残されている。
- Admin Viewのデータソース登録・編集機能はFileSystem Connectorのみを対象としている。

### あるべき姿(To-Be)

- Web Connectorが実装され、Webサイトをデータソースとして登録できる。
- 起点となるURLおよびクロール対象範囲を指定し、Webサイト上の文書を収集できる。
- 収集した文書が既存のCrawler・Indexerの仕組みを通じて登録され、検索対象となる。
- 定期クロール、文書の更新および削除など、既存のCrawlerの機能をWeb Connectorでも利用できる。
- Webサイトの一時的な障害などによって、既存の文書が意図せず削除されることを防止できる。
- Admin ViewからWeb Connectorを利用したデータソースの登録・編集・クロール実行・状態確認ができる。

### 具体的にやること

- 既存の設計書および実装の把握
  - Web Connector概要設計書の確認。
  - Connector共通インタフェースおよびFileSystem Connectorの実装の確認。
  - Crawler、Indexer、Admin API、Admin Viewへの影響範囲の確認。

- Web Connectorの詳細設計
  - 概要設計書に記載されている未決事項（CW-U-1〜20）の検討。
  - クロール対象範囲、URL正規化、文書の同一性、リンク探索方式の設計。
  - リダイレクト、robots.txt、サイトマップ、認証への対応方針の検討。
  - HTTP通信、タイムアウト、レート制限、リトライおよびエラーハンドリングの設計。
  - 文書メタデータ、MIMEタイプ、文字コードおよび原本データの扱いの設計。
  - 列挙の完全性および削除の安全性の検討。
  - クロールトラップ、メモリ使用量、取得サイズおよび処理時間の上限の検討。
  - URLやHTTP通信に含まれる機密情報の取り扱い、および意図しない接続先への通信を防止するための設計。
  - 利用するライブラリの選定。
  - 今回実装する機能と将来的な拡張機能の整理。

- 関連する設計書の見直し
  - Connector共通インタフェースとの整合性の確認。
  - 列挙中の一時的な失敗の扱い（I-40）の検討。
  - Indexerにおける文字コードの取り扱い（I-44）の検討。
  - 必要に応じたCrawler、Indexer、Admin API、Admin Viewの設計書の更新。
  - 設計書が完了した段階で、一度PRを作成し、ユーザーに承認を求める。

- Web Connectorの実装
  - Connector固有の設定およびバリデーション。
  - Webサイト上の文書の列挙および取得。
  - 文書識別子およびメタデータの生成。
  - HTTP通信およびエラーハンドリング。
  - Connector Registryへの登録。
  - 既存のCrawlerとの連携。

- Admin APIおよびAdmin Viewの対応
  - Web Connectorを利用したデータソースの登録・編集。
  - Web Connector固有の設定項目の入力・表示。
  - 既存のクロール実行および状態確認機能との連携。

- テストの作成・実施
  - Web Connectorの単体テスト。
  - Connector共通インタフェースの契約に関するテスト。
  - CrawlerのIntegration TestへのWeb Connectorのテストケースの追加。
  - Admin APIおよびAdmin Viewの変更箇所に対するテスト。
  - 既存機能の回帰テスト。

- READMEおよび関連する利用者向けドキュメントの更新。

## 対象範囲

- `apps/crawler`
  - Web Connectorの新規実装。
  - Connector Registryおよび関連する設定。
  - 必要に応じたCrawler共通処理の変更。
- `apps/indexer`
  - Web Connectorへの対応に必要な変更に限る。
- `apps/api`
  - Web Connectorへの対応に必要なAdmin APIの変更。
- `apps/web`
  - Web Connectorへの対応に必要なAdmin Viewの変更。
- `tests/integration`
  - Web Connectorに関するIntegration Test。
- `docs/v0.x/system-design`
  - Web Connectorおよび関連する設計書。
- READMEおよび関連するドキュメント。

## スコープ外

- Web ConnectorおよびFileSystem Connector以外の新規Connectorの実装。
- JavaScriptの実行を必要とするWebページのレンダリング。
- ブラウザ操作を必要とする複雑な認証への対応。
- 大規模Webサイトを対象とした分散クロールおよび並列クロール。
- HTTPの条件付きリクエストなどを利用した差分クロールの最適化。
- Web Connectorの実装に直接関係しない既存機能の改善およびリファクタリング。

## 制約・前提条件

- 既存の設計書および実装を確認した上で詳細設計を行うこと。
- 既存のConnector共通インタフェースを原則として利用し、Web Connector固有の処理はWeb Connector内に閉じること。
- 共通インタフェースや既存の設計方針を変更する必要がある場合は、その理由および既存機能への影響を整理し、ユーザーの承認を得ること。
- 概要設計書の未決事項を承認済みの仕様として扱わないこと。
- 詳細設計で今回対応しないと判断した機能については、その理由を設計書に記録すること。
- 列挙の不完全な終了を正常終了として扱わず、意図しない文書の削除を防止すること。
- 文書の識別子は安定したものとし、同一文書がクロールのたびに別文書として登録されないこと。
- クロール対象のWebサイトに過度な負荷を与えないこと。
- 社内Webサイトをクロール対象とすることを考慮した上で、設定された対象範囲外への意図しない通信を防止すること。
- 認証情報などの機密情報を平文で永続化したり、ログや検索インデックスに意図せず出力したりしないこと。
- 既存のFileSystem Connectorおよび関連機能の動作を維持すること。
- 自動テストは外部のWebサイトに依存せず、制御可能なテスト環境で実施できること。
- 実装前に詳細設計および作業プランについてユーザーの承認を得ること。

## 完了条件

- [ ] Web Connectorの詳細設計書が作成され、ユーザーの承認を得ている。
- [ ] 概要設計書の未決事項について、対応方針または対応を見送る理由が整理されている。
- [ ] 関連する設計書と実装の整合性が取れている。
- [ ] Web Connectorを利用したデータソースの登録・編集ができる。
- [ ] 指定した範囲のWebサイトをクロールし、文書を検索できる。
- [ ] 再クロールによる文書の更新および削除が既存の仕様に従って行われる。
- [ ] 列挙中の通信障害などによる不完全なクロールで、既存文書が意図せず削除されないことが確認されている。
- [ ] クロール対象範囲の制御および機密情報の取り扱いが設計どおりに機能することが確認されている。
- [ ] Admin ViewからWeb Connectorを利用できる。
- [ ] 追加・変更した単体テストおよびIntegration Testがすべて成功している。
- [ ] 既存のFileSystem Connectorを含む関連機能の回帰テストが成功している。
- [ ] READMEおよび関連するドキュメントが更新されている。

## 成果物

- Web Connectorの詳細設計書。
- Web Connectorのソースコード。
- 関連するコンポーネントの設計書およびソースコードの変更。
- 単体テストおよびIntegration Test。
- 更新されたREADMEおよび関連するドキュメント。

## 補足・参考情報

### 設計書

以下の設計書の最新版を参照する。

- `docs/v0.x/system-design/crawler/connector/connector-web-v0.X.md`
- `docs/v0.x/system-design/crawler/connector/connector-interface-v0.X.md`
- `docs/v0.x/system-design/crawler/connector/connector-file-system-v0.X.md`
- `docs/v0.x/system-design/crawler/crawler-architecture-v0.X.md`
- `docs/v0.x/system-design/crawler/crawler-api-v0.X.md`
- `docs/v0.x/system-design/crawler/crawler-module-structure-v0.X.md`
- `docs/v0.x/system-design/crawler/crawler-design-decisions-v0.X.md`

必要に応じてIndexer、Admin API、Admin ViewおよびProduct Designの最新版も参照する。

### 既存実装

- `apps/crawler/src/loreley_crawler/connectors/interface`
- `apps/crawler/src/loreley_crawler/connectors/filesystem`
- `apps/crawler/src/loreley_crawler/connectors/registry.py`
- `apps/web/src/admin/features/sources/form/connectors`
- `tests/integration/crawler`

### 詳細設計における留意事項

Web Connector概要設計書v0.3の第5章に詳細設計時の検討事項が整理されている。

特にI-40（列挙中の一時的な失敗の扱い）およびI-44（Indexerにおける文字コードの制約）は、他のコンポーネントの設計にも影響するため、早期に検討すること。