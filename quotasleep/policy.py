"""Pure policy: explicit subscription bucket, no extrapolated or guessed quota."""
from dataclasses import dataclass
import math


class Unknown(ValueError):
    pass


class ExpiredWindow(Unknown):
    """The provider still reports a window that has already rolled over."""


@dataclass(frozen=True)
class Window:
    remaining: float
    reset: float


def windows(result, now):
    if not isinstance(result, dict):
        raise Unknown('invalid response')
    buckets = result.get('rateLimitsByLimitId')
    bucket = buckets.get('codex') if isinstance(buckets, dict) and buckets else result.get('rateLimits')
    if not isinstance(bucket, dict) or bucket.get('limitId') not in ('codex', None):
        raise Unknown('no unambiguous Codex subscription bucket')
    out = {}
    for key in ('primary', 'secondary'):
        data = bucket.get(key)
        if not isinstance(data, dict):
            raise Unknown('missing window')
        duration, used, reset = (data.get(k) for k in ('windowDurationMins','usedPercent','resetsAt'))
        if duration not in (300, 10080) or duration in out:
            raise Unknown('unexpected window durations')
        if type(used) not in (int,float) or not math.isfinite(used) or not 0 <= used <= 100:
            raise Unknown('invalid utilization')
        if type(reset) in (int,float) and math.isfinite(reset) and 0 < reset <= now:
            raise ExpiredWindow('expired quota window')
        if type(reset) not in (int,float) or not math.isfinite(reset) or not now < reset <= now + duration*60 + 600:
            raise Unknown('missing, stale or implausible reset')
        out[duration] = Window(100-used,reset)
    if bucket.get('rateLimitReachedType') and all(v.remaining > 0 for v in out.values()):
        raise Unknown('account reports an unexplained limit')
    return out


def low_windows(rows, reserve):
    if not 1 <= reserve <= 30:
        raise ValueError('reserve must be 1..30 percent')
    return {k:v.reset for k,v in rows.items() if v.remaining <= reserve}
