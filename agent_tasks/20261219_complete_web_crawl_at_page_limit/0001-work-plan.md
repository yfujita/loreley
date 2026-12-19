# 0001 作業プラン

- 日付: 2026-12-19
- 担当: planner(メインエージェントが報告を要約して保存し、5 章の注記を加えた)
- 状態: ユーザー承認待ち(U1)
- 要件確認: メインエージェントが直接行った。0000 はユーザー確認済みで、残る 2 点は設計で決めると明記されているため、追加の質問はない。

## 1. ゴール

Web Connector は、`max_pages` に達したとき、上限までに列挙した文書を登録してジョブを `succeeded` で終える。見つけた URL の数の上限(`max_pages` の 10 倍)は廃止する。受け入れ基準は 0000 の完了条件と同じ。あわせて PR の CI(`ci-result`)の成功と、T1 の指摘の解消を条件にする。

## 2. 前提

- 調査フェーズは置かない(判断はリポジトリ内の設計とコードだけで決まる)。
- Admin API の本体と OpenAPI は変えない見込み。`warnings` の要素は API がそのまま返す(`job_view.py`、`admin/schemas/jobs.py`)。
- Indexer の変更が必要と分かった場合は、実装に進まずユーザーに確認する。
- 比較基準は、実装を始める時点の main の HEAD(現在は `849c3ac`)。
- 結合テストのポート 9200・8000・8001、E2E のポート 15173・15174 が使用中でも、他のコンテナやプロセスは止めずに報告する。test-reviewer の変異確認の間は、結合テストと E2E を実行しない。
- サブエージェントには、作業記録と `STATUS.md` を書かないこと、要件にない機能を足さないこと、`/bin/rm -f`・`/bin/cp -f` を使うこと、起動したプロセスの停止を ps で確かめることを指示する。

## 3. 影響範囲

### Crawler(`apps/crawler`)

| ファイル | 変更 |
|---|---|
| `connectors/interface/models.py` | `Completed` に、上限に達したことを示す項目を足す |
| `documents/enumeration.py` | `Completed` の形の検査を、新しい項目にも広げる |
| `connectors/web/enumeration.py` | 上限で `Completed` を返す。`_DISCOVERED_URLS_PER_PAGE` を削除する。メモリの扱いを変える。終わりのログに上限到達を出す |
| `connectors/web/classify.py` | `page_limit_error`・`discovered_limit_error` を削除する |
| `crawl/run.py`、`crawl/warning_log.py` | 警告を記録する。警告コードを足す |
| `README.md`、`tests/` | `max_pages` の説明と失敗の例を直す。単体テストを直し、足す |

### Admin View(`apps/web`)

- `admin/features/jobs/catalogs/warningCatalog.ts`: 新しい警告の表示を足す。
- `admin/features/sources/form/connectors/web.ts`: `max_pages` の説明文を直す。
- Vitest と、`tests/e2e/admin/jobs/`・`tests/e2e/admin/sources/`。

### 結合テスト

- `tests/integration/crawler/test_61_web_enumeration.py` の CIT-75(上限で失敗するテスト)を書き換え、ケースを足す。同 `README.md` の一覧も直す。

### 文書(`docs/v0.x`。版の上げ方は前例に合わせる)

- `system-design/crawler/connector/connector-interface`: 3.3 の 2・8。
- 同 `connector-web`(v0.4 と v0.5 を組で読む): `max_pages`、6.1、6.5、6.7、テストケース、CW-U-15、CW-P-20。
- `system-design/crawler/crawler-architecture`: 3.3.1 の警告コード、4.5・4.6。
- `ui-design/admin/jobs`(警告の表)、`ui-design/admin/sources`(説明文)。モックの要否は web-ui-designer が判断する。
- 影響があれば直すもの: crawler の design-decisions・module-structure、admin-api の `warnings` の例、ui-admin の機能設計とフロントエンド設計。
- プロダクト設計は `max_pages` に触れていないので、変えない見込み。

## 4. フェーズ

| ID | 内容 | 担当 | 依存 | 完了条件 |
|---|---|---|---|---|
| U1 | このプランと PR 構成の承認 | ユーザー | — | 回答を作業記録に残す |
| D1 | 5 章の論点を決め、設計書を改める。確定事項と案を分け、案の一覧を返す | system-designer | U1 | 該当節が新しい動きと矛盾しない |
| D2 | 警告の表と説明文の UI 仕様を直す | web-ui-designer | D1 | 文言が D1 の動きと一致する |
| DR | D1・D2 を 0000 と照合してレビューする | document-reviewer | D2 | Critical / Important が解消している |
| U2 | 設計の承認(案の一覧を確認する)。判断が変われば D1 に戻す | ユーザー | DR | 回答を作業記録に残す |
| I1 | Crawler の実装、単体テスト、README | code-implementer | U2 | Crawler の test・lint・型検査が成功する(FS を含む) |
| I2 | Admin View の実装、テスト(I1 と並列可) | code-implementer | U2 | Vitest・lint・型検査・ビルド・対象の E2E が成功する |
| I3 | 結合テスト | code-implementer | I1 | `scripts/run-crawler-integration-test.sh` が全件成功する |
| V1 | code-reviewer・test-reviewer・web-ui-reviewer のレビュー | 各レビュアー | I1〜I3 | Critical / Important が解消している |
| V2 | PR を作り、CI を確認する | メイン | V1 | `ci-result` が成功する |
| T1 | タスク全体のレビュー | task-reviewer | V2 | Critical / Important が解消している |

