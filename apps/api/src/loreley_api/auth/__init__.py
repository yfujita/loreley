"""認証・認可の入口(機能パッケージ): Auth API のサブアプリと、各サブアプリを包む guard。

`main` が `AccessGate` を 1 つ作り、`guard_auth_api`・`guard_admin_api`・`guard_search_api` を
それぞれのマウントに付ける。
"""

from loreley_api.auth.app import AUTH_API_PREFIX, create_auth_app
from loreley_api.auth.guard import AccessGate

__all__ = ["AUTH_API_PREFIX", "AccessGate", "create_auth_app"]
