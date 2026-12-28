import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from quotasleep import desktop, install
from quotasleep.hooks import handle,root_id
from quotasleep.store import State,key


class Desktop(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(prefix='quota-ui-')
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)/'project with spaces';self.root.mkdir()
        self.home=Path(t.name)/'profile with spaces'
        self.env=patch.dict(os.environ, {'LOCALAPPDATA':str(self.home)})
        self.env.start();self.addCleanup(self.env.stop)
    def op(self,action,**kw):
        return desktop.dispatch(dict(action=action,root=str(self.root),reserve=8,mode='all',**kw))
    def test_first_view_no_writes(self):
        self.assertEqual(self.op('snapshot')['kind'],'new')
        self.assertFalse(desktop.prefs_db().exists());self.assertFalse((self.root/'.codex').exists())
    def test_wait_for_actual_hook(self):
        self.assertEqual(self.op('attach')['observed'],0)
        self.assertEqual(self.op('snapshot')['state'],'')
        desktop.note_hook(self.root)
        self.assertGreater(self.op('snapshot')['observed'],0)
    def test_pe_settings_no_hash_change(self):
        self.op('attach');p,r=install.paths(self.root);before=(p.read_bytes(),r.read_bytes())
        desktop.dispatch(dict(action='settings',root=str(self.root),reserve=17,mode='marked'))
        self.assertEqual(before,(p.read_bytes(),r.read_bytes()))
        self.assertEqual(self.op('snapshot')['reserve'],17)
        self.assertEqual(self.op('snapshot')['mode'],'marked')
    def test_repeated_home_connect_is_safe(self):
        self.op('attach');self.assertRaises(ValueError,self.op,'attach')
        self.op('detach');self.assertEqual(self.op('snapshot')['kind'],'new')
        self.assertRaises(ValueError,self.op,'detach')
    def test_edited_hook_kept(self):
        self.op('attach');p,_=install.paths(self.root);p.write_text('third-party',encoding='utf8')
        self.assertEqual(self.op('snapshot')['kind'],'foreign')
        self.assertRaises(ValueError,self.op,'detach');self.assertEqual(p.read_text(),'third-party')
    def test_legacy_adopt_restore_no_files_changed(self):
        p=install.install(self.root,30,21600);_,r=install.paths(self.root)
        before=(p.read_bytes(),r.read_bytes())
        self.assertEqual(self.op('snapshot')['kind'],'adoptable')
        self.assertEqual(self.op('attach')['kind'],'adopted')
        self.assertEqual(self.op('detach')['kind'],'adoptable')
        self.assertEqual(before,(p.read_bytes(),r.read_bytes()))
    def test_stale_legacy_code_is_not_adoptable(self):
        p=install.install(self.root)
        with patch('quotasleep.legacy.compatible',return_value=False):
            self.assertEqual(self.op('snapshot')['kind'],'legacy')
            self.assertRaises(ValueError,self.op,'attach')
        self.assertTrue(p.exists())
    def test_plain_mode_is_explicit(self):
        st=State();evt=dict(hook_event_name='UserPromptSubmit',session_id='s',turn_id='t',cwd=str(self.root),prompt='ordinary')
        self.assertEqual(handle(evt,self.root,8,100,state=st,runner=lambda *a:'ready'),{})
        self.assertEqual(st.latest(root_id(self.root)),[])
        self.assertEqual(handle(evt,self.root,8,100,state=st,runner=lambda *a:'ready',guard_plain=True),{})
        self.assertTrue(st.latest(root_id(self.root)))
    def test_cancel_only_live_waits(self):
        self.op('attach');st=State();scope=root_id(self.root);st.arm(scope,'old');st.status('old','ready');st.arm(scope,'now');st.status('now','holding')
        self.assertEqual(self.op('cancel')['cancelled'],1);self.assertFalse(st.turn('old')[1]);self.assertTrue(st.turn('now')[1])
    def test_native_shell_accepts_gui_command(self):
        self.op('attach')
        p,_=install.paths(self.root);cmd=json.loads(p.read_bytes())['hooks']['UserPromptSubmit'][0]['hooks'][0]['command']
        evt={'hook_event_name':'UserPromptSubmit','session_id':'s','cwd':str(self.root),'prompt':'ordinary'} # no IDs: no RPC
        raw=json.dumps(evt)
        proc=subprocess.run(cmd,shell=True,input=raw,capture_output=True,text=True,timeout=12)
        self.assertEqual(proc.returncode,0,proc.stderr);out=json.loads(proc.stdout)
        self.assertEqual(out['decision'],'block');self.assertGreater(self.op('snapshot')['observed'],0)
    def test_official_trust_no_bypass(self):
        self.op('attach')
        with patch('quotasleep.desktop.provider.resolve',return_value='C:/official/codex.exe'), patch('quotasleep.desktop.subprocess.Popen') as pop:
            self.op('review');args=pop.call_args.args[0]
            self.assertIn('--no-daemon',args);self.assertNotIn('--dangerously-bypass-hook-trust',args)
            self.assertIn('on-request',args);self.assertNotIn('/hooks',args);self.assertNotIn('prompt',args)
    def test_no_read_or_enroll_other_project(self):
        self.op('attach');other=self.root.parent/'unrelated';other.mkdir()
        self.assertEqual(desktop.snapshot(other)['kind'],'new');self.assertIsNone(desktop.read_prefs(other))

    def test_stale_wait_does_not_look_live(self):
        self.op('attach');desktop.note_hook(self.root)
        st=State();scope=root_id(self.root);st.arm(scope,'old');st.status('old','holding')
        with st.conn() as c: c.execute("UPDATE turns SET seen=seen-700 WHERE id='old'")
        self.assertEqual(self.op('snapshot')['state'],'stale wait')
        st.halt('old','quota unavailable')
        self.assertEqual(self.op('snapshot')['state'],'stopped unavailable')
    def test_active_wait_not_masked_by_other_task(self):
        self.op('attach');desktop.note_hook(self.root)
        st=State();scope=root_id(self.root);st.arm(scope,'one');st.status('one','holding')
        st.arm(scope,'two');st.status('two','ready')
        self.assertEqual(self.op('snapshot')['state'],'holding')
    @unittest.skipUnless(os.name=='nt','Windows PowerShell')
    def test_windows_powershell_generated_command_and_spaces(self):
        import base64
        self.op('attach');p,_=install.paths(self.root)
        cmd=json.loads(p.read_bytes())['hooks']['UserPromptSubmit'][0]['hooks'][0]['command']
        data=json.dumps({'hook_event_name':'UserPromptSubmit','session_id':'s','cwd':str(self.root),'prompt':'plain'})
        ps="$OutputEncoding=[Text.UTF8Encoding]::new($false); '"+data.replace("'","''")+"' | "+cmd
        exe=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        r=subprocess.run([str(exe),'-NoProfile','-NonInteractive','-EncodedCommand',base64.b64encode(ps.encode('utf-16le')).decode()],capture_output=True,timeout=15)
        self.assertEqual(r.returncode,0,r.stderr[-300:]);self.assertEqual(json.loads(r.stdout)['decision'],'block')
