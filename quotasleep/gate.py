"""One synchronous safe-point wait; never starts another turn or approves anything."""
import time
from .policy import ExpiredWindow, Unknown, windows, low_windows


def wait(probe, reserve, max_wait, cancelled, state=lambda _:None,
         wall=time.time, mono=time.monotonic, sleep=time.sleep, poll=180, observe=lambda kind,rows:None):
    start=mono(); observed={}; awaiting=False; failures=0; had_error=False
    if not 1 <= reserve <= 30 or not 0 < max_wait <= 21600 or not 0 < poll <= 300:
        raise ValueError('invalid guard configuration')
    while True:
        if cancelled():
            return 'cancelled'
        if mono()-start >= max_wait:
            return 'timed out'
        try:
            rows=windows(probe(),wall()); low=low_windows(rows,reserve); failures=0
            if cancelled():
                return 'cancelled'
            if mono()-start >= max_wait:
                return 'timed out'
            for k,t in low.items():
                observed[k]=min(observed.get(k,t),t)
            if had_error:
                observe('provider_recovered',rows); had_error=False
            if not low and all(wall()>=t or rows[k].reset>t for k,t in observed.items()):
                if awaiting: observe('released',rows)
                state('released' if awaiting else 'ready'); return 'ready'
            observe('sample' if awaiting else 'holding',rows)
            state('holding'); awaiting=True
            # Wake at reset, and periodically recheck for an early natural refresh.
            delays=[t-wall()+1 for t in low.values() if t>wall()]
            delay=min([poll]+delays)
        except (Unknown, OSError, TimeoutError) as error:
            failures+=1; had_error=True; state('quota unavailable')
            stale=isinstance(error,ExpiredWindow)
            observe('expired_reading' if stale else 'provider_unavailable',None)
            near_reset=stale or any(0 <= wall()-t <= 125 for t in observed.values())
            if failures >= (5 if near_reset else 3):
                return 'quota unavailable'
            delay=min(poll,(5,15,30,60)[failures-1]) if near_reset else poll
        until=min(mono()+delay,start+max_wait)
        while mono()<until:
            if cancelled():
                return 'cancelled'
            sleep(max(0,min(2,until-mono())))
