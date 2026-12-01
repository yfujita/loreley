# 20261202_recheck_admin_view_on_real_env

## 背景・目的

GitHub Issue #41。Admin View の実装では、実機(専用 compose 環境)で確認できなかった項目、完了の記録が見当たらない項目が残った。専用環境の再構築コストが大きいため、リスクを受容して残していた(0032 決定 #2)。実環境で未確認項目をまとめて確認し、結果を記録する。

## 要件

### 現状(As-Is)

下記の項目が未確認、または完了の記録がない。

### あるべき姿(To-Be)

各項目の確認結果(OK / 問題あり)が作業記録に残り、問題があれば別タスクまたは Issue として切り出されている。

### 具体的にやること

- 実機で未確認の項目を確認する
  - DLG-5 の解放の成功経路と EP-08 `released=false`(止まったロックの再現手段が要る)
  - 10,000 件の窓(EP-09)
  - S1 の `status=null`、要約未生成タブ、`document_id=null` の行
  - `stalled=true` かつ `lease_expires_at=null` の実機表示
- ブラウザ・環境の確認
  - Firefox 128・Safari 16.4(指定版。159・27.2 で代替済み)、スクリーンリーダー、`prefers-reduced-motion` の実描画
- 完了の記録が見当たらないものを確認する
  - 0007 8章(タブ非表示中の更新停止・IME 変換中の絞り込み・200% 拡大・Nginx 越しの favicon)
  - 0011 8章(320px のダイアログ・幅変更直後に「データソースを登録」ボタンがはみ出す件)
  - 0014 10章(1 MiB 超の 413 と `client_max_body_size 2m` の整合・S1/S2 の `OperationFailureAlert` の 375px・S4 の `status=null` と「編集」の整合・`config_invalid` の固定文)
  - 0016 8章(実 API の `job_already_finished` の `details.status` と `warnings[]`・J1 全列表示の最小幅)
  - 0015 5章(「手動実行のみにする」の見た目と再送ボタンの無効状態)
- EP-11 の行型ごとの実データ検査
- ブラウザと Crawler の TZ が異なるときの日時表示(FARC-U-19)

## 対象範囲

- Admin View(`web`)と Admin API の実機での挙動確認
- 確認結果の作業記録

## スコープ外

- 確認で見つかった問題の修正(別タスク・別 Issue にする)
- 設計書の追従改訂(Issue #39)

## 制約・前提条件

- 専用環境が後始末済みのため、確認用の compose 環境を再構築する必要がある
- 止まったロックの再現手段(DLG-5・EP-08)は未定。検討が要る
- 他プロジェクトのコンテナ(Fess など)を勝手に止めない。結合テスト用ポートは 9200/8000/8001 固定

## 完了条件

- [ ] 上記の各項目に確認結果(OK / NG / 確認不能とその理由)が記録されている
- [ ] NG の項目は修正タスクまたは Issue に切り出されている
- [ ] 確認用環境が後始末されている

## 成果物

- 確認結果の作業記録(`agent_tasks/20261202_recheck_admin_view_on_real_env/`)

## 補足・参考情報

- GitHub Issue #41
- 元の作業記録: `agent_tasks/_archive/20261127_implement_admin_view/` の 0030 D-1・0032 1章
