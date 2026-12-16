"""Hunt 12-06 fight_openers. PVE Miserable 12-06 (0.8.227.38 traces): 7 of 56 'Dangerous fight — mist' openers went out
a second or two after a bless (mans/blur) or into a round our attack spell already had, and the game said "You have
already cast a spell this round!". The mist never went up, but the opener counted it as cast and the nuke went on
without it. Now a refused curse goes again once the round's slot is free (no try used); a fizzle is a try, like a
resist. Same for the pre-attack spell, which also waits for a free slot before it goes."""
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

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.danger_opener_spell = "mist"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g, w = s.bot, s.state, s.world
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
s.log = lambda m, *a, **k: None
chief = w.monster_names["stone giant chieftain"]
guard = next(m for m in w.monsters.values() if m.get("num") == 640)
g.view = RoomView("Stone Encampment, Chieftain's Tent", ["south"])
g.view.t = time.time()
g.view.monsters = [("stone giant guard", guard), ("stone giant guard", guard), ("stone giant chieftain", chief)]
g.candidates = [(16, 1095)]
g.level, g.cls = 63, 5
g.hp, g.max_hp, g.ma, g.max_ma = 900, 972, 580, 582
b.spell_ok = lambda sp, n=1: True
b.s.spellbook.useless = lambda rec, sp: False
slot = {"free": True}
b.slot_free = lambda: slot["free"]
b._late_round = lambda cmd, sp: False
b._cool = {}
mobs = list(g.view.monsters)

# --- the danger opener's curse is refused: it isn't 'cast'
b._dopen = None; b._danger_open_done = False
sent.clear()
check("mist goes out", b._danger_opener(mobs, "a boss") is True and sent == ["mist"])
slot["free"] = False
b.note_line("You have already cast a spell this round!")
b._dopen["sent"] = b._dopen["sent"] - 0.5 if b._dopen["sent"] else 0.0
r = b._danger_opener(mobs, "a boss")
check(f"refused: the opener isn't done, the nuke waits ({r})", r is True and not b._danger_open_done)
check("…and no try was used", b._dopen["tries"] == 0)
sent.clear(); slot["free"] = True
r = b._danger_opener(mobs, "a boss")
check(f"next round: mist again ({sent})", r is True and sent == ["mist"])
b._dopen["sent"] -= 0.5
r = b._danger_opener(mobs, "a boss")
check(f"cast this time: the nuke goes 0.4 s later ({r})", r is False and b._danger_open_done)

# an 'already cast' that belongs to another spell (a bless sent after the curse) doesn't reset the curse
b._dopen = None; b._danger_open_done = False; b._cool = {}; slot["free"] = True
sent.clear(); b._danger_opener(mobs, "a boss")
b._last_spell_cmd = "blur"
b.note_line("You have already cast a spell this round!")
check("someone else's refusal: the curse still counts as cast", b._dopen["sent"] > 0)

# a fizzle: again, as a try (3 at most)
b._dopen = None; b._danger_open_done = False; b._cool = {}; slot["free"] = True
sent.clear(); b._danger_opener(mobs, "a boss")
b.note_line("You attempt to cast mystic mist, but fail.")
b._dopen["sent"] -= 0.5
check("fizzle: the opener waits to mist again", b._danger_opener(mobs, "a boss") is True and not b._danger_open_done)
# a resist by a little guy still doesn't count (Dan's rule)
b._dopen = None; b._danger_open_done = False; b._cool = {}; slot["free"] = True
sent.clear(); b._danger_opener(mobs, "a boss")
b.note_line("You attempt to cast mystic mist on stone giant guard, but the spell is resisted!")
b._dopen["sent"] -= 0.5
check("a guard resisting: the nuke goes", b._danger_opener(mobs, "a boss") is False)

# --- the pre-attack spell
st.danger_opener_spell = ""
st.auto_preattack = True; st.pre_attack_spell = "mist"; st.pre_attack_min_mobs = 1
b._pre_done, b._pre_tries, b._pre_sent = False, 0, 0.0
g.in_combat = False
b._cool = {}; slot["free"] = False
sent.clear()
r = b._pre_attack(mobs, chief, "chief")
check(f"pre-attack waits for a free slot ({sent})", r is True and not sent)
slot["free"] = True; b._cool = {}
r = b._pre_attack(mobs, chief, "chief")
check(f"pre-attack goes once the slot's free ({sent})", r is True and sent == ["mist"])
b.note_line("You have already cast a spell this round!")
check("pre-attack refused: not done, no try used", not b._pre_done and b._pre_tries == 0 and not b._pre_sent)
sent.clear(); slot["free"] = True
r = b._pre_attack(mobs, chief, "chief")
check(f"pre-attack again ({sent})", r is True and sent == ["mist"])
b.note_line("An opalescent white mist billows through the room!")
check("0.1 s later: still letting it land", b._pre_attack(mobs, chief, "chief") is True)
b.step_lags = [0.1] * 5                      # a quick board: the game answers in ~0.1 s
b._pre_sent -= 0.5
check("out of combat, nothing refused by 0.4 s: instant — the attack goes now, not ~6 s later",
      b._pre_attack(mobs, chief, "chief") is False)
# 0.8.258 (report, a board ~1 s away): the refusal came after 0.4 s — counted as cast, straight to melee
b._pre_done, b._pre_tries, b._pre_sent = False, 0, 0.0
b._cool = {}; slot["free"] = True; g.in_combat = False
b.step_lags = [1.0] * 5
sent.clear(); b._pre_attack(mobs, chief, "chief")
b._pre_sent -= 0.6
check("~1 s lag: 0.6 s on, still waiting for the game's answer", b._pre_attack(mobs, chief, "chief") is True)
b.note_line("You have already cast a spell this round!")
check("…the refusal lands at 1 s: not done, it goes again", not b._pre_done and b._pre_tries == 0 and not b._pre_sent)
sent.clear(); b._cool = {}
r = b._pre_attack(mobs, chief, "chief")
check(f"…and the next try is the spell, not melee ({sent})", r is True and sent == ["mist"])
b._pre_sent -= 1.4
check("…nothing refused by 1.3 s: done, the attack goes", b._pre_attack(mobs, chief, "chief") is False)
b.step_lags = []
# a pre-attack spell that engaged combat (it fires on the round): the attack still waits for that round
b._pre_done, b._pre_tries, b._pre_sent = False, 0, 0.0
b._cool = {}; slot["free"] = True; g.in_combat = False
b._pre_attack(mobs, chief, "chief")
g.in_combat = True; b._pre_sent -= 0.5
check("engaged combat: waits for its round", b._pre_attack(mobs, chief, "chief") is True)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
