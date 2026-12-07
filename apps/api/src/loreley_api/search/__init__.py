"""Search API(機能パッケージ。FastAPI のサブアプリ。`/api/search/v1`。SD' 4章)。

`main` が、Reader と `BlockingRunner` から `build_search_dependencies` で `SearchDependencies` を
作り、`create_search_app(deps)` を `SEARCH_API_PREFIX` にマウントする。
"""

from loreley_api.search.app import SEARCH_API_PREFIX, create_search_app
from loreley_api.search.dependencies import (
    SearchDependencies,
    SearchReaders,
    build_search_dependencies,
)

__all__ = [
    "SEARCH_API_PREFIX",
    "SearchDependencies",
    "SearchReaders",
    "build_search_dependencies",
    "create_search_app",
]
