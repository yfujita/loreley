"""CW-U-21 (1): _new_conn の差し替え、TCP 接続前の登録、IP 固定での SNI・証明書検証、内部 API の確認。"""
import json
import socket
import ssl
import sys
import tempfile
import time
from pathlib import Path

import urllib3
import lxml  # noqa: F401  (版の表示用)

sys.path.insert(0, str(Path(__file__).parent))
import pki  # noqa: E402
import server  # noqa: E402
from conn import PinnedHTTPSConnection, PinnedHTTPConnection  # noqa: E402
from guard import DeadlineExpired, DeadlineGuard  # noqa: E402

certdir = Path(tempfile.mkdtemp(prefix="g0pki-", dir="/tmp"))
pki.make_pki(certdir)
CA = str(certdir / "ca.pem")
ports = server.start_servers(certdir)
print("urllib3", urllib3.__version__, "ports", ports)

gai_calls: list = []
_orig_gai = socket.getaddrinfo
def counting_gai(*a, **k):
    gai_calls.append(a[:2])
    return _orig_gai(*a, **k)
socket.getaddrinfo = counting_gai

results = {}

def mk(host, port, **kw):
    guard = DeadlineGuard(5.0)
    guard.start()
    c = PinnedHTTPSConnection(host, port, timeout=5, **kw)
    c.guard = guard
    c.pinned_ip = "127.0.0.1"
    return c, guard

# (a) 正常系: ホスト名 site.test のまま、接続先だけを IP に固定
c, g = mk("site.test", ports["https"], ca_certs=CA)
try:
    c.request("GET", "/ok", preload_content=False)
    r = c.getresponse()
    body = json.loads(r.read())
    ev = [n for _, n in g.events]
    results["a_pinned_ok"] = {
        "status": r.status, "host_header": body["host"], "is_verified": c.is_verified,
        "sni_seen_by_server": list(server.SNI_LOG), "guard_events": ev,
        "registered_before_connect": ev.index("registered") < ev.index("connect-start"),
        "getaddrinfo_calls": list(gai_calls),
        "peer": c.sock.getpeername(), "tls_version": c.sock.version(),
    }
finally:
    g.disarm(); c.close()

# (b) CA を渡さない → 検証失敗
server.SNI_LOG.clear()
c, g = mk("site.test", ports["https"])
try:
    c.request("GET", "/ok", preload_content=False)
    results["b_no_ca"] = "UNEXPECTED SUCCESS"
except Exception as e:
    results["b_no_ca"] = f"{type(e).__name__}: {e}"
finally:
    g.disarm(); c.close()

# (c) 別名(other.test)で同じ IP に接続 → 検証は other.test で行われ、不一致で失敗
server.SNI_LOG.clear()
c, g = mk("other.test", ports["https"], ca_certs=CA)
try:
    c.request("GET", "/ok", preload_content=False)
    results["c_hostname_mismatch"] = "UNEXPECTED SUCCESS"
except Exception as e:
    results["c_hostname_mismatch"] = {"err": f"{type(e).__name__}: {e}", "sni_seen_by_server": list(server.SNI_LOG)}
finally:
    g.disarm(); c.close()

# (d) server_hostname 明示(host=IP 文字列、server_hostname=site.test)の別形でも検証が元のホスト名で行われる
server.SNI_LOG.clear()
guard = DeadlineGuard(5.0); guard.start()
c = PinnedHTTPSConnection("127.0.0.1", ports["https"], timeout=5, ca_certs=CA, server_hostname="site.test")
c.guard = guard; c.pinned_ip = "127.0.0.1"
try:
    c.request("GET", "/ok", preload_content=False)
    r = c.getresponse(); r.read()
    results["d_ip_host_plus_server_hostname"] = {"status": r.status, "is_verified": c.is_verified, "sni": list(server.SNI_LOG)}
except Exception as e:
    results["d_ip_host_plus_server_hostname"] = f"{type(e).__name__}: {e}"
finally:
    guard.disarm(); c.close()

# (e) 登録の時点で EXPIRED → 接続せずに例外
guard = DeadlineGuard(0.05); guard.start(); time.sleep(0.2)
c = PinnedHTTPSConnection("site.test", ports["https"], timeout=5, ca_certs=CA)
c.guard = guard; c.pinned_ip = "127.0.0.1"
try:
    c.connect()
    results["e_register_when_expired"] = "UNEXPECTED SUCCESS"
except DeadlineExpired as e:
    results["e_register_when_expired"] = {"raised": "DeadlineExpired", "events": [n for _, n in guard.events], "sock_after": c.sock is None}
except Exception as e:
    results["e_register_when_expired"] = f"{type(e).__name__}: {e}"
finally:
    guard.disarm(); c.close()

# (f) 接続拒否のエラー型(元の _new_conn と同じ NewConnectionError に載るか)
guard = DeadlineGuard(5.0); guard.start()
s = socket.socket(); s.bind(("127.0.0.1", 0)); closed_port = s.getsockname()[1]; s.close()
c = PinnedHTTPConnection("site.test", closed_port, timeout=5)
c.guard = guard; c.pinned_ip = "127.0.0.1"
try:
    c.connect()
except Exception as e:
    results["f_connection_refused"] = type(e).__name__
finally:
    guard.disarm(); c.close()

# (g) 平文 HTTP も同じ _new_conn で動く
guard = DeadlineGuard(5.0); guard.start()
c = PinnedHTTPConnection("site.test", ports["http"], timeout=5)
c.guard = guard; c.pinned_ip = "127.0.0.1"
try:
    c.request("GET", "/ok", preload_content=False)
    r = c.getresponse()
    results["g_http_pinned"] = {"status": r.status, "body": r.read().decode()}
finally:
    guard.disarm(); c.close()

# (h) detach 問題: 作った直後のソケットのオブジェクトを保持する形(dup なし)は、TLS ラップ後に shutdown できるか
raw = socket.socket(); raw.connect(("127.0.0.1", ports["https"]))
ctx = ssl.create_default_context(cafile=CA)
wrapped = ctx.wrap_socket(raw, server_hostname="site.test")
try:
    results["h_raw_after_wrap"] = {"raw.fileno()": raw.fileno(), "shutdown": None}
    try:
        raw.shutdown(socket.SHUT_RDWR)
        results["h_raw_after_wrap"]["shutdown"] = "ok"
    except OSError as e:
        results["h_raw_after_wrap"]["shutdown"] = f"{type(e).__name__}: {e}"
finally:
    wrapped.close()

print(json.dumps(results, indent=2, ensure_ascii=False, default=str))
