"""Optional no-model check: list project hook definitions with official native Codex.
Creates only a temporary repository and a new temporary CODEX_HOME. Does not trust hooks, call
a model, or inherit the user's credentials. Output is counts/types, not raw host state.
"""
import json, os, subprocess, sys, tempfile, threading, queue, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from quotasleep.install import install
from quotasleep.provider import resolve


def check(exe=None,fixture_profile=False):
    exe=resolve(exe); version=subprocess.check_output([exe,'--version'],text=True).strip()
    with tempfile.TemporaryDirectory(prefix='quota-sleep-native-') as t:
        root=Path(t)/'project'; home=Path(t)/'home'; root.mkdir(); home.mkdir()
        subprocess.run(['git','init','--quiet',str(root)],check=True)
        installed=install(root,8,21600)
        if fixture_profile:
            (home/"hooks.json").write_bytes(installed.read_bytes())  # isolated, disposable profile; never trusted or run
        env={k:v for k,v in os.environ.items() if k.upper() not in ('OPENAI_API_KEY','CODEX_API_KEY','CHATGPT_ACCESS_TOKEN')}
        env['CODEX_HOME']=str(home)
        proc=subprocess.Popen([exe,'app-server','--stdio'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,cwd=root,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        q=queue.Queue()
        def pump():
            try:
                for raw in proc.stdout:
                    o=json.loads(raw)
                    if 'id' in o and 'method' not in o: q.put(o)
            except (OSError,ValueError): pass
        th=threading.Thread(target=pump,daemon=True); th.start()
        def send(method,params,idx=None):
            msg={'method':method,'params':params}
            if idx is not None: msg['id']=idx
            proc.stdin.write((json.dumps(msg)+'\n').encode()); proc.stdin.flush()
            if idx is not None:
                response=q.get(timeout=18)
                if response.get('id')!=idx or 'result' not in response:
                    err=response.get('error') or {}
                    raise RuntimeError(f'{method} unavailable ({err.get("code")})')
                return response['result']
        try:
            send('initialize',{'clientInfo':{'name':'quota_sleep_diag','version':'0.1'},'capabilities':{'experimentalApi':True}},1)
            send('initialized',{}); result=send('hooks/list',{'cwds':[str(root)]},2)
            records=result.get('data',[]) if isinstance(result,dict) else []
            def walk(obj):
                if isinstance(obj,dict):
                    for k,v in obj.items():
                        yield k,v
                        yield from walk(v)
                elif isinstance(obj,list):
                    for v in obj: yield from walk(v)
            pairs=list(walk(records))
            found={str(v) for k,v in pairs if k in ('event','eventName','hookEventName') and isinstance(v,str)}
            timeouts=sorted({v for k,v in pairs if k=='timeoutSec' and isinstance(v,int)})
            print('Mode:',('anonymous temporary profile sample' if fixture_profile else 'untrusted disposable project'),'| Native:',version,'| rows:',len(records),'| discovered:',sorted(found),'| timeout seconds:',timeouts)
            # Discovery, not permission to run and not proof of same-turn model continuity.
            return 0 if any(v.lower()=='pretooluse' for v in found) and any(v.lower()=='userpromptsubmit' for v in found) and 21645 in timeouts else 2
        finally:
            proc.stdin.close()
            try: proc.wait(timeout=2)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()
            th.join(timeout=2); proc.stdout.close()


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(); parser.add_argument('codex',nargs='?'); parser.add_argument('--fixture-profile',action='store_true'); args=parser.parse_args()
    try: raise SystemExit(check(args.codex,args.fixture_profile))
    except Exception as exc: print('No-model check inconclusive:',type(exc).__name__,str(exc)); raise SystemExit(2)
