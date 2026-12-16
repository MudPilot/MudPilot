"""Dan, 2026-12-08: "Sometimes you don't want to wait for rest to full" — the ⏩ next to Rest (Bot.skip_rest), or
Rest switched off and back on, gets up and carries on when you're over the rest lines (Rest below HP / MA %). Rest
off-and-on under a line keeps resting as usual; a ⏩ click under a line gets up anyway (12-12). Rest off still lets it
go on regardless."""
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
st.rest_below_hp, st.rest_until_hp, st.rest_below_ma, st.rest_until_ma = 60, 100, 30, 90
st.smart_rest = st.auto_regen_gear = st.rest_up_on_tick = st.rest_smart_full = st.rest_on_tick = False
g.set_room((1, 1)); g.in_combat = False
g.max_hp, g.max_ma = 400, 200

def resting(hp, ma):
    g.hp, g.ma = hp, ma
    g.resting = True
    b._rest_begun, b._rest_room, b._rest_skip, b._rest_end = True, (1, 1), 0, None
    b._cool.clear()

# over both lines, short of rest-until: keeps resting until skipped
resting(320, 120)                        # 80% HP, 60% mana
check("over the lines, short of 'rest until': keeps resting", b.should_rest([], False))
logs.clear()
check("⏩ skips it", b.skip_rest())
check(f"…said in the log ({logs[-1:]})", logs and "Rest skipped" in logs[-1])
check("…and it gets up / carries on", not b.should_rest([], False))
check(f"…ended as 'skipped by you' ({b._rest_end})", b._rest_end == "skipped by you")
check("…the rest is over (no @ok left hanging)", not b._rest_begun)
g.resting = False
b._last_spell_at = time.time()           # a buff right after: the own-spell rule mustn't sit it back down
check("a buff straight after doesn't sit it back down", not b.should_rest([], False))

# under a line: ⏩ still gets up (12-12 report: players read ⏩ as 'get up now') — see test_rest_skip_force.py
resting(200, 120)                        # 50% HP — under 'Rest below HP' 60
logs.clear()
check("under 'Rest below HP': skipped anyway", b.skip_rest())
check(f"…says so ({logs[-1:]})", logs and "skipping anyway" in logs[-1] and "HP 50%" in logs[-1])
check("…gets up", not b.should_rest([], False))
g.resting = False; b._rest_skip, b._rest_skip_force = 0, None

# not resting at all: nothing to skip
g.resting = False; b._rest_begun = False; b._rest_skip = 0; g.hp, g.ma = 400, 200
logs.clear()
check("not resting: nothing to skip", not b.skip_rest() and logs and "nothing to skip" in logs[-1])

# the skip doesn't stick: the next time we drop under a line, it rests as usual
resting(320, 120); b.skip_rest(); b.should_rest([], False); g.resting = False
g.hp = 200; b._cool.clear(); sent.clear()
check("later, under the line again: rests as usual", b.should_rest([], False) and ("rest" in sent or "medi" in sent))
check("…the skip is cleared", not b._rest_skip)

# Rest off, then back on — over the lines: carries on
resting(320, 120)
g.resting = False                        # Rest off: the walk went on and stood us up, _rest_begun still set
st.auto_rest = False; b._auto_rest_was = True
b.tick()                                 # sees Rest off
st.auto_rest = True
logs.clear()
b.tick()                                 # sees it back on
check(f"Rest off then on, over the lines: skipped ({logs[:3]})", b._rest_skip and any("Rest skipped" in m for m in logs))
b._cool.clear(); sent.clear()
check("…doesn't sit back down", not b.should_rest([], False) and "rest" not in sent and "medi" not in sent)
# Rest off, then back on — under a line: rests
resting(200, 120); g.resting = False
st.auto_rest = False; b.tick(); st.auto_rest = True; b.tick()
check("Rest off then on, under the line: not skipped", not b._rest_skip)
b._cool.clear(); sent.clear()
check("…sits back down", b.should_rest([], False))

# Grimor, 12-10: ⏩ during 'Danger ahead — resting to 100% HP first' (a step hold, not should_rest): let it go too
resting(380, 120)                        # 95% HP, over both lines
check("before ⏩: the danger top-up may hold the step", not b._rest_barred())
b.skip_rest()
check("after ⏩: danger / hurt-ahead top-ups don't hold the step", b._rest_barred())
g.hp = 200
check("…but not once you're under a rest line", not b._rest_barred())
b._rest_skip = time.time() - 31; g.hp = 380
check("…nor after 30 s", not b._rest_barred())

# 0.8.258 (player report "stuck on resting to full at 100%, can't skip"): Hands off on — ⏩ says so, not 'carrying on'
resting(380, 120)
b._rest_skip = 0
st.hands_off = True
said = []
_log = b.log
b.log = lambda m, *a, **k: said.append(m)
r = b.skip_rest()
check(f"Hands off: ⏩ says Hands off is on ({said[-1:]})", r is False and said and "Hands off is on" in said[-1])
st.hands_off = False
b.log = _log

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
