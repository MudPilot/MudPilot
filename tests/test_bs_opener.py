"""A ranger's ask (2026-12-11): "a more straightforward settings UI for this, such as mega's 'Do BS attacks'" and
"atm I have bs in the melee command slot, but what would I do if I want to bs and then bash/smash for regular
melee?" — 'Open each fight with a backstab' + its own backstab command; the melee command (bash…) once it lands; a
backstab that doesn't start the fight falls back to melee; a monster-count limit; shield off for the backstab."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None

# -- the opening attack
st.bs_attacks, st.attack_cmd, st.bs_cmd = True, "bash {target}", "bs {target}"
atk = b._opening_attack("bash orc", "orc", 1)
check(f"opens with the backstab ({atk})", atk == "bs orc")
check(f"…bash queued for once it lands ({b._bs_follow})", b._bs_follow and b._bs_follow[0] == "bash orc")
atk = b._opening_attack("bash orc", "orc", 1)
check(f"a backstab that didn't start the fight: melee next ({atk})", atk == "bash orc")
b._bs_try = None
st.bs_max_mobs = 1
atk = b._opening_attack("bash orc", "orc", 3)
check(f"3 here with a limit of 1: no backstab ({atk})", atk == "bash orc")
st.bs_max_mobs = 0
b._bs_try = None
st.attack_cmd = "a {target}"
atk = b._opening_attack("a orc", "orc", 2)
check(f"plain attack as melee: backstab, nothing to send after ({atk}, {b._bs_follow})",
      atk == "bs orc" and b._bs_follow is None)
# off: as before
st.bs_attacks = False; b._bs_try = None
check("off: the melee command as it is", b._opening_attack("bash orc", "orc", 1) == "bash orc")
# the old way, 'bs {target}' as the melee command: still opens with it, plain attack as the fallback
atk = b._opening_attack("bs orc", "orc", 1)
check(f"old 'bs' melee command still backstabs ({atk})", atk == "bs orc")
check(f"…and falls back to a plain attack ({b._opening_attack('bs orc', 'orc', 1)})",
      b._opening_attack("bs orc", "orc", 1) == "a orc")

# -- the real fight(): a backstab first, then once it lands (*Combat Engaged*) 'bash' goes out once
sent = []
b.send = lambda c, *a, **k: sent.append(c)
st.bs_attacks, st.attack_cmd, st.backstab_weapon = True, "bash {target}", ""
st.attack_spells, st.auto_spells = [], False
b._bs_try = b._bs_follow = None
rec = s.world.monster_names.get("orc") or next(iter(s.world.monster_names.values()))
mob = (rec["name"], rec)
g.in_combat, b._melee_on = False, False
b._attack_sent_at = 0
b.fight([mob])
check(f"fight() opens with the backstab ({sent})", any(c.startswith("bs ") for c in sent))
sent.clear()
g.in_combat, b._melee_on = True, True
b._cool = {}
b.fight([mob])
check(f"…then bash once it's in ({sent})", any(c.startswith("bash ") for c in sent))
sent.clear(); b._cool = {}
b.fight([mob])
check(f"…and not again ({sent})", not any(c.startswith("bash ") for c in sent))

# -- shield off for the backstab (a one-handed blade) when asked
g.carrying = "longsword (Weapon Hand), darkwood shield (Off-Hand), shortsword"
b._bs_off = ""
st.bs_remove_shield = False
pre, back = b._bs_swap("shortsword")
check(f"one-handed blade: shield stays on ({pre})", pre == ["eq shortsword"])
st.bs_remove_shield = True
pre, back = b._bs_swap("shortsword")
check(f"…'take my shield off' on: off, blade, then back ({pre} / {back})",
      pre == ["remove darkwood shield", "eq shortsword"] and back == ["eq longsword", "eq darkwood shield"])

# -- run if the backstab fails: it started the fight, but no "You surprise …" came
fled = []
b.flee = lambda *a, **k: fled.append(1)
st.bs_run_on_fail = True
b._bs_try = ("orc", time.time()); b._attack_cmd = ("bs orc", time.time()); b._bs_follow = None
g.in_combat, b._melee_on = True, True
b.fight([mob])
check("backstab started the fight: waiting to see it land", getattr(b, "_bs_wait", None) and not fled)
b._bs_wait = time.time() - 5
b.fight([mob])
check(f"no 'You surprise' in 5 s: runs ({fled})", fled)
fled.clear()
b._bs_try = ("orc", time.time()); b._attack_cmd = ("bs orc", time.time())
b.fight([mob])
s._line([("You surprise the orc and stab it for 300 damage!", __import__("mudpilot.ansi", fromlist=["Style"]).Style())])
b._bs_wait and setattr(b, "_bs_wait", time.time() - 5)
b.fight([mob])
check("it landed: no running", not fled)
st.bs_run_on_fail = False

# -- still holding the blade when a spell goes out: normal weapon first
sent.clear()
b._bs_back = ["eq longsword"]
sp = next(iter(s.world.spells.values())) if getattr(s.world, "spells", None) else {"Number": 1, "Short": "mmis"}
try:
    b._cast_pick(sp, 10, 1.0, "test", mob, rec, "orc", 1)
except Exception as ex:
    print("(cast pick raised after the swap:", ex, ")")
check(f"normal weapon back before casting ({sent[:2]})", sent[:1] == ["eq longsword"] and not b._bs_back)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
