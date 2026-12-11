"""Qzyphus 12-11 ('resting above threshold after disease ended'): a 'rest while we wait' that outlives the wait
(the walk then stood still for a door) turned into a full rest — gear swap ('You sat down yourself') and on to
'Rest until' 95% from 84% HP with 'Rest below HP' 60. Once the wait is over it stays a sit-down the walk ends."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
from mudpilot import config
from mudpilot.session import Session

ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def send_raw(self, x): pass
    def close(self): pass


def fresh(**kw):
    st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
    for k, v in kw.items():
        setattr(st, k, v)
    s = Session(st); s._no_log_file = True
    s.telnet = T(); s._entered = True
    sent = []
    s.bot.send = lambda c, *a, **k: sent.append(c)
    s.send = lambda c, from_bot=False: sent.append(c)
    logs = []
    s.bot.log = lambda m, *a, **k: logs.append(m)
    return s, s.bot, s.state, sent, logs


KW = dict(rest_below_hp=60, rest_until_hp=95, rest_below_ma=30, rest_until_ma=80, auto_rest=True,
          rest_swap_on=True, pre_rest_cmd="eq crimson earrings", post_rest_cmd="eq cobra ear")

s, b, g, sent, logs = fresh(**KW)
g.max_hp, g.hp, g.max_ma, g.ma = 673, 566, 106, 104      # 84% HP, 98% mana: over both rest lines
b.idle_regen([])
check(f"waiting: sits down for the wait ({sent})", s.settings.rest_cmd in sent and b._idle_rest)
g.resting = True
sent.clear()
check("wait over: gets up ('done waiting')", not b.should_rest([], False) and b._rest_end == "done waiting")
for i in range(3):                                       # the walk is waiting on a door: still sitting
    r = b.should_rest([], False)
check(f"still sitting after the wait: not kept resting ({r})", not r)
check(f"no rest gear swap for it ({sent}, {logs})",
      not any(c.startswith("eq ") for c in sent) and not any("sat down yourself" in m for m in logs))

# HP falls under the rest line while still sitting: a real rest again
g.hp = 300
check("under 'Rest below HP' while sitting: rests", b.should_rest([], False))
g.hp = 566

# stood up, then the player types 'rest' himself: that one swaps gear as before
s, b, g, sent, logs = fresh(**KW)
g.max_hp, g.hp, g.max_ma, g.ma = 673, 566, 106, 104
b.idle_regen([]); g.resting = True
b.should_rest([], False)
g.resting = False
b.should_rest([], False)
check("standing up clears it", not getattr(b, "_idle_rest_over", False))
g.resting = True
b._cool = {}
sent.clear()
b.should_rest([], False)
check(f"a rest you type yourself still gets the gear swap ({sent})", any(c.startswith("eq ") for c in sent))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
