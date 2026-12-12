"""12-12 report: "skip button wouldn't skip resting for mana" — ⏩ refused at 29% mana with 'Rest below MA' 30. Now a
click always gets up; under a rest line it says so in the log and doesn't sit back down for that same reason until the
next fight ends or 60 s pass. A new reason (HP under its line too) rests as usual."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st); s._no_log_file = True
sent, logs = [], []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g = s.bot, s.state
b.send = lambda c, *a, **k: sent.append(c)
b.log = lambda m, *a, **k: logs.append(m)
st.auto_rest, st.use_meditate, st.meditate_cmd, st.rest_cmd = True, True, "medi", "rest"
st.rest_below_hp, st.rest_until_hp, st.rest_below_ma, st.rest_until_ma = 60, 100, 30, 80
st.smart_rest = st.auto_regen_gear = st.rest_up_on_tick = st.rest_smart_full = st.rest_on_tick = False
g.set_room((1, 1)); g.in_combat = False
g.max_hp, g.max_ma = 400, 200

def resting(hp, ma):
    g.hp, g.ma = hp, ma
    g.resting = True
    b._rest_begun, b._rest_room, b._rest_skip, b._rest_end = True, (1, 1), 0, None
    b._rest_skip_force, b._rest_skip_fight = None, False
    b._cool.clear()

def sits():
    b._cool.clear(); sent.clear()
    return b.should_rest([], False) and ("rest" in sent or "medi" in sent)

# the report: mana 29% under 'Rest below MA' 30
resting(400, 58)
logs.clear()
check("⏩ under 'Rest below MA': skipped", b.skip_rest())
check(f"…log says it's skipping anyway ({logs[-1:]})", logs and "skipping anyway" in logs[-1] and "mana 29%" in logs[-1])
check("…gets up", not b.should_rest([], False))
check(f"…ended 'skipped by you' ({b._rest_end})", b._rest_end == "skipped by you")
g.resting = False
check("next tick: doesn't sit straight back down for mana", not sits())
check("…nor 40 s later", (setattr(b, "_rest_skip", time.time() - 40) or True) and not sits())
check("…the walk's danger/hurt top-up holds are let go too", b._rest_barred())

# a new reason: HP under its line as well → rests as usual
g.hp = 200
check("HP drops under its line too: rests", sits())
check("…the skip is cleared", not b._rest_skip)

# 60 s pass → rests again for mana
resting(400, 58); b.skip_rest(); b.should_rest([], False); g.resting = False
b._rest_skip = time.time() - 61
check("after 60 s: rests for mana again", sits())

# a fight ends → rests again
resting(400, 58); b.skip_rest(); b.should_rest([], False); g.resting = False
check("straight after the skip: up", not sits())
g.in_combat = True
b.tick()                                 # tick notes the fight
check("tick noted the fight", b._rest_skip_fight)
g.in_combat = False
check("fight over: rests for mana again", sits())

# Rest off and back on (not a click) under a line: still keeps resting
resting(400, 58); g.resting = False
st.auto_rest = False; b._auto_rest_was = True; b.tick(); st.auto_rest = True; b.tick()
check("Rest off-and-on under the line: not skipped", not b._rest_skip)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
