"""Portable desktop bridge. JSON on stdout; explicit project actions only."""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from . import install, provider, legacy, journal
from .hooks import root_id
from .policy import windows
from .store import db_path, State

LABEL = 'Codex Quota Sleep desktop project v2'
MAX_WAIT = 21600


# Backward-compatible error text for earlier clients. Localized clients use the stable code.
ERROR_TEXT = {
    'bridge.reserve': '提醒阈值须为 1–30%，守候模式无效。',
    'bridge.processor': '无法识别 Windows 系统命令处理器。',
    'bridge.foreign': '此项目已有配置；未覆盖也未移除。',
    'bridge.values': '设置值无效。',
    'bridge.unmanaged': '只可移除本工具管理且未经改动的配置。',
    'bridge.first': '请先为此项目开启守候。',
    'bridge.unsupported': '当前项目不是图形版管理的配置。',
    'bridge.action': '未知操作。',
    'bridge.missing': '找不到项目目录或 Codex 程序。',
    'bridge.access': '没有访问该目录的权限，未确认接入。',
    'bridge.codex': '未找到 Codex。请先打开并登录官方 Codex 桌面端，再点刷新。',
    'bridge.quota': '未能读取有效额度。请确认 Codex 已登录、网络正常，再点刷新。',
    'bridge.path': '此路径含暂不支持的命令符号。尚未接入，请使用只含文字、数字、空格、横线的路径。',
    'bridge.root': '请选择具体项目，不要选择整个磁盘或用户主目录。',
    'bridge.link': '为避免写入其他位置，不接入通过链接重定向的配置目录。',
    'bridge.generic': '操作未能确认完成。请重新选择项目或刷新状态。',
}


class DesktopError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(ERROR_TEXT[code])


def prefs_db():
    return db_path().parent / 'desktop-profiles.sqlite3'


def connect(write=False):
    path = prefs_db()
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
        c = sqlite3.connect(path, timeout=4)
        c.execute('CREATE TABLE IF NOT EXISTS profiles (root TEXT PRIMARY KEY, reserve INTEGER, mode TEXT, touched REAL DEFAULT 0, observed REAL DEFAULT 0)')
        return c
    if not path.exists():
        return None
    return sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True, timeout=3)


def read_prefs(root):
    c = connect()
    if c is None:
        return None
    try:
        row = c.execute('SELECT reserve,mode,observed FROM profiles WHERE root=?', (root_id(root),)).fetchone()
        return dict(reserve=row[0], mode=row[1], observed=row[2]) if row else None
    finally:
        c.close()


def set_prefs(root, reserve, mode):
    if type(reserve) is not int or not 1 <= reserve <= 30 or mode not in ('all', 'marked'):
        raise DesktopError('bridge.reserve')
    c = connect(True)
    try:
        with c:
            c.execute('INSERT INTO profiles(root,reserve,mode,touched) VALUES(?,?,?,?) ON CONFLICT(root) DO UPDATE SET reserve=excluded.reserve,mode=excluded.mode,touched=excluded.touched',
                      (root_id(root), reserve, mode, time.time()))
    finally:
        c.close()


def note_hook(root):
    c = connect(True)
    try:
        with c:
            c.execute('UPDATE profiles SET observed=? WHERE root=?',(time.time(),root_id(root)))
    finally:
        c.close()


def delete_prefs(root):
    if not prefs_db().exists(): return
    c=connect(True)
    try:
        with c: c.execute('DELETE FROM profiles WHERE root=?',(root_id(root),))
    finally: c.close()


def kind(root):
    target, receipt = install.paths(root)
    if target.is_symlink() or receipt.is_symlink(): return 'foreign'
    if not target.exists() and not receipt.exists(): return 'new'
    if not (target.is_file() and receipt.is_file()): return 'foreign'
    if target.stat().st_size > 200000 or receipt.stat().st_size > 160: return 'foreign'
    try:
        data=target.read_bytes()
        if hashlib.sha256(data).hexdigest()!=receipt.read_text(encoding='utf-8').strip(): return 'foreign'
        spec=json.loads(data)
        if spec.get('description')==install.TAG and legacy.compatible(spec,root):
            return 'adopted' if read_prefs(root) else 'adoptable'
        return {LABEL:'managed',install.TAG:'legacy'}.get(spec.get('description'),'foreign')
    except (OSError, ValueError, AttributeError): return 'foreign'


def definition(root):
    # Use the installed stable runtime, never the caller's PATH. CALL accepts
    # quoted executable paths in cmd.exe on Windows, including profile spaces.
    exe = install.cmd_part(sys.executable)
    entry = install.cmd_part(install.ENTRY)
    r = install.cmd_part(Path(root).resolve())
    cmd=str(Path(os.environ.get('SystemRoot','C:/Windows'))/'System32'/'cmd.exe')
    if os.name=='nt' and (not Path(cmd).is_absolute() or not Path(cmd).is_file() or ' ' in cmd):
        raise DesktopError('bridge.processor')
    command = (f'{cmd} /d /c call {exe} -I -B {entry}' if os.name=='nt'
               else f'{exe} -I -B {entry}')+f' hook --desktop --project {r}'
    spec=dict(type='command',command=command,timeout=MAX_WAIT+45,statusMessage='Quota Sleep · Checking quota / 正在检查可用额度')
    return (json.dumps({'description':LABEL,'hooks':{n:[{'hooks':[spec]}] for n in ('UserPromptSubmit','PreToolUse')}},ensure_ascii=False,indent=2)+'\n').encode()


