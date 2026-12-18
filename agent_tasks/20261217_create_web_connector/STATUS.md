# タスク状態

## 基本情報

- 状態: in_progress
- 現在工程: 設計 PR #122 はマージ済み(U4 完了)。実装の再プラン(G2。0027)はユーザー承認済み(U5。Q1=CW-U-28 もゲートにする)。G0・R7 は完了しゲート通過(0028)。P1-1〜P1-7 と V1a の対応は完了。P1-8 を実施中。ブランチ `feat/web-connector`(main 21ad3c3 から)
- 最終更新: 2026-12-18
- 最新作業記録: 0031-p1-4-to-v1a.md(P1-1〜P1-7 と V1a の対応まで完了。P1-8 を実施中)

## 現在の状況

- 調査(R1〜R6)、D1〜D5(設計書の起草・レビュー・関連文書の改訂・全体レビュー)が完了。ユーザー回答は 0008・0011・0013・0015・0019 に記録済み。D5 の結果と修正は 0022
- 設計 PR #122(https://github.com/yfujita/loreley/pull/122)は 2026-12-18 にマージ済み(案の承認を含む)。以下は作成時の記述。`docs/` の新版 21 本と、このタスクの作業記録・調査結果を含む。既存ファイルの変更なし。CI の `ci-result` は成功
- マージ(= 設計の承認と、残りの案 CW-P・CI-P・CA-P・CM-P・CFS-P の承認)はユーザーが行う(U4)

## 次のアクション

0. **現在**: P1-8(列挙・取得・Connector・登録)→ P1-9(compose と IT)→ P1-10(README・CI)∥ P1-11(設計書の追補。0031 の一覧)→ V1(PR-1)→ V2(CI)→ ユーザーが PR-1 をマージ(0027 の 4章)

1. U4: ユーザーが PR #122 をレビューしてマージする。コメントで案の修正を求められたら、system-designer などで反映する(個別確認なしで PR に載せている案: CW-P-59、CW-P-60(設定値のセッション ID・認証値を登録時に拒否)、ゲート(CW-U-21・22)の通過条件の仮値。S-1 の `include_prefixes` の必須化はユーザー判断)
2. マージ後、`main` に切り替えて最新化し、G2(CW-U-21・22 を通過条件つきの最初のゲートとして置き、HTTP 通信モジュールを独立したフェーズに分ける。CW-U-28(lxml の打ち切り検知)をゲートにするかも検討する。planner による実装の再プラン。I2 の分割、PR 分割、Admin API の変更の有無、0003 の I3 のテスト条件からの逸脱、urllib3・lxml のバージョン方針)→ U5(再プランの承認)
3. 実装 I1〜I5(別ブランチ・別 PR)→ V1(code-reviewer・test-reviewer・web-ui-reviewer)→ V2(CI)→ T1(task-reviewer)→ 完了チェックリスト

## 未解決事項

- 案 CW-P-7〜56 と CW-P-59〜61(15・21・27・51・53 を除く)ほかは、PR のマージで承認する扱い。未決 CW-U-21〜30 は、実装フェーズ冒頭の実機確認事項(設計書 18.4 に逃げ道を併記。Linux での `shutdown`、`_new_conn` の上書き、lxml の打ち切り検知、AWS の `fd00:ec2::253`・`::123` など)
- PR を分けるか(Crawler+Indexer と Admin API・View)、Admin API の変更の有無、I2 の分割(G2 で決める)
- Indexer・api の lock の lxml が 6.1.3、urllib3 が 2.8.0(範囲外)。Crawler だけ urllib3 2.8.1 以上にすると版がずれる(G2 で決める)。完了報告でユーザーに伝える
- I-49(登録されていない connector_type の PUT が 500 になる見込み): ユーザー判断で別 Issue。設計書 15.1 の既知の制約に残す。完了報告で別 Issue 候補として伝える
- 0003 の I3 のテスト条件(URL 表記違いの重複)は、ユーザー承認で「RFC 3986 の正規化で同一になる URL とリダイレクトでまとまる URL」に限定した(G2 のプランに反映)
- 実装時に直す既存テスト: `apps/indexer/tests/api/test_validation.py:277-293`、`apps/web/src/admin/features/sources/form/fromSettings.test.ts:256`
- デプロイの順序: Indexer を先に、戻すときは Crawler を先に(古い Indexer は `source_updated_at` なしのバッチを 400 で拒否するため。設計書 15章)

## ユーザー判断待ち

- なし(G0 が不合格なら、ユーザー確認が要る)
