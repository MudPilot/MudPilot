"""12-12, a ranger's report (Sneak by on): 'bs small sandworm' → *Combat Engaged* → 'e' — the walk stepped out of the
room before our own backstab landed, so it was thrown away. While our backstab is still to land, Sneak by keeps the
fight and the walk doesn't step on."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.ansi import Style
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
line = lambda t: s._line([(t, Style())])
st.bs_attacks, st.attack_cmd, st.bs_cmd = True, "a {target}", "bs {target}"
st.backstab_weapon, st.main_weapon = "heartseeker", "deathcoil"
st.auto_combat, st.sneak_by, st.attack_last = True, True, False
st.attack_spells, st.auto_spells = [], False
sent = []
b.send = lambda c, *a, **k: sent.append(c)
clock = getattr(s, "clock", None)
if clock is not None:
    clock.period = 5.0
b._held_now = lambda: False

rec = s.world.monster_names.get("orc") or next(iter(s.world.monster_names.values()))
mob = (rec["name"], rec)
g.carrying = "heartseeker (Weapon Hand), deathcoil"
b._held = "heartseeker"
b.walking = True
g.candidates = [(1, 1)]

check("nothing pending to start with", not b._bs_pending())
g.sneaking = True; g.in_combat = False
b._melee_on, b._attack_sent_at, b._bs_try, b._cool = False, 0, None, {}
b.fight([mob])
check(f"opens with the backstab ({sent})", any(c.startswith("bs ") for c in sent))
check("sent, not engaged yet: pending", b._bs_pending())
line("*Combat Engaged*")
g.in_combat = True
b.fight([mob])
check("engaged: still waiting for it to land", b._bs_pending())

# Sneak by: the sneak's gone (*Combat Engaged*), the room even looks too stacked to fight — our backstab still wins
b._sneak_stacked = lambda mobs: (True, 999.0, 100)
check("Sneak by keeps the fight while our backstab's on its way", b._sneak_by_filter([mob], False) == [mob])
check("…not running from the room", not b._sneak_running())

# the walk doesn't step on
sent.clear()
b.walk([mob], True)
check(f"walk: no step while the backstab's to land ({sent})", not sent and "Backstabbing" in b.status)

# it lands: nothing pending any more
line(f"You surprise loose an arrow and strike {rec['name']} for 454 damage!")
check("landed: not pending", not b._bs_pending())

# one that never lands is let go after a round and a second
b._bs_wait = time.time() - 6.5
b._bs_try = None
check("6.5 s and nothing: not pending", not b._bs_pending())
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
