"""Tool のテストで使う、Search API の応答の見本。"""

from typing import Any

DOCUMENT_ID = "0123456789abcdef" * 4
# 形だけが正しいトークン(有効かは Search API が判定する)。
SESSION_TOKEN = "S" * 43
API_TOKEN = "lrly_" + "A" * 43
AUTHORIZATION = {"Authorization": f"Bearer {API_TOKEN}"}
# MCP が返さない項目。応答に出ないことを確かめるために混ぜる。
UNLISTED = "UNLISTED-FIELD-VALUE"


def search_item(**overrides: Any) -> dict[str, Any]:
    return {
        "document_id": DOCUMENT_ID,
        "source_id": "handbook",
        "title": "手引き",
        "digest": ["経費の精算"],
        "summary": None,
        "url": UNLISTED,
        "path": UNLISTED,
        "score": 1.5,
        "connection_settings": UNLISTED,
    } | overrides


def search_page(*items: dict[str, Any], **overrides: Any) -> dict[str, Any]:
    return {"items": list(items), "total": len(items), "limit": 10, "offset": 0} | overrides


def document(**overrides: Any) -> dict[str, Any]:
    return {
        "document_id": DOCUMENT_ID,
        "source_id": "handbook",
        "title": "手引き",
        "url": None,
        "path": "a.md",
        "index_status": "indexed",
        "content": "本文",
        "offset": 0,
        "length": 2,
        "total_length": 2,
        "next_offset": None,
        "truncated": False,
        "connection_settings": UNLISTED,
    } | overrides


def source(**overrides: Any) -> dict[str, Any]:
    return {
        "source_id": "handbook",
        "connector_type": "filesystem",
        "description": "社内の手引き",
        "status": "enabled",
        "document_count": 1,
        "last_crawl": None,
        "last_completed_at": None,
        "credentials": UNLISTED,
    } | overrides
