import json, os, subprocess, sys
S='/private/tmp/claude-501/s/097320145810/scratchpad'
def run(name, prompt, mcp='mcp-127.json', tools='mcp__loreley__probe_markers,mcp__loreley__search_documents,mcp__loreley__get_document,mcp__loreley__list_sources'):
    env=dict(os.environ, ENABLE_CLAUDEAI_MCP_SERVERS='false', CLAUDE_CODE_DISABLE_CLAUDE_MDS='1', CLAUDE_CODE_DISABLE_AUTO_MEMORY='1', ENABLE_TOOL_SEARCH='false')
    for k in list(env):
        if k in ('CLAUDECODE','CLAUDE_CODE_ENTRYPOINT','CLAUDE_CODE_SESSION_ID','MAX_MCP_OUTPUT_TOKENS'): del env[k]
    cmd=['claude','-p','--model','claude-sonnet-5-6','--strict-mcp-config','--mcp-config',f'{S}/mcp-verify/client/{mcp}','--tools','','--allowedTools',tools,
         '--permission-mode','dontAsk','--setting-sources','project,local','--settings','{"disableAllHooks": true}',
         '--disable-slash-commands','--no-chrome','--output-format','stream-json','--verbose']
    p=subprocess.run(cmd,input=prompt,capture_output=True,text=True,cwd=f'{S}/cc-empty',env=env,timeout=300)
    open(f'{S}/v6/{name}.jsonl','w').write(p.stdout)
    ev=[json.loads(l) for l in p.stdout.splitlines() if l.startswith('{')]
    if not ev: print(name,'NO OUTPUT',p.returncode,p.stderr[-800:]); sys.exit(1)
    return ev
def summary(name, ev):
    init=next(e for e in ev if e.get('subtype')=='init')
    usage={}; order=[]; results=[]; final=None
    for e in ev:
        if e['type']=='assistant':
            m=e['message']; 
            if m['id'] not in usage: order.append(m['id'])
            usage[m['id']]=m['usage']
        if e['type']=='user':
            for c in e['message']['content']:
                if isinstance(c,dict) and c.get('type')=='tool_result':
                    t=c['content']; t=t if isinstance(t,str) else ''.join(x.get('text','') for x in t)
                    results.append(t)
        if e['type']=='result': final=e.get('result')
    tot=[u.get('input_tokens',0)+u.get('cache_creation_input_tokens',0)+u.get('cache_read_input_tokens',0) for u in (usage[i] for i in order)]
    return init, tot, [usage[i].get('output_tokens') for i in order], results, final
