"""計測用の合成データ: ローカルの Web サイトと、ファイルツリー。"""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

NAV_PAGES = 30
# 1 ページの子リンクの数。要求数を抑えて、発見する URL を増やす。
CHILD_LINKS_PER_PAGE = 110
FILES_PER_DIRECTORY = 10
SUBDIRECTORIES_PER_DIRECTORY = 100


def _document_path(index: int) -> str:
    return "/" if index == 0 else f"/docs/section-{index % 100:02d}/document-{index:07d}.html"


def _document_index(path: str) -> int:
    if path == "/":
        return 0
    return int(path.rsplit("-", 1)[1].removesuffix(".html"))


class SyntheticSite:
    """起点 + 共通ナビ 30 ページ + 文書ページで、合わせて `num_urls` 個の URL を持つサイト。

    どの文書ページも、共通ナビと 110 個の文書ページへリンクする。子の番号は文書ページの数で
    一周するので、全 URL を発見した後のページは、発見済みの URL ばかりを指す。
    """

    def __init__(self, *, num_urls: int, port: int) -> None:
        self.num_urls = num_urls
        self._num_documents = num_urls - NAV_PAGES - 1
        self._max_linked_index = 0
        self.num_requests = 0
        site = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                site._respond(self)

            def log_message(self, *_: object) -> None:
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def num_linked_urls(self) -> int:
        return 1 + NAV_PAGES + self._max_linked_index

    def __enter__(self) -> "SyntheticSite":
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._server.shutdown()
        self._server.server_close()

    def _respond(self, handler: BaseHTTPRequestHandler) -> None:
        if handler.path == "/robots.txt":
            handler.send_error(404)
            return
        self.num_requests += 1
        links = [f"/nav/page-{k:02d}.html" for k in range(NAV_PAGES)]
        if not handler.path.startswith("/nav/"):
            index = _document_index(handler.path)
            for j in range(CHILD_LINKS_PER_PAGE):
                child = (index * CHILD_LINKS_PER_PAGE + j) % self._num_documents + 1
                self._max_linked_index = max(self._max_linked_index, child)
                links.append(_document_path(child))
        anchors = "".join(f'<li><a href="{link}">{link}</a></li>' for link in links)
        body = (
            f"<!doctype html><html><head><meta charset='utf-8'><title>{handler.path}</title></head>"
            f"<body><h1>{handler.path}</h1><p>社内ドキュメントの合成ページ。</p>"
            f"<ul>{anchors}</ul></body></html>"
        ).encode()
        handler.send_response(200)
        handler.send_header("Content-Type", "text/html; charset=utf-8")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)


def ensure_file_tree(work_dir: Path, *, num_files: int, num_directories: int) -> Path:
    """`num_directories` 個の末端ディレクトリに 10 件ずつ置いたツリー。作成済みなら使い回す。"""
    if num_files != num_directories * FILES_PER_DIRECTORY:
        raise ValueError("num_files must be num_directories * 10")
    root = work_dir / f"tree-{num_files}"
    completed_marker = work_dir / f"tree-{num_files}.completed"
    if completed_marker.exists():
        return root
    for directory_index in range(num_directories):
        top, sub = divmod(directory_index, SUBDIRECTORIES_PER_DIRECTORY)
        directory = root / f"department-{top:03d}" / f"project-{sub:03d}"
        directory.mkdir(parents=True, exist_ok=True)
        for file_index in range(FILES_PER_DIRECTORY):
            name = f"document-{directory_index:05d}-{file_index}.txt"
            (directory / name).write_text(
                f"{name}\n社内ドキュメントの合成ファイル。\n", encoding="utf-8"
            )
    completed_marker.touch()
    return root
