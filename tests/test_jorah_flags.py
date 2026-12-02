"""Grimor, 2026-12-02 (report 1577665389033169059): a level 3 cleric with no quest flags; Go to from the Blue Tower to
Newhaven / the bank kept typing 'ask Jorah transport' (Jorah's teleport needs NeutralQuest 2+, the game says nothing at
all without it). The window had opened as another character (Qzyphus) and switched with New character…: that one's
quest flags stayed, and an 'abil' answer with an empty GrantedAbilities was never taken in, so they never went.
Now: an answered 'abil' drops quest flags it didn't list, and a quest-gated talk teleport that does nothing 4 times is
gone round (with its other wordings) instead of being sent 8 times per wording."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_jorah_flags"))
from mudpilot import config
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"; st.char_class = "Cleric"
st.known_abils = {"127": 3}                            # what the window opened with (the other character's)
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
out, logs = [], []
class T:
    connected = True
    def send_line(self, x): out.append(x)
s.telnet = T()
b.log = lambda m, *a, **k: logs.append(m)
s.log = b.log
g.level = 3; g.hp = g.max_hp = 61; g.char_class = "Cleric"
g.max_hp_read = True; g.strength = 50; g.picklocks = 10      # (st read: no parking for it)
TOWER, BANK = (1, 2327), (1, 297)

def jorah(r):
    return any("jorah" in (e.dir or "").lower() for e in (r or ()))

s.route_char()
r = w.route(TOWER, BANK, level=3)
check(f"with the stale NeutralQuest 3 the bank route uses Jorah ({len(r or ())} steps)", jorah(r))

# 1. 'abil' answered (worn rows, an empty GrantedAbilities): the stale flag goes
t0 = time.time() - 5
b._abil_read = ("sent", t0)
for line in ("Worn Items", "AC(2)                      438", "ManaRegen(145)             10", "",
             "Spell effects", "", "GrantedAbilities", ""):
    g._scan_abil_table(line)
b._take_abil_answer(time.time())
check(f"stale quest flag dropped ({ {k: v for k, v in g.abil_rows.items() if k[0] == 'granted'} })",
      not any(k[0] == "granted" for k in g.abil_rows))
check(f"saved flags cleared ({st.known_abils})", st.known_abils == {})
s.route_char()
r = w.route(TOWER, BANK, level=3)
check(f"now the bank route walks ({len(r or ())} steps, no Jorah)", r and not jorah(r))

# a board that never answers 'abil': nothing is dropped
g.abil_rows[("granted", 127)] = (3, 0.0); g.abil_seen_at = 0
b._abil_read = ("sent", time.time() - 5)
b._take_abil_answer(time.time())
check("no answer at all: flags kept", g.abil_rows.get(("granted", 127)) == (3, 0.0))
g.abil_rows.pop(("granted", 127), None); w.forget_routes()

# 2. the walker: the teleport planned anyway (say the flags were wrong) and the game ignores it
g.abil_rows[("granted", 127)] = (3, time.time())
s.route_char()
g.candidates = [TOWER]
b.goto(BANK)
check(f"Go to planned through Jorah ({b.path and [x.move for x in b.path.steps][:3]})",
      b.path and any("jorah" in str(x.move).lower() for x in b.path.steps))
mv = next(str(x.move) for x in b.path.steps if "jorah" in str(x.move).lower())
g.abil_rows.pop(("granted", 127), None)              # (the truth: no flag)
s.route_char()
rounds = []
real_round = b.route_around
def spy(here_, d, why):
    rounds.append((here_, d, why))
    return real_round(here_, d, why)
b.route_around = spy
b._resends = (None, 0)
for i in range(5):
    if rounds:
        break
    b._resend_guard(TOWER, mv)
check(f"gone round after 4 silent tries, not 8 ({len(rounds)} round(s), try {i})", rounds and i == 4)
fe = getattr(w, "failed_edges", {}) or {}
check(f"every Jorah wording struck off ({sorted(d for (rm, d) in fe if rm == TOWER)})",
      all((TOWER, d) in fe for d in w.room(TOWER).exits if "jorah" in d))
check(f"re-planned the long way ({b.path and len(b.path.steps)} steps)",
      b.path and not any("jorah" in str(x.move).lower() for x in b.path.steps))
check("quest flags asked again", getattr(b, "_quest_poke", 0) > time.time() - 5)

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
