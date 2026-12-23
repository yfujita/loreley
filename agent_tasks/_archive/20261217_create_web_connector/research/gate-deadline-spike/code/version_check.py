"""別版の urllib3(pip install --target した場所)で、_new_conn の差し替えが同じように動くかを確かめる(補足)。
使い方: python -I version_check.py <urllib3 の入った target ディレクトリ>
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, sys.argv[1])
sys.path.insert(1, str(Path(__file__).parent))
import urllib3  # noqa: E402

import pki  # noqa: E402
import server  # noqa: E402
import run_cases  # noqa: E402
from conn import PinnedHTTPSConnection  # noqa: E402
from guard import DeadlineGuard  # noqa: E402

certdir = Path(tempfile.mkdtemp(prefix="g0pki-", dir="/tmp"))
pki.make_pki(certdir)
ports = server.start_servers(certdir)
ca = str(certdir / "ca.pem")
out = {"urllib3": urllib3.__version__, "file": urllib3.__file__}

# 内部 API の存在
from urllib3.connection import HTTPConnection, HTTPSConnection  # noqa: E402
out["has__new_conn"] = hasattr(HTTPConnection, "_new_conn")
out["https_connect_calls__new_conn"] = "_new_conn()" in __import__("inspect").getsource(HTTPSConnection.connect)

# 通常の接続(SNI・検証が元のホスト名)
g = DeadlineGuard(5.0); g.start()
c = PinnedHTTPSConnection("site.test", ports["https"], timeout=5, ca_certs=ca)
c.guard = g; c.pinned_ip = "127.0.0.1"
try:
    c.request("GET", "/ok", preload_content=False)
    r = c.getresponse()
    out["pinned_status"] = r.status
    out["is_verified"] = c.is_verified
    out["sni"] = list(server.SNI_LOG)
except Exception as e:
    out["pinned_error"] = f"{type(e).__name__}: {e}"
finally:
    g.disarm(); c.close()

run_cases.DEADLINE = 3.0
for name in ("hs_trickle", "gz_https", "body_http"):
    row = run_cases.run_once(name, ports, ca)
    out[name] = {"elapsed": row["elapsed"], "expired": row["expired"], "outcome": row["outcome"]}
print(json.dumps(out, ensure_ascii=False))