def attach(root, reserve, mode):
    if kind(root)!='new': raise DesktopError('bridge.foreign')
    data=definition(root)
    if not 1<=reserve<=30 or mode not in ('all','marked'): raise DesktopError('bridge.values')
    target,receipt=install.paths(root); target.parent.mkdir(exist_ok=True)
    with receipt.open('x',encoding='utf-8') as f: f.write(hashlib.sha256(data).hexdigest())
    try:
        with target.open('xb') as f: f.write(data)
    except Exception:
        receipt.unlink(); raise
    try: set_prefs(root,reserve,mode)
    except Exception:
        if kind(root)=='managed': target.unlink(); receipt.unlink()
        raise


def detach(root):
    if kind(root)!='managed': raise DesktopError('bridge.unmanaged')
    target,receipt=install.paths(root)
    target.unlink(); receipt.unlink(); delete_prefs(root)


def snapshot(root):
    k=kind(root); pref=read_prefs(root) if k in ('managed','adopted') else None
    state=''; stamp=0
    if pref and pref['observed'] and db_path().is_file():
        c=sqlite3.connect(db_path().resolve().as_uri()+'?mode=ro',uri=True,timeout=3)
        try:
            row=c.execute("SELECT status,seen,cancel FROM turns WHERE root=? ORDER BY (cancel=0 AND status IN ('holding','quota unavailable') AND seen>=?) DESC,seen DESC LIMIT 1",(root_id(root),time.time()-400)).fetchone()
            if row:
                state,stamp,cancelled=row
                if state=='quota unavailable' and cancelled: state='stopped unavailable'
                if state in ('holding','quota unavailable') and time.time()-stamp>400: state='stale wait'
        except sqlite3.OperationalError: pass
        finally: c.close()
    return dict(kind=k,reserve=(pref or {}).get('reserve',8),mode=(pref or {}).get('mode','all'),
                observed=(pref or {}).get('observed',0),state=state,seen=stamp)


def review(root):
    if kind(root) not in ('managed','adopted'): raise DesktopError('bridge.first')
    # Official interactive trust only; no injected keys, commands, prompt or escalation.
    exe=provider.resolve()
    env=dict(os.environ,TERM='xterm-256color')
    subprocess.Popen([exe,'--no-daemon','-C',str(root),'-s','read-only','--ask-for-approval','on-request'],
                     cwd=root,env=env,creationflags=getattr(subprocess,'CREATE_NEW_CONSOLE',0),
                     close_fds=True)
    return {}


def dispatch(req):
    act=req['action']
    if act=='quota':
        q=windows(provider.read(),time.time())
        return dict(five=q[300].remaining,week=q[10080].remaining,
                    fiveReset=q[300].reset,weekReset=q[10080].reset)
    root=Path(req['root']).resolve(strict=True)
    install.paths(root)
    if act=='snapshot': return snapshot(root)
    if act=='timeline': return dict(schema=1,events=journal.read(db_path(),root_id(root)))
    if act=='attach':
        if kind(root)=='adoptable': set_prefs(root,req['reserve'],req['mode'])
        else: attach(root,req['reserve'],req['mode'])
    elif act=='settings':
        if kind(root) not in ('managed','adopted'): raise DesktopError('bridge.unsupported')
        set_prefs(root,req['reserve'],req['mode'])
    elif act=='detach':
        if kind(root)=='adopted': delete_prefs(root)
        else: detach(root)
    elif act=='review': return review(root)
    elif act=='cancel':
        if kind(root) not in ('managed','adopted'): raise DesktopError('bridge.unsupported')
        if db_path().exists():
            # Only signal currently waiting/unavailable rows. Completed or unrelated
            # rows must not be cancelled as a side effect of the desktop button.
            s=State()
            with s.conn() as c:
                n=c.execute("UPDATE turns SET cancel=1,status='cancelled',seen=? WHERE root=? AND cancel=0 AND status IN ('holding','quota unavailable')",(time.time(),root_id(root))).rowcount
        else: n=0
        return dict(cancelled=n)
    else: raise DesktopError('bridge.action')
    return snapshot(root)


def main():
    try:
        req=json.loads(sys.stdin.buffer.readline(131072))
        data=dispatch(req)
        print(json.dumps(dict(ok=True,data=data),ensure_ascii=True))
    except Exception as exc:
        s=str(exc)
        if isinstance(exc,FileNotFoundError): code='bridge.missing'
        elif isinstance(exc,PermissionError): code='bridge.access'
        elif 'Codex executable' in s: code='bridge.codex'
        elif 'RPC' in s or 'timed out' in s or 'quota' in s or 'window' in s: code='bridge.quota'
        elif 'shell characters' in s: code='bridge.path'
        elif 'dedicated project' in s: code='bridge.root'
        elif 'linked' in s: code='bridge.link'
        elif isinstance(exc,DesktopError): code=exc.code
        else: code='bridge.generic'
        print(json.dumps(dict(ok=False,error=ERROR_TEXT[code],errorCode=code),ensure_ascii=True))
    return 0
