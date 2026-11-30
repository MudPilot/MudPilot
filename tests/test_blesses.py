"""Bless lengths go by the game's level, not a stale Settings level (bug hunt 2026-11-30: party Miserable's setting
said 46 at level 55, so bladed sphere was recast with ~44 s of its 180 left); a bless Paradigm casts without a
'You cast…' line learns its start line from 'st' (bladed sphere, manashield)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.spells import spell_duration
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
b, gs = s.bot, s.state
st.char_level = 46
st.bless_margin_secs = 15
blsh = {"name": "blsh", "cast": "blsh", "enabled": True}
st.buffs = [blsh]
sp = b.spell_for_cast("blsh")
d46, d55 = spell_duration(sp, 46), spell_duration(sp, 55)
check(f"bladed sphere grows with level ({d46}s -> {d55}s)", sp and d55 > d46)
gs.level = 55                                   # 'st' said Level: 55
check("bless level = the game's", b.bless_level() == 55)
check(f"recast goes by level 55 ({b.auto_recast(blsh)}s)", b.auto_recast(blsh) == d55 - b.bless_margin(blsh))
b._buff_cast["blsh"] = time.time() - (d46 - 10)      # past the old level-46 recast time
need, why = b.buff_status(blsh)
check(f"not recast early ({why})", not need)
gs.level = 0
check("no game level yet: the setting", b.bless_level() == 46)
gs.level = 55
# start line learned from 'st' right after a cast (no 'You cast…' line on Paradigm)
b._buff_cast["blsh"] = time.time() - 18
ST = ["Name: Miserable Revolution             Lives/CP:      9/5",
      "Willpower: 50     Charm:   50          MagicRes:       87",
      "You feel weak and powerless! (33s)",
      f"You are surrounded by a sphere of blades! ({d55 - 18}s)"]
for l in ST:
    b.note_line(l)
check(f"start line learned from st ({blsh.get('on_msg')!r})",
      blsh.get("on_msg") == "You are surrounded by a sphere of blades!" and blsh.get("on_msg_learned"))
# an old cast (not fresh): nothing learned
blur = {"name": "blur", "cast": "blur", "enabled": True}
st.buffs = [blsh, blur]
b._buff_cast["blur"] = time.time() - 300
b._st_read = 0
for l in ST[:2] + ["You are blurred! (27s)"]:
    b.note_line(l)
check("old cast: no start line guessed", not blur.get("on_msg"))
# fresh cast but the length doesn't fit: nothing learned
b._buff_cast["blur"] = time.time() - 3
b._st_read = 0
for l in ST[:2] + ["You feel weak and powerless! (33s)"]:
    b.note_line(l)
check("a line of the wrong length isn't taken", not blur.get("on_msg"))
# a fitting line: learned
b._st_read = 0
for l in ST[:2] + [f"You are blurred! ({spell_duration(b.spell_for_cast('blur'), 55) - 3}s)"]:
    b.note_line(l)
check("blur's line learned once it fits", blur.get("on_msg") == "You are blurred!")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
