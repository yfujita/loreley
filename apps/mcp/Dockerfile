# Loreley MCP Server のコンテナイメージ。
# ビルドコンテキストは `apps/mcp`: docker build -t loreley-mcp apps/mcp
#
# ベースイメージ(タグ+ダイジェスト)・uv の版・ステージの構成は `apps/api/Dockerfile` に揃える
# (理由は同ファイルを参照。ベースイメージは `api`・`indexer`・`crawler` と同時に更新する)。
ARG PYTHON_IMAGE=python:3.12.16-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df

# --- ビルドステージ: 依存を仮想環境に入れる(最終イメージには uv を持ち込まない) ---
FROM ${PYTHON_IMAGE} AS builder

ARG UV_VERSION=0.13.7
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore \
    "uv==${UV_VERSION}"

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# 依存だけを先に入れる。アプリ自身はインストールせず、`PYTHONPATH` で参照する。
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY src ./src
RUN python -m compileall -q src


# --- ランタイムステージ ---
FROM ${PYTHON_IMAGE} AS runtime

# 非 root で動かす(書き込む場所は不要。ログは標準エラー出力に出す)。
RUN groupadd --system --gid 10001 mcp \
    && useradd --system --uid 10001 --gid mcp --no-create-home --shell /usr/sbin/nologin mcp

WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/src /app/src

# LORELEY_MCP_HOST: 既定の 127.0.0.1 ではコンテナの外から届かない。
#   **認証・認可はない**。ホストの公開先は `127.0.0.1` に限る(`docker run -p
#   127.0.0.1:8003:8003`)。
ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LORELEY_MCP_HOST=0.0.0.0

USER mcp

EXPOSE 8003

# `/healthz` は何にも接続しない。slim イメージに curl はないので、urllib で確認する。
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request as u; u.build_opener(u.ProxyHandler({})).open('http://127.0.0.1:%s/healthz' % os.environ.get('LORELEY_MCP_PORT', '8003'), timeout=3)"]

# 単一プロセスで動かす(回数と同時数の制限がプロセス内の状態のため)。
CMD ["python", "-m", "loreley_mcp.main"]
