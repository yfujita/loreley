"""テスト用の LLM のスタブ(`POST /v1/responses`)。Chat の結合テストとブラウザのスモークで使う。

応答の筋書きは、質問に含まれる目印 `[stub:名前]` で選ぶ(なければ `lookup`)。
前の要求によらず、受け取った `input` だけで次の応答が決まるので、テストの順序に依存しない。
目印を除いた残りの文が検索語になる。

    lookup       検索 → 先頭の文書を読む → 出典つきで回答(0 件・Tool の失敗は、その旨を回答する)
    reread       会話(history)の最後の出典の文書を読み直して回答
    read_all     検索 → 見つかった文書をすべて読み、全部を出典にする(1 件以上見つかる質問用)
    burst        1 回の応答で多数の検索を呼んで `mcp` の回数の制限に当て、lookup と同じく読んで回答
    linger       lookup と同じで、検索の前と文書を読む前に数秒待つ(回答の途中で状態を変えるテスト用)
    echo_key     受け取った `Authorization` をエラーの文に入れて、500 を返す
    slow         lookup と同じで、回答の断片を 1 秒おきに送る
    endless      lookup と同じで、回答の断片を切断されるまで送り続ける
    hang         応答ヘッダーだけを返し、何も送らない
    drop         応答せずに接続を閉じる
    cut          lookup と同じで、回答の途中で接続を閉じる
    error_event  lookup と同じで、回答の途中で `error` イベントを送る

受け取った要求と切断を検知した時刻は、`GET /records` で読める。
"""

import json
import re
import select
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8005
MARKER = re.compile(r"\s*\[stub:([a-z_]+)\]\s*")
# `mcp` の枠(連続 10 回、毎秒 2 回)は、順に実行しても全部が通るには 10 秒かかるので、必ず超える。
NUM_BURST_SEARCHES = 30
# `mcp` の回数の枠(毎秒 2 回)が、続けて呼んだ後に 1 回分より多く戻るまでの時間。
BURST_RECOVERY_SECONDS = 2.0
# `linger` のテストが、Tool が呼ばれる前に、セッションを消すか `api` を止めるのに足りる時間。
LINGER_SECONDS = 3.0
SLOW_DELTA_INTERVAL_SECONDS = 1.0
ENDLESS_DELTA_INTERVAL_SECONDS = 0.2

ANSWER_DELTAS = ["手引きに", "よると、", "月末までに", "申請します。", "[出典1]"]
NOT_FOUND_ANSWER = "該当する文書は見つかりませんでした。"
TOOL_FAILURE_ANSWER = "文書を調べられませんでした。"

records: list[dict] = []
records_lock = threading.Lock()


