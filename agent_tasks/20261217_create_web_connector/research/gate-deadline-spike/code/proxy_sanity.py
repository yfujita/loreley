"""対照: 遅い TLS ハンドシェイクのプロキシが、間隔を詰めれば有効なハンドシェイクを中継する(=遅いだけの正常なサーバになっている)ことの確認。"""
import socket, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import pki, server
from conn import PinnedHTTPSConnection
from guard import DeadlineGuard

certdir = Path(tempfile.mkdtemp(prefix="g0pki-", dir="/tmp")); pki.make_pki(certdir)
ports = server.start_servers(certdir)
for interval in (0.002, 0.2):
    ls = server._listen()
    threading.Thread(target=server.trickle_proxy, args=(ls, ports["https"], interval, 120), daemon=True).start()
    g = DeadlineGuard(5.0); g.start()
    c = PinnedHTTPSConnection("site.test", ls.getsockname()[1], timeout=30, ca_certs=str(certdir / "ca.pem"))
    c.guard = g; c.pinned_ip = "127.0.0.1"
    t0 = time.monotonic()
    try:
        c.request("GET", "/ok", preload_content=False); r = c.getresponse(); r.read(); res = f"status={r.status} verified={c.is_verified}"
    except Exception as e:
        res = f"{type(e).__name__}"
    print(f"interval={interval}s -> {res} elapsed={time.monotonic()-t0:.2f}s expired={g.expired}")
    g.disarm(); c.close()
