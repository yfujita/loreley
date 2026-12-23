"""補足: TCP 接続の最中(SYN が捨てられて connect が進まない)に期限が来たとき、登録済みのソケットへの shutdown で戻るか。
backlog を使い切ったローカルの待ち受けへ接続する(外部には接続しない)。"""
import socket, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from conn import PinnedHTTPConnection
from guard import DeadlineGuard

ls = socket.socket(); ls.bind(("127.0.0.1", 0)); ls.listen(0)
port = ls.getsockname()[1]
fillers = []
for _ in range(4):  # backlog を埋める(accept しない)
    s = socket.socket(); s.settimeout(0.5)
    try:
        s.connect(("127.0.0.1", port))
    except OSError:
        pass
    fillers.append(s)
for i in range(3):
    g = DeadlineGuard(3.0); g.start()
    c = PinnedHTTPConnection("site.test", port, timeout=30)
    c.connect_timeout = 30.0  # 接続の待ちは期限より長くする
    c.guard = g; c.pinned_ip = "127.0.0.1"
    t0 = time.monotonic()
    try:
        c.connect(); res = "connected (backlog not exhausted)"
    except Exception as e:
        res = f"{type(e).__name__}"
    print(f"run{i+1}: {res} elapsed={time.monotonic()-t0:.2f}s expired={g.expired} events={[(round(t,2),n) for t,n in g.events]} shutdown_error={g.shutdown_error}")
    g.disarm(); c.close()
