"""Public CLI and host stdin/stdout interface; no transcript or raw quota logging."""
import argparse
import json
from pathlib import Path
import sys
import time
from . import install as config, provider
from .gate import wait
from .hooks import handle, root_id, stop
from .policy import windows
from .store import State,db_path


def sample(start,now):
    refreshed = now >= start + 2
    def window(minutes,used,reset):
        return dict(windowDurationMins=minutes, usedPercent=used, resetsAt=reset)
    return {'rateLimits':{'limitId':'codex','primary':window(300, 2 if refreshed else 96,start+(18000 if refreshed else 2)),'secondary':window(10080,17,start+604800)}}


def demo(report=print):
    start=time.time()
    report('DEMO only: 4% available. Waiting in this function; no account or Codex session.')
    out=wait(lambda:sample(start,time.time()),8,10,lambda:False,state=lambda s:report(s),poll=.5)
    report('Same local call returned: '+out+'. Desktop host continuity is not inferred.')
    return 0 if out=='ready' else 1


def doctor(exe=None):
    q=windows(provider.read(exe),time.time())
    return 'Read-only check OK: '+', '.join(f'{k//60}h {v.remaining:g}% remaining' for k,v in sorted(q.items()))


def main(argv=None):
    a=argparse.ArgumentParser(prog='quota-sleep')
    subs=a.add_subparsers(dest='command',required=True)
    for name in ('hook','install','uninstall','cancel','status'):
        p=subs.add_parser(name); p.add_argument('--project',required=True,type=Path)
        if name=='hook': p.add_argument('--desktop',action='store_true')
        if name in ('hook','install'):
            p.add_argument('--reserve',default=8,type=int); p.add_argument('--max-wait',default=21600,type=int)
    subs.add_parser('demo'); subs.add_parser('gui')
    p=subs.add_parser('doctor'); p.add_argument('--codex')
    args=a.parse_args(argv)
    if args.command=='hook':
        name=''
        try:
            # The host may include prompts/tool arguments: never log input and do not open transcript_path.
            raw=sys.stdin.buffer.read(4*1024*1024+1)
            if len(raw)>4*1024*1024:
                raise ValueError('oversized hook input')
            event=json.loads(raw)
            name=event.get('hook_event_name','')
            from .desktop import read_prefs,note_hook,prefs_db
            if args.desktop or (prefs_db().is_file() and read_prefs(args.project) is not None):
                root=args.project.resolve()
                if name not in ('PreToolUse','UserPromptSubmit') or not event.get('cwd') or not Path(event['cwd']).resolve().is_relative_to(root):
                    reply={}
                else:
                    prefs=read_prefs(root)
                    if prefs is None:
                        reply={}
                    else:
                        note_hook(root)
                        reply=handle(event,root,prefs['reserve'],args.max_wait,guard_plain=prefs['mode']=='all')
            else:
                reply=handle(event,args.project,args.reserve,args.max_wait)
        except (ValueError,TypeError,AttributeError,OSError,RuntimeError) as exc:
            reply=stop('invalid hook input or local error: '+type(exc).__name__,name)
        except Exception:
            reply=stop('local state unavailable',name)
        print(json.dumps(reply,ensure_ascii=True)); return 0
    try:
        if args.command=='doctor':
            print(doctor(args.codex))
        elif args.command=='demo':
            return demo()
        elif args.command=='gui':
            from .ui import launch
            launch()
        elif args.command=='install':
            print(config.install(args.project,args.reserve,args.max_wait))
        elif args.command=='uninstall':
            config.uninstall(args.project); print('Managed project hook removed.')
        elif args.command=='cancel':
            n=State().cancel(root_id(args.project)) if db_path().exists() else 0
            print('Cancellation recorded for',n,'registered turn(s).')
        elif args.command=='status':
            print(State().latest(root_id(args.project)) if db_path().exists() else [])
        return 0
    except Exception as exc:
        print('Quota Sleep: '+str(exc),file=sys.stderr); return 1
