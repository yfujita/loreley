"""サービスを `docker restart` し、停止・再起動・healthy までの時間と、その間の Admin API の見え方を記録する。

使い方: python3 -I restart_probe.py <service> [回数]
- 0.5 秒ごとに EP-13(/dashboard)を取り、各コンポーネントの state を記録する
- 再起動の直後から 1 秒ごとに EP-06(クロール起動。ソース p1)を叩き、HTTP ステータスと所要時間を記録する(Crawler 再起動の見え方)
"""
import json, subprocess, sys, threading, time, urllib.request, urllib.error

B = "http://127.0.0.1:18090/api/admin/v1"
P = "loreley-timeout-measure"
svc = sys.argv[1]
runs = int(sys.argv[2]) if len(sys.argv) > 2 else 3
cname = f"{P}-{svc}-1"

def health():
    r = subprocess.run(["docker", "inspect", "--format", "{{.State.Health.Status}}", cname], capture_output=True, text=True)
    return r.stdout.strip()

def get(url, method="GET", data=None, timeout=100):
    t = time.time()
    req = urllib.request.Request(url, method=method, data=data, headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, time.time() - t, r.read()
    except urllib.error.HTTPError as e:
        return e.code, time.time() - t, e.read()
    except Exception as e:  # noqa: BLE001
        return type(e).__name__, time.time() - t, b""

for n in range(1, runs + 1):
    stop = threading.Event()
    events = []
    t0 = time.time()

    def poll():
        while not stop.is_set():
            code, dt, body = get(B + "/dashboard", timeout=10)
            st = ""
            if code == 200:
                d = json.loads(body)
                st = " ".join(f"{c['id']}={c['state']}" for c in d["components"] if c["id"] in ("crawler", "indexer", "opensearch"))
            events.append((time.time() - t0, "dash", code, round(dt, 3), st))
            time.sleep(0.5)

    th = threading.Thread(target=poll); th.start()
    time.sleep(1.5)
    t_cmd = time.time()
    subprocess.run(["docker", "restart", cname], capture_output=True)
    t_ret = time.time()
    first_healthy = None
    last = None
    ep06 = []
    while time.time() - t_ret < 400:
        h = health()
        if svc == "crawler" and len(ep06) < 30:
            code, dt, body = get(B + "/sources/p1/crawl-jobs", "POST", b"{}")
            ep06.append((round(time.time() - t_ret, 1), code, round(dt, 3), body[:60].decode(errors="replace") if code != 202 else "accepted"))
        if h == "healthy":
            first_healthy = time.time() - t_ret
            break
        time.sleep(1)
    time.sleep(2)
    stop.set(); th.join()
    print(f"### {svc} run {n}: restart command={t_ret - t_cmd:.1f}s, healthy {first_healthy if first_healthy is None else round(first_healthy, 1)}s after command returned")
    prev = None
    for e in events:
        key = (e[2], e[4])
        if key != prev:
            print(f"  dash t={e[0]:6.1f}s code={e[2]} dt={e[3]}s {e[4]}")
            prev = key
    for e in ep06:
        print(f"  EP-06 t+{e[0]}s -> {e[1]} {e[2]}s {e[3]}")
    sys.stdout.flush()
    time.sleep(3)
