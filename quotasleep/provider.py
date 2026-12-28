"""Only three stdio messages are sent, via a fresh official local app-server.""" 
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading
import time
from .policy import Unknown


def resolve(executable=None):
    if executable:
        p = Path(executable).expanduser()
        if not p.is_absolute() or not p.is_file():
            raise Unknown('choose an absolute Codex executable path')
        return str(p.resolve())
    if os.name == 'nt' and os.environ.get('LOCALAPPDATA'):
        local = Path(os.environ['LOCALAPPDATA'])/'OpenAI'/'Codex'/'bin'
        choices = list(local.glob('*/codex.exe')) + list(local.glob('codex.exe'))
        if choices:
            return str(max(choices,key=lambda p:p.stat().st_mtime))
    if os.name != 'nt':
        trusted = [d for d in ('/usr/local/bin','/usr/bin','/opt/homebrew/bin') if Path(d).is_dir()]
        found=shutil.which('codex',path=os.pathsep.join(trusted))
        if found: return found
    raise Unknown('Codex executable not found in known install locations')


def read(executable=None, timeout=15):
    return rpc([resolve(executable), 'app-server', '--stdio'],timeout,cwd=Path(__file__).resolve().parent.parent)


def rpc(argv, timeout, cwd=None):
    """Ignore stderr and unrelated notifications. No model requests or auth export."""
    inbox = queue.Queue(maxsize=2)
    end = time.monotonic() + timeout
    p = subprocess.Popen(argv,shell=False,cwd=cwd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    def pump():
        try:
            for raw in p.stdout:
                obj=json.loads(raw)
                if isinstance(obj,dict) and obj.get('id') in (1,2) and 'method' not in obj:
                    inbox.put_nowait(obj)
        except (ValueError,OSError,queue.Full):
            pass
    th=threading.Thread(target=pump,daemon=True)
    th.start()
    def send(msg):
        p.stdin.write((json.dumps(msg)+'\n').encode())
        p.stdin.flush()
    def receive(i):
        while time.monotonic()<end:
            try:
                msg=inbox.get(timeout=min(0.25,max(.01,end-time.monotonic())))
            except queue.Empty:
                if p.poll() is not None:
                    break
                continue
            if msg.get('id')==i:
                if 'result' not in msg:
                    raise Unknown('rate-limit RPC unavailable')
                return msg['result']
        raise Unknown('Codex read timed out or was disconnected')
    try:
        send({'id':1,'method':'initialize','params':{'clientInfo':{'name':'quota_sleep','version':'0.1.0'}}})
        receive(1)
        send({'method':'initialized'})
        send({'id':2,'method':'account/rateLimits/read','params':{}})
        return receive(2)
    finally:
        try:
            p.stdin.close()
        except OSError:
            pass
        try:
            p.wait(timeout=1)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        th.join(timeout=1)
        p.stdout.close()
