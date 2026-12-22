"""Omni party 12-21 05:38: Tank dropped to the ground (-4 HP) in 7/1340; the leader aided once and walked on to fetch
two escaped members. Tank lay alone, the game took him out of the party without a word, and the leader looped 3.5 hours
without him. Dan: "heal him and invite him back to party".
1. a member who drops: the walk holds while they're down (par shows them below 0), lets go once par shows them up;
2. out of the party but still lying here: invited back, still held;
3. a member gone from a fresh 'par' with no line saying why: the leader notices (invite if here, fetch if not)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.party_comeback = True
st.auto_spells = False; st.auto_rest = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent, logs = [], []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
w, b, g = s.world, s.bot, s.state
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
room = (1, 364)
r = w.room(room)
g.candidates = [room]; g.max_hp, g.hp = 300, 300
b.x._own_party = True
def row(hp, t=None, guess=False):
    return {"class": "Warrior", "ma": 100, "hp": hp, "rank": "", "t": t or time.time(), "flags": "", **({"guess": True} if guess else {})}
g.party = {"Tester": row(100), "Tank": row(40)}
g.view = RoomView(r.name, set(r.exits), [])
g.view.players = ["Tank"]

# 1. drops: held
b.x.note_line("Tank drops to the ground!")
h = b.walk_holds()
check(f"member drops: walk held ({h})", any("Tank is down" in v for v in h.values()))
check("…logged", any("Tank is down" in l for l in logs))
time.sleep(0.01)
g.party["Tank"] = row(-3)
check("par shows them below 0: still held", any("Tank is down" in v for v in b.walk_holds().values()))
time.sleep(0.01)
g.party["Tank"] = row(12)
h = b.walk_holds()
check(f"par shows them up: hold lets go ({h})", not any("Tank is down" in v for v in h.values())
      and any("back up" in l for l in logs))

# 2. out of the party, still lying here: invited back, held
sent.clear()
g.party = {"Tester": row(100), "Tank": row(40)}
b.x.note_line("Tank drops to the ground!")
g.party = {"Tester": row(100)}
h = b.walk_holds()
check(f"out of the party but here: invited back ({sent})", any(c.strip().lower() == "invite tank" for c in sent))
check("…and still held", any("Tank is down" in v for v in h.values()))
g.view.players = []
check("gone from the room and the party: not held any more (comeback's job)",
      not any("Tank is down" in v for v in b.walk_holds().values()))
b._downed = {}

# 3. silent drop from 'par'
cb = s.comeback
sent.clear(); logs.clear()
g.party = {"Tester": row(100), "Hog": row(100)}
g.party_seq += 1
cb.tick()
g.view.players = ["Hog"]
g.party = {"Tester": row(100)}
g.party_seq += 1
cb.tick()
check(f"gone from par without a word, in the room: invited back ({sent})",
      any(c.strip().lower() == "invite hog" for c in sent))
sent.clear(); logs.clear()
g.party = {"Tester": row(100), "Hog": row(100)}
g.party_seq += 1
cb.tick()
g.view.players = []
b.walking = True
g.party = {"Tester": row(100)}
g.party_seq += 1
called = []
cb._ask_where = lambda n, ask=True: called.append(n) or setattr(cb, "fetch", {"name": n, "phase": "asked", "t": time.time()})
cb.tick()
check(f"gone from par without a word, not here: goes to find them ({called}, {logs[-3:]})",
      called == ["Hog"] and "Hog" in cb.missing)
# a line said why: not treated as silent
cb.missing.clear(); cb.fetch = None; called.clear()
g.party = {"Tester": row(100), "Hog": row(100)}
g.party_seq += 1
cb.tick()
cb.feed_line("Hog just disconnected!!!")
g.party = {"Tester": row(100)}
g.party_seq += 1
cb.tick()
check(f"'just disconnected' line: the silent-drop check stays out of it ({called})", not called)
b.walking = False
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
