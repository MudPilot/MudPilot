"""Grimor, 2026-12-04: "prev double casting after success". A 'due' prev fizzled ("You attempt to cast protection from
evil, but fail.") while the old one still had 6 s left; the 'st' right after showed '(6s)' and was taken as the new
cast's full length ("Learned prev lasts 6s"), so the real recast was followed by another prev 6 s later."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
s = Session(st); s._no_log_file = True
b = s.bot
b.log = lambda m, *a, **k: None
st.char_level = 8
prev = {"name": "prev", "cast": "prev", "on_msg": "You feel safe from evil!", "enabled": True}
st.buffs = [prev]
b.spell_for_cast = lambda c: {"Name": "protection from evil"} if c == "prev" else None
ST = lambda secs: ["Name: Grimor                           Lives/CP:      9/1",
                   "Race: Dwarf       Exp: 244523          Perception:     65",
                   f"You feel safe from evil! ({secs}s)"]

# a good cast: st right after teaches the full length
b._buff_cast["prev"] = time.time() - 2
for l in ST(147):
    b.note_line(l)
check(f"full length learned after a real cast ({b.learned_duration(prev)})", b.learned_duration(prev) in (148, 149, 150))

# recast 'due' with ~6 s left fizzles; st afterwards shows the OLD prev's 6 s
b._st_read = 0
b._buff_cast["prev"] = time.time()
b.note_line("You attempt to cast protection from evil, but fail.")
for l in ST(6):
    b.note_line(l)
check(f"a fizzled cast's st reading doesn't relearn the length ({b.learned_duration(prev)})",
      b.learned_duration(prev) in (148, 149, 150))

# the real recast after that still learns
b._st_read = 0
b._buff_off.clear()
b._buff_cast["prev"] = time.time() + 0.01
for l in ST(150):
    b.note_line(l)
check(f"the next good cast learns again ({b.learned_duration(prev)})", b.learned_duration(prev) in (150, 151, 152))

# not enough mana: same thing
b._st_read = 0
b._buff_cast["prev"] = time.time() + 0.02
b.note_line("You do not have enough mana to cast that spell.")
for l in ST(9):
    b.note_line(l)
check(f"'not enough mana' st reading doesn't relearn either ({b.learned_duration(prev)})",
      b.learned_duration(prev) in (150, 151, 152))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
