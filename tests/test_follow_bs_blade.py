"""Report 12-31 (a ninja following a party): "not equipping backstab weapon to bs". The walker puts the backstab
blade on before its 'sn' (_bs_ready); a follower never walks a step, so _follow_sneak sneaked in each clear room
with the usual weapon still in hand, and every fight was "Backstabbing with what's in hand — … goes on after this
fight". A follower now puts the blade on first (once a room), then sneaks."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b = s.bot
b.log = lambda m, *a, **k: None
b.send = lambda c, *a, **k: sent.append(c)
st.backstab_weapon, st.main_weapon = "ebony ninjato", "poisoned shuriken"
st.auto_sneak = st.bs_attacks = True
st.sneak_cmd = "sn"


def feed(*ls):
    for ln in ls:
        s._line([(ln, Style())])


feed("You are carrying poisoned shuriken (Weapon Hand), ebony ninjato, rope and grapple")
b._held = "poisoned shuriken"; b._inv_stale = False
b.x._following = "Mayhem"
b.walking = False
gs = b.st
gs.candidates = [(15, 155)]; gs.view = None; gs.sneaking = False; gs.in_combat = False; gs.resting = False
gs.need_refresh = False
b._sneak_hopeless = lambda: False
sent.clear()
b._follow_sneak()
check(f"following: the blade goes on before the sneak ({sent})",
      "eq ebony ninjato" in sent and "sn" in sent and sent.index("eq ebony ninjato") < sent.index("sn"))

# same room again (a re-sneak after the view changed): no second 'eq' spam
sent.clear(); gs.sneaking = False; gs.view_seq = (getattr(gs, "view_seq", 0) or 0) + 1
b._follow_sneak()
check(f"same room: one 'eq' a room ({sent})", "sn" in sent and not any(c.startswith("eq ") for c in sent))

# already holding the blade: just sneak
b._held = "ebony ninjato"
gs.candidates = [(15, 156)]; sent.clear()
b._follow_sneak()
check(f"holding the blade: just 'sn' ({sent})", sent == ["sn"])

# backstabs off: never swaps
st.bs_attacks = False; b._held = "poisoned shuriken"
gs.candidates = [(15, 157)]; sent.clear(); gs.sneaking = False
b._follow_sneak()
check(f"backstabs off: no swap ({sent})", not any(c.startswith("eq ") for c in sent))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
