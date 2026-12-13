"""A ranger's reports (2026-12-12): "opening fight with bs when not in stealth (just killed another mob)" and
"removing shield to equip bs weapon broke sneak, then still tried to bs". 'Open each fight with a backstab' sent
'bs' (shield off, blade on) with no sneak going — Paradigm just starts a plain fight with the wrong weapon. Now: a
backstab only while sneaking, or hidden in this room; otherwise the melee command and no weapon swap."""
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

def opener():
    b._bs_try = None
    return b._opening_attack("a wolf", "wolf", 1)

g.sneaking = False; g.hidden_room = None
check(f"not sneaking: plain attack ({opener()})", opener() == "a wolf")
line("Attempting to sneak...")
check(f"after 'Attempting to sneak...': backstab ({opener()})", g.sneaking and opener() == "bs wolf")
line("*Combat Engaged*")
check(f"a fight started (just killed another mob): no backstab ({opener()})", opener() == "a wolf")
line("Attempting to sneak...")
line("You don't think you're sneaking.")
check(f"sneak failed: plain attack ({opener()})", opener() == "a wolf")

# hidden (e.g. hide while resting) in this room: backstab; somewhere else: no
g.candidates = [(1, 1810)]
line("Attempting to hide...")
check(f"hidden in this room: backstab ({opener()})", g.hidden_room == (1, 1810) and opener() == "bs wolf")
g.candidates = [(1, 1811)]
check(f"moved on from where we hid: plain ({opener()})", opener() == "a wolf")
g.candidates = [(1, 1810)]
line("*Combat Engaged*")
check(f"combat ends the hide ({opener()})", opener() == "a wolf")

# the real fight(): no swap and no 'bs' when not sneaking
sent = []
b.send = lambda c, *a, **k: sent.append(c)
st.backstab_weapon, st.bs_remove_shield = "heartseeker", True
st.attack_spells, st.auto_spells = [], False
g.carrying = "deathcoil (Weapon Hand), darkwood shield (Off-Hand), heartseeker"
rec = s.world.monster_names.get("orc") or next(iter(s.world.monster_names.values()))
mob = (rec["name"], rec)
g.in_combat, b._melee_on, b._attack_sent_at, b._bs_try = False, False, 0, None
g.sneaking = False; b._cool = {}
b.fight([mob])
check(f"not sneaking: no shield off / blade swap / bs ({sent})",
      sent and not any(c.startswith(("remove", "eq", "bs ")) for c in sent))
sent.clear()
g.in_combat, b._melee_on, b._attack_sent_at, b._bs_try = False, False, 0, None
g.sneaking = True; b._cool = {}
b.fight([mob])
# (12-12: a gear change in the monster's room ends the sneak — the blade goes on while walking, before 'sn'.
#  Sneaking but the blade not in hand here: a plain attack, no gear change)
check(f"sneaking, blade not in hand: backstab with what's in hand, no swap ({sent})",
      any(c.startswith("bs ") for c in sent) and not any(c.startswith(("remove", "eq")) for c in sent))
sent.clear()
b._held = "heartseeker"
g.in_combat, b._melee_on, b._attack_sent_at, b._bs_try = False, False, 0, None
g.sneaking = True; b._cool = {}
b.fight([mob])
check(f"sneaking with the blade in hand: bs, no gear change ({sent})",
      any(c.startswith("bs ") for c in sent) and not any(c.startswith(("remove", "eq")) for c in sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
