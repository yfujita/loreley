# 0001 要件確認の結果

日付: 2026-12-17
担当: requirements-clarifier(報告をメインエージェントが保存)

## 実施内容

要件定義(0000)を requirements-clarifier で確認し、ユーザーへ質問 Q1〜Q3 を行った。回答後に再確認し、STATUS: REQUIREMENTS_READY を得た。0000 は書き換えていない。

## 確定済みの回答(ユーザー回答)

- **Q1 認証の範囲**: 認証なしのみ。今回の実装は匿名でアクセスできるサイトだけを対象にする。認証は方針だけを設計書に書き、将来拡張に回す理由を記録する。
  - 0000 は「ブラウザ操作を必要とする複雑な認証」だけをスコープ外としているが、この回答により認証全体(Basic・Bearer・Cookie・フォームログイン)が今回のスコープ外になった。本記録を確定事項とする。
- **Q2 PR の段取り**:
  - 設計書だけの PR を作り、ユーザーがマージした時点を設計の承認とする。
  - 実装は main から新しいブランチを切り、別の PR にする。大きければ「Crawler」と「Admin API・Admin View」に分けてよい。
  - 作業プランは先に全体を承認してもらい、設計が確定した後、実装フェーズを見直して再承認を取る。
- **Q3 改訂する文書**: system-design に加え、プロダクト設計(PD)と Admin View の UI デザイン仕様(`docs/v0.x/ui-design/admin/sources` とモック。担当は web-ui-designer)も改訂対象に含める。

## 確定した要件

### 目的
HTTP/HTTPS でアクセスできる社内サイトをデータソースとして扱えるよう Web Connector を追加し、収集した文書を既存の Crawler・Indexer の仕組みで索引化して検索できるようにする。

### スコープ(やること)
1. 既存の設計書・実装の把握(connector-web v0.3、interface v0.3、FS Connector、Crawler・Indexer・Admin API・Admin View への影響範囲)
2. Web Connector の詳細設計。CW-U-1〜20 のそれぞれについて、対応方針または見送る理由を設計書に記録する
3. 認証は方針と将来拡張に回す理由だけを記録する(CW-U-6、interface CI-U-7)。認証なしでも 401・403・ログイン画面の扱いは設計で決める(CW-U-9 に関わる)
4. 関連設計書の改訂(共通インタフェースとの整合、I-40、I-44、Crawler・Indexer・Admin API・Admin View、PD、UI デザイン仕様)
5. 設計書 PR の作成(マージ=承認)
6. 実装(別ブランチ・別 PR): Crawler(設定・検証、列挙・取得、識別子・メタデータ、HTTP 通信・エラー処理、Registry 登録)、Indexer(必要な範囲のみ)、Admin API(必要な範囲。connector_type と設定は Crawler が検証するため小さい見込み。AAPI-K-5)、Admin View(登録・編集、設定項目の入力・表示、既存のクロール実行・状態確認との連携)
7. テスト(単体、契約、Crawler Integration Test(テスト用 HTTP サーバ。外部サイトに依存しない)、Admin API・Admin View、FS を含む回帰)
8. README など利用者向けドキュメントの更新

### スコープ外
- Web と FS 以外の Connector
- JavaScript によるレンダリング
- 認証が必要なサイトのクロール(Basic・Bearer・Cookie・フォームログインのいずれも実装しない)
- 分散・並列クロール
- 条件付きリクエストによる差分クロール
- 関係のない改善・リファクタリング

### 制約・前提
- 共通インタフェースは原則として変えない。変えるとき(I-40 の (a)〜(c) など)は、理由と影響を整理してユーザーの承認を得る。
- 概要設計の「未決」と「案」を承認済みの仕様として扱わない(CW-P-1〜6 は承認済みの案で、変更にはユーザー判断が要る)。
- 列挙が不完全に終わったときは正常終了にしない。意図しない削除を防ぐ。
- external_id を安定させる。
- 対象サイトに過度な負荷をかけない。
- 設定した範囲の外へ通信しない。社内サイトが対象なので、プライベート IP の一律拒否はできない。
- 機密情報(URL のクエリ中のトークンなど)を平文で永続化せず、ログや索引にも出さない(CW-U-17)。
- FS Connector と関連機能の動作を維持する。
- 自動テストは制御できるテスト環境で行う。
- 既存設計から引き継ぐ確定事項: 0 件列挙時の削除の保留は CA-U-19 の (a) 現状維持。長い URL による `invalid_external_id` は警告のみ(CI-U-4・CA-U-7)。