class Disconnected(Exception):
    """呼び出し側(`chat`)が接続を閉じた。"""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        if self.path == "/healthz":
            self._send_json({"status": "ok"})
            return
        if self.path == "/records":
            with records_lock:
                self._send_json({"records": records})
            return
        self.send_error(404)

    def do_POST(self) -> None:
        if self.path != "/v1/responses":
            self.send_error(404)
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        user_message = json.loads(body["input"][0]["content"])
        question = user_message["question"]
        record = {
            "question": question,
            "authorization": self.headers.get("Authorization"),
            "body": body,
            "disconnected_at": None,
            "completed_at": None,
        }
        with records_lock:
            records.append(record)

        marker = MARKER.search(question)
        scenario = marker.group(1) if marker else "lookup"
        query = MARKER.sub(" ", question).strip()
        self.close_connection = True
        try:
            self._respond(scenario, query, user_message["history"], tool_outputs(body["input"]))
            record["completed_at"] = time.time()
        except (Disconnected, ConnectionError):
            record["disconnected_at"] = time.time()

    def _respond(self, scenario: str, query: str, history: list, outputs: list[str]) -> None:
        if scenario == "drop":
            return
        if scenario == "echo_key":
            message = f"stub error: {self.headers.get('Authorization')}"
            self._send_json({"error": {"type": "server_error", "message": message}}, status=500)
            return
        self._start_stream()
        if scenario == "hang":
            self._wait(None)
        if scenario == "reread":
            if not outputs:
                document_id = history[-1]["citations"][0]["document_id"]
                self._call_tools([("get_document", {"document_id": document_id})])
            else:
                self._answer(ANSWER_DELTAS)
            return
        if scenario == "read_all":
            self._read_all(query, outputs)
            return

        num_searches = NUM_BURST_SEARCHES if scenario == "burst" else 1
        if not outputs:
            # 2 件目以降は `offset` をずらし、引数の違う呼び出しにする(回数の制限で失敗した
            # 呼び出しが後の成功で回復扱いになり、結果が実行のたびに変わるのを避ける)。
            searches = [
                ("search_documents", {"query": query, "offset": offset})
                for offset in range(num_searches)
            ]
            if scenario == "linger":
                self._wait(LINGER_SECONDS)
            self._call_tools(searches)
            return
        if len(outputs) == num_searches:
            found = first_found_document_id(outputs)
            if found is None:
                failed = any(parse_json(output) is None for output in outputs)
                self._answer([TOOL_FAILURE_ANSWER if failed else NOT_FOUND_ANSWER])
                return
            if scenario == "burst":
                self._wait(BURST_RECOVERY_SECONDS)
            if scenario == "linger":
                self._wait(LINGER_SECONDS)
            self._call_tools([("get_document", {"document_id": found})], len(outputs))
            return
        self._answer_with_scenario(scenario)

    def _read_all(self, query: str, outputs: list[str]) -> None:
        if not outputs:
            self._call_tools([("search_documents", {"query": query})])
        elif len(outputs) == 1:
            found = parse_json(outputs[0])["items"]
            reads = [("get_document", {"document_id": item["document_id"]}) for item in found]
            self._call_tools(reads, len(outputs))
        else:
            # 1 件目は検索の結果。2 件目以降の読んだ文書の数だけ、出典の印を並べる。
            self._answer([f"[出典{number}]" for number in range(1, len(outputs))])

    def _answer_with_scenario(self, scenario: str) -> None:
        if scenario == "slow":
            self._answer(ANSWER_DELTAS, interval_seconds=SLOW_DELTA_INTERVAL_SECONDS)
        elif scenario == "endless":
            while True:
                self._send_delta("続き。")
                self._wait(ENDLESS_DELTA_INTERVAL_SECONDS)
        elif scenario == "cut":
            self._send_delta("途中まで")
        elif scenario == "error_event":
            self._send_delta("途中まで")
            self._send_event("error", code="server_error", message="stub error")
        else:
            self._answer(ANSWER_DELTAS)

    def _call_tools(self, calls: list[tuple[str, dict]], num_previous_calls: int = 0) -> None:
        for index, (name, arguments) in enumerate(calls):
            item = {
                "type": "function_call",
                "call_id": f"call_{num_previous_calls + index}",
                "name": name,
                "arguments": json.dumps(arguments, ensure_ascii=False),
            }
            self._send_event("response.output_item.done", output_index=index, item=item)
        self._complete()

    def _answer(self, deltas: list[str], *, interval_seconds: float = 0) -> None:
        for delta in deltas:
            self._send_delta(delta)
            self._wait(interval_seconds)
        self._complete()

    def _start_stream(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()

    def _send_delta(self, text: str) -> None:
        self._send_event("response.output_text.delta", output_index=0, delta=text)

    def _complete(self) -> None:
        self._send_event("response.completed", response={"status": "completed"})

    def _send_event(self, event_type: str, **fields: object) -> None:
        data = json.dumps({"type": event_type, **fields}, ensure_ascii=False)
        self.wfile.write(f"event: {event_type}\ndata: {data}\n\n".encode())

    def _wait(self, seconds: float | None) -> None:
        """`seconds` 秒(`None` なら切断されるまで)待つ。待つ間に切断されたら `Disconnected`。"""
        deadline = None if seconds is None else time.monotonic() + seconds
        while True:
            remaining = None if deadline is None else max(0.0, deadline - time.monotonic())
            readable, _, _ = select.select([self.connection], [], [], remaining)
            if not readable:
                return
            # 要求は読み終えているので、読めるようになるのは相手が閉じたときだけ。
            if not self.connection.recv(1, socket.MSG_PEEK):
                raise Disconnected

    def _send_json(self, payload: object, *, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_: object) -> None:
        """healthcheck と記録の読み出しで、ログが埋まらないようにする。"""


def tool_outputs(input_items: list[dict]) -> list[str]:
    return [item["output"] for item in input_items if item.get("type") == "function_call_output"]


def parse_json(text: str) -> dict | None:
    """Tool の成功は JSON のオブジェクト、失敗は固定の英語文。"""
    try:
        return json.loads(text)
    except ValueError:
        return None


def first_found_document_id(outputs: list[str]) -> str | None:
    for output in outputs:
        result = parse_json(output)
        if result and result.get("items"):
            return result["items"][0]["document_id"]
    return None


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
