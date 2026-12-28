"""Small process-safe state store. No prompts, paths, credentials or transcripts persisted."""
import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import time
from .policy import Unknown


def key(*parts):
    return hashlib.sha256(json.dumps(parts,ensure_ascii=True).encode()).hexdigest()


def db_path():
    local=Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.local'/'state')
    return local/'CodexQuotaSleep'/'guard.sqlite3'


class State:
    def __init__(self,path=None):
        self.path=Path(path or db_path())
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        with self.conn() as db:
            db.execute('CREATE TABLE IF NOT EXISTS turns (id TEXT PRIMARY KEY, root TEXT, status TEXT, cancel INTEGER DEFAULT 0, seen REAL)')
            db.execute('CREATE TABLE IF NOT EXISTS readings (id TEXT PRIMARY KEY, at REAL, data TEXT, lease REAL)')
            db.execute('DELETE FROM turns WHERE seen < ?', (time.time()-86400,))
    @contextlib.contextmanager
    def conn(self):
        db=sqlite3.connect(self.path,timeout=3)
        try:
            with db:
                yield db
        finally:
            db.close()
    def arm(self,root,turn):
        with self.conn() as db:
            db.execute('INSERT OR IGNORE INTO turns VALUES(?,?,?,0,?)',(turn,root,'armed',time.time()))
    def turn(self,turn):
        with self.conn() as db:
            return db.execute('SELECT status,cancel FROM turns WHERE id=?',(turn,)).fetchone()
    def cancel(self,root):
        with self.conn() as db:
            return db.execute("UPDATE turns SET cancel=1,status='cancelled' WHERE root=? AND cancel=0",(root,)).rowcount
    def halt(self,turn,reason):
        with self.conn() as db:
            db.execute("UPDATE turns SET cancel=1,status=?,seen=? WHERE id=? AND cancel=0",(reason,time.time(),turn))
    def status(self,turn,status):
        with self.conn() as db:
            db.execute('UPDATE turns SET status=?,seen=? WHERE id=? AND cancel=0',(status,time.time(),turn))
    def latest(self,root):
        with self.conn() as db:
            return db.execute('SELECT substr(id,1,8),status FROM turns WHERE root=? ORDER BY seen DESC LIMIT 8',(root,)).fetchall()
    def probe(self,read,namespace):
        # Serialize refreshes across parallel hooks; never treat a stale snapshot as fresh.
        now=time.time()
        with self.conn() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT at,data,lease FROM readings WHERE id=?',(namespace,)).fetchone()
            if row:
                at,data,lease=row
                if data and 0 <= now-at < 20:
                    cached=json.loads(data)
                    resets=[(cached['rateLimits'].get(k) or {}).get('resetsAt') for k in ('primary','secondary')]
                    # Never reuse a pre-rollover reading after either window reset.
                    # A fresh but expired upstream sample may be shared briefly by
                    # concurrent readers; the next 5s boundary retry reads again.
                    expired=[t for t in resets if type(t) in (float,int) and t<=now]
                    if not expired or (all(t<=at for t in expired) and now-at<3):
                        return cached
                if now < lease <= now+25:
                    raise Unknown('another reader is refreshing quota')
            db.execute('INSERT OR REPLACE INTO readings VALUES(?,0,NULL,?)',(namespace,now+25))
        try:
            raw=read()
            # Persist only sanctioned window fields, never the provider's raw response/upstream identifiers.
            if not isinstance(raw,dict): raise Unknown('invalid response')
            b=raw.get('rateLimitsByLimitId') or {}
            if not isinstance(b,dict):
                raise Unknown('malformed buckets')
            v=b.get('codex') if b else raw.get('rateLimits')
            if not isinstance(v,dict) or v.get('limitId') not in ('codex',None):
                raise Unknown('no Codex quota bucket')
            clean={'limitId':'codex','rateLimitReachedType':bool(v.get('rateLimitReachedType'))}
            for k in ['primary','secondary']:
                w=v.get(k)
                clean[k]={f:(w[f] if type(w.get(f)) in (float,int) and math.isfinite(w[f]) else None)
                          for f in ('windowDurationMins','usedPercent','resetsAt')} if isinstance(w,dict) else None
            result={'rateLimits':clean}
            with self.conn() as db:
                db.execute('UPDATE readings SET at=?,data=?,lease=0 WHERE id=?',(time.time(),json.dumps(result),namespace))
            return result
        except Exception:
            with self.conn() as db:
                db.execute('UPDATE readings SET lease=0 WHERE id=?',(namespace,))
            raise
