# 0019 ゲート3の回答の反映と R3 の再確認

- 日付: 2026-12-07
- 工程: ゲート3の回答の反映(0002 の 6 章)、R3 の再確認(新しい `document-reviewer`)、指摘への対応
- 担当: `document-writer`(反映・修正。同一インスタンスを再開して 3 回)、`document-reviewer`(R3 再確認)
- 変更ファイル(すべて未コミット): `docs/v0.x/system-design/api/search/` の S・SC・SD'、`docs/v0.x/system-design/api/api-base-design-v0.9.md`、本記録、`STATUS.md`、`0018`(SG3-27 の追記)。`CLAUDE.md` は +1 行のまま
- 確認(メイン): `git status` は ` M CLAUDE.md`(+1 行)、未追跡の `agent_tasks/20261206_create_search_api_design_doc/`・`api-base-design-v0.9.md`・`search/` のみ。v0.8 は無変更

## 反映の内容(0018 のユーザー回答 27 問)

- **区分**: 回答のあった項目は区分欄を「確定(ゲート3。0018 SG3-n)」に。ID の接頭辞は変えない(参照の多さと ID 再利用禁止のため)。K の定義に (v) を追加(S・SC・SD' の凡例。ゲート3の確定は K 相当)。「ゲート3の確認候補」の表は「ゲート3の回答(0018)」の表に置換。SG3-25 の対象(C・N にない SAA-P・SAM-P)と SAPI-U・SAA-U・SAM-U は案・未決のまま(解決したのは SAPI-U-1・U-9・U-10 のみ)
- **推奨と違う回答の反映**:
  - SG3-3: 契約で非 null の項目(SEP-01 の `source_id`・`index_status`、SEP-03 の `connector_type`・`status`)がキーなし・型違いの行は、その行だけ除外して ERROR ログ。`total` は除外前。SAPI-P-45 を新設
  - SG3-4: 400 を含め読み取り失敗はすべて 503。「400 → 500」・`QueryRejectedError`・`guarded_search`・SAM-U-2 を取り下げ。SEP-02 の `get` は `reading.fetch_documents` を再利用(実コードで確認。SEP-01 の `search` は `_score`・`highlight` を捨てる既存関数を再利用できないため `parse_scored_search` を新設)
  - SG3-5: Search も A 5.6 のとおり 429 を 2 回再試行。SAPI-P-18 を改訂し、SAPI-U-1 を解決。ハイライト連続での 429 多発の実測と再試行の効果が未確認である点はリスクとして残した
  - SG3-9: 共有の読み取りクライアント + `search` 区分 16。専用クライアント・`create_search_connection` を削除。HO-83 は残す(取り合いを実装時に実測)
- **SG3-27(追加確認)**: SEP-02 の単独取得で非 null の項目が読めない文書は 503 + ERROR ログ(writer の反映で出た論点をメインが追加確認。推奨どおり)
- **HO**: A v0.9 の 9.2.16 は HO-73〜93 の 21 行。取り下げ HO-86(A 5.6 への注記が不要になった)・HO-87(A 4 章は既に中立)、有効 19 件。HO-88 は Search も対象に見直し、HO-83・84・77・89・91 の内容を回答に合わせた。種別・緊急度は HO-88・89・90・93 以外が仮置き(ゲート3後に見直す)
- 版の表記は「ゲート3回答済み」、更新日は 2026-12-07

## R3 再確認の結果(新しい document-reviewer)

Critical 0 件(ユーザーの回答との不一致なし。古い仕様が現行として残っている箇所なし。実コードの引用は一致)。Important 4 件、Suggestion 4 件、Nitpick 4 件。

| 指摘 | 対応 |
|---|---|
| Important-1: SEP-01 の `index_status` が未知の値のときの扱いが S 内と SC で食い違う | 4 項目(SEP-01 の `source_id`・`index_status`、SEP-03 の `connector_type`・`status`)は**キーなし・型違い(文字列でない)だけ除外し、未知の文字列はそのまま返す**に統一(S 2.3・SAPI-P-43 の「列挙値の追加は互換」と整合。将来列挙が増えても文書が黙って消えない)。実ファイル確認: `IndexStatus` は 2 値で定義済み、`SourceStatus` は `active`/`deleting`(`admin/base/codes.py:130`)、`connector_type` は列挙の定義なし(`str`)。**区分は案(導出。SG3-3 は「読めない行」の範囲を決めていない)**。SAPI-P-45 (c) |
| Important-2: ログの `document_id` が SC 11.2・13.5 の「出さない」と衝突 | 11.2 の表に「出す」行を追加(行の除外・SEP-02 の形の異常: `document_id`(索引の `_id`)・`source_id`・項目名だけ)。「出さない」はアクセスログと 4xx の応答・ログに限定。13.5 を直した。A 5.2・5.5 との関係(入力値でなく識別子。案・解釈)を記載。**ログに出す項目と層(`services`)は 0018 にない設計案**と SAPI-P-45 (d)・SAA-P-17 (d)・SAA-P-29・SAM-P-12 に明記 |
| Important-3: 除外時のページングの次の `offset` と 10,000 件上限 | 次の `offset` は応答の `offset + limit`(`items` の件数ではない)。続きがあるのは `offset + limit < min(total, 10,000)`。S 2.6・3.4・SAPI-P-45、SC 7.1、SD' 4.5 を統一 |
| Important-4: 区分の水増し(SAA-P-28・P-25) | SAA-P-28 を案に戻した(確定は Origin・CORS を入れないこと(SAPI-P-10)だけ)。SAA-P-25 は確定(SG3-20)、S の引用(SG3-24)、A 5.6 の引用、SG3-5、案(読み込み上限なし)に分けた。SAA-P-1・P-13・P-22・P-26 の確定の範囲も根拠の対象に絞った |
| Suggestion | SEP-01 の最悪所要時間を「1 回の読み取りは最大約 30 秒(10 秒 × 3 試行)」に(SC 10.4、S 6.4 R-3)、ログの層は案と明記(SAM-P-12)、SC 3.5 の「変更しない」→「挙動を変えない」、STATUS の古い記述の修正(本記録と同時) |
| Nitpick | 更新日 2026-12-07、HO-88 の緊急度の統一、S 冒頭・体裁の修正、SD' 凡例に K の (v) |

## 0000 の受け入れ基準(R3 再確認の判定と対応後)

充足: 設計書 3 文書、API 契約と処理方式、共通基盤・Schema・Indexer・Crawler との整合(A v0.9 は SG3-26 で承認、申し送り HO-73〜93)、Search View・MCP と Admin の責務、検証観点、ユーザー承認(0018 の 27 回答 + SG3-25)。矛盾の指摘(Important-1・2)は対応済み。残り: task-reviewer と完了チェックリスト。

## ユーザーへの報告が要る点(ユーザー回答のない writer の案)

- 非 null 4 項目の「未知の文字列はそのまま返す」(SAPI-P-45 (c))、ログに出す項目・層(`services`)・A 5.2・5.5 の解釈((d))は案(SG3-25 の扱い。実装時に確認)
- 非 null 4 項目の型チェックの厳密さ(`source_id` が空文字のときなど)は実装時の確認

## 未対応事項

- task-reviewer(フェーズ7)と完了チェックリスト。SAPI-U・SAA-U・SAM-U(未決。実装時確認)
- Mermaid・コード断片は未検証(`mmdc` なし)。HO の種別・緊急度(HO-88・89・90・93 以外)の見直し
- フェーズ8(commit・push・PR)はユーザーの指示があったときだけ

## 次にやること

- フェーズ7: task-reviewer(10 章)。観点は 0000・0001・0002・作業記録・成果物の突き合わせ、ゲート回答の反映漏れ、スコープ外の混入、作業記録と STATUS の整合
