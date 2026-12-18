"""Web Connector(Web 設計書 12.1)。"""

from loreley_crawler.connectors.web.address_guard import WebNet
from loreley_crawler.connectors.web.connector import WebConnectorType
from loreley_crawler.connectors.web.settings import WebSettings

__all__ = ["WebConnectorType", "WebNet", "WebSettings"]
