from concurrent.futures import ThreadPoolExecutor
from run import *
import re
kinds=['japanese','json','source','logs','emoji','emoji_mixed','rare']
def one(a):
    tool,k=a
    args={'search_documents':f'query="{k}", limit=20','get_document':f'document_id="{k}"','list_sources':f'description_kind="{k}"'}[tool]
    tail={'search_documents':'search','get_document':'document','list_sources':'sources'}[tool]
    try:
        ev=run(f'{tool}-{k}', f'mcp__loreley__{tool} を {args} で1回だけ呼び、呼んだ後は「OK」とだけ答えてください。')
        init,tot,out,res,final=summary(k,ev)
        r=res[0] if res else ''
        return tool,k,len(res),len(r),f'TAIL-{tail}-{k}-7Q4' in r, ('saved to' in r.lower() or 'persisted' in r), (tot[1]-tot[0]) if len(tot)>1 else None, r[:120] if f'TAIL-{tail}' not in r else ''
    except BaseException as e: return tool,k,'ERR',repr(e)
jobs=[(t,k) for t in ['get_document','search_documents','list_sources'] for k in kinds]
with ThreadPoolExecutor(4) as ex:
    print('tool,kind,n_results,chars,tail_present,saved,token_delta')
    for r in ex.map(one,jobs): print(*r)
