"""A ranger's report (2026-12-12, 0.8.227.101): "still not always waiting for bs to land before re-attack". The
backstab goes off on the next combat round — up to a whole 5 s round on Paradigm — but MudPilot gave it 4 s: a 'bs'
sent just after a round was called failed, the usual weapon went on ('eq deathcoil' ends the fight) and attack last
answered the party member with a plain 'a'. The wait is now at least a round plus a second."""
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
st.backstab_weapon, st.main_weapon, st.bs_remove_shield = "heartseeker", "deathcoil", False
st.attack_last, st.auto_combat, st.bs_run_on_fail = True, True, False
st.attack_spells, st.auto_spells = [], False
sent = []
b.send = lambda c, *a, **k: sent.append(c)
clock = getattr(s, "clock", None)
if clock is not None:
    clock.period = 5.0

rec = s.world.monster_names.get("orc") or next(iter(s.world.monster_names.values()))
mob = (rec["name"], rec)
tgt = b.target_word(mob)
g.carrying = "heartseeker (Weapon Hand), deathcoil"
b._held = "heartseeker"
g.sneaking = True; g.in_combat = False
b._melee_on, b._attack_sent_at, b._bs_try, b._cool = False, 0, None, {}
b.fight([mob])
check(f"sneaking with the blade: opens with bs ({sent})", any(c.startswith("bs ") for c in sent))
sent.clear()
line("*Combat Engaged*")
g.in_combat = True
b.fight([mob])                                   # backstab waiting to land
check("waiting for the backstab", getattr(b, "_bs_wait", None))
b._attack_after_party("Grimor")                  # the member joins straight after
check(f"member join not answered yet ({sent})", not sent and getattr(b, "_al_pending", None))

# 4.5 s on — past the old 4 s, still inside the 5 s round: the backstab can still land
b._bs_wait -= 4.5
b._attack_cmd = (b._attack_cmd[0], b._attack_cmd[1] - 4.5)
b._al_pending = (b._al_pending[0], b._attack_cmd[1])
b._cool = {}
b.fight([mob])
check(f"4.5 s in: usual weapon not put back ({sent})", not any(c.startswith("eq ") for c in sent))
check("…still waiting for it", getattr(b, "_bs_wait", None))
b._al_pending_tick(time.time())
check(f"4.5 s in: attack last sends nothing ({sent})", not sent)

# it lands on the round: the join is answered with the melee command
line(f"You surprise loose an arrow and strike {rec['name']} for 454 damage!")
b._al_pending_tick(time.time())
check(f"after it lands: answered with the melee command ({sent})",
      f"a {tgt}" in sent and not any(c.startswith("bs") for c in sent))

# a backstab that never lands is still given up on after a round and a second
sent.clear()
b._bs_wait = time.time() - 6.5
b._bs_back = ["eq deathcoil"]
b._bs_landed_at = 0
b._cool = {}
b.fight([mob])
check(f"6.5 s and no backstab: gives up, usual weapon back ({sent})",
      getattr(b, "_bs_wait", None) is None and "eq deathcoil" in sent)

# 0.8.227.105 regression (report 12-13, "switched to non-bs weapon before bs could land"): in the fight with the
# backstab still to land, fight() picked a spell; send() held it, but melee was marked off and the next tick sent
# 'bs' again. Now fight() does nothing until the backstab lands or fails
sent.clear()
b._held = "heartseeker"; b._bs_back = ["eq deathcoil"]; b._bs_wait = None; b._bs_landed_at = 0
g.in_combat = False; g.sneaking = True; b._melee_on = False; b._attack_sent_at = 0; b._bs_try = None; b._cool = {}
b._attack_cmd = None
b.fight([mob])
check(f"opens with bs ({sent})", sent and sent[0].startswith("bs "))
line("*Combat Engaged*"); g.in_combat = True
sent.clear()
st.attack_spells, st.auto_spells = ["mmis"], True
for _ in range(4):
    b._cool = {}
    b.fight([mob])
check(f"backstab still to land: no second bs, no spell, no weapon swap ({sent})", not sent)
st.attack_spells, st.auto_spells = [], False
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
