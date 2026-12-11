"""Report 2026-12-11: Go to from the Floating Citadel Great Hall (1/160) to the Guildmaster's Office (1/546) kept typing
'ask Lord code' (MME: NeutralQuest = 2 and alignment checked; the game says nothing when it fails) and stopped "the
only way", while 'ask Lord teleport' goes to the same Town Square room with no check at all.
Now: a talk teleport that needs nothing is planned ahead of a checked one to the same room, and going round a failed
checked wording only strikes off the wordings with the same check."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_lord_teleport"))
from mudpilot import config
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_class = "Ranger"
st.known_abils = {"127": 2}                            # NeutralQuest 2: 'ask Lord code' plans too
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
out, logs = [], []
class T:
    connected = True
    def send_line(self, x): out.append(x)
s.telnet = T()
b.log = lambda m, *a, **k: logs.append(m)
s.log = b.log
g.level = 50; g.hp = g.max_hp = 673; g.char_class = "Ranger"
g.max_hp_read = True; g.strength = 80; g.picklocks = 60
HALL, GM, SQUARE = (1, 160), (1, 546), (1, 224)

ex = w.room(HALL).exits
check(f"both wordings go to Town Square ({ex['@ask lord code'].to}, {ex['@ask lord teleport'].to})",
      ex["@ask lord code"].to == SQUARE and ex["@ask lord teleport"].to == SQUARE)
check("'ask Lord teleport' needs nothing, 'ask Lord code' is checked",
      not w.talk_gated(ex["@ask lord teleport"]) and w.talk_gated(ex["@ask lord code"]))
order = [d for d in ex if d.startswith("@ask lord") and ex[d].to == SQUARE]
check(f"the unchecked wording comes first ({order})", order and order[0] == "@ask lord teleport")

s.route_char()
r = w.route(HALL, GM, level=50)
moves = [e.dir for e in (r or ())]
check(f"route from the Great Hall asks the Lord 'teleport' ({moves[:3]})",
      r and "@ask lord teleport" in moves and not any("code" in m or "word" in m for m in moves))

# the walker: a checked wording was planned (say an old route) and did nothing — going round it keeps 'teleport'
s.route_char()
g.candidates = [HALL]
b.goto(GM)
check(f"Go to planned ({b.path and [x.move for x in b.path.steps][:3]})", b.path and b.path.steps)
w.failed_edges = {}
b.route_around(HALL, "@ask lord code", "'ask Lord code' from 1/160 did nothing (4 tries)")
fe = getattr(w, "failed_edges", {}) or {}
check(f"the code wordings are struck off ({sorted(d for (rm, d) in fe if rm == HALL)})",
      all((HALL, d) in fe for d in ("@ask lord code", "@ask lord code word", "@ask lord codeword", "@ask lord word")))
check("'ask Lord teleport' is not", (HALL, "@ask lord teleport") not in fe)
check(f"re-planned through 'ask Lord teleport' ({b.path and [x.move for x in b.path.steps][:3]})",
      b.path and any("teleport" in str(x.move).lower() for x in b.path.steps)
      and not any("code" in str(x.move).lower() for x in b.path.steps))
check("not stopped as 'the only way'", not any("staying with it" in m for m in logs))

print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
