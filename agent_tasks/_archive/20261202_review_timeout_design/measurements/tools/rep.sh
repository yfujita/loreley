#!/bin/bash
# 使い方: rep.sh <名前> <回数> <curl 引数...>  各回の「HTTP ステータス 秒」を出し、中央値と最大を表示する
name=$1; n=$2; shift 2
vals=()
codes=""
for i in $(seq 1 $n); do
  r=$(curl -s -o /dev/null -w '%{http_code} %{time_total}' "$@")
  codes="$codes ${r%% *}"
  vals+=("${r##* }")
done
python3 -I -c "
import sys,statistics as s
v=sorted(float(x) for x in sys.argv[2:])
print(f'{sys.argv[1]:34} n={len(v)} codes={sys.argv[2:][0:0]}'.rstrip(), 'median=%.3f max=%.3f min=%.3f  all=%s' % (s.median(v), max(v), min(v), ' '.join('%.3f'%x for x in v)))
" "$name" "${vals[@]}"
echo "   codes:$codes"
