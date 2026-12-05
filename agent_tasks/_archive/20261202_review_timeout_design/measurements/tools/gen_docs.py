"""測定用データの生成(シード固定)。

使い方: python3 gen_docs.py <出力ディレクトリ> [件数] [シード]
- 件数 N の .txt を、100 件ずつのサブディレクトリ(d0000 …)に分けて作る
- 1 ファイルは 2〜4 KB 程度の日本語・英語まじりのテキスト。文書ごとに内容が異なる
- ファイルは 0644、ディレクトリは 0755(Crawler は uid 10001 で読む)
"""
import os
import random
import sys

out = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 10000
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 20261205
rnd = random.Random(seed)

ja = ["検索", "文書", "社内", "手順", "設計", "運用", "障害", "復旧", "申請", "承認", "規程", "報告",
      "会議", "議事録", "仕様", "要件", "監視", "更新", "削除", "登録", "権限", "契約", "予算", "計画"]
en = ["index", "crawler", "timeout", "retry", "policy", "guide", "design", "review", "release",
      "backup", "incident", "runbook", "metric", "latency", "cluster", "shard", "report"]
words = ja + en
total = 0
for i in range(n):
    d = os.path.join(out, f"d{i // 100:04d}")
    os.makedirs(d, mode=0o755, exist_ok=True)
    os.chmod(d, 0o755)
    title = f"doc-{i:05d} " + " ".join(rnd.choice(words) for _ in range(4))
    body = [title, ""]
    size = 0
    target = rnd.randint(2000, 4000)
    while size < target:
        line = " ".join(rnd.choice(words) for _ in range(rnd.randint(8, 20))) + f" #{rnd.randint(0, 10**6)}"
        body.append(line)
        size += len(line.encode())
    path = os.path.join(d, f"f{i:05d}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(body) + "\n")
    os.chmod(path, 0o644)
    total += os.path.getsize(path)
print(f"files={n} total_bytes={total} avg={total // n} seed={seed}")
