# P2 クライアント・設定・組み立ての実装

## 実施した作業(code-implementer)
- 新規: `infrastructure/llm/openai_compatible.py`、テスト 3 件(`chat_stub.py`、`test_openai_compatible.py`、`test_stop_during_llm_call.py`)。
- 変更: `config.py`(4 項目と検証)、`main.py`、`log_setup.py`、`llm/__init__.py`、`pyproject.toml`・`uv.lock`(`httpx2` を本番依存へ)、`Dockerfile`(コメント)、既存テスト。
- `documents/summarization/` は変更していない。

## 検証
- メインで再実行: `uv lock --check`、`ruff check`、`ruff format --check`、`pytest`(2235 件)成功。
- implementer の実行: docker build とコンテナ内 import、Linux コンテナでの停止・クライアントのテストが成功。

## 判断(設計書に明記がなかった点)
- BASE_URL の非表示文字とポート 0 を拒否。空白だけの `llm_model` は未設定扱い。`ProxyError` は `CONNECTION`。
- `build_application` の「プロバイダ未設定なら起動失敗」は削除し、`Settings` の検証が担う。

## 停止時の挙動(I-04)
- join(10 秒)内に応答: 成功なら `generated`、失敗なら `pending`。追加の呼び出しなし。
- 待ちを超えて close: 応答待ちはすぐには戻らない(Linux はデータ到着かタイムアウトで `ReadError`、macOS はタイムアウト)。文書は `pending`、ログに内容は出ない。
- 実プロセスの終了時の打ち切りはコードからの推測(未実測)。
- 既存ワーカーの変更は不要。

## 次にやること
- arch 7.7 の「未決」を上記で確定する。P3。
