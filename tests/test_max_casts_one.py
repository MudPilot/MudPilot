"""Grimor (12-02, level 3 Cleric, Max casts in a row = 1): "harm kobold thief", then "a kobold thief" straight after,
before the cast's round went off — the attack replaced the spell and it never cast. The last allowed cast now gets
its round ("You cast … at" / "You attempt to cast") before melee takes over, and the *Combat Off* that our own
switch to melee causes doesn't reset the count (or it would cast again)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
w, b = s.world, s.bot
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st.char_class = "Cleric"; st.auto_combat = True; st.auto_spells = True; st.max_off_casts = 1
st.attack_spells = ["harm"]   # (12-11: no spell set = no spells)
st.char_level = 3; s.state.level = 3; s.state.max_ma = 18; s.state.ma = 18; s.state.max_hp = 61; s.state.hp = 61
s.state.known_spells = st.known_spells = ["harm", "bles"]
kt = w.monster_names["kobold thief"]
mobs = [("kobold thief", kt)]


def go():
    sent.clear(); b.fight(mobs)
    return list(sent)


c = go()
check(f"opens with harm ({c})", any(x.startswith("harm") for x in c))
s.state.in_combat = True
c = go()
check(f"right after: no attack yet — the cast's round hasn't gone off ({c})", not any(x.startswith("a ") for x in c))
b.note_line("You attempt to cast harm, but fail.")
b.note_line("You cast harm at kobold thief for 11 damage!")
c = go()
check(f"after the cast round: melee ({c})", "a kobold thief" in c)
b.note_line("*Combat Off*"); b.note_line("*Combat Engaged*")
b._melee_on = True
c = []
for _ in range(3):
    b._cool.clear(); c += go()
check(f"the *Combat Off* from switching to melee doesn't start the count over ({c})",
      not any(x.startswith("harm") for x in c))
# no cast line ever shows (lag, a missed line): it doesn't hold melee forever
b.x._casts_this_fight = 1; b.x._cast_unresolved = time.time() - 30; b._melee_on = False; b._cool.clear()
c = go()
check(f"cast line never seen: melee after the wait ({c})", "a kobold thief" in c)
# the fight really ended (kill): next fight casts again
b._kill_at = time.time()
b.note_line("*Combat Off*")
check("a kill's *Combat Off* starts the count over", b.x._casts_this_fight == 0)
s.state.in_combat = False; b._kill_at = 0; b._cool.clear(); b._last_spell = None; b._cast_sent_at = 0
b._melee_on = False
c = go()
check(f"next fight opens with harm again ({c})", any(x.startswith("harm") for x in c))
# no limit (0): unchanged — keeps casting, never held
st.max_off_casts = 0
check("Max casts 0: nothing held", not b.x.last_cast_pending(10))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
