"""12-12, a ranger's report "equipping bs weapon when bs is off": with "Open each fight with a backstab" unticked, a
melee command of 'bs {target}' still counted as backstabs on — it swapped to the backstab blade. Dan: the box wins
('bs {target}' as the melee command = a plain attack, no swap), and unticking it puts the usual weapon back straight
away out of a fight, not at the next fight in the monster's room."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
logs = []
b.log = lambda m, *a, **k: logs.append(m)
st.bs_attacks, st.attack_cmd, st.bs_cmd = False, "bs {target}", "bs {target}"
st.backstab_weapon, st.main_weapon, st.bs_remove_shield = "heartseeker", "deathcoil", False
st.auto_combat, st.attack_last, st.auto_sneak = True, False, True
st.attack_spells, st.auto_spells = [], False
sent = []
b.send = lambda c, *a, **k: sent.append(c)

rec = s.world.monster_names.get("orc") or next(iter(s.world.monster_names.values()))
mob = (rec["name"], rec)
tgt = b.target_word(mob)

# box off, melee command 'bs {target}', sneaking with the usual weapon in hand: a plain attack, no swap
g.carrying = "deathcoil (Weapon Hand), heartseeker"
b._held = "deathcoil"
g.sneaking = True; g.in_combat = False
b._melee_on, b._attack_sent_at, b._bs_try, b._cool = False, 0, None, {}
b.fight([mob])
check(f"plain attack, no backstab, no swap ({sent})", sent == [f"a {tgt}"])
check("…no backstab waited for", not getattr(b, "_bs_try", None))

# after a fight with the box off: the blade isn't readied for the next one
sent.clear()
g.view = RoomView("Somewhere", {"E"}, [], [], [], time.time())
b._bs_rearm = time.time() - 2
b._bs_rearm_tick(time.time())
check(f"box off: no backstab blade after the fight ({sent})", not any("heartseeker" in c for c in sent))

# box ticked, blade in hand (readied after the last fight) — then unticked
st.bs_attacks = True
b._held = "heartseeker"
b._bs_back = ["eq deathcoil"]
b._bs_rearm_tick(time.time())
sent.clear()
st.bs_attacks = False
g.in_combat = True
b._bs_rearm_tick(time.time())
check(f"unticked mid-fight: no gear change yet ({sent})", not sent)
g.in_combat = False
b._bs_rearm_tick(time.time())
check(f"out of the fight: usual weapon back on straight away ({sent})", sent == ["eq deathcoil"])
check("…said so", any("usual weapon back on" in m for m in logs))
sent.clear()
b._bs_rearm_tick(time.time())
check(f"…only once ({sent})", not sent)

# unticked while the shield came off for a two-handed blade: both go back
st.bs_attacks = True
b._held = "heartseeker"
b._bs_back = ["eq deathcoil", "eq darkwood shield"]
b._bs_rearm_tick(time.time())
st.bs_attacks = False
sent.clear()
b._bs_rearm_tick(time.time())
check(f"shield back too ({sent})", sent == ["eq deathcoil", "eq darkwood shield"])

# box ticked: the 'bs' opener is unchanged
st.bs_attacks = True; st.attack_cmd = "a {target}"
b._held = "heartseeker"; g.carrying = "heartseeker (Weapon Hand), deathcoil"
g.sneaking = True; g.in_combat = False
b._melee_on, b._attack_sent_at, b._bs_try, b._cool = False, 0, None, {}
sent.clear()
b.fight([mob])
check(f"box on: still opens with the backstab ({sent})", f"bs {tgt}" in sent)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
