# P3 設計レビューと反映

- document-reviewer: Critical 1(C-1 件数不一致後の再開で照合を素通りし誤削除に進みうる)、Important 8、Suggestion 10。
- system-designer がすべて反映(見送りなし)。主な変更: `expected_enumerated_count` の追加、`add_targets` が pending のキーを返す、空 root 検査を `open_enumeration` へ、`realpath_strict`、生成直後は未 refresh 扱い。
- C-1 の反映で再開判定と終了手順が変わったため、crawl-state 4.1〜4.3・5.2・5.5・6.1〜6.4 を再レビューする(P5 と並行)。
- 残る限界: 最後の状態更新から停止までの間の記録が索引破損で欠けた場合は検出できない(README に記載する)。
