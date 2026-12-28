"""Local bounded wait diagnostics. Only approved fields ever reach SQLite/export."""
import re
import sqlite3
import time

CAP=1000
AGE=7*86400
EVENTS=frozenset(("holding","sample","expired_reading","provider_unavailable","provider_recovered",
                  "released","cancelled","timed_out","stopped_unavailable"))
PHASES=("submit","tool")
SCHEMA="""CREATE TABLE IF NOT EXISTS wait_events (
 seq INTEGER PRIMARY KEY, stamp INTEGER NOT NULL, scope TEXT NOT NULL, turn TEXT NOT NULL,
 callid TEXT NOT NULL, phase TEXT NOT NULL, event TEXT NOT NULL, five REAL, week REAL,
 reset_five INTEGER, reset_week INTEGER)"""
def setup(c):
    c.execute(SCHEMA)
    c.execute("CREATE INDEX IF NOT EXISTS wait_events_call ON wait_events(scope,turn,callid,seq)")

def add(state,scope,turn,callid,phase,event,rows=None,now=None):
    if phase not in PHASES or event not in EVENTS or not all(
            isinstance(h,str) and re.fullmatch("[a-f0-9]{64}",h) for h in (scope,turn,callid)):
        raise ValueError("invalid diagnostic event")
    stamp=int(time.time() if now is None else now)
    fields=(None,)*4 if rows is None else (rows[300].remaining,rows[10080].remaining,
                                            int(rows[300].reset),int(rows[10080].reset))
    if any(v is not None and (type(v) not in (int,float) or not 0<=v<=m)
           for v,m in zip(fields,(100,100,2**48,2**48))): raise ValueError("invalid sample")
    with state.conn() as c:
        c.execute("BEGIN IMMEDIATE");setup(c)
        last=c.execute("SELECT event,five,week,reset_five,reset_week,stamp FROM wait_events "
                       "WHERE scope=? AND turn=? AND callid=? ORDER BY seq DESC LIMIT 1",
                       (scope,turn,callid)).fetchone()
        if last:
            if event==last[0] and event!="sample": return
            if event=="sample" and last[1:5]==fields and stamp-last[5]<900: return
        c.execute("INSERT INTO wait_events(stamp,scope,turn,callid,phase,event,five,week,reset_five,reset_week) "
                  "VALUES(?,?,?,?,?,?,?,?,?,?)",(stamp,scope,turn,callid,phase,event,*fields))
        c.execute("DELETE FROM wait_events WHERE stamp<?",(stamp-AGE,))
        c.execute("DELETE FROM wait_events WHERE seq<=(SELECT seq FROM wait_events ORDER BY seq DESC LIMIT 1 OFFSET ?)",(CAP,))

def read(state_path,scope,now=None):
    """Read only. Project/turn/call keys are replaced by report-local ordinals."""
    if not state_path.is_file(): return []
    c=sqlite3.connect(state_path.resolve().as_uri()+"?mode=ro",uri=True,timeout=3)
    try:
        if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='wait_events'").fetchone(): return []
        rows=c.execute("SELECT stamp,turn,callid,phase,event,five,week,reset_five,reset_week FROM wait_events "
                       "WHERE scope=? AND stamp>=? ORDER BY seq LIMIT ?",
                       (scope,int(time.time() if now is None else now)-AGE,CAP)).fetchall()
    finally: c.close()
    turns={};calls={};result=[]
    for stamp,t,call,phase,event,f,w,fr,wr in rows:
        if phase not in PHASES or event not in EVENTS:continue
        # No stored identifier leaves this function. Ordinals apply only to this report.
        result.append(dict(at=stamp,turn=turns.setdefault(t,len(turns)+1),
            call=calls.setdefault((t,call),len(calls)+1),stage=phase,event=event,
            five=f,week=w,five_reset=fr,week_reset=wr))
    return result
