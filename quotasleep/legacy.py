"""Recognise our exact v1 install without executing an external Python file."""
import hashlib
from pathlib import Path
import re

def compatible(spec, root):
    try:
        hooks=spec['hooks']
        if set(hooks)!={'UserPromptSubmit','PreToolUse'} or hooks['PreToolUse']!=hooks['UserPromptSubmit']: return False
        (group,)=hooks['PreToolUse']; (h,)=group['hooks']
        m=re.fullmatch(r'[\w:/\\.-]+ -I "([^"]+)" hook --project "([^"]+)" --reserve (\d+) --max-wait (\d+)',h['command'])
        if not m or h.get('timeout')!=int(m[4])+45 or Path(m[2]).resolve()!=Path(root).resolve(): return False
        entry=Path(m[1])
        if not entry.is_absolute() or entry.name!='quota_sleep.py' or str(entry).startswith('\\\\'): return False
        src=entry.parent
        if src.resolve()!=src: return False
        bundled=Path(__file__).resolve().parent.parent
        for name in ('quota_sleep.py','quotasleep/cli.py','quotasleep/hooks.py','quotasleep/desktop.py'):
            a=src/name; b=bundled/name
            if a.resolve()!=a or not a.is_file() or a.stat().st_size!=b.stat().st_size or b.stat().st_size>200000: return False
            if hashlib.sha256(a.read_bytes()).digest()!=hashlib.sha256(b.read_bytes()).digest():return False
        return True
    except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError): return False
