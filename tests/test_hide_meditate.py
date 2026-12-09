"""Qzyphus, 2026-12-08 ("more resting when it shouldn't be"): Hide while resting sent 'hide' every 30 s (each Enter's
room view counted as new), and on Paradigm hiding stands you up from meditating — nearly every meditate ended after one
tick at ~45-50% mana and the walk went on. In the next room a buff then counted as 'our own spell stood us up mid-rest'
and he sat back down at 35% mana / 94% HP. Now: hide once a rest per room, never while meditating; a rest the walk went
on from is over."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st); s._no_log_file = True
sent = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T(); s._entered = True
s.log = lambda *a, **k: None
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g = s.bot, s.state
b.send = lambda c, *a, **k: sent.append(c)
st.auto_hide, st.hide_cmd = True, "hide"

# ---- hide
fn = b.misc_tick
st.auto_light = st.auto_search = False
g.set_room((1, 1))
def run():
    b._cool.pop("hide", None)
    sent.clear()
    fn()
    return "hide" in sent
g.resting, g.meditating = True, True
check("meditating: no 'hide' (it stands you up)", not run())
g.meditating = False
check("resting: hides", run())
g.view_seq += 5
check("…once per room, not every room view", not run())
g.resting = False; run()
g.resting = True
check("a new rest: hides again", run())
g.set_room((1, 2))
check("another room: hides again", run())

# ---- a rest the walk went on from is over
st.auto_rest, st.use_meditate, st.meditate_cmd, st.rest_cmd = True, True, "medi", "rest"
st.rest_below_hp, st.rest_until_hp, st.rest_below_ma, st.rest_until_ma = 70, 95, 30, 75
st.smart_rest = False; st.auto_regen_gear = False
g.max_hp, g.hp, g.max_ma, g.ma = 466, 437, 198, 70        # 94% HP, 35% mana
g.resting = g.meditating = False; g.in_combat = False
b._rest_begun = True; b._rest_room = (1, 1); b._last_spell_at = time.time() - 1; b._cool.clear()
g.set_room((1, 2))
sent.clear()
check(f"walked on, buff in the next room: doesn't sit back down ({sent})",
      not b.should_rest([], False) and "rest" not in sent and "medi" not in sent)
g.set_room((1, 1)); g.hp = 466
b._rest_begun = True; b._rest_room = (1, 1); b._last_spell_at = time.time() - 1; b._cool.clear()
sent.clear()
check(f"same room (own spell mid-rest): still sits back down ({sent})", b.should_rest([], False) and "medi" in sent)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
