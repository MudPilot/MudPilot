"""2026-11-29 bug hunt (rest): a bless or heal cast mid-meditate stands you up. The 0.8.225 'own spell mid-rest: keep
resting' rule only looked at HP, so with HP fine and mana between 'rest below' and 'rest until' the walk went on short
(party Miserable: blur at 47% mana, rest until 70 — walked on; Revolution sent the leader @ok early). Mana counts too
now; a rest with HP still short carries on as before (a rest stays a rest)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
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
st.auto_rest, st.use_meditate, st.meditate_cmd, st.rest_cmd = True, True, "medi", "rest"
st.rest_below_hp, st.rest_until_hp, st.rest_below_ma, st.rest_until_ma = 70, 90, 40, 70
st.smart_rest = False; st.auto_regen_gear = False; st.safe_rest_steps = 0
g.resting = False; g.in_combat = False

def stood_up(hp, ma, spell_ago=1.0):
    sent.clear()
    g.max_hp, g.hp, g.max_ma, g.ma = 741, hp, 466, ma
    b._rest_begun = True; b._last_spell_at = time.time() - spell_ago; b._cool.clear()
    return b.should_rest([], False)

# party Miserable 2026-11-29 19:27:49: meditating, the tick took him to 47%, then 'blur' stood him up
check("blur stood us up at 47% mana (until 70): still sitting", stood_up(711, 221))
check(f"…back to meditating ({sent})", "medi" in sent and "rest" not in sent)
check("mana at 'rest until' after the spell: up and walking", not stood_up(711, 330))
check("not our own spell (moved / something else, 10 s ago): no change — walk on", not stood_up(711, 221, 10))
# HP still short of 'rest until' (an HP rest stood up by our heal) and mana in between: still a rest, as before
check("HP rest stood up by our heal: still sitting", stood_up(600, 280))
check(f"…and it's a rest ({sent})", "rest" in sent and "medi" not in sent)
# rest below MA 0 (a melee character): mana never keeps us down
st.rest_below_ma = 0
check("no mana rest line: mana doesn't keep us down", not stood_up(711, 100))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
