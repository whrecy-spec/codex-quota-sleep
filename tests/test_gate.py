import math,time,unittest
from quotasleep.gate import wait
from quotasleep.policy import windows,Unknown,low_windows


def limits(now,r=99,w=99,reset=None,week=None):
    def win(n,p,t): return {'windowDurationMins':n,'usedPercent':100-p,'resetsAt':t}
    return {'rateLimits':{'limitId':'codex','primary':win(300,r,reset if reset is not None else now+18000),'secondary':win(10080,w,week if week is not None else now+604800)}}


class Clock:
    def __init__(self): self.t=1000
    def now(self): return self.t
    def sleep(self,s): self.t+=s


class GateTests(unittest.TestCase):
    def simulate(self,fn,cap=100,cancel=None,poll=5):
        self.clock=Clock(); self.events=[]; self.calls=0
        def probe(): self.calls+=1; return fn(self.clock.now())
        return wait(probe,8,cap,cancel or (lambda:False),self.events.append,self.clock.now,self.clock.now,self.clock.sleep,poll)
    def test_ready(self):
        self.assertEqual(self.simulate(lambda t:limits(t)),'ready'); self.assertEqual(self.calls,1)
    def test_equality_enters_gate(self):
        self.assertEqual(self.simulate(lambda t:limits(t,8),cap=4),'timed out')
    def test_natural_reset(self):
        self.assertEqual(self.simulate(lambda t:limits(t,1 if t<1010 else 98,reset=1010 if t<1010 else t+18000)),'ready')
        self.assertEqual(self.events[-1],'released')
    def test_wait_both_windows(self):
        self.assertEqual(self.simulate(lambda t:limits(t,3 if t<1005 else 99,4 if t<1020 else 99,1005 if t<1005 else t+18000,1020 if t<1020 else t+604800)),'ready')
        self.assertGreaterEqual(self.clock.now(),1020)
    def test_no_release_on_percentage_bounce(self):
        self.assertEqual(self.simulate(lambda t:limits(t,2 if t<1005 else 96,reset=1100),cap=15),'timed out')
    def test_early_window_roll(self):
        self.assertEqual(self.simulate(lambda t:limits(t,4 if t<1005 else 95,reset=1050 if t<1005 else 1300)),'ready')
    def test_not_guess_from_expired_time(self):
        self.assertEqual(self.simulate(lambda t:limits(t,0,reset=1006)),'quota unavailable')
    def test_recent_unknown_not_safe(self):
        self.assertEqual(self.simulate(lambda t:{}),'quota unavailable'); self.assertEqual(self.calls,3)
    def test_outage_recovers(self):
        self.assertEqual(self.simulate(lambda t:{} if t<1010 else limits(t)),'ready')
    def test_cancel_while_waiting(self):
        self.assertEqual(self.simulate(lambda t:limits(t,1),cancel=lambda:self.clock.now()>=1002),'cancelled')
    def test_5h_simulation(self):
        self.assertEqual(self.simulate(lambda t:limits(t,1 if t<19000 else 99,reset=19000 if t<19000 else t+18000),cap=20000,poll=180),'ready')
        self.assertLess(self.calls,110)
    def test_reached_with_full_exhaustion(self):
        r=limits(1000,0);r['rateLimits']['rateLimitReachedType']='limit_reached'
        self.assertEqual(windows(r,1000)[300].remaining,0)
    def test_ambiguous_reached(self):
        r=limits(1000);r['rateLimits']['rateLimitReachedType']='unknown'
        with self.assertRaises(Unknown):windows(r,1000)
    def test_select_codex_not_first(self):
        r=limits(1000);r['rateLimitsByLimitId']={'other':{},'codex':r['rateLimits']}; self.assertEqual(len(windows(r,1000)),2)
    def test_wrong_bucket(self):
        r=limits(1000);r['rateLimitsByLimitId']={'other':{}}
        with self.assertRaises(Unknown):windows(r,1000)
    def test_bad_fields(self):
        for field,values in [('windowDurationMins',[True,10080,None,999]),('usedPercent',[-1,101,float('nan'),False,'12']),('resetsAt',[1000,1,999999999,float('inf')])]:
            for v in values:
                with self.subTest(field=field,v=v):
                    r=limits(1000);r['rateLimits']['primary'][field]=v
                    with self.assertRaises(Unknown):windows(r,1000)
    def test_invalid_reserve(self):
        with self.assertRaises(ValueError):low_windows({},0)
