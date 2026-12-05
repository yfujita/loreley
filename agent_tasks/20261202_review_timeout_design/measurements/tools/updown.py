"""compose 全体を down(ボリュームは消さない)→ up して、各サービスが healthy になるまでの時間を測る(M4)。"""
import subprocess, sys, time
SP = "<scratchpad>/measure/measure.env"
D = "<repo>/deploy/compose"
P = "loreley-timeout-measure"
svcs = ["opensearch", "indexer", "crawler", "api", "web"]
base = ["docker", "compose", "-p", P, "--env-file", SP, "-f", "compose.yaml"]
runs = int(sys.argv[1])
for n in range(1, runs + 1):
    t = time.time()
    subprocess.run(base + ["down"], cwd=D, capture_output=True)
    t_down = time.time() - t
    t0 = time.time()
    subprocess.run(base + ["up", "-d"], cwd=D, capture_output=True)
    t_up = time.time() - t0
    seen = {}
    while len(seen) < len(svcs) and time.time() - t0 < 400:
        for s in svcs:
            if s in seen:
                continue
            r = subprocess.run(["docker", "inspect", "--format", "{{.State.Health.Status}}", f"{P}-{s}-1"], capture_output=True, text=True)
            if r.stdout.strip() == "healthy":
                seen[s] = time.time() - t0
        time.sleep(0.5)
    print(f"### M4 run {n}: down={t_down:.1f}s up(コマンド)={t_up:.1f}s", " ".join(f"{s}={seen.get(s, float('nan')):.1f}s" for s in svcs), f"全 healthy={max(seen.values()):.1f}s")
    sys.stdout.flush()
    time.sleep(3)
