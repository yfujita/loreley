# 0007 P3 土台の実装

## 実施

- `apps/mcp/` を新規作成した(設定、ログ、アクセスログ、Host・Origin の検証、`/healthz`、起動・停止、単体テスト)。Tool と Search API への接続は P4・P5。
- 設計書は、M v0.2・MA v0.2 を起こし、レビュー指摘を反映した(MM は版を変えずに追記)。
- メインで再実行: `uv sync --locked`、`ruff check`、`ruff format --check`、`pytest`(63 passed)。docker build と healthy の確認は実装担当の報告。

## 判断

- `__version__` は定数(イメージがパッケージをインストールしないため)。`pyproject.toml` との一致はテストで固定。

## 未対応(後のフェーズ)

- P4・P5: クライアントと制限の生成、`call_tool` の上書き、`instructions`、Tool の登録、MA 9 章の実出力で調べるログのテスト。
- P7: MM 3 章の表は `main` の外部依存が `uvicorn` だけだが、実装は `starlette`(型)も使うので合わせる。

## 次にやること

ユーザーに M 2.3 と `get_document` の超過の扱いを確認してから、P4。
