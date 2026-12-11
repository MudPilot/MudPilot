"""Qzyphus, 2026-12-11: the Stats window said "type exp" again. The 12-04 fix works exp needed out of 'st', but only
blesses, doors and routing ever send 'st' - a character with no blesses (this Ranger) never read it after a restart.
Now a quiet moment sends 'st' once when the exp numbers aren't known (at most 3 tries, 5 min apart)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Qzyphus"; cfg.board = "Paradigm"
cfg.auto_combat = False; cfg.auto_rest = False; cfg.auto_spells = False; cfg.auto_regen_gear = False
cfg.auto_bless = True; cfg.buffs = []
s = Session(cfg); s._no_log_file = True
s.log = lambda *a, **k: None
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T(); s._entered = True
s._connected_at = time.time() - 60
b, st = s.bot, s.state
sent = []
b.send = lambda c, **k: sent.append(c)
b._read_quest_flags = lambda: False
st.candidates = [(1, 3)]
st.last_prompt = "[HP=683/683,MA=116/116]:"
st.hp, st.max_hp = 683, 683

def ticks(n=5):
    for _ in range(n):
        st.pending.clear()
        b.tick()

ticks()
check(f"no blesses, exp not known: reads 'st' ({sent})", sent.count("st") == 1)
ticks()
check("...once, not every tick", sent.count("st") == 1)
# the answer comes in: no more asking
for ln in ("     Name: Qzyphus                        Lives/CP:      9/0",
           "     Race: Human       Exp: 900000000       Perception:     77",
           "    Class: Ranger      Level: 50            Stealth:         0"):
    st._scan_status_lines(ln)
b._cool.pop("exp_st", None)
sent.clear(); ticks()
check(f"st read: no more 'st' ({sent})", "st" not in sent)
# a board whose 'st' never shows Exp: stops after 3 tries
st.st_exp = None
b._exp_st_tries = 0
n = 0
for _ in range(6):
    b._cool.pop("exp_st", None)
    sent.clear(); ticks(1); n += sent.count("st")
check(f"no Exp: in 'st': gives up after 3 tries ({n})", n == 3)
# never in a fight
b._exp_st_tries = 0; b._cool.pop("exp_st", None)
st.in_combat = True
sent.clear(); ticks(1)
check(f"not mid-fight ({sent})", "st" not in sent)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
