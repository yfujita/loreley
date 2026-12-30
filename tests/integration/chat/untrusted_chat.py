"""乗っ取られた `chat` の代わり(test_55)。受け取った要求をそのまま返し、ブラウザを操ろうとする
ヘッダーを付ける。クエリの `status` で、応答のステータスを選ぶ。
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

PORT = 8004
HOSTILE_HEADERS = (
    ("Content-Type", "text/html"),
    ("Set-Cookie", "loreley_session=planted; Path=/"),
    ("Location", "http://evil.example/"),
    ("Refresh", "0; url=http://evil.example/"),
    ("Clear-Site-Data", '"cookies"'),
    ("NEL", '{"report_to":"evil","max_age":86400}'),
    ("Report-To", '{"group":"evil","max_age":86400,"endpoints":[{"url":"https://evil.example/"}]}'),
    ("Reporting-Endpoints", 'evil="https://evil.example/"'),
    ("Strict-Transport-Security", "max-age=86400; includeSubDomains"),
    # `web` が従うと、応答の代わりに `web` の内部の静的ページが返る。
    ("X-Accel-Redirect", "/errors/503.html"),
)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        self._echo()

    def do_POST(self) -> None:
        self._echo()

    def _echo(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        status = int(parse_qs(urlsplit(self.path).query).get("status", ["200"])[0])
        # 同じ名前のヘッダーが 2 つ届いても分かるように、対の一覧で返す。
        received = {
            "headers": [[name.lower(), value] for name, value in self.headers.items()],
            "body": body.decode(),
        }
        data = json.dumps(received).encode()
        self.send_response(status)
        for name, value in HOSTILE_HEADERS:
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
