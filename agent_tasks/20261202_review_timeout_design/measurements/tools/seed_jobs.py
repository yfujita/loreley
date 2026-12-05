"""測定環境の loreley-jobs に、合成ジョブ記録を bulk で投入する(A11)。実在のジョブ記録を雛形にする。"""
import json, sys, urllib.request, datetime
base = "http://127.0.0.1:19200"
n = int(sys.argv[1])
tmpl = json.load(urllib.request.urlopen(base + "/loreley-jobs/_search?size=1&q=record_type:job"))["hits"]["hits"][0]["_source"]
t0 = datetime.datetime(2026, 12, 4, 22, 0, 0, tzinfo=datetime.timezone.utc)
lines = []
for i in range(n):
    q = t0 - datetime.timedelta(minutes=10 + i)
    s = dict(tmpl)
    s["job_id"] = f"job-syn-{i:05d}"
    s["queued_at"] = q.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    s["started_at"] = (q + datetime.timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    s["finished_at"] = (q + datetime.timedelta(seconds=200)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    s["trigger"] = "scheduled"
    lines.append(json.dumps({"index": {"_index": "loreley-jobs", "_id": s["job_id"]}}))
    lines.append(json.dumps(s, ensure_ascii=False))
body = ("\n".join(lines) + "\n").encode()
req = urllib.request.Request(base + "/_bulk?refresh=true", data=body, headers={"content-type": "application/x-ndjson"})
r = json.load(urllib.request.urlopen(req))
print("errors=", r["errors"], "items=", len(r["items"]), "took_ms=", r["took"])