- 各フェーズの終了時に、作業記録を作り `STATUS.md` を更新する。
- 実装が設計と合わないと分かったら、実装を止めて D1 に戻し、変わる判断をユーザーに確認する。
- V1 は省略しない。削除が行われる条件を変える変更のため。web-ui-reviewer の確認環境(実バックエンドかモックか)は、V1 の前にメインエージェントが用意する。
- T1 は行う。複数のフェーズと設計の承認があり、データの削除に関わるため。
- Suggestion / Nitpick は、対応するかをメインエージェントが判断し、理由を作業記録に残す。

## 5. 設計で決める論点(D1 で起草し、U2 で承認する)

| # | 論点 | planner の推奨 | 主な別案と、採らない理由 |
|---|---|---|---|
| 1 | `Completed` の契約(interface 3.3 の 2) | 例外を 1 つ足す。「管理者が設定した処理量の上限で打ち切った場合は、その事実を付帯情報で示して `Completed` を返してよい」 | 新しい終端の型を足す案は、扱いが通常の完了と同じで分ける利点がない |
| 2 | メモリの扱い | frontier の長さを残りの予算(`max_pages` − 要求した URL の数)までに抑え、超えたリンクは捨てて印を残す | 上限を置かない案は、メモリの量に上限がなくなる(10,000 ページで約 125 MB、100,000 ページで 1 GB 超と推測) |
| 3 | 上限到達の判定 | 予算を使い切って未処理の URL が残るか、リンクを捨てた印があれば「上限に達した」。起点の数が `max_pages` を超える場合も同じ。予算を使い切った後は robots.txt を新しく問い合わせない | robots で許可された次の 1 件を要求する時点で判定する案は、表示が正確になるが、予算の後の robots.txt の取得失敗の扱いが別に要る |
| 4 | 記録方法 | `warnings` に新しいコード(候補 `page_limit_reached`、項目 `max_pages`)。J2 の警告カードに表示する | ジョブ記録の専用項目は、API・OpenAPI・型生成まで変更が広がる |
| 5 | 既存処理 | スキップ記録・サイズ超過記録の整理、0 件の警告、前回の完了クロールの扱いは、通常の成功と同じ | — |

### メインエージェントの注記(論点 2)

planner の推奨案は、そのままでは要件に反する可能性がある。

- robots で拒否する URL は、今のコードでは取り出した時点で判定し、予算を使わない。
- そのため、拒否される URL が frontier の枠を先に埋めると、後から見つけた許可された URL が捨てられる。
- この場合、要求した数が `max_pages` より少ないまま列挙が終わり、「上限に達した」成功になる。取り込まれなかった文書は、いずれ TTL で削除される。
- これは「上限は処理したページの数だけで判定する」「見つけた URL の数を打ち切りの条件にしない」に反する。

D1 では、予算内に要求できる URL を落とさないことを条件にする(例: robots の拒否を frontier に入れる前に除く。転送先として処理済みになる URL の扱いも確認する)。単体テストでも確かめる。

## 6. テスト方針

- **Crawler 単体**: 上限で例外を出さず `Completed` を返す。ちょうど `max_pages` ページでは上限到達にしない。見つけた URL が 10 倍を超えても失敗しない。frontier の抑え方が予算内の URL を落とさない。起点の数が上限を超える場合。新しい項目の形の検査。上限到達のときだけ警告を記録する。上限以外の失敗の既存テストがそのまま通る。
- **Admin View**: 警告の文言(上限の値があるとき・ないとき)と説明文の Vitest。対象ディレクトリの E2E。
- **結合テスト**: `max_pages=2` で、ジョブが `succeeded`、上限内の文書を検索できる、期限切れの上限外の文書が削除される、警告がある。10 倍超のリンクを持つサイトで成功する(Issue の再現)。上限に達した回に安全装置が働く(組めない場合は単体テストで代え、理由を記録する)。
- **Admin API**: 本体を変えなければ追加しない。

## 7. PR 構成(U1 でユーザーが選ぶ)

1. **1 つの PR(推奨)**: 設計書の変更を先にコミットし、U2 の回答で設計の承認を得てから、同じブランチに実装を積む。変更が小さく、設計と実装が密に結び付いているため。
2. **設計 PR と実装 PR**: 前例(Web Connector)と同じ。承認の記録が明確になるが、CI とマージの往復が 1 回増える。

## 8. リスク

| リスク | 対策 |
|---|---|
| 上限の外の文書が TTL で削除され続ける | 0000 で許容済み。説明文・README・警告の詳細に書く |
| 上限に達した回で大量に削除される | 安全装置は変えない。結合テストで確かめる |
| メモリの抑え方の誤りで列挙が漏れる | 5 章の注記の条件を、設計と単体テストで確かめる |
| 戻すとき | PR を revert する。残った警告コードは、古い画面で「未知の警告」と出るだけ |
