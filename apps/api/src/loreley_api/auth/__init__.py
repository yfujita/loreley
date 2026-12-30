"""認証・認可の入口(機能パッケージ): Auth API と内部向けのサブアプリ、各サブアプリを包む guard。

`main` が `AccessGate` を 1 つ作り、`guard_auth_api`・`guard_admin_api`・`guard_search_api` を
それぞれのマウントに付ける。内部向けのサブアプリは、資格情報を求めない(`internal.py`)。
"""

from loreley_api.auth.app import AUTH_API_PREFIX, create_auth_app
from loreley_api.auth.guard import AccessGate
from loreley_api.auth.internal import INTERNAL_AUTH_API_PREFIX, create_internal_auth_app

__all__ = [
    "AUTH_API_PREFIX",
    "INTERNAL_AUTH_API_PREFIX",
    "AccessGate",
    "create_auth_app",
    "create_internal_auth_app",
]
