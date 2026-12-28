import concurrent.futures
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from quotasleep import journal
from quotasleep.gate import wait
from quotasleep.hooks import handle, root_id
from quotasleep.policy import Unknown, windows
from quotasleep.store import State,key
from test_gate import Clock,limits

class DiagTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.state=State(self.root/'state.db')
        self.scope=root_id(self.root);self.turn=key('private turn');self.call=key('private tool identifier')
    def record(self,event,now=1000,rows=None):
        journal.add(self.state,self.scope,self.turn,self.call,'tool',event,rows,now)
    def events(self,now=1000):
        return journal.read(self.state.path,self.scope,now)
    def test_timeline_rollover(self):
        c=Clock();samples=iter([limits(1000,4,reset=1006),limits(1000,0,reset=1006),
            limits(1000,0,reset=1006),limits(1011,99,reset=19010)])
        result=wait(lambda:next(samples),8,100,lambda:False,wall=c.now,mono=c.now,sleep=c.sleep,
                    poll=4,observe=lambda label,rows:self.record(label,c.now(),rows))
        self.assertEqual(result,'ready')
        seen=self.events(c.now())
        self.assertEqual([x['event'] for x in seen],['holding','sample','expired_reading','provider_recovered','released'])
        self.assertEqual([x['five'] for x in seen],[4,0,None,99,99])
        self.assertEqual(seen[0]['at'],1000);self.assertLess(c.now(),1025)
    def test_stale_cache_forces_single_fresh_fetch(self):
        with patch('quotasleep.store.time.time',return_value=1000):
            self.state.probe(lambda:limits(1000,4,reset=1005),'x')
        def fail(): raise AssertionError('duplicate fetch')
        with patch('quotasleep.store.time.time',return_value=1005):
            got=self.state.probe(lambda:limits(1005,100),'x')
            self.assertEqual(100,windows(got,1005)[300].remaining)
            self.assertEqual(got,self.state.probe(fail,'x'))
    def test_expired_upstream_short_lived(self):
        with patch('quotasleep.store.time.time',return_value=1006):
            self.state.probe(lambda:limits(1000,0,reset=1005),'n')
        with patch('quotasleep.store.time.time',return_value=1011):
            self.assertEqual(99,windows(self.state.probe(lambda:limits(1011,99),'n'),1011)[300].remaining)
    def test_parallel_dedupe_and_distinct_calls(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(lambda _:self.record('holding'),range(20)))
        self.assertEqual(len(self.events()),1)
        journal.add(self.state,self.scope,self.turn,key('call2'),'tool','holding',None,1001)
        self.assertEqual([i['call'] for i in self.events()],[1,2])
        self.assertEqual([i['turn'] for i in self.events()],[1,1])
    def test_different_projects_and_retention(self):
        self.record('holding');self.assertEqual(journal.read(self.state.path,key('other'),1000),[])
        self.assertEqual(self.events(1000+journal.AGE+1),[])
        with patch.object(journal,'CAP',3):
            for i in range(8):self.record('expired_reading' if i%2==0 else 'provider_unavailable',2000+i)
            self.assertEqual(len(self.events(2008)),3)
    def test_privacy_input_and_export(self):
        raw='private-do-not-store';scope=self.scope
        event=dict(hook_event_name='UserPromptSubmit',session_id=raw,turn_id=raw,cwd=str(self.root),
                   prompt='[quota-sleep]\n'+raw,tool_name=raw,tool_input={'token':raw},transcript_path=raw)
        def runner(p,r,m,c,s):return 'cancelled'
        self.assertIn('stopReason',handle(event,self.root,8,20,self.state,lambda:None,runner))
        out=json.dumps(journal.read(self.state.path,scope))
        self.assertTrue('cancelled' in out)
        for secret in (raw,scope,self.root.name):self.assertNotIn(secret,out)
        rawdata=limits(1000);rawdata['rateLimits']['primary']['usedPercent']=raw
        rawdata['rateLimits']['accountEmail']=raw
        self.state.probe(lambda:rawdata,'test')
        self.assertNotIn(raw.encode(),self.state.path.read_bytes())
    def test_provider_unavailable_not_a_claim_of_disconnect(self):
        c=Clock();seen=[];probes=[OSError('private host name'),limits(1010,98)]
        def get():
            x=probes.pop(0)
            if isinstance(x,Exception):raise x
            return x
        self.assertEqual(wait(get,8,100,lambda:False,wall=c.now,mono=c.now,sleep=c.sleep,poll=5,
                              observe=lambda event,rows:seen.append(event)),'ready')
        self.assertEqual(seen,['provider_unavailable','provider_recovered'])
    def test_repeated_expired_provider_does_not_authorize(self):
        c=Clock()
        self.assertEqual(wait(lambda:limits(1000,99,reset=995),8,200,lambda:False,wall=c.now,mono=c.now,
                              sleep=c.sleep,poll=180),'quota unavailable')
        self.assertEqual(c.now(),1110)
    def test_open_empty_report_does_not_create_database(self):
        missing=self.root/'absent';self.assertEqual(journal.read(missing,self.scope),[]);self.assertFalse(missing.exists())
