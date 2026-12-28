"""Seed *only* a freshly created UI automation sandbox, never real user state."""
import sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from quotasleep.hooks import root_id
from quotasleep.journal import add
from quotasleep.policy import Window
from quotasleep.store import State,key
def seed(box,project):
    box,project=Path(box).resolve(),Path(project).resolve()
    if box.parent!=ROOT/'build' or not box.name.startswith('QuotaSleep-UI-') or project!=box/'Sample project':
        raise ValueError('only synthetic GUI fixtures are accepted')
    state=State(box/'CodexQuotaSleep'/'guard.sqlite3');at=int(time.time())
    for kind,t,pc in [('holding',at-30,4),('released',at,99)]:
        rows={300:Window(pc,t+18000),10080:Window(87,t+604800)}
        add(state,root_id(project),key('synthetic turn'),key('synthetic call'),'tool',kind,rows,t)
if __name__=='__main__':seed(*sys.argv[1:])
