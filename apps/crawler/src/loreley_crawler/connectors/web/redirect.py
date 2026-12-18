"""リダイレクトの各段の検査(Web 設計書 7.6)。列挙と取得で同じ検査を使う。

接続先の検査は `transport` が各段で行うので、ここでは URL で決まるものだけを確かめる。
"""

from loreley_crawler.connectors.web.classify import Refusal, RequestRefused
from loreley_crawler.connectors.web.retry import EnumerationRetrier
from loreley_crawler.connectors.web.robots import RobotsPolicy, to_request_target
from loreley_crawler.connectors.web.transport import FollowRedirect, RequestTarget
from loreley_crawler.connectors.web.urls import CrawlScope, find_exclusion, normalize_link


def create_redirect_check(
    *,
    scope: CrawlScope,
    login_url_prefixes: tuple[str, ...],
    robots: RobotsPolicy,
    retrier: EnumerationRetrier | None = None,
) -> FollowRedirect:
    """次の段へ要求してよければ宛先を返し、だめなら `RequestRefused` を送出する `follow`。

    列挙では `retrier` を渡す(転送先の robots.txt の取得をリトライする)。
    """

    def follow(current: RequestTarget, location: str) -> RequestTarget:
        link = normalize_link(current.url, location)
        if link is None:
            raise RequestRefused(Refusal.OUT_OF_SCOPE)
        # ログイン画面は範囲の外にあることが多いので、範囲より先に見て、原因を示せるようにする。
        if link.url.startswith(login_url_prefixes):
            raise RequestRefused(Refusal.LOGIN_PAGE)
        if find_exclusion(link.url, scope) is not None:
            raise RequestRefused(Refusal.OUT_OF_SCOPE)
        if not robots.is_allowed(link.url, retrier=retrier):
            raise RequestRefused(Refusal.ROBOTS_DENIED)
        return to_request_target(link.url)

    return follow
