"""Opt-in project hooks only. Never overwrite a foreign hook set."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

ENTRY=Path(__file__).resolve().parent.parent/'quota_sleep.py'
TAG='Codex Quota Sleep local project installation v1'


def paths(root):
    root=Path(root).resolve(strict=True)
    if not root.is_dir() or root in (Path.home().resolve(),Path(root.anchor)):
        raise ValueError('choose a dedicated project directory, not home or drive root')
    folder=root/'.codex'
    if folder.resolve() != folder:
        raise ValueError('refusing a linked configuration directory')
    return folder/'hooks.json',folder/'quota-sleep.receipt'


def cmd_part(path):
    # Conservative subset that stays literal under cmd, sh and PowerShell, including quoted spaces.
    s=str(path)
    if not re.fullmatch(r'[\w .:/\\\-]+',s):
        raise ValueError('project or utility location contains unsupported shell characters; move to a plain path')
    return '"'+s+'"'


def contents(root,reserve,max_wait):
    if not 1 <= reserve <= 30 or not 60 <= max_wait <= 21600:
        raise ValueError('reserve=1..30; wait=60..21600 seconds')
    # On Windows resolve a *safe bare absolute exe*, avoiding PowerShell's quoted-program ambiguity.
    # Where interpreter path includes spaces, use a controlled launcher command and document PATH.
    exe=sys.executable
    if not re.fullmatch(r'[\w:/\\\-\.]+',exe):
        raise ValueError('Python path contains spaces or shell characters; use a simple absolute installation path for this alpha')
    cmd=f'{exe} -I {cmd_part(ENTRY)} hook --project {cmd_part(Path(root).resolve())} --reserve {reserve} --max-wait {max_wait}'
    spec={'type':'command','command':cmd,'timeout':max_wait+45,'statusMessage':'Checking project quota gate'}
    data={'description':TAG,'hooks':{event:[{'hooks':[spec]}] for event in ('UserPromptSubmit','PreToolUse')}}
    return (json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()


def install(root,reserve=8,max_wait=21600):
    target,receipt=paths(root); data=contents(root,reserve,max_wait)
    target.parent.mkdir(exist_ok=True)
    if receipt.exists() or target.exists() or target.is_symlink() or receipt.is_symlink():
        raise ValueError('existing hooks or receipt: no changes; inspect manually')
    with receipt.open('x',encoding='utf-8') as f:
        f.write(hashlib.sha256(data).hexdigest())
    try:
        with target.open('xb') as f:
            f.write(data)
    except Exception:
        receipt.unlink()
        raise
    return target


def uninstall(root):
    target,receipt=paths(root)
    if target.is_symlink() or receipt.is_symlink() or not all(p.is_file() for p in (target,receipt)):
        raise ValueError('not a managed installation')
    data=target.read_bytes()
    if hashlib.sha256(data).hexdigest()!=receipt.read_text().strip() or json.loads(data).get('description')!=TAG:
        raise ValueError('modified configuration; refused to remove')
    target.unlink()
    receipt.unlink()
