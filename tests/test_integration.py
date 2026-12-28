import io,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from quotasleep import install,provider
from quotasleep.hooks import handle,root_id
from quotasleep.store import State,key
from quotasleep.cli import sample

ENTRY=Path(__file__).resolve().parents[1]/'quota_sleep.py'


class Integration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='quota-sleep-tests-')
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'clean project';self.root.mkdir()
        self.st=State(Path(self.tmp.name)/'test.sqlite3')
        self.env=dict(os.environ,LOCALAPPDATA=self.tmp.name)
        self.event={'session_id':'s','turn_id':'t','cwd':str(self.root)}
    def manual(self,**updates):
        data={**self.event,**updates}
        return handle(data,self.root,8,5,self.st,probe=lambda:sample(1000,2000),runner=lambda p,r,m,c,s:'cancelled' if c() else 'ready')
    def cli(self,*args,stdin=''):
        return subprocess.run([sys.executable,'-I',str(ENTRY),*args],input=stdin,capture_output=True,text=True,env=self.env,timeout=14)
    def test_arm_and_isolate(self):
        self.manual(hook_event_name='UserPromptSubmit',prompt='please run')
        self.assertFalse(self.st.latest(root_id(self.root)))
        self.assertEqual(self.manual(hook_event_name='UserPromptSubmit',prompt='[quota-sleep]\r\nDO NOT STORE THIS'),{})
        self.assertTrue(self.st.latest(root_id(self.root)))
        self.st.cancel(root_id(self.root))
        out=self.manual(hook_event_name='PreToolUse'); self.assertEqual(out['continue'],False)
        self.assertEqual(self.manual(hook_event_name='PreToolUse',turn_id='t2'),{})
        self.assertEqual(self.manual(hook_event_name='PreToolUse',session_id='s2'),{})
        self.assertNotIn(b'DO NOT STORE',self.st.path.read_bytes())
    def test_desktop_markdown_marker_lf_and_crlf(self):
        prompts = ['[quota-sleep]' + chr(92) + '\nmock task',
                   '[quota-sleep]' + chr(92) + '\r\nmock task',
                   '[quota-sleep]\r\nmock task']
        for i,prompt in enumerate(prompts):
            with self.subTest(prompt=prompt):
                tid='desktop-turn-'+str(i)
                out=self.manual(hook_event_name='UserPromptSubmit',turn_id=tid,prompt=prompt)
                self.assertEqual(out,{})
                self.assertIsNotNone(self.st.turn(key(root_id(self.root),'s',tid)))

    def test_first_line_still_exact_not_a_substring(self):
        prompts = ['prefix [quota-sleep]','[quota-sleep] extra',
                   '[quota-sleep]'+chr(92)*2+'\nmock task',
                   '\n[quota-sleep]\nmock task','- [quota-sleep]',
                   '~~~\n[quota-sleep]\n~~~','[quota-sleep]'+chr(92)+' more']
        for i,prompt in enumerate(prompts):
            with self.subTest(prompt=prompt):
                tid='not-opted-'+str(i)
                self.assertEqual(self.manual(hook_event_name='UserPromptSubmit',turn_id=tid,prompt=prompt),{})
                self.assertIsNone(self.st.turn(key(root_id(self.root),'s',tid)))
        self.assertEqual(self.manual(hook_event_name='PreToolUse',prompt='[quota-sleep]'),{})
        self.assertFalse(self.st.latest(root_id(self.root)))

    def test_stop_latches_without_restarting(self):
        marker={**self.event,'hook_event_name':'UserPromptSubmit','prompt':'[quota-sleep]'}
        handle(marker,self.root,8,5,self.st,runner=lambda *a:'quota unavailable')
        res=handle({**self.event,'hook_event_name':'PreToolUse'},self.root,8,5,self.st,runner=lambda *a:1/0)
        self.assertIn('quota unavailable',res['stopReason'])
    def test_missing_turn(self):
        self.assertEqual(self.manual(hook_event_name='UserPromptSubmit',turn_id=None,prompt='[quota-sleep]')['decision'],'block')
    def test_root_boundary(self):
        self.assertEqual(self.manual(hook_event_name='UserPromptSubmit',cwd=str(self.root.parent),prompt='[quota-sleep]'),{})
        self.assertFalse(self.st.latest(root_id(self.root)))
    def test_duplicate_registration(self):
        for _ in range(2):self.manual(hook_event_name='UserPromptSubmit',prompt='[quota-sleep]')
        self.assertEqual(len(self.st.latest(root_id(self.root))),1)
    def test_cache_and_privacy(self):
        data=sample(1000,2000);data['privateDebug']='never-put-in-db';get=lambda:data
        one=self.st.probe(get,'a')
        self.assertEqual(one,self.st.probe(lambda:1/0,'a'))
        self.assertNotIn(b'never-put-in-db',self.st.path.read_bytes())
    def test_cache_stale_not_returned(self):
        self.st.probe(lambda:sample(1000,2000),'a')
        with self.st.conn() as db:db.execute('UPDATE readings SET at=0')
        with self.assertRaises(ZeroDivisionError):self.st.probe(lambda:1/0,'a')
    def test_install_uninstall(self):
        p=install.install(self.root); data=json.loads(p.read_text());self.assertEqual(set(data['hooks']),{'UserPromptSubmit','PreToolUse'})
        with self.assertRaises(ValueError):install.install(self.root)
        install.uninstall(self.root);self.assertFalse(p.exists())
    def test_refuse_modified(self):
        p=install.install(self.root);p.write_text('MY EDIT')
        with self.assertRaises(ValueError):install.uninstall(self.root)
        self.assertEqual(p.read_text(),'MY EDIT')
    def test_refuse_foreign(self):
        p=self.root/'.codex'/'hooks.json';p.parent.mkdir();p.write_text('keep me')
        with self.assertRaises(ValueError):install.install(self.root)
        self.assertEqual(p.read_text(),'keep me')
    def test_dangerous_path(self):
        with self.assertRaises(ValueError):install.cmd_part('abc&def')
    def test_real_cli_unmarked_hook(self):
        proc=self.cli('hook','--project',str(self.root),stdin=json.dumps({**self.event,'hook_event_name':'UserPromptSubmit','prompt':'normal'}))
        self.assertEqual((proc.returncode,proc.stdout.strip()),(0,'{}'))
        self.assertFalse((Path(self.tmp.name)/'CodexQuotaSleep').exists())
    def test_bad_input_neutral_never_granted(self):
        proc=self.cli('hook','--project',str(self.root),stdin='not JSON')
        self.assertFalse(json.loads(proc.stdout)['continue'])
    def test_native_install_commands(self):
        proc=self.cli('install','--project',str(self.root));self.assertEqual(proc.returncode,0,proc.stderr)
        event={**self.event,'hook_event_name':'UserPromptSubmit','prompt':'not opted in'}
        cmd=json.loads((self.root/'.codex'/'hooks.json').read_text())['hooks']['UserPromptSubmit'][0]['hooks'][0]['command']
        # Reproduce shell + stdin invocation in isolated project, not launched by the Desktop host.
        r=subprocess.run(cmd,input=json.dumps(event),shell=True,capture_output=True,env=self.env,text=True,timeout=8)
        self.assertEqual((r.returncode,r.stdout.strip()),(0,'{}'))
        self.assertEqual(self.cli('uninstall','--project',str(self.root)).returncode,0)
    def test_same_hook_process_waits_and_releases(self):
        import time
        from quotasleep.gate import wait
        now=time.time(); seen=[]
        def runner(p,r,m,c,s): return wait(p,r,5,c,lambda v:(seen.append(v),s(v)),poll=.25)
        out=handle({**self.event,'hook_event_name':'UserPromptSubmit','prompt':'[quota-sleep]'+chr(92)+'\r\nmock task'},self.root,8,5,self.st,lambda:sample(now,time.time()),runner)
        self.assertEqual(out,{});self.assertIn('holding',seen);self.assertEqual(seen[-1],'released')
        self.assertGreaterEqual(time.time()-now,2)
    def test_actual_rpc_transport(self):
        server=Path(self.tmp.name)/'fake_codex.py'
        server.write_text("import json,sys\nfor wanted in ('initialize','initialized','account/rateLimits/read'):\n m=json.loads(input()); assert m['method']==wanted\n if 'id' in m: print(json.dumps({'id':m['id'],'result':{'test':True}}),flush=True)\n",encoding='utf-8')
        self.assertEqual(provider.rpc([sys.executable,'-I',str(server)],4),{'test':True})
    def test_demo_entry(self):
        p=self.cli('demo');self.assertEqual(p.returncode,0,p.stderr);self.assertIn('released',p.stdout)
    def test_cannot_use_relative_provider(self):
        with self.assertRaises(ValueError):provider.resolve('not-an-absolute.exe')
