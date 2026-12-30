"""トークンの生成と、資格情報の文書 ID の導出。生のトークンは保存せず、ログにも出さない。"""

import hashlib
import re
import secrets

from loreley_api.common.identifiers import CredentialId

API_TOKEN_PREFIX = "lrly_"
# `token_urlsafe(32)` は 43 文字。API トークンは接頭辞つき。
_TOKEN_PATTERN = re.compile(rf"(?:{API_TOKEN_PREFIX})?[A-Za-z0-9_-]{{43}}")


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def generate_delegated_token() -> str:
    """代理トークン。`chat`・`mcp` の形の検査を通る、セッションと同じ形。"""
    return secrets.token_urlsafe(32)


def generate_api_token() -> str:
    return API_TOKEN_PREFIX + secrets.token_urlsafe(32)


def generate_auth_version() -> str:
    return secrets.token_hex(16)


def credential_id_of(token: str) -> CredentialId | None:
    """受け取ったトークンの文書 ID。形が合わなければ `None`(未認証として扱う)。"""
    if _TOKEN_PATTERN.fullmatch(token) is None:
        return None
    return CredentialId(hashlib.sha256(token.encode("ascii")).hexdigest())
