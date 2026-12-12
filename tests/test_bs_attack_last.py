"""A ranger's report (2026-12-12): "switched to non-bs weapon before bs landed". With attack last on, a party member
joining straight after the opening 'bs' got answered with another 'bs' — the game toggled *Combat Off* / *Engaged*,
the backstab was thrown away, and that *Combat Off* cleared the wait for it, so the usual weapon went straight back
on. Now attack last waits for the backstab to land (or fail) and then re-attacks with the melee command, never 'bs'."""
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
st.attack_last, st.auto_combat = True, True
st.attack_spells, st.auto_spells = [], False
sent = []
b.send = lambda c, *a, **k: sent.append(c)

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
b.fight([mob])                                   # (the tick after: backstab waiting to land)

# a party member joins: attack last must not re-send the backstab
b._attack_after_party("Grimor")
check(f"member joins before the backstab lands: no 'bs' re-sent ({sent})", not any(c.startswith("bs") for c in sent))
check("…the answer is kept for later", getattr(b, "_al_pending", None) is not None)
b._al_pending_tick(time.time())
check(f"pending tick while still waiting: nothing sent ({sent})", not sent)
b._al_last_call(time.time())
check(f"last call: no 'bs' either ({sent})", not any(c.startswith("bs") for c in sent))
b.fight([mob])
check(f"usual weapon not put back before the backstab lands ({sent})", not any(c.startswith("eq ") for c in sent))

# the backstab lands: the member's join is answered with the melee command
line(f"You surprise the {rec['name']}!")
b._bs_try = None
b._al_pending_tick(time.time())
check(f"after it lands: re-attack with the melee command, not bs ({sent})",
      f"a {tgt}" in sent and not any(c.startswith("bs") for c in sent))
check("attack last remembers the melee command", b._attack_cmd[0] == f"a {tgt}")

# a non-backstab attack still re-sends straight away (unchanged)
sent.clear()
b._attack_cmd = (f"a {tgt}", time.time() - 3)
b._al_answered = {}
b._attack_after_party("Grimor")
check(f"plain attack: member join answered at once ({sent})", sent == [f"a {tgt}"])
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
