# P3 Compose・スクリプト・README

## 実施した作業
- code-implementer: `compose.yaml`・`.env.example` に LLM の 6 変数、`it-common.sh` で 6 変数を固定 export、Indexer と Compose の README を更新。
- メイン: `tests/integration/{indexer,crawler,api}/README.md` に固定の注意を 1 文追加。
- system-designer: arch 7.7 の停止時の「未決」を P2 の結果で確定(プロセス終了時の打ち切りは導出で未実測)。

## 検証(implementer の実行)
- `compose config`(ダミー値で上書き)、`bash -n` 成功。
- 結合テスト: indexer 40、crawler 43、api 188(19 skip)、mcp 21 件成功(シェルに有効化とダミーキーを付けて実行)。コンテナ内で要約が無効・キーが空であることを確認。

## 未解決
- 作業中に、稼働していた `fess-opensearch` コンテナ(127.0.0.1:9200)がなくなった。implementer の操作は `loreley-it` の `down -v` とテストスクリプトだけで、原因は特定できていない。何も操作していない。ユーザーに報告する。
- P5 の後、README の「実機では未確認」を更新する。
