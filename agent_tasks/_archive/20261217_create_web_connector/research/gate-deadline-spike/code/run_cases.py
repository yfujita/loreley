"""CW-U-21 (2) / CW-U-22: 遅い応答に対して、期限(既定 5 秒)+ 1 秒以内に呼び出しが戻るかを、ケースごとに N 回続けて測る。

使い方: python -I run_cases.py <portfile> <certdir> <runs> [case ...]
ケース名: hs_trickle hs_silent hdr_http hdr_https body_http body_https gz_http gz_https
          (対照) ctrl_hs_trickle ctrl_hdr_http ctrl_gz_https(ガードなし。サーバが自分で終わるまで戻らないことを見る)
          (負の対照) nodup_hs_trickle nodup_body_https(作った直後のソケットのオブジェクトをそのまま保持する形)
"""
import json
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from conn import PinnedHTTPConnection, PinnedHTTPSConnection  # noqa: E402
from guard import DeadlineGuard  # noqa: E402

DEADLINE = 5.0
READ_TIMEOUT = 30.0  # 1 回の受信の待ちは期限より長くする(settimeout では止まらない条件にする)
LIMIT = DEADLINE + 1.0

# ケース名 -> (方式, ポートのキー, パス, dup, ガードの有無, 読み取り方)
CASES = {
    "hs_trickle": ("https", "tls_trickle", "/ok", True, True, "read1"),
    "hs_silent": ("https", "tls_silent", "/ok", True, True, "read1"),
    "hdr_http": ("http", "http", "/trickle-header", True, True, "read1"),
    "hdr_https": ("https", "https", "/trickle-header", True, True, "read1"),
    "body_http": ("http", "http", "/trickle-body", True, True, "read1"),
    "body_https": ("https", "https", "/trickle-body", True, True, "read1"),
    "gz_http": ("http", "http", "/trickle-gzip", True, True, "read1_decode"),
    "gz_https": ("https", "https", "/trickle-gzip", True, True, "read1_decode"),
    "ctrl_hs_trickle": ("https", "tls_trickle_ctrl8s", "/ok", True, False, "read1"),
    "ctrl_hdr_http": ("http", "http", "/trickle-header?secs=8", True, False, "read1"),
    "ctrl_gz_https": ("https", "https", "/trickle-gzip?secs=8", True, False, "read1_decode"),
    "nodup_hs_trickle": ("https", "tls_trickle", "/ok", False, True, "read1"),
    "nodup_body_https": ("https", "https", "/trickle-body", False, True, "read1"),
}


def count_fds() -> int:
    return len(os.listdir("/proc/self/fd"))


def run_once(name: str, ports: dict, ca: str) -> dict:
    scheme, port_key, path, dup, with_guard, mode = CASES[name]
    fds_before, threads_before = count_fds(), threading.active_count()
    t0 = time.monotonic()
    guard = DeadlineGuard(DEADLINE if with_guard else 1000.0, dup=dup, safety_secs=None if dup else 15.0)
    guard.start()
    if scheme == "https":
        conn = PinnedHTTPSConnection("site.test", ports[port_key], timeout=READ_TIMEOUT, ca_certs=ca)
    else:
        conn = PinnedHTTPConnection("site.test", ports[port_key], timeout=READ_TIMEOUT)
    conn.guard = guard
    conn.pinned_ip = "127.0.0.1"
    outcome, nbytes, status = "completed", 0, None
    try:
        conn.request("GET", path, preload_content=False)
        resp = conn.getresponse()
        status = resp.status
        while True:
            data = resp.read1(65536, decode_content=(mode == "read1_decode"))
            if not data:
                break
            nbytes += len(data)
    except BaseException as e:  # 期限切れの判定は例外の型ではなく guard.expired で行う(設計書 7.4)
        outcome = type(e).__name__
    finally:
        guard.disarm()
        conn.close()
    elapsed = time.monotonic() - t0
    time.sleep(0.05)
    return {
        "case": name,
        "elapsed": round(elapsed, 3),
        "expired": guard.expired,
        "outcome": outcome,
        "status": status,
        "bytes_read": nbytes,
        "shutdown_error": guard.shutdown_error,
        "events": [(round(t, 3), n) for t, n in guard.events],
        "fd_delta": count_fds() - fds_before,
        "thread_delta": threading.active_count() - threads_before,
    }


def main():
    ports = json.loads(Path(sys.argv[1]).read_text())
    ca = str(Path(sys.argv[2]) / "ca.pem")
    runs = int(sys.argv[3])
    names = sys.argv[4:] or [n for n in CASES if not n.startswith(("ctrl_", "nodup_"))]
    for name in names:
        rows = [run_once(name, ports, ca) for _ in range(runs)]
        for i, r in enumerate(rows, 1):
            print(json.dumps({"run": i, **r}, ensure_ascii=False), flush=True)
        el = [r["elapsed"] for r in rows]
        guarded = not name.startswith("ctrl_")
        ok = all(r["expired"] and r["elapsed"] <= LIMIT for r in rows) if guarded else None
        print(json.dumps({
            "SUMMARY": name, "runs": runs, "min": min(el), "max": max(el), "mean": round(sum(el) / len(el), 3),
            "all_expired": all(r["expired"] for r in rows), "pass_within_deadline_plus_1s": ok,
            "outcomes": sorted({r["outcome"] for r in rows}),
            "max_fd_delta": max(r["fd_delta"] for r in rows), "max_thread_delta": max(r["thread_delta"] for r in rows),
        }, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