### 前提として置く事項
- 対象サイトの規模は 1 データソースあたり数千ページ程度。メモリの見積もり(I-42・CW-U-14)はこの規模で行い、数値は設計で決めて設定で変えられるようにする。
- 取得は直列。毎回すべての文書を更新する(差分取得はしない)。
- Search API と Search View は変更しない(connector_type は任意の文字列のまま通る)。変更が必要と分かった場合は改めて確認する。
- Integration Test は、テスト用 HTTP サーバのコンテナを `tests/integration/crawler/compose.test.yaml` に追加して行う。
- 本番の Crawler は社内サイトへ外向きに通信できる前提。プロキシ・社内 CA の設定項目は CW-U-19 で設計する。
- 認証の設定項目は今回の connector_config に入れない。将来の互換性をどう保つかは設計で決める。

### 完了条件
0000 の完了条件に加え、次を確認する。
- 設計書 PR がマージされている(設計の承認)。
- PD、system-design、UI デザイン仕様が実装と整合している。
- 実装 PR の CI(`ci-result`)が成功している。

## 後続で確認する事項(詳細設計の中で system-designer が案を出し、ユーザーが判断する)
1. **I-40 / CI-U-11(列挙中の一時失敗)**: (a) 列挙中の取得に限り Connector 内で上限付きリトライを許す、(b) 再開の契約、(c) 列挙全体の再実行、(d) 現状維持。共通インタフェースか architecture の変更に当たるためユーザー承認が必須。設計の最初のフェーズで判断を仰ぐ(有力なのは (a))。429 と Retry-After(CW-U-7・CW-U-8)も一緒に決める。
2. **認証なし前提の判定表(CW-U-9・CW-U-18)**: 401・403 の扱い(起点は `source_access_denied`、範囲内ページは `enumeration_incomplete` が安全側という案)、200 で返るログイン画面の検知、範囲外ログイン画面へのリダイレクト(CW-U-2)。
3. **I-44(文字コード)**: Indexer の対応を広げるか、Connector が UTF-8 に変換するか(CW-U-12)。
4. **robots.txt・サイトマップ**(CW-U-4・CW-U-5)
5. **範囲外への通信の防止**: 許可ホスト・パスの指定、リダイレクト先の検証、名前解決後の IP の扱い(CW-U-3・CW-U-19)
6. **URL まわり**: 正規化(CW-U-1)、canonical・リダイレクトでの確定点(CW-U-2)、起点変更時の扱い(CW-U-20)、URL 内の秘密情報(CW-U-17)
7. **メタデータ**: source_updated_at(CW-U-10)、title・path・url(CW-U-11)
8. **上限・保持量・所要時間**: CW-U-14・CW-U-15・CW-U-16、CI-U-9
9. **Admin View**: 設定項目の見せ方と config_invalid の文言の照合(web-ui-designer が案を出し、重要な判断はユーザーが承認する)

## 調査が必要な論点(web-researcher / tech-advisor。ユーザーには聞かない)
- HTTP クライアント(httpx など): リダイレクトの手動制御、ストリーミング読み取り中のサイズ上限、プロキシ・CA、タイムアウト
- HTML 解析・リンク抽出(lxml / selectolax / BeautifulSoup)
- robots.txt パーサ(urllib.robotparser と protego)、URL 正規化(w3lib、RFC 3986)
- 文字コード判定(charset-normalizer)、meta charset と Content-Type の優先順位
- SSRF 対策の定石(名前解決後の IP 検証、DNS rebinding)
- 429・Retry-After、User-Agent の慣行

## コードから分かった影響範囲
- Admin API は connector_type と設定の書式を検証せず Crawler に任せる(`apps/api/src/loreley_api/admin/services/source_commands.py`)。
- Admin View はフォーム定義(`apps/web/src/admin/features/sources/form/connectors/`)の追加と `config_invalid` の固定文の照合(`serverErrors.ts`)が主な変更点。`fromSettings.test.ts` に `connector_type: 'web'` を「種別が未対応」とするテストがある。
- PD v0.22(211 行付近)と connector-web v0.3(CW-K-1)は Web Connector を MVP の対象外と明記している。

## 未対応事項・次にやること
- planner で全体の作業プランを作り、ユーザーの承認を得る(調査フェーズ、設計の最初に I-40 を判断、設計書 PR、実装フェーズの再承認、実装 PR を含める)。
