"""Grimor (Cleric 20), 2026-12-10 (report-20261210-075235): "abil spam while buying/reading scrolls". At the Blue
Tower priest shop every 'read <scroll>' (learning a spell: 'read disr', 'read divine f', 'read god') sent 'abil' a few
seconds later - 'read' is a quest-command word. A spell scroll is routine now; 'read sign' / 'read book' still re-read."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
g.candidates = [(1, 3308)]

def poked(cmd):
    b._quest_poke = 0
    b.note_quest_cmd(cmd)
    return b._quest_poke > 0

for cmd in ("read disr", "read divine f", "read divine", "read god", "read godst", "read undead",
            "read scroll of disrupt", "read scroll"):
    check(f"'{cmd}' (a spell scroll) doesn't re-read abil", not poked(cmd))
for cmd in ("read sign", "read book", "read plaque", "ask commander orb", "say hello"):
    check(f"'{cmd}' still re-reads abil", poked(cmd))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
