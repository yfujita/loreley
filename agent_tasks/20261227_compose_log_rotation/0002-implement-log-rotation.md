# 実装と実機確認

## 変更
- `deploy/compose/compose.yaml`: `x-logging`(アンカー `default_logging`)を追加し、全8サービスに適用
- `deploy/compose/.env.example`: `LOG_MAX_SIZE=50m`・`LOG_MAX_FILE=5`
- `deploy/compose/README.md`: 変数の表と「コンテナログの上限」節
- `README.md`: 「ログ」節

## 実機確認(Docker 20.10.13 / compose v2.3.3。別プロジェクト名・別サブネットで実施し、後始末した)
- 全8コンテナの `LogConfig` が json-file・50m・5
- 値を変えて `up` すると全コンテナが作り直され、10m・2 になる。空値は既定になる
- override ファイルで `web` の driver を `local` に差し替えられる
- `LOG_MAX_FILE=0` はコンテナ作成は通り、起動時にエラー
- `docker run`(10k×3)で 1000 行を出すと、`docker logs` は残った 338 行をファイルをまたいで読める

## 判断
- 設計書 `crawler-module-structure-v0.10.md` 7.7 の「logging の設定がない」は、v0.10 時点の事実の記録として書き換えない(設計の決定事項ではなく、版を足すほどの変更ではない)
