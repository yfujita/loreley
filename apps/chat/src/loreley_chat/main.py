"""エントリポイント: 設定の読み込み、ログ設定、組み立て、起動。

起動: `python -m loreley_chat.main`
"""

import uvicorn
from starlette.types import ASGIApp

from loreley_chat.access_log import AccessLogMiddleware
from loreley_chat.config import ChatConfig, load_config
from loreley_chat.logging_setup import configure_logging
from loreley_chat.server import create_app

# compose の `stop_grace_period`(30 秒)より短くし、強制終了の前に終了処理を済ませる。
GRACEFUL_SHUTDOWN_TIMEOUT_SECONDS = 10


def build_app(config: ChatConfig) -> ASGIApp:
    return AccessLogMiddleware(create_app(config))


def main() -> None:
    # 設定が不正なら `ConfigError`(値を含まない)で、ここで異常終了する。
    config = load_config()
    configure_logging(level=config.log_level, secret=config.llm.api_key if config.llm else "")
    # ログの設定は `configure_logging` に任せ(`log_config=None`)、uvicorn のアクセスログは
    # 生のパスを出すので無効にする。
    uvicorn.run(
        build_app(config),
        host=config.host,
        port=config.port,
        log_config=None,
        access_log=False,
        timeout_graceful_shutdown=GRACEFUL_SHUTDOWN_TIMEOUT_SECONDS,
    )


if __name__ == "__main__":
    main()
