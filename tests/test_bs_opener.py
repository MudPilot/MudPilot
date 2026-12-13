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
g.sneaking = True        # (a backstab needs a sneak: tests/test_bs_needs_sneak.py)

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
# 'bs {target}' as the melee command with the box unticked: the box wins — a plain attack (12-12, Dan)
atk = b._opening_attack("bs orc", "orc", 1)
check(f"'bs' melee command with backstabs off = plain attack ({atk})", atk == "a orc" and b._bs_try is None)

# -- the real fight(): a backstab first, then once it lands (*Combat Engaged*) 'bash' goes out once
sent = []
b.send = lambda c, *a, **k: sent.append(c)
st.bs_attacks, st.attack_cmd, st.backstab_weapon = True, "bash {target}", ""
st.attack_spells, st.auto_spells = [], False
b._bs_try = b._bs_follow = None
rec = s.world.monster_names.get("orc") or next(iter(s.world.monster_names.values()))
mob = (rec["name"], rec)
g.in_combat, b._melee_on = False, False
g.sneaking = True
b._attack_sent_at = 0
b.fight([mob])
check(f"fight() opens with the backstab ({sent})", any(c.startswith("bs ") for c in sent))
sent.clear()
g.in_combat, b._melee_on = True, True
b._cool = {}
b.fight([mob])
check(f"…nothing while the backstab's still to land ({sent})", not any(c.startswith("bash ") for c in sent))
from mudpilot.ansi import Style
s._line([("You surprise the orc and stab it for 300 damage!", Style())])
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
b._bs_wait = time.time() - 6.5     # (a round + 1 s: it lands on the next round, up to 5 s away)
b.fight([mob])
check(f"no 'You surprise' in a round and a second: runs ({fled})", fled)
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

# -- (12-12, Dan) the blade stays on after the room's cleared; the usual weapon only when it's needed
Sty = __import__("mudpilot.ansi", fromlist=["Style"]).Style
st.backstab_weapon, st.main_weapon, st.bs_attacks, st.attack_cmd = "heartseeker", "deathcoil", True, "a {target}"
st.bs_run_on_fail = False
b._bs_back = ["eq deathcoil", "eq darkwood shield"]
b._held = "heartseeker"
sent.clear()
g.sneaking = False
s._line([("*Combat Off*", Sty())])
check(f"*Combat Off*: blade stays on ({sent})", not sent and b._bs_back)
# next fight opens with a backstab (sneaking): no swap at all
g.in_combat, b._melee_on, g.sneaking = False, False, True
b._bs_try = None; b._attack_sent_at = 0; b._cool = {}; b._attack_backoff_until = 0
g.carrying = "heartseeker (Weapon Hand)"
b.fight([mob])
check(f"next backstab: no 'eq' ({sent})", any(c.startswith("bs ") for c in sent) and not any(c.startswith("eq ") for c in sent))
# it lands and the fight goes on: usual weapon (and shield)
sent.clear()
g.in_combat, b._melee_on = True, True
b.fight([mob])
s._line([("You surprise the orc and stab it for 300 damage!", Sty())])
b._bs_landed_at = time.time() - 2; b._cool = {}
b.fight([mob])
check(f"landed, still fighting: usual weapon back ({sent})", "eq deathcoil" in sent and "eq darkwood shield" in sent)
# a fight that can't open with a backstab (not sneaking): usual weapon before the attack
sent.clear()
b._bs_back = ["eq deathcoil"]; b._held = "heartseeker"
g.in_combat, b._melee_on, g.sneaking = False, False, False
b._bs_try = None; b._attack_sent_at = 0; b._cool = {}; g.hidden_room = None
b.fight([mob])
check(f"not sneaking: usual weapon, then attack ({sent})", sent[:1] == ["eq deathcoil"] and any(c.startswith("a ") for c in sent[1:]))
# after a restart (nothing remembered) but holding the blade: still swaps
sent.clear()
b._bs_back = None; b._held = "heartseeker"; b._bs_off = ""
b._attack_sent_at = 0; b._cool = {}; b._bs_try = None
b.fight([mob])
check(f"holding the blade after a restart: usual weapon first ({sent})", sent[:1] == ["eq deathcoil"])

# -- smart sneak with backstabs on sneaks into every room
import inspect
src = inspect.getsource(type(b).walk)
check("smart sneak counts backstabs", "bs_on" in src)

# -- (12-12) gear changes end the sneak; the blade goes on before the sneak, never in the monster's room
g.sneaking = True
s._line([("You are now holding heartseeker.", Sty())])
check("'You are now holding' ends the sneak", not g.sneaking)
# in the monster's room, blade not in hand: a plain attack, no swap (it would end the sneak)
sent.clear()
b._held = "deathcoil"; b._bs_back = None; b._bs_off = ""
g.carrying = "deathcoil (Weapon Hand), darkwood shield (Off-Hand), heartseeker"
g.in_combat, b._melee_on, g.sneaking = False, False, True
b._bs_try = None; b._attack_sent_at = 0; b._cool = {}
b.fight([mob])
# (12-13 report: sneaking with the blade not in hand, it opened with a plain 'a' — it backstabs with what's in hand)
check(f"blade not in hand in the monster's room: backstab with what's in hand, no gear change ({sent})",
      any(c.startswith("bs ") for c in sent) and not any(c.startswith(("eq ", "remove ")) for c in sent))
# walking with an empty room: the blade goes on, then the sneak
sent.clear(); b._cool = {}
g.sneaking = False                                # (sneaking, the swap waits — it would end the sneak)
b._bs_ready()
check(f"walking: blade on before sneaking ({sent})", "eq heartseeker" in sent and not g.sneaking and b._bs_back)

# -- (12-12, Dan) the blade goes back on as soon as the room's clear, before leaving
from mudpilot.gamestate import RoomView
st.auto_sneak = True
b._held = "deathcoil"; b._bs_back = None; b._cool = {}
sent.clear()
s._line([("*Combat Off*", Sty())])
b._bs_rearm = time.time() - 2
g.in_combat = False
g.view = RoomView("Black Foothills", {"N"}, [("displacer cat", None)], [], [], time.time())
b._bs_rearm_tick(time.time())
check(f"a monster still here: no swap yet ({[c for c in sent if c.startswith('eq ')]})", "eq heartseeker" not in sent)
g.view = RoomView("Black Foothills", {"N"}, [], [], [], time.time())
b._cool = {}
b._bs_rearm_tick(time.time())
check(f"room clear: blade on straight away ({[c for c in sent if c.startswith(('eq ','remove '))]})", "eq heartseeker" in sent)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
