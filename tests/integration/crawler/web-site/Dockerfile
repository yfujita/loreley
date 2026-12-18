# Web Connector の結合テスト用の HTTP サーバ(本番では使わない)。
# 基盤イメージは Crawler(apps/crawler/Dockerfile)と同じ値にそろえる(取得するイメージを増やさないため)。
ARG PYTHON_IMAGE=python:3.12.16-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df
FROM ${PYTHON_IMAGE}

COPY server.py /app/server.py

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# 非 root で動かす。80 番を使えるのは、Docker がコンテナ内の特権ポートの制限を外すため(20.03 以降)。
USER 65534

EXPOSE 80

CMD ["python", "/app/server.py"]
