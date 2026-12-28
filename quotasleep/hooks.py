"""Direct event adapter; does not read the transcript path or write to any Codex thread."""
import os
import secrets
import sqlite3
from . import journal
from pathlib import Path
from . import provider
from .gate import wait
from .store import State,db_path,key

MARKER='[quota-sleep]'


def is_opted_prompt(text):
    """Permit exactly one desktop Markdown hard-break suffix on the marker line.

    Accept LF and CRLF; the marker must be the first line and contain no other
    text, list/quote prefix, code-fence delimiter, or extra backslashes.
    """
    if not isinstance(text,str):
        return False
    first=text.partition('\n')[0].strip()
    return first in (MARKER,MARKER+chr(92))


def root_id(root):
    return key(os.path.normcase(str(Path(root).resolve())))


def stop(reason,event):
    result={'continue':False,'stopReason':'Quota Sleep: '+reason+'. Check the panel before retrying.'}
    if event=='PreToolUse':
        result['hookSpecificOutput']={'hookEventName':event,'permissionDecision':'deny','permissionDecisionReason':result['stopReason']}
    elif event=='UserPromptSubmit':
        result.update(decision='block',reason=result['stopReason'])
    return result


def handle(event,root,reserve,max_wait,state=None,probe=None,runner=wait,guard_plain=False):
    name=event.get('hook_event_name'); sid=event.get('session_id'); tid=event.get('turn_id')
    if name not in ('UserPromptSubmit','PreToolUse') or not event.get('cwd'):
        return {}
    root=Path(root).resolve()
    if not Path(event['cwd']).resolve().is_relative_to(root):
        return {}
    text=event.get('prompt','') if name=='UserPromptSubmit' else ''
    opted=is_opted_prompt(text) or (guard_plain and name=='UserPromptSubmit')
    if not all(isinstance(v,str) and 0<len(v)<=256 for v in (sid,tid)):
        return stop('client does not supply session/turn IDs',name) if opted else {}
    if state is None and not opted and not db_path().exists():
        return {}
    state=state or State(); scope=root_id(root); turn=key(scope,sid,tid)
    if opted:
        state.arm(scope,turn)
    row=state.turn(turn)
    if row is None:
        return {}
    if row[1]:
        return stop(row[0],name)
    def cancelled():
        row=state.turn(turn)
        return row is None or bool(row[1])
    def default_probe():
        executable=provider.resolve()
        return state.probe(lambda:provider.read(executable),key(executable,os.environ.get('CODEX_HOME','')))
    # No 'allow' output; normal host approval policy always runs after our gate.
    supplied=event.get('tool_use_id') if name=='PreToolUse' else 'submit'
    token=supplied if isinstance(supplied,str) and 0<len(supplied)<=256 else secrets.token_hex(16)
    call=key(turn,name,token); phase='tool' if name=='PreToolUse' else 'submit'
    def event_record(kind,rows=None):
        try: journal.add(state,scope,turn,call,phase,kind,rows)
        except (sqlite3.Error,OSError): pass  # optional diagnostics are not permission decisions
    args=(probe or default_probe,reserve,max_wait,cancelled,lambda s:state.status(turn,s))
    result=wait(*args,observe=event_record) if runner is wait else runner(*args)
    if result in ('cancelled','timed out','quota unavailable'):
        event_record({'cancelled':'cancelled','timed out':'timed_out','quota unavailable':'stopped_unavailable'}[result])
    if result!='ready':
        state.halt(turn,result)
        return stop(result,name)
    return {}
