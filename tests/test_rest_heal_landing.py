"""Hunt 12-20 rest. (1) Our own heal on the way: don't sit down and @wait the leader on the HP from before it lands
(stock Dimebag 12-19/20: 'grhe', then '@wait (resting)' + 'rest' 60 ms later, the heal took 69% → 88% and '@ok' went
out in the same second — 36 needless @wait/@ok pairs). (2) The rest log's reason matches the numbers: a rest our own
spell stood us up from, back down short of 'Rest until', no longer says "HP below 70% (90%)"."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"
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
b, g, x = s.bot, s.state, s.bot.x
b.send = lambda c, *a, **k: sent.append(c)
x.send = lambda c, *a, **k: sent.append(c)
st.auto_rest, st.use_meditate, st.meditate_cmd, st.rest_cmd = True, True, "medi", "rest"
st.rest_below_hp, st.rest_until_hp, st.rest_below_ma, st.rest_until_ma = 70, 80, 60, 70
st.smart_rest = False; st.auto_regen_gear = False
st.party_wait_msg, st.party_resume_msg = "@wait", "@ok"
# a follower of Miserable
g.party = {"Miserable": {"hp": 100, "ma": 100, "t": time.time()}, "Dimebag": {"hp": 69, "ma": 68, "t": time.time()}}
x.leader = lambda: "Miserable"
x.leading = lambda: False
g.max_hp, g.hp, g.max_ma, g.ma = 245, 169, 166, 113        # 69% HP, 68% mana
g.resting = False; g.in_combat = False

def reset():
    sent.clear(); b._cool.clear()
    b._rest_begun = False; b._fled = False; b._rest_reason = None
    x._sent_wait = False; x.__dict__.pop("_hold_reasons", None)

# 1. a heal on ourselves just went out, HP not moved yet: wait for it — no rest, no @wait
reset()
b._self_heal_sent = (time.time(), g.hp)
r = b.should_rest([], False)
check(f"heal on the way: holds this tick ({r})", r is True)
check(f"…but doesn't sit or tell the leader @wait ({sent})", not any(c in ("rest", "medi") or "@wait" in c for c in sent))
# 2. the heal lands: 88% — over the rest line, no rest at all
g.hp = 215
r = b.should_rest([], False)
check(f"heal landed over the line: no rest ({sent})", not r and not any(c in ("rest", "medi") or "@wait" in c for c in sent))
# 3. a heal that never shows (missed / fizzled): after HEAL_LAND_SECS it rests as before
reset(); g.hp = 169
b._self_heal_sent = (time.time() - b.HEAL_LAND_SECS - 0.5, g.hp)
r = b.should_rest([], False)
check(f"heal result never came: rests and tells the leader ({sent})", r and "rest" in sent and any("@wait" in c for c in sent))
# 4. heal_tick records a heal on ourselves
reset(); g.hp = 169; b._self_heal_sent = None
st.auto_heal, st.heal_cmd, st.heal_pct = True, "mihe", 90
st.party_heal = False
b.slot_free = lambda: True
b.early_in_round = lambda: True
b.heal_tick()
h = getattr(b, "_self_heal_sent", None)
check(f"heal_tick: a heal on ourselves is noted ({sent}, {h})", "mihe" in sent and h and h[1] == 169)
# 5. reason text: back down after our own spell at 86% HP / 65% mana (rest below 70 / 60, until 90 / 70)
reset()
st.rest_until_hp = 90
g.hp, g.ma = 211, 108                                       # 86% HP, 65% mana
b._self_heal_sent = None
b._rest_begun = True; b._last_spell_at = time.time() - 1; b._rest_room = g.room
r = b.should_rest([], False)
why = b._rest_reason or ""
check(f"keep-down rest: sat back down ({sent})", r and ("medi" in sent or "rest" in sent))
check(f"…reason doesn't claim 'HP below 70%' at 86% ({why!r})", "below 70%" not in why and "short of 'Rest until'" in why)
# 6. a real line crossing still reads as before, rounded down (59.6% mana isn't 'below 60% (60%)')
reset()
g.hp, g.ma = 245, 99                                        # 100% HP, 59.6% mana
b._rest_begun = False; b._last_spell_at = 0
r = b.should_rest([], False)
why = b._rest_reason or ""
check(f"mana under the line: reason ({why!r})", why == "mana below 60% (59%)")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
